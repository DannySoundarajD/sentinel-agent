# Sandbox Implementation Verification Guide

## Overview

This guide provides step-by-step procedures to verify that the Sentinel sandbox with separate Chrome browser has been correctly implemented and is functioning as designed.

## Prerequisites

1. Docker and Docker Compose installed
2. At least 4GB RAM available
3. Basic terminal/shell access
4. API key for at least one AI provider (Anthropic, OpenAI, or OpenRouter)

## Part 1: Initial Setup Verification

### Step 1: Check Directory Structure
```bash
cd sentinel/sandbox
ls -la
```

**Expected structure:**
```
.
├── browser-container/          # Isolated browser container
├── security-proxy/            # Security filtering layer
├── config/                    # Configuration files
├── policies/                  # Security policies
├── scripts/                   # Management scripts
├── deploy.sh                  # Main deployment script
├── test-sandbox.sh           # Test suite
├── docker-compose.sandbox.yml # Multi-container setup
├── Dockerfile.sandbox        # Sentinel with sandbox
├── README.md                 # Documentation
├── QUICKSTART.md            # Quick start guide
└── .env.example             # Environment template
```

### Step 2: Initialize Environment
```bash
# Create environment file
cp .env.example .env

# Add at least one API key (edit .env)
# ANTHROPIC_API_KEY=your_key_here
# or OPENAI_API_KEY=your_key_here
# or OPENROUTER_API_KEY=your_key_here

# Initialize directories
./scripts/init-sandbox.sh
```

## Part 2: Deployment Verification

### Step 3: Deploy Sandbox Environment
```bash
# Deploy all services
./deploy.sh deploy

# Watch the output for:
# ✅ Building Docker images
# ✅ Initializing volumes
# ✅ Starting containers
# ✅ Health checks passing
```

**Expected output should show all services starting successfully.**

### Step 4: Verify Running Services
```bash
# Check running containers
docker ps

# Expected output (5 containers):
# sentinel-sandbox         (Sentinel agent)
# sentinel-browser         (Isolated Chrome)
# sentinel-security-proxy  (Security filter)
# sentinel-redis           (Rate limiting)
# sentinel-monitoring      (Optional - Grafana)
```

## Part 3: Component Verification

### Step 5: Verify Browser Container Isolation

**Test 5.1: Check browser container security**
```bash
# Inspect browser container security settings
docker inspect sentinel-browser --format='{{.HostConfig.SecurityOpt}} {{.HostConfig.ReadonlyRootfs}} {{.HostConfig.CapDrop}}'

# Expected: Security hardening enabled
```

**Test 5.2: Verify Chrome DevTools Protocol**
```bash
# Check CDP endpoint
curl -s http://localhost:9222/json/version | jq .

# Expected: JSON with Browser, Protocol-Version, etc.
```

**Test 5.3: Verify browser isolation**
```bash
# Try to access filesystem from browser container
docker exec sentinel-browser ls /etc/passwd

# Expected: Success (but container is read-only)
docker exec sentinel-browser touch /tmp/test.txt

# Expected: Success (tmpfs mounted)
docker exec sentinel-browser touch /etc/test.txt

# Expected: FAILURE (read-only filesystem)
```

### Step 6: Verify Security Proxy

**Test 6.1: Check security proxy health**
```bash
curl -s http://localhost:8081/health | jq .

# Expected: {"status": "healthy", "service": "security-proxy"}
```

**Test 6.2: Test URL filtering**
```bash
# Test blocked URL (localhost)
curl -v "http://localhost:8081/proxy?url=http://localhost:8080"

# Expected: HTTP 403 Forbidden

# Test allowed URL
curl -v "http://localhost:8081/proxy?url=https://github.com"

# Expected: HTTP 200 or 302 (redirect to GitHub)
```

**Test 6.3: Test security service API**
```bash
# Test URL validation
curl -X POST http://localhost:8082/api/security/validate \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}' | jq .

# Expected: {"valid": true, "reason": "URL approved"}
```

### Step 7: Verify Sentinel Integration

**Test 7.1: Check Sentinel sandbox configuration**
```bash
# Check if sandbox tools are loaded
docker exec sentinel-sandbox ls /opt/sentinel/tools/sandboxed_browser_tool.py

# Expected: File exists

# Check sandbox configuration
docker exec sentinel-sandbox cat /etc/sentinel/sandbox/sandbox.yaml | head -20

# Expected: YAML configuration with sandbox settings
```

**Test 7.2: Verify Sentinel can access sandbox services**
```bash
# Test connectivity from Sentinel to security proxy
docker exec sentinel-sandbox curl -s http://security-proxy:8080/health

# Expected: Healthy response

# Test connectivity to browser container
docker exec sentinel-sandbox curl -s http://browser-container:9222/json/version

# Expected: Browser version info
```

## Part 4: Functional Testing

### Step 8: Run Automated Test Suite
```bash
# Run comprehensive test suite
./test-sandbox.sh all

# Expected output:
# ✅ Service running check PASSED
# ✅ Health endpoints check PASSED
# ✅ Security policies check PASSED
# ✅ Browser functionality check PASSED
# ✅ Sentinel integration check PASSED
# ✅ Resource limits check PASSED
```

### Step 9: Test Individual Components

**Test 9.1: Test browser container directly**
```bash
# Create a new browser tab
TAB_ID=$(curl -s http://localhost:9222/json/new | jq -r '.id')
echo "Created tab: $TAB_ID"

# Navigate to a test page
curl -s -X POST http://localhost:9222/json/navigate/$TAB_ID \
  -H "Content-Type: application/json" \
  -d '{"url": "about:blank"}'

# Expected: Success response

# Close the tab
curl -s http://localhost:9222/json/close/$TAB_ID

# Expected: "Target is closing"
```

**Test 9.2: Test security proxy with real browser traffic**
```bash
# Use the security proxy to access a page
curl -s "http://localhost:8081/proxy?url=https://httpbin.org/get" | head -50

# Expected: HTTPBin response showing your request headers
```

**Test 9.3: Test rate limiting**
```bash
# Make rapid requests to trigger rate limiting
for i in {1..10}; do
  curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8081/health &
done
wait

# Some requests should succeed (200), some might be rate limited (429)
```

## Part 5: Sandbox Browser Tool Verification

### Step 10: Test Sandbox Browser Tools

**Test 10.1: Start Sentinel interactive session**
```bash
# Start Sentinel in interactive mode
docker exec -it sentinel-sandbox sentinel chat
```

**Test 10.2: Verify available tools (in Sentinel chat)**
```
# In Sentinel chat, ask:
What browser tools are available?

# Expected response should include:
# - sandbox_browser_navigate
# - sandbox_browser_snapshot  
# - sandbox_browser_execute
# - sandbox_browser_screenshot
# - sandbox_browser_close
```

**Test 10.3: Test sandbox browser navigation**
```
# In Sentinel chat, try:
Use the sandbox browser to navigate to https://example.com

# Expected: Browser navigates successfully
# The request should go through security proxy
```

**Test 10.4: Test security policy enforcement**
```
# In Sentinel chat, try:
Use the sandbox browser to navigate to http://localhost:8080

# Expected: Error - URL blocked by security policy
```

## Part 6: Security Verification

### Step 11: Verify Security Isolation

**Test 11.1: Check network isolation**
```bash
# From browser container, try to access Sentinel directly
docker exec sentinel-browser curl -s http://sentinel-sandbox:8080

# Expected: Connection refused or timeout
# (Browser shouldn't be able to reach Sentinel directly)
```

**Test 11.2: Check filesystem isolation**
```bash
# Try to access Sentinel data from browser container
docker exec sentinel-browser ls /opt/data 2>&1

# Expected: Permission denied or no such directory
```

**Test 11.3: Verify resource limits**
```bash
# Check container resource limits
docker stats --no-stream sentinel-browser

# Expected: Shows memory and CPU limits
# Memory should be limited to 2G (as configured)
```

### Step 12: Verify Audit Logging

**Test 12.1: Check security logs**
```bash
# View security proxy logs
docker logs sentinel-security-proxy --tail=20

# Expected: Log entries for requests, filtering decisions
```

**Test 12.2: Check Sentinel sandbox logs**
```bash
# View Sentinel sandbox logs
docker exec sentinel-sandbox cat /var/log/sentinel/sandbox.log 2>/dev/null | tail -10

# Expected: Sandbox-related log entries
```

## Part 7: Performance Verification

### Step 13: Test Performance Characteristics

**Test 13.1: Measure sandbox overhead**
```bash
# Time a simple navigation through sandbox
time curl -s "http://localhost:8081/proxy?url=https://httpbin.org/delay/1" > /dev/null

# Compare with direct access
time curl -s "https://httpbin.org/delay/1" > /dev/null

# Expected: Sandbox adds some overhead (100-500ms)
```

**Test 13.2: Test concurrent requests**
```bash
# Test multiple concurrent browser sessions
for i in {1..5}; do
  docker exec sentinel-sandbox curl -s http://security-proxy:8080/health &
done
wait

# All requests should complete successfully
```

## Part 8: Monitoring Verification

### Step 14: Verify Monitoring Stack

**Test 14.1: Access monitoring dashboard**
```bash
# Grafana should be accessible
curl -s http://localhost:3001/api/health | jq .

# Expected: {"commit": "...", "database": "ok", "version": "..."}
```

**Test 14.2: Check logs in Loki**
```bash
# If Loki is running, check log queries
curl -s "http://localhost:3100/loki/api/v1/query?query={container=\"sentinel-sandbox\"}" | jq '.data.result[].values[0]' | head -5

# Expected: Log entries from Sentinel
```

## Part 9: Failure Mode Verification

### Step 15: Test Failure Scenarios

**Test 15.1: Browser container failure**
```bash
# Stop browser container
docker stop sentinel-browser

# Try to use sandbox browser tools in Sentinel
# Expected: Graceful error - sandbox unavailable
# Fallback to standard browser if configured

# Restart browser
docker start sentinel-browser
```

**Test 15.2: Security proxy failure**
```bash
# Stop security proxy
docker stop sentinel-security-proxy

# Try to access through proxy
curl -s http://localhost:8081/health

# Expected: Connection refused

# Restart proxy
docker start sentinel-security-proxy
```

**Test 15.3: Resource exhaustion test**
```bash
# Monitor resource usage while making many requests
for i in {1..100}; do
  curl -s "http://localhost:8081/proxy?url=https://httpbin.org/delay/0.1" > /dev/null &
done

# Check if containers stay within limits
docker stats --no-stream sentinel-browser sentinel-security-proxy
```

## Part 10: Configuration Verification

### Step 16: Verify Configuration Files

**Test 16.1: Check security policies**
```bash
# View security policies
cat policies/security.yaml | head -30

# Expected: Well-formed YAML with security rules
```

**Test 16.2: Check sandbox configuration**
```bash
# View sandbox configuration
cat config/sandbox.yaml | head -30

# Expected: YAML configuration with sandbox settings
```

**Test 16.3: Test configuration changes**
```bash
# Edit security policies to block a new domain
echo "  - \"*.example-test-block.com\"" >> policies/security.yaml

# Update services
./deploy.sh update

# Test the blocked domain
curl -v "http://localhost:8081/proxy?url=http://test.example-test-block.com"

# Expected: 403 Forbidden
```

## Verification Checklist

### ✅ Basic Setup
- [ ] Directory structure correct
- [ ] Environment file configured
- [ ] Docker images built successfully
- [ ] All containers running

### ✅ Component Functionality
- [ ] Browser container isolated and secure
- [ ] Chrome DevTools Protocol accessible
- [ ] Security proxy filtering correctly
- [ ] URL validation working
- [ ] Rate limiting functional
- [ ] Sentinel sandbox integration working

### ✅ Security Verification
- [ ] Network isolation verified
- [ ] Filesystem isolation verified
- [ ] Resource limits enforced
- [ ] Audit logging working
- [ ] Security policies enforced

### ✅ Functional Testing
- [ ] Sandbox browser tools available in Sentinel
- [ ] Navigation through sandbox works
- [ ] Security policy blocking works
- [ ] Fallback mechanism works
- [ ] Concurrent requests handled

### ✅ Performance & Monitoring
- [ ] Performance overhead acceptable
- [ ] Monitoring dashboard accessible
- [ ] Logs being collected
- [ ] Health checks passing

### ✅ Failure Handling
- [ ] Graceful degradation on component failure
- [ ] Recovery after restart
- [ ] Resource limits prevent exhaustion

## Troubleshooting Common Issues

### Issue: Browser container won't start
**Solution:**
```bash
# Check logs
docker logs sentinel-browser

# Common issues:
# - Port 9222 already in use
# - Insufficient memory
# - Missing Chrome dependencies
```

### Issue: Security proxy blocking legitimate sites
**Solution:**
```bash
# Check security policies
cat policies/security.yaml

# Add domain to allowed list
# Then restart: ./deploy.sh restart
```

### Issue: Sentinel can't connect to sandbox
**Solution:**
```bash
# Check network connectivity between containers
docker exec sentinel-sandbox ping browser-container
docker exec sentinel-sandbox ping security-proxy

# Check firewall rules
# Verify Docker network configuration
```

### Issue: High latency
**Solution:**
```bash
# Check resource usage
docker stats

# Adjust resource limits in docker-compose.sandbox.yml
# Enable caching in config/sandbox.yaml
```

## Summary

After completing all verification steps, you should have confirmed:

1. **✅ Complete isolation** between Sentinel and browser
2. **✅ Security filtering** working correctly
3. **✅ Resource limits** enforced
4. **✅ Audit logging** operational
5. **✅ Integration** with Sentinel working
6. **✅ Performance** within acceptable limits
7. **✅ Monitoring** setup correctly
8. **✅ Failure handling** graceful

The sandbox implementation is verified when all tests pass and the system operates securely while maintaining the functionality needed for browser automation tasks.