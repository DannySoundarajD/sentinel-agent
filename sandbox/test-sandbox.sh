#!/bin/bash
# Test script for Sentinel Sandbox environment

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

log_info() {
    echo -e "${BLUE}[TEST]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[PASS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[FAIL]${NC} $1"
}

# Check if services are running
check_services_running() {
    log_info "Checking if services are running..."
    
    local all_healthy=true
    
    # Check Sentinel
    if docker ps --filter "name=sentinel-sandbox" --format "table {{.Names}}\t{{.Status}}" | grep -q "sentinel-sandbox"; then
        log_success "Sentinel container is running"
    else
        log_error "Sentinel container is not running"
        all_healthy=false
    fi
    
    # Check browser container
    if docker ps --filter "name=sentinel-browser" --format "table {{.Names}}\t{{.Status}}" | grep -q "sentinel-browser"; then
        log_success "Browser container is running"
    else
        log_error "Browser container is not running"
        all_healthy=false
    fi
    
    # Check security proxy
    if docker ps --filter "name=sentinel-security-proxy" --format "table {{.Names}}\t{{.Status}}" | grep -q "sentinel-security-proxy"; then
        log_success "Security proxy is running"
    else
        log_error "Security proxy is not running"
        all_healthy=false
    fi
    
    # Check Redis
    if docker ps --filter "name=sentinel-redis" --format "table {{.Names}}\t{{.Status}}" | grep -q "sentinel-redis"; then
        log_success "Redis is running"
    else
        log_error "Redis is not running"
        all_healthy=false
    fi
    
    if [ "$all_healthy" = true ]; then
        log_success "All containers are running"
        return 0
    else
        return 1
    fi
}

# Test service health endpoints
test_health_endpoints() {
    log_info "Testing service health endpoints..."
    
    local all_healthy=true
    
    # Test browser CDP endpoint
    if curl -s --max-time 5 http://localhost:9222/json/version | grep -q '"Browser"'; then
        log_success "Browser CDP endpoint is healthy"
    else
        log_error "Browser CDP endpoint is not responding"
        all_healthy=false
    fi
    
    # Test security proxy health
    if curl -s --max-time 5 http://localhost:8081/health | grep -q '"status":"healthy"'; then
        log_success "Security proxy is healthy"
    else
        log_error "Security proxy is not healthy"
        all_healthy=false
    fi
    
    # Test security service API
    if curl -s --max-time 5 http://localhost:8082/health | grep -q '"status":"healthy"'; then
        log_success "Security service API is healthy"
    else
        log_error "Security service API is not healthy"
        all_healthy=false
    fi
    
    # Test Redis
    if docker exec sentinel-redis redis-cli ping 2>/dev/null | grep -q "PONG"; then
        log_success "Redis is responding"
    else
        log_error "Redis is not responding"
        all_healthy=false
    fi
    
    # Test Sentinel health (if dashboard is up)
    if curl -s --max-time 5 http://localhost:8080/api/health 2>/dev/null | grep -q "healthy"; then
        log_success "Sentinel dashboard is healthy"
    else
        log_warning "Sentinel dashboard may not be fully started"
    fi
    
    if [ "$all_healthy" = true ]; then
        log_success "All health endpoints are responding"
        return 0
    else
        return 1
    fi
}

# Test security policies
test_security_policies() {
    log_info "Testing security policies..."
    
    local all_passed=true
    
    # Test URL validation API
    log_info "Testing URL validation..."
    
    # Test blocked URL (localhost)
    local blocked_test=$(curl -s --max-time 5 -X POST http://localhost:8082/api/security/validate \
        -H "Content-Type: application/json" \
        -d '{"url": "http://localhost:8080"}')
    
    if echo "$blocked_test" | grep -q '"valid":false'; then
        log_success "localhost correctly blocked"
    else
        log_error "localhost should be blocked but was allowed"
        all_passed=false
    fi
    
    # Test allowed URL (public site)
    local allowed_test=$(curl -s --max-time 5 -X POST http://localhost:8082/api/security/validate \
        -H "Content-Type: application/json" \
        -d '{"url": "https://github.com"}')
    
    if echo "$allowed_test" | grep -q '"valid":true'; then
        log_success "github.com correctly allowed"
    else
        log_error "github.com should be allowed but was blocked"
        all_passed=false
    fi
    
    # Test malicious protocol (javascript:)
    local malicious_test=$(curl -s --max-time 5 -X POST http://localhost:8082/api/security/validate \
        -H "Content-Type: application/json" \
        -d '{"url": "javascript:alert(1)"}')
    
    if echo "$malicious_test" | grep -q '"valid":false'; then
        log_success "javascript: protocol correctly blocked"
    else
        log_error "javascript: protocol should be blocked"
        all_passed=false
    fi
    
    # Test security proxy URL filtering
    log_info "Testing security proxy filtering..."
    
    # Test blocked URL through proxy
    local proxy_blocked=$(curl -s --max-time 5 -w "%{http_code}" http://localhost:8081/proxy?url=http://localhost:8080 -o /dev/null)
    
    if [ "$proxy_blocked" = "403" ]; then
        log_success "Proxy correctly blocked localhost"
    else
        log_error "Proxy should block localhost, got HTTP $proxy_blocked"
        all_passed=false
    fi
    
    # Test rate limiting (make multiple rapid requests)
    log_info "Testing rate limiting (first request should work)..."
    local first_request=$(curl -s --max-time 5 -w "%{http_code}" http://localhost:8081/health -o /dev/null)
    
    if [ "$first_request" = "200" ]; then
        log_success "First request succeeded"
    else
        log_error "First request failed with HTTP $first_request"
        all_passed=false
    fi
    
    if [ "$all_passed" = true ]; then
        log_success "All security policy tests passed"
        return 0
    else
        return 1
    fi
}

# Test browser functionality
test_browser_functionality() {
    log_info "Testing browser functionality..."
    
    local all_passed=true
    
    # Test CDP endpoints
    log_info "Testing CDP endpoints..."
    
    # Get browser version
    local version_info=$(curl -s --max-time 5 http://localhost:9222/json/version)
    
    if echo "$version_info" | grep -q '"Browser"'; then
        log_success "Browser version endpoint working"
        echo "  Browser: $(echo "$version_info" | jq -r '.Browser' 2>/dev/null || echo 'Unknown')"
        echo "  Protocol: $(echo "$version_info" | jq -r '."Protocol-Version"' 2>/dev/null || echo 'Unknown')"
    else
        log_error "Browser version endpoint not working"
        all_passed=false
    fi
    
    # List available targets
    local targets=$(curl -s --max-time 5 http://localhost:9222/json/list)
    
    if [ -n "$targets" ] && [ "$targets" != "null" ]; then
        log_success "Browser targets endpoint working"
        local target_count=$(echo "$targets" | jq '. | length' 2>/dev/null || echo "0")
        echo "  Available targets: $target_count"
    else
        log_warning "No browser targets available (this is normal if no tabs are open)"
    fi
    
    # Test creating a new tab
    log_info "Testing new tab creation..."
    local new_tab=$(curl -s --max-time 10 http://localhost:9222/json/new?about:blank)
    
    if echo "$new_tab" | grep -q '"id"'; then
        log_success "New tab created successfully"
        local tab_id=$(echo "$new_tab" | jq -r '.id' 2>/dev/null)
        echo "  Tab ID: $tab_id"
        
        # Try to close the tab
        sleep 1
        local close_result=$(curl -s --max-time 5 "http://localhost:9222/json/close/$tab_id")
        if [ "$close_result" = "Target is closing" ]; then
            log_success "Tab closed successfully"
        else
            log_warning "Tab close may have failed: $close_result"
        fi
    else
        log_warning "New tab creation may have failed (could be normal if browser is busy)"
    fi
    
    # Test security proxy CDP passthrough
    log_info "Testing security proxy CDP passthrough..."
    local proxy_version=$(curl -s --max-time 5 http://localhost:8081/json/version)
    
    if echo "$proxy_version" | grep -q '"Browser"'; then
        log_success "Security proxy CDP passthrough working"
    else
        log_error "Security proxy CDP passthrough not working"
        all_passed=false
    fi
    
    if [ "$all_passed" = true ]; then
        log_success "Browser functionality tests passed"
        return 0
    else
        return 1
    fi
}

# Test Sentinel integration
test_sentinel_integration() {
    log_info "Testing Sentinel integration..."
    
    local all_passed=true
    
    # Check if sandbox tools are registered
    log_info "Checking sandbox tool registration..."
    
    # This would require running Sentinel and checking tools
    # For now, check if the sandbox tool file exists
    if docker exec sentinel-sandbox ls /opt/sentinel/tools/sandboxed_browser_tool.py > /dev/null 2>&1; then
        log_success "Sandbox browser tool file exists in container"
    else
        log_error "Sandbox browser tool file not found"
        all_passed=false
    fi
    
    # Check if sandbox configuration is loaded
    if docker exec sentinel-sandbox ls /etc/sentinel/sandbox/sandbox.yaml > /dev/null 2>&1; then
        log_success "Sandbox configuration file exists"
        
        # Check if sandbox is enabled in config
        local sandbox_enabled=$(docker exec sentinel-sandbox grep -q "enabled: true" /etc/sentinel/sandbox/sandbox.yaml && echo "true" || echo "false")
        if [ "$sandbox_enabled" = "true" ]; then
            log_success "Sandbox is enabled in configuration"
        else
            log_warning "Sandbox may not be enabled in configuration"
        fi
    else
        log_error "Sandbox configuration file not found"
        all_passed=false
    fi
    
    # Test Sentinel CLI health
    log_info "Testing Sentinel CLI..."
    if docker exec sentinel-sandbox sentinel --version > /dev/null 2>&1; then
        log_success "Sentinel CLI is working"
    else
        log_error "Sentinel CLI is not working"
        all_passed=false
    fi
    
    # Test if Sentinel can access browser via proxy
    log_info "Testing Sentinel browser access..."
    # This is a simple connectivity test
    if docker exec sentinel-sandbox curl -s --max-time 5 http://security-proxy:8080/health > /dev/null 2>&1; then
        log_success "Sentinel can reach security proxy"
    else
        log_error "Sentinel cannot reach security proxy"
        all_passed=false
    fi
    
    if [ "$all_passed" = true ]; then
        log_success "Sentinel integration tests passed"
        return 0
    else
        return 1
    fi
}

# Test resource limits
test_resource_limits() {
    log_info "Testing resource limits..."
    
    local all_passed=true
    
    # Check container resource limits
    log_info "Checking container resource limits..."
    
    # Check Sentinel container limits
    local sentinel_limits=$(docker inspect sentinel-sandbox --format '{{.HostConfig.Memory}} {{.HostConfig.NanoCpus}}')
    if [ -n "$sentinel_limits" ] && [ "$sentinel_limits" != "0 0" ]; then
        log_success "Sentinel has resource limits configured"
        echo "  Memory: $(echo "$sentinel_limits" | awk '{print $1}') bytes"
        echo "  CPU: $(echo "$sentinel_limits" | awk '{print $2}') nanos"
    else
        log_warning "Sentinel may not have resource limits"
    fi
    
    # Check browser container limits
    local browser_limits=$(docker inspect sentinel-browser --format '{{.HostConfig.Memory}} {{.HostConfig.NanoCpus}}')
    if [ -n "$browser_limits" ] && [ "$browser_limits" != "0 0" ]; then
        log_success "Browser has resource limits configured"
        echo "  Memory: $(echo "$browser_limits" | awk '{print $1}') bytes"
        echo "  CPU: $(echo "$browser_limits" | awk '{print $2}') nanos"
    else
        log_warning "Browser may not have resource limits"
    fi
    
    # Check security container limits
    local security_limits=$(docker inspect sentinel-security-proxy --format '{{.HostConfig.Memory}} {{.HostConfig.NanoCpus}}')
    if [ -n "$security_limits" ] && [ "$security_limits" != "0 0" ]; then
        log_success "Security proxy has resource limits configured"
        echo "  Memory: $(echo "$security_limits" | awk '{print $1}') bytes"
        echo "  CPU: $(echo "$security_limits" | awk '{print $2}') nanos"
    else
        log_warning "Security proxy may not have resource limits"
    fi
    
    # Check current resource usage
    log_info "Current resource usage:"
    docker stats --no-stream sentinel-sandbox sentinel-browser sentinel-security-proxy sentinel-redis 2>/dev/null || \
        echo "  Docker stats not available"
    
    log_success "Resource limit checks completed"
    return 0
}

# Run all tests
run_all_tests() {
    local all_tests_passed=true
    
    log_info "Starting Sentinel Sandbox Test Suite"
    echo "========================================"
    
    # Test 1: Service running check
    if check_services_running; then
        log_success "✅ Service running check PASSED"
    else
        log_error "❌ Service running check FAILED"
        all_tests_passed=false
    fi
    echo ""
    
    # Test 2: Health endpoints
    if test_health_endpoints; then
        log_success "✅ Health endpoints check PASSED"
    else
        log_error "❌ Health endpoints check FAILED"
        all_tests_passed=false
    fi
    echo ""
    
    # Test 3: Security policies
    if test_security_policies; then
        log_success "✅ Security policies check PASSED"
    else
        log_error "❌ Security policies check FAILED"
        all_tests_passed=false
    fi
    echo ""
    
    # Test 4: Browser functionality
    if test_browser_functionality; then
        log_success "✅ Browser functionality check PASSED"
    else
        log_error "❌ Browser functionality check FAILED"
        all_tests_passed=false
    fi
    echo ""
    
    # Test 5: Sentinel integration
    if test_sentinel_integration; then
        log_success "✅ Sentinel integration check PASSED"
    else
        log_error "❌ Sentinel integration check FAILED"
        all_tests_passed=false
    fi
    echo ""
    
    # Test 6: Resource limits
    if test_resource_limits; then
        log_success "✅ Resource limits check PASSED"
    else
        log_warning "⚠️  Resource limits check has warnings"
    fi
    echo ""
    
    # Final summary
    echo "========================================"
    log_info "Test Suite Complete"
    
    if [ "$all_tests_passed" = true ]; then
        log_success "🎉 All tests PASSED! Sandbox environment is working correctly."
        echo ""
        log_info "Next steps:"
        echo "  1. Access the dashboard at http://localhost:8080"
        echo "  2. Try browser automation with: docker exec sentinel-sandbox sentinel chat"
        echo "  3. Monitor logs with: ./deploy.sh logs"
        echo "  4. Check metrics at: http://localhost:3001"
        return 0
    else
        log_error "❌ Some tests FAILED. Please check the logs and fix the issues."
        echo ""
        log_info "Troubleshooting tips:"
        echo "  1. Check logs: ./deploy.sh logs"
        echo "  2. Restart services: ./deploy.sh restart"
        echo "  3. Verify configuration files"
        echo "  4. Check Docker resource allocation"
        return 1
    fi
}

# Main execution
main() {
    local command=${1:-all}
    
    case $command in
        all)
            run_all_tests
            ;;
        services)
            check_services_running
            ;;
        health)
            test_health_endpoints
            ;;
        security)
            test_security_policies
            ;;
        browser)
            test_browser_functionality
            ;;
        integration)
            test_sentinel_integration
            ;;
        resources)
            test_resource_limits
            ;;
        help|--help|-h)
            echo "Sentinel Sandbox Test Script"
            echo ""
            echo "Usage: ./test-sandbox.sh [command]"
            echo ""
            echo "Commands:"
            echo "  all          Run all tests (default)"
            echo "  services     Check if services are running"
            echo "  health       Test health endpoints"
            echo "  security     Test security policies"
            echo "  browser      Test browser functionality"
            echo "  integration  Test Sentinel integration"
            echo "  resources    Test resource limits"
            echo "  help         Show this help"
            ;;
        *)
            log_error "Unknown command: $command"
            echo "Use './test-sandbox.sh help' for usage information"
            return 1
            ;;
    esac
}

# Run main function
main "$@"