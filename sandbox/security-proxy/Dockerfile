# Security Proxy for Sentinel Sandbox
# Provides network filtering, rate limiting, and content inspection

FROM nginx:1.27-alpine AS base

# Install Python for security filtering logic
RUN apk add --no-cache \
    python3 \
    py3-pip \
    curl \
    jq \
    && rm -rf /var/cache/apk/*

# Install Python dependencies
RUN pip3 install --no-cache-dir \
    aiohttp==3.10.0 \
    python-dotenv==1.0.0 \
    PyYAML==6.0.3 \
    redis==5.2.0

# Create non-root user
RUN adduser -D -u 1000 security

# Copy configuration
COPY nginx.conf /etc/nginx/nginx.conf
COPY security.conf /etc/nginx/conf.d/security.conf
COPY security-policies.yaml /etc/security/policies.yaml
COPY scripts/ /usr/local/bin/

# Create necessary directories
RUN mkdir -p /var/log/security-proxy /var/cache/nginx \
    && chown -R security:security /var/log/security-proxy /var/cache/nginx

# Apply security hardening
RUN echo "security hard nofile 4096" >> /etc/security/limits.conf \
    && echo "security hard nproc 256" >> /etc/security/limits.conf

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

# Switch to non-root user
USER security

# Working directory
WORKDIR /home/security

# Environment variables
ENV SECURITY_PROXY_PORT=8080
ENV UPSTREAM_BROWSER=http://browser-container:9222
ENV REDIS_HOST=redis
ENV REDIS_PORT=6379
ENV MAX_REQUESTS_PER_MINUTE=60
ENV MAX_CONTENT_SIZE=10485760  # 10MB

# Expose proxy port
EXPOSE 8080

# Start script
CMD ["/usr/local/bin/start-security-proxy.sh"]