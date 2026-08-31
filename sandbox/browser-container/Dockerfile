# Browser Container for Sandboxed Sentinel Environment
# Based on Alpine Linux for minimal footprint

FROM alpine:3.21 AS build

# Install build dependencies
RUN apk add --no-cache \
    git \
    curl \
    wget \
    python3 \
    py3-pip \
    nodejs \
    npm \
    chromium \
    chromium-chromedriver \
    && rm -rf /var/cache/apk/*

# Install agent-browser for browser automation
RUN npm install -g @agent-browser/cli@latest

# Create non-root user
RUN adduser -D -u 1000 -s /bin/sh browseruser

# Copy configuration and scripts
COPY --chown=browseruser:browseruser ./scripts/ /usr/local/bin/
COPY --chown=browseruser:browseruser ./config/ /etc/browser-sandbox/

# Create necessary directories
RUN mkdir -p /tmp/browser-data /tmp/browser-cache \
    && chown -R browseruser:browseruser /tmp/browser-data /tmp/browser-cache

# Install Python dependencies for CDP proxy
RUN pip3 install --no-cache-dir \
    websockets \
    aiohttp \
    python-dotenv

# Final stage with minimal footprint
FROM alpine:3.21

# Install runtime dependencies only
RUN apk add --no-cache \
    chromium \
    chromium-chromedriver \
    python3 \
    py3-pip \
    nodejs \
    npm \
    xvfb-run \
    tini \
    && rm -rf /var/cache/apk/*

# Copy from build stage
COPY --from=build /usr/local/bin/ /usr/local/bin/
COPY --from=build /etc/browser-sandbox/ /etc/browser-sandbox/
COPY --from=build /home/browseruser /home/browseruser

# Install Python runtime dependencies
RUN pip3 install --no-cache-dir \
    websockets==13.0.1 \
    aiohttp==3.10.0 \
    python-dotenv==1.0.0

# Create runtime directories
RUN mkdir -p /tmp/browser-data /tmp/browser-cache /var/log/browser \
    && chown -R browseruser:browseruser /tmp/browser-data /tmp/browser-cache /var/log/browser

# Apply security hardening
RUN echo "browseruser hard nofile 4096" >> /etc/security/limits.conf \
    && echo "browseruser hard nproc 256" >> /etc/security/limits.conf \
    && echo "kernel.unprivileged_userns_clone=0" >> /etc/sysctl.d/99-hardening.conf \
    && echo "kernel.kptr_restrict=2" >> /etc/sysctl.d/99-hardening.conf

# Copy seccomp profile for Chrome
COPY seccomp-chrome.json /etc/seccomp/chrome.json

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:9222/json/version || exit 1

# Switch to non-root user
USER browseruser

# Working directory
WORKDIR /home/browseruser

# Environment variables
ENV CHROMIUM_FLAGS="--remote-debugging-port=9222 \
                    --remote-debugging-address=0.0.0.0 \
                    --no-sandbox \
                    --disable-dev-shm-usage \
                    --disable-gpu \
                    --disable-software-rasterizer \
                    --disable-setuid-sandbox \
                    --disable-web-security \
                    --disable-features=IsolateOrigins,site-per-process \
                    --disable-background-networking \
                    --disable-default-apps \
                    --disable-extensions \
                    --disable-sync \
                    --metrics-recording-only \
                    --no-first-run \
                    --safebrowsing-disable-auto-update \
                    --disable-component-update \
                    --disable-background-timer-throttling \
                    --disable-backgrounding-occluded-windows \
                    --disable-renderer-backgrounding \
                    --disable-breakpad \
                    --password-store=basic \
                    --use-mock-keychain"

ENV DISPLAY=:99
ENV XVFB_RESOLUTION=1280x720x24
ENV MAX_MEMORY=2G
ENV MAX_CPU=2
ENV CDP_PROXY_PORT=9223
ENV BROWSER_DATA_DIR=/tmp/browser-data
ENV BROWSER_CACHE_DIR=/tmp/browser-cache

# Expose CDP port
EXPOSE 9222
EXPOSE 9223

# Entrypoint
ENTRYPOINT ["tini", "--"]
CMD ["/usr/local/bin/start-browser.sh"]