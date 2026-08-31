# Quick Start Guide - Sentinel Sandbox

## 5-Minute Setup

### Step 1: Prerequisites
```bash
# Ensure Docker and Docker Compose are installed
docker --version
docker-compose --version

# Minimum: 4GB RAM, 2 CPU cores
# Recommended: 8GB RAM, 4 CPU cores
```

### Step 2: Setup
```bash
# Navigate to sandbox directory
cd sentinel/sandbox

# Initialize directory structure
./scripts/init-sandbox.sh

# Edit configuration (at minimum, add an API key)
# Open .env in your editor and add at least one API key:
# ANTHROPIC_API_KEY=your_key_here
# or
# OPENAI_API_KEY=your_key_here
# or
# OPENROUTER_API_KEY=your_key_here
```

### Step 3: Deploy
```bash
# Deploy the sandbox environment
./deploy.sh deploy

# This will:
# 1. Build Docker images
# 2. Initialize volumes
# 3. Start all services
# 4. Wait for health checks
```

### Step 4: Verify
```bash
# Check if everything is working
./test-sandbox.sh

# Expected output should show:
# ✅ Service running check PASSED
# ✅ Health endpoints check PASSED
# ✅ Security policies check PASSED
# ✅ Browser functionality check PASSED
# ✅ Sentinel integration check PASSED
# ✅ Resource limits check PASSED
```

### Step 5: Use Sentinel
```bash
# Option 1: Use CLI inside container
docker exec -it sentinel-sandbox sentinel chat

# Option 2: Access dashboard
# Open browser: http://localhost:8080

# Option 3: Use TUI
docker exec -it sentinel-sandbox sentinel --tui
```

## Quick Test Commands

### Test browser automation (in Sentinel chat):
```
Can you browse to https://github.com and tell me what's on the page?
```

This will use the sandboxed browser with security filtering.

### Check sandbox status:
```bash
# View service status
./deploy.sh status

# View logs
./deploy.sh logs

# View metrics
./deploy.sh metrics
```

## Common Operations

### Restart services:
```bash
./deploy.sh restart
```

### Stop services:
```bash
./deploy.sh stop
```

### Update configuration:
```bash
# Edit configuration files, then:
./deploy.sh update
```

### Cleanup (remove everything):
```bash
./deploy.sh cleanup
```

## Troubleshooting

### If services won't start:
```bash
# Check Docker resource allocation
docker system df
docker info | grep -i memory

# Increase Docker memory (Docker Desktop):
# Settings -> Resources -> Memory (set to at least 4GB)
```

### If browser doesn't work:
```bash
# Check browser container logs
docker logs sentinel-browser

# Test CDP endpoint directly
curl http://localhost:9222/json/version
```

### If security proxy blocks legitimate sites:
```bash
# Edit policies/security.yaml
# Add domain to allowed list
# Then restart:
./deploy.sh restart
```

## Security Testing

### Test security policies:
```bash
# Test blocked URL
curl "http://localhost:8081/proxy?url=http://localhost:8080"
# Should return 403 Forbidden

# Test allowed URL
curl "http://localhost:8081/proxy?url=https://github.com"
# Should proxy the request

# Test URL validation API
curl -X POST http://localhost:8082/api/security/validate \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}'
```

## Monitoring

Access monitoring dashboard:
- Grafana: http://localhost:3001 (admin/admin)
- Security events: Check security proxy logs

## Next Steps

1. **Customize security policies** in `policies/security.yaml`
2. **Configure resource limits** in `docker-compose.sandbox.yml`
3. **Add monitoring alerts** in Grafana
4. **Set up backup** for important data
5. **Review audit logs** regularly in `logs/` directory

## Getting Help

If you encounter issues:

1. Check logs: `./deploy.sh logs`
2. Run tests: `./test-sandbox.sh`
3. Review configuration files
4. Check Docker resource allocation
5. Consult the main README.md for detailed documentation