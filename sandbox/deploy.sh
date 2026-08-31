#!/bin/bash
# Deployment script for Sentinel Sandbox environment

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
ENV_FILE="$SCRIPT_DIR/.env"
COMPOSE_FILE="$SCRIPT_DIR/docker-compose.sandbox.yml"

# Logging
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    # Check Docker
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed"
        exit 1
    fi
    
    # Check Docker Compose
    if ! command -v docker-compose &> /dev/null; then
        log_error "Docker Compose is not installed"
        exit 1
    fi
    
    # Check available resources
    local total_mem=$(docker info --format '{{.MemTotal}}' 2>/dev/null || echo "0")
    if [ "$total_mem" -lt 4000000000 ]; then
        log_warning "Recommended minimum memory is 4GB, found $(($total_mem/1000000))MB"
    fi
    
    log_success "Prerequisites check passed"
}

# Load environment
load_environment() {
    if [ -f "$ENV_FILE" ]; then
        log_info "Loading environment from $ENV_FILE"
        set -a
        source "$ENV_FILE"
        set +a
    else
        log_warning "No .env file found, using defaults"
        
        # Create default .env file
        cat > "$ENV_FILE" << EOF
# Sentinel Sandbox Environment Variables

# API Keys (configure as needed)
ANTHROPIC_API_KEY=
OPENAI_API_KEY=
OPENROUTER_API_KEY=

# Browser cloud services (optional)
BROWSERBASE_API_KEY=
BROWSERBASE_PROJECT_ID=
BROWSER_USE_API_KEY=

# Security
GRAFANA_PASSWORD=admin

# Paths
SENTINEL_DATA_PATH=./data

# Resource limits (adjust based on your system)
SENTINEL_MEMORY_LIMIT=4G
SENTINEL_CPU_LIMIT=4
BROWSER_MEMORY_LIMIT=2G
BROWSER_CPU_LIMIT=2
EOF
        
        log_info "Created default .env file at $ENV_FILE"
        log_warning "Please edit $ENV_FILE with your API keys and configuration"
    fi
}

# Build images
build_images() {
    log_info "Building Docker images..."
    
    # Build browser container
    log_info "Building browser container..."
    docker build -t sentinel-browser:sandbox \
        -f "$SCRIPT_DIR/browser-container/Dockerfile" \
        "$SCRIPT_DIR/browser-container"
    
    # Build security proxy
    log_info "Building security proxy..."
    docker build -t sentinel-security-proxy:latest \
        -f "$SCRIPT_DIR/security-proxy/Dockerfile" \
        "$SCRIPT_DIR/security-proxy"
    
    # Check if Sentinel sandbox image exists
    if [ ! -f "$SCRIPT_DIR/Dockerfile.sandbox" ]; then
        log_warning "Sentinel sandbox Dockerfile not found, using standard image"
    else
        log_info "Building Sentinel sandbox image..."
        docker build -t sentinel-agent:sandbox \
            -f "$SCRIPT_DIR/Dockerfile.sandbox" \
            "$PROJECT_ROOT"
    fi
    
    log_success "Images built successfully"
}

# Initialize volumes and directories
init_volumes() {
    log_info "Initializing volumes and directories..."
    
    # Create data directory
    mkdir -p "$SCRIPT_DIR/data"
    mkdir -p "$SCRIPT_DIR/logs"
    mkdir -p "$SCRIPT_DIR/config"
    mkdir -p "$SCRIPT_DIR/policies"
    mkdir -p "$SCRIPT_DIR/monitoring"
    mkdir -p "$SCRIPT_DIR/skills"
    
    # Copy configuration if not exists
    if [ ! -f "$SCRIPT_DIR/config/sandbox.yaml" ]; then
        cp "$SCRIPT_DIR/config/sandbox.yaml.example" "$SCRIPT_DIR/config/sandbox.yaml" 2>/dev/null || true
    fi
    
    if [ ! -f "$SCRIPT_DIR/policies/security.yaml" ]; then
        cp "$SCRIPT_DIR/security-proxy/security-policies.yaml" "$SCRIPT_DIR/policies/security.yaml"
    fi
    
    # Set permissions
    chmod -R 755 "$SCRIPT_DIR/data"
    chmod -R 755 "$SCRIPT_DIR/logs"
    
    log_success "Volumes initialized"
}

# Start services
start_services() {
    log_info "Starting Sentinel sandbox services..."
    
    cd "$SCRIPT_DIR"
    
    # Start services
    docker-compose -f "$COMPOSE_FILE" up -d
    
    # Wait for services to be healthy
    log_info "Waiting for services to be healthy..."
    
    # Check Redis
    for i in {1..30}; do
        if docker-compose -f "$COMPOSE_FILE" exec -T redis redis-cli ping 2>/dev/null | grep -q "PONG"; then
            log_success "Redis is healthy"
            break
        fi
        if [ $i -eq 30 ]; then
            log_error "Redis failed to start"
            exit 1
        fi
        sleep 2
    done
    
    # Check browser container
    for i in {1..30}; do
        if curl -s http://localhost:9222/json/version 2>/dev/null | grep -q '"Browser"'; then
            log_success "Browser container is healthy"
            break
        fi
        if [ $i -eq 30 ]; then
            log_error "Browser container failed to start"
            exit 1
        fi
        sleep 2
    done
    
    # Check security proxy
    for i in {1..30}; do
        if curl -s http://localhost:8081/health 2>/dev/null | grep -q '"status":"healthy"'; then
            log_success "Security proxy is healthy"
            break
        fi
        if [ $i -eq 30 ]; then
            log_error "Security proxy failed to start"
            exit 1
        fi
        sleep 2
    done
    
    # Check Sentinel
    for i in {1..60}; do
        if docker-compose -f "$COMPOSE_FILE" logs sentinel 2>/dev/null | grep -q "Ready for commands"; then
            log_success "Sentinel is healthy"
            break
        fi
        if [ $i -eq 60 ]; then
            log_error "Sentinel failed to start"
            exit 1
        fi
        sleep 2
    done
    
    log_success "All services started successfully"
}

# Show status
show_status() {
    log_info "Service Status:"
    echo ""
    
    # Docker Compose status
    docker-compose -f "$COMPOSE_FILE" ps
    
    echo ""
    log_info "Access URLs:"
    echo "  Sentinel Dashboard: http://localhost:8080"
    echo "  Security Proxy:     http://localhost:8081"
    echo "  Security API:       http://localhost:8082"
    echo "  Monitoring:         http://localhost:3001"
    echo "  Browser CDP:        http://localhost:9222"
    echo "  Redis:              localhost:6379"
    
    echo ""
    log_info "Useful commands:"
    echo "  View logs:          ./deploy.sh logs"
    echo "  Stop services:      ./deploy.sh stop"
    echo "  Restart services:   ./deploy.sh restart"
    echo "  View metrics:       ./deploy.sh metrics"
    echo "  Shell into Sentinel: docker exec -it sentinel-sandbox /bin/bash"
    
    echo ""
    log_info "To use Sentinel with sandbox mode:"
    echo "  1. Access the dashboard at http://localhost:8080"
    echo "  2. Or use CLI: docker exec sentinel-sandbox sentinel chat"
    echo "  3. Browser tools will automatically use sandbox mode"
}

# Stop services
stop_services() {
    log_info "Stopping services..."
    cd "$SCRIPT_DIR"
    docker-compose -f "$COMPOSE_FILE" down
    log_success "Services stopped"
}

# Restart services
restart_services() {
    log_info "Restarting services..."
    stop_services
    start_services
    show_status
}

# View logs
view_logs() {
    log_info "Showing logs (Ctrl+C to exit)..."
    cd "$SCRIPT_DIR"
    docker-compose -f "$COMPOSE_FILE" logs -f
}

# Show metrics
show_metrics() {
    log_info "System metrics:"
    echo ""
    
    # Docker stats
    docker stats --no-stream sentinel-sandbox sentinel-browser sentinel-security-proxy sentinel-redis 2>/dev/null || \
        echo "Docker stats not available"
    
    echo ""
    log_info "Service metrics:"
    
    # Sentinel health
    if curl -s http://localhost:8080/api/health 2>/dev/null | grep -q "healthy"; then
        echo "  Sentinel:      ✅ Healthy"
    else
        echo "  Sentinel:      ❌ Unhealthy"
    fi
    
    # Browser health
    if curl -s http://localhost:9222/json/version 2>/dev/null | grep -q '"Browser"'; then
        echo "  Browser:       ✅ Healthy"
    else
        echo "  Browser:       ❌ Unhealthy"
    fi
    
    # Security proxy health
    if curl -s http://localhost:8081/health 2>/dev/null | grep -q '"status":"healthy"'; then
        echo "  Security:      ✅ Healthy"
    else
        echo "  Security:      ❌ Unhealthy"
    fi
    
    # Redis health
    if docker exec sentinel-redis redis-cli ping 2>/dev/null | grep -q "PONG"; then
        echo "  Redis:         ✅ Healthy"
    else
        echo "  Redis:         ❌ Unhealthy"
    fi
}

# Cleanup (remove everything)
cleanup() {
    log_warning "This will remove all containers, volumes, and images. Continue? (y/N)"
    read -r response
    if [[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
        log_info "Cleaning up..."
        
        cd "$SCRIPT_DIR"
        
        # Stop and remove containers
        docker-compose -f "$COMPOSE_FILE" down -v
        
        # Remove images
        docker rmi sentinel-browser:sandbox sentinel-security-proxy:latest sentinel-agent:sandbox 2>/dev/null || true
        
        # Remove data directories
        rm -rf "$SCRIPT_DIR/data" "$SCRIPT_DIR/logs"
        
        log_success "Cleanup complete"
    else
        log_info "Cleanup cancelled"
    fi
}

# Update configuration
update_config() {
    log_info "Updating configuration..."
    
    # Reload environment
    load_environment
    
    # Restart services with new config
    restart_services
    
    log_success "Configuration updated"
}

# Main menu
show_help() {
    echo "Sentinel Sandbox Deployment Script"
    echo ""
    echo "Usage: ./deploy.sh [command]"
    echo ""
    echo "Commands:"
    echo "  deploy      Deploy the sandbox environment (default)"
    echo "  start       Start services"
    echo "  stop        Stop services"
    echo "  restart     Restart services"
    echo "  status      Show service status"
    echo "  logs        View service logs"
    echo "  metrics     Show system metrics"
    echo "  update      Update configuration and restart"
    echo "  cleanup     Remove all containers and data"
    echo "  help        Show this help message"
    echo ""
}

# Main execution
main() {
    local command=${1:-deploy}
    
    case $command in
        deploy)
            check_prerequisites
            load_environment
            build_images
            init_volumes
            start_services
            show_status
            ;;
        start)
            load_environment
            start_services
            show_status
            ;;
        stop)
            stop_services
            ;;
        restart)
            load_environment
            restart_services
            ;;
        status)
            show_status
            ;;
        logs)
            view_logs
            ;;
        metrics)
            show_metrics
            ;;
        update)
            update_config
            ;;
        cleanup)
            cleanup
            ;;
        help|--help|-h)
            show_help
            ;;
        *)
            log_error "Unknown command: $command"
            show_help
            exit 1
            ;;
    esac
}

# Run main function
main "$@"