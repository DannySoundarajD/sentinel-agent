#!/bin/bash
# Initialize Sentinel Sandbox directory structure

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SANDBOX_DIR="$(dirname "$SCRIPT_DIR")"

echo "Initializing Sentinel Sandbox..."

# Create directory structure
mkdir -p "$SANDBOX_DIR"/{data,logs,config,policies,monitoring,skills}

# Copy configuration files if they don't exist
if [ ! -f "$SANDBOX_DIR/config/sandbox.yaml" ]; then
    cp "$SANDBOX_DIR/config/sandbox.yaml.example" "$SANDBOX_DIR/config/sandbox.yaml" 2>/dev/null || \
        echo "# Sandbox configuration" > "$SANDBOX_DIR/config/sandbox.yaml"
    echo "Created config/sandbox.yaml"
fi

if [ ! -f "$SANDBOX_DIR/.env" ]; then
    cp "$SANDBOX_DIR/.env.example" "$SANDBOX_DIR/.env"
    echo "Created .env (please edit with your API keys)"
fi

if [ ! -f "$SANDBOX_DIR/policies/security.yaml" ]; then
    cp "$SANDBOX_DIR/security-proxy/security-policies.yaml" "$SANDBOX_DIR/policies/security.yaml"
    echo "Created policies/security.yaml"
fi

# Create monitoring directories
mkdir -p "$SANDBOX_DIR/monitoring"/{dashboards,datasources}

# Create example monitoring configuration
cat > "$SANDBOX_DIR/monitoring/datasources/prometheus.yaml" << EOF
apiVersion: 1

datasources:
  - name: Prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
EOF

cat > "$SANDBOX_DIR/monitoring/datasources/loki.yaml" << EOF
apiVersion: 1

datasources:
  - name: Loki
    type: loki
    access: proxy
    url: http://loki:3100
EOF

# Set permissions
chmod -R 755 "$SANDBOX_DIR/data" "$SANDBOX_DIR/logs" 2>/dev/null || true

echo ""
echo "Sandbox initialization complete!"
echo ""
echo "Next steps:"
echo "1. Edit $SANDBOX_DIR/.env with your API keys"
echo "2. Review $SANDBOX_DIR/config/sandbox.yaml"
echo "3. Review $SANDBOX_DIR/policies/security.yaml"
echo "4. Run ./deploy.sh deploy to start the sandbox"
echo ""