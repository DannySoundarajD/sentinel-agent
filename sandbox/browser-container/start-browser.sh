#!/bin/sh
# Start script for sandboxed browser container

set -e

# Set resource limits if specified
if [ -n "$MAX_MEMORY" ]; then
    echo "Setting memory limit to $MAX_MEMORY"
    # Note: In container environments, limits are typically set via Docker/container runtime
fi

if [ -n "$MAX_CPU" ]; then
    echo "Setting CPU limit to $MAX_CPU"
    # Note: In container environments, limits are typically set via Docker/container runtime
fi

# Start Xvfb for headless browser
echo "Starting Xvfb on display $DISPLAY with resolution $XVFB_RESOLUTION"
Xvfb $DISPLAY -screen 0 ${XVFB_RESOLUTION:-1280x720x24} -ac +extension GLX +render -noreset &
XVFB_PID=$!

# Wait for Xvfb to be ready
sleep 2

# Start CDP proxy (optional)
if [ "$ENABLE_CDP_PROXY" = "true" ]; then
    echo "Starting CDP proxy on port $CDP_PROXY_PORT"
    python3 /usr/local/bin/cdp_proxy.py --port $CDP_PROXY_PORT --upstream localhost:9222 &
    CDP_PROXY_PID=$!
fi

# Start Chrome with remote debugging
echo "Starting Chrome with flags: $CHROMIUM_FLAGS"
chromium-browser $CHROMIUM_FLAGS \
    --user-data-dir="$BROWSER_DATA_DIR" \
    --disk-cache-dir="$BROWSER_CACHE_DIR" \
    --disable-background-networking \
    --disable-background-timer-throttling \
    --disable-backgrounding-occluded-windows \
    --disable-breakpad \
    --disable-client-side-phishing-detection \
    --disable-component-update \
    --disable-default-apps \
    --disable-dev-shm-usage \
    --disable-extensions \
    --disable-features=TranslateUI \
    --disable-hang-monitor \
    --disable-ipc-flooding-protection \
    --disable-popup-blocking \
    --disable-prompt-on-repost \
    --disable-renderer-backgrounding \
    --disable-sync \
    --enable-automation \
    --metrics-recording-only \
    --no-first-run \
    --remote-debugging-port=9222 \
    --remote-debugging-address=0.0.0.0 \
    --safebrowsing-disable-auto-update \
    --password-store=basic \
    --use-mock-keychain &

CHROME_PID=$!

# Function to cleanup processes
cleanup() {
    echo "Shutting down browser container..."
    
    if [ -n "$CHROME_PID" ]; then
        kill -TERM "$CHROME_PID" 2>/dev/null || true
    fi
    
    if [ -n "$CDP_PROXY_PID" ]; then
        kill -TERM "$CDP_PROXY_PID" 2>/dev/null || true
    fi
    
    if [ -n "$XVFB_PID" ]; then
        kill -TERM "$XVFB_PID" 2>/dev/null || true
    fi
    
    wait
    echo "Browser container shutdown complete"
}

# Set up trap for graceful shutdown
trap cleanup TERM INT

# Monitor Chrome process
while kill -0 "$CHROME_PID" 2>/dev/null; do
    sleep 5
done

# If Chrome exits, cleanup and exit
cleanup
exit 0