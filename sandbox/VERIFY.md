# Quick Verification Guide

## One-Command Verification

```bash
# From sentinel/sandbox directory
python verify-implementation.py
```

This will run comprehensive automated tests and provide a detailed report.

## Step-by-Step Manual Verification

### 1. Basic Setup Check
```bash
# Check directory structure
ls -la

# Check containers are running
docker ps | grep sentinel

# Expected: 4-5 containers including:
# sentinel-sandbox, sentinel-browser, sentinel-security-proxy, sentinel-redis
```

### 2. Quick Health Checks
```bash
# Browser container
curl -s http://localhost:9222/json/version | jq '.Browser'

# Security proxy
curl -s http://localhost:8081/health | jq '.status'

# Security API
curl -s -X POST http://localhost:8082/api/security/validate \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}' | jq '.valid'
```

### 3. Security Verification
```bash
# Test security filtering
curl -v "http://localhost:8081/proxy?url=http://localhost:8080"
# Should return 403 Forbidden

curl -v "http://localhost:8081/proxy?url=https://github.com"
# Should succeed (200 or 302)
```

### 4. Functional Test
```bash
# Create and use a browser tab through sandbox
TAB_ID=$(curl -s http://localhost:9222/json/new | jq -r '.id')
echo "Tab created: $TAB_ID"

# Navigate
curl -s -X POST "http://localhost:9222/json/navigate/$TAB_ID" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://httpbin.org/html"}'

# Check tab status
curl -s "http://localhost:9222/json/list" | jq ".[] | select(.id == \"$TAB_ID\")"

# Clean up
curl -s "http://localhost:9222/json/close/$TAB_ID"
```

### 5. Sentinel Integration Check
```bash
# Check sandbox tools in Sentinel container
docker exec sentinel-sandbox ls /opt/sentinel/tools/sandboxed_browser_tool.py

# Check connectivity
docker exec sentinel-sandbox curl -s http://security-proxy:8080/health
```

### 6. Performance Check
```bash
# Measure sandbox overhead
time curl -s "https://httpbin.org/delay/0.1" > /dev/null
time curl -s "http://localhost:8081/proxy?url=https://httpbin.org/delay/0.1" > /dev/null
# Overhead should be < 2 seconds
```

## Verification Checklist

Run this quick checklist:

```bash
cd sentinel/sandbox

echo "1. Directory structure..."
ls -la | grep -E "(browser-container|security-proxy|deploy.sh|docker-compose)"

echo "2. Docker containers..."
docker ps --format "table {{.Names}}\t{{.Status}}" | grep sentinel

echo "3. Browser container..."
curl -s http://localhost:9222/json/version 2>/dev/null | grep -q '"Browser"' && echo "✅ Browser running" || echo "❌ Browser not responding"

echo "4. Security proxy..."
curl -s http://localhost:8081/health 2>/dev/null | grep -q '"status":"healthy"' && echo "✅ Proxy healthy" || echo "❌ Proxy not healthy"

echo "5. Security filtering..."
curl -s -o /dev/null -w "%{http_code}" "http://localhost:8081/proxy?url=http://localhost:8080" 2>/dev/null | grep -q "403" && echo "✅ Filtering working" || echo "❌ Filtering not working"

echo "6. Sentinel integration..."
docker exec sentinel-sandbox ls /opt/sentinel/tools/sandboxed_browser_tool.py 2>/dev/null && echo "✅ Sandbox tools installed" || echo "❌ Sandbox tools missing"

echo ""
echo "Verification complete!"
```

## Expected Results

If everything is working correctly, you should see:

1. ✅ All 4-5 Docker containers running
2. ✅ Browser responding on port 9222
3. ✅ Security proxy healthy on port 8081
4. ✅ Localhost URLs blocked (403)
5. ✅ Public URLs allowed (200/302)
6. ✅ Sandbox tools installed in Sentinel
7. ✅ Acceptable performance overhead (< 2s)

## Troubleshooting Quick Fixes

### If browser container won't start:
```bash
# Check logs
docker logs sentinel-browser

# Common fix: Increase Docker memory to at least 4GB
# Docker Desktop: Settings -> Resources -> Memory
```

### If security proxy blocks everything:
```bash
# Check security policies
cat policies/security.yaml

# Add domain to allowed list, then restart:
./deploy.sh restart
```

### If Sentinel can't connect:
```bash
# Check network between containers
docker exec sentinel-sandbox ping browser-container
docker exec sentinel-sandbox ping security-proxy

# Restart services
./deploy.sh restart
```

## Complete Verification

For a complete verification with detailed reporting:

```bash
cd sentinel/sandbox

# 1. Deploy if not already running
./deploy.sh deploy

# 2. Run automated verification
python verify-implementation.py

# 3. Check results
cat verification-results.json | jq '.summary'

# 4. Run manual tests from VERIFICATION_GUIDE.md
```

## Success Indicators

The sandbox implementation is verified when:

1. **✅ Isolation**: Browser runs in separate container
2. **✅ Security**: All traffic filtered through security proxy
3. **✅ Functionality**: Browser automation works through sandbox
4. **✅ Integration**: Sentinel can use sandbox tools
5. **✅ Performance**: Overhead is acceptable (< 2s)
6. **✅ Reliability**: Services recover from failures