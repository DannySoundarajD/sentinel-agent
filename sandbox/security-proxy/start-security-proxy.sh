#!/bin/sh
# Startup script for security proxy

set -e

echo "Starting Sentinel Security Proxy..."

# Load environment variables
if [ -f /etc/security/env.conf ]; then
    . /etc/security/env.conf
fi

# Validate configuration
echo "Validating configuration..."
if [ -z "$UPSTREAM_BROWSER" ]; then
    echo "ERROR: UPSTREAM_BROWSER environment variable not set"
    exit 1
fi

echo "Upstream browser: $UPSTREAM_BROWSER"
echo "Proxy port: ${SECURITY_PROXY_PORT:-8080}"

# Start Python security service in background
echo "Starting security policy service..."
python3 /usr/local/bin/security_service.py &
SECURITY_SERVICE_PID=$!

# Wait for security service to start
sleep 2

# Test security service
if ! curl -f http://localhost:8081/health > /dev/null 2>&1; then
    echo "ERROR: Security service failed to start"
    exit 1
fi

echo "Security service started (PID: $SECURITY_SERVICE_PID)"

# Start Redis for rate limiting if available
if command -v redis-server > /dev/null 2>&1; then
    if [ -n "$REDIS_HOST" ] && [ "$REDIS_HOST" != "redis" ]; then
        echo "Using external Redis at $REDIS_HOST:$REDIS_PORT"
    else
        echo "Starting local Redis..."
        redis-server --daemonize yes --bind 127.0.0.1 --port 6379 --maxmemory 64mb --maxmemory-policy allkeys-lru
        sleep 1
    fi
fi

# Update Nginx configuration with environment variables
echo "Configuring Nginx..."
envsubst '\$UPSTREAM_BROWSER \$SECURITY_PROXY_PORT' < /etc/nginx/conf.d/security.conf.template > /etc/nginx/conf.d/security.conf 2>/dev/null || true

# Test Nginx configuration
echo "Testing Nginx configuration..."
if ! nginx -t; then
    echo "ERROR: Nginx configuration test failed"
    exit 1
fi

# Start Nginx
echo "Starting Nginx..."
nginx -g "daemon off;" &
NGINX_PID=$!

echo "Nginx started (PID: $NGINX_PID)"
echo "Security proxy is running on port ${SECURITY_PROXY_PORT:-8080}"

# Function to cleanup processes
cleanup() {
    echo "Shutting down security proxy..."
    
    if [ -n "$NGINX_PID" ]; then
        echo "Stopping Nginx..."
        nginx -s stop
        wait "$NGINX_PID" 2>/dev/null || true
    fi
    
    if [ -n "$SECURITY_SERVICE_PID" ]; then
        echo "Stopping security service..."
        kill -TERM "$SECURITY_SERVICE_PID" 2>/dev/null || true
        wait "$SECURITY_SERVICE_PID" 2>/dev/null || true
    fi
    
    # Stop Redis if we started it
    if [ -z "$REDIS_HOST" ] || [ "$REDIS_HOST" = "redis" ]; then
        if command -v redis-cli > /dev/null 2>&1; then
            echo "Stopping Redis..."
            redis-cli shutdown nosave 2>/dev/null || true
        fi
    fi
    
    echo "Security proxy shutdown complete"
}

# Set up trap for graceful shutdown
trap cleanup TERM INT

# Monitor processes
while kill -0 "$NGINX_PID" 2>/dev/null && kill -0 "$SECURITY_SERVICE_PID" 2>/dev/null; do
    sleep 5
    
    # Health check
    if ! curl -f http://localhost:${SECURITY_PROXY_PORT:-8080}/health > /dev/null 2>&1; then
        echo "Health check failed"
        break
    fi
done

# If any process exits, cleanup and exit
cleanup
exit 0