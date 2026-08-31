# Sentinel Sandbox Environment

A secure, isolated sandbox environment for the Sentinel AI agent with separate Chrome browser execution.

## Overview

This sandbox environment provides enhanced security for Sentinel by:

1. **Browser Isolation**: Chrome/Chromium runs in a separate container
2. **Security Filtering**: All browser traffic passes through a security proxy
3. **Resource Limits**: Strict CPU, memory, and network limits
4. **Audit Logging**: Comprehensive activity tracking
5. **Policy Enforcement**: Configurable security policies

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Sentinel Sandbox                      │
├─────────────────┬─────────────────┬─────────────────────┤
│   Sentinel      │   Browser       │   Security Layer    │
│   Container     │   Container     │   (Proxy/Gateway)   │
├─────────────────┼─────────────────┼─────────────────────┤
│ • AI Agent Core │ • Chrome/Chromium│ • Network Filtering│
│ • TUI Gateway   │ • Playwright    │ • URL Validation    │
│ • Tools Registry│ • CDP Interface │ • Content Scanning  │
│ • Skills Engine │ • Screenshot    │ • Rate Limiting    │
│ • Memory DB     │ • Automation    │ • Audit Logging     │
└─────────────────┴─────────────────┴─────────────────────┘
                        │                     │
                        └─────────────────────┘
                          Security Proxy
```

## Quick Start

### Prerequisites

- Docker and Docker Compose
- 4GB RAM minimum (8GB recommended)
- Linux, macOS, or Windows with WSL2

### Deployment

1. **Clone and configure**:
   ```bash
   cd sentinel/sandbox
   cp .env.example .env
   # Edit .env with your API keys
   ```

2. **Deploy the sandbox**:
   ```bash
   ./deploy.sh deploy
   ```

3. **Access Sentinel**:
   - Dashboard: http://localhost:8080
   - CLI: `docker exec -it sentinel-sandbox sentinel chat`
   - TUI: `docker exec -it sentinel-sandbox sentinel --tui`

### Management Commands

```bash
# Start services
./deploy.sh start

# Stop services
./deploy.sh stop

# View logs
./deploy.sh logs

# Check status
./deploy.sh status

# View metrics
./deploy.sh metrics

# Update configuration
./deploy.sh update

# Cleanup everything
./deploy.sh cleanup
```

## Configuration

### Environment Variables

Edit `.env` file:

```bash
# API Keys
ANTHROPIC_API_KEY=your_key_here
OPENAI_API_KEY=your_key_here
OPENROUTER_API_KEY=your_key_here

# Browser services (optional)
BROWSERBASE_API_KEY=
BROWSERBASE_PROJECT_ID=

# Security
GRAFANA_PASSWORD=admin

# Paths
SENTINEL_DATA_PATH=./data

# Resource limits
SENTINEL_MEMORY_LIMIT=4G
SENTINEL_CPU_LIMIT=4
```

### Security Policies

Edit `policies/security.yaml`:

```yaml
network:
  allowed_protocols: ["http", "https"]
  blocked_protocols: ["file", "javascript", "data"]
  rate_limits:
    requests_per_minute: 60
    max_concurrent: 5

domains:
  always_blocked:
    - "localhost"
    - "127.0.0.1"
    - "*.local"
    - "*.internal"
  
  allowed:
    - "*.github.com"
    - "*.stackoverflow.com"
    - "*.wikipedia.org"
```

### Sentinel Configuration

Edit `config/sandbox.yaml`:

```yaml
sandbox:
  enabled: true
  browser:
    cdp_url: "http://browser-container:9222"
    security_proxy: "http://security-proxy:8080"
    toolset: "sandbox_browser"
  
  security:
    validate_urls: true
    filter_content: true
    max_page_size: 10485760
```

## Features

### Browser Isolation

- Chrome runs in separate container with seccomp profiles
- No direct filesystem access from browser
- Memory and CPU limits enforced
- Read-only filesystem for browser container

### Security Filtering

- URL validation against policies
- Content type filtering
- Rate limiting per client
- Suspicious pattern detection
- Audit logging for all requests

### Resource Management

- Container-level resource limits
- Connection pooling
- Cache management
- Automatic cleanup

### Monitoring

- Health checks for all services
- Metrics collection
- Log aggregation with Loki
- Dashboard with Grafana

## Browser Tools

In sandbox mode, Sentinel uses special browser tools:

- `sandbox_browser_navigate` - Navigate with security validation
- `sandbox_browser_snapshot` - Get page snapshot
- `sandbox_browser_execute` - Execute JavaScript
- `sandbox_browser_screenshot` - Take screenshot
- `sandbox_browser_close` - Close browser session

These tools automatically route through the security proxy and enforce policies.

## Security Considerations

### Benefits

1. **Reduced Attack Surface**: Browser vulnerabilities can't compromise main agent
2. **Data Isolation**: Browser can't access Sentinel's data or credentials
3. **Resource Containment**: Browser crashes don't affect agent
4. **Audit Trail**: All browser activity is logged
5. **Policy Enforcement**: Consistent security rules

### Limitations

1. **Performance Overhead**: Additional network hops between containers
2. **Complexity**: More moving parts to manage
3. **Resource Usage**: Additional containers consume more memory
4. **Debugging**: More complex troubleshooting

## Troubleshooting

### Common Issues

1. **Browser container won't start**:
   ```bash
   ./deploy.sh logs
   # Check for missing dependencies or port conflicts
   ```

2. **Security proxy blocking legitimate requests**:
   ```bash
   # Check security policies
   curl http://localhost:8082/api/security/policies
   # Add domain to allow list in policies/security.yaml
   ```

3. **Sentinel can't connect to browser**:
   ```bash
   # Check if browser is healthy
   curl http://localhost:9222/json/version
   # Check network connectivity between containers
   ```

4. **High resource usage**:
   ```bash
   ./deploy.sh metrics
   # Adjust resource limits in docker-compose.sandbox.yml
   ```

### Logs and Diagnostics

```bash
# View all logs
./deploy.sh logs

# View specific service logs
docker logs sentinel-sandbox
docker logs sentinel-browser
docker logs sentinel-security-proxy

# Check service health
curl http://localhost:8080/health
curl http://localhost:9222/json/version
curl http://localhost:8081/health

# Monitor resource usage
docker stats sentinel-sandbox sentinel-browser sentinel-security-proxy
```

## Monitoring Dashboard

Access Grafana at http://localhost:3001 (default password: admin)

Pre-configured dashboards:
- **System Overview**: Container resource usage
- **Security Events**: Policy violations and blocked requests
- **Browser Activity**: Page loads and interactions
- **Network Traffic**: Request rates and patterns

## Development

### Building Custom Images

```bash
# Build browser container
docker build -t sentinel-browser:custom \
  -f browser-container/Dockerfile \
  browser-container/

# Build security proxy
docker build -t sentinel-security-proxy:custom \
  -f security-proxy/Dockerfile \
  security-proxy/

# Build Sentinel with sandbox
docker build -t sentinel-agent:custom \
  -f Dockerfile.sandbox \
  ../
```

### Extending Security Policies

1. Edit `security-proxy/security_service.py` for custom validation
2. Update `policies/security.yaml` for policy changes
3. Modify Nginx configuration in `security-proxy/security.conf`

### Adding New Browser Tools

1. Add tool implementation to `tools/sandboxed_browser_tool.py`
2. Register tool in `register_sandbox_tools()` function
3. Update security policies if needed

## Performance Tuning

### Resource Allocation

Edit `docker-compose.sandbox.yml`:

```yaml
services:
  sentinel:
    deploy:
      resources:
        limits:
          cpus: '4'
          memory: 4G
  
  browser-container:
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 2G
```

### Cache Settings

Edit `config/sandbox.yaml`:

```yaml
sandbox:
  performance:
    cache:
      enabled: true
      size: "500M"
      ttl: 600
```

### Network Optimization

```bash
# Use host network for better performance (less secure)
# In docker-compose.sandbox.yml:
networks:
  sentinel-sandbox:
    driver: host
```

## Security Best Practices

1. **Regular Updates**: Keep all images updated
2. **Policy Review**: Regularly review and update security policies
3. **Access Control**: Limit who can access the dashboard
4. **Log Monitoring**: Set up alerts for security events
5. **Backup Policies**: Regularly backup configuration and policies

## Support

For issues and questions:

1. Check the [Sentinel documentation](https://github.com/NousResearch/Sentinel-Agent)
2. Review logs with `./deploy.sh logs`
3. Check service health with `./deploy.sh status`
4. File issues in the GitHub repository

## License

This sandbox environment is part of the Sentinel project and is released under the MIT License.