#!/usr/bin/env python3
"""
Security Service for Sentinel Sandbox
Provides API for security policy management and validation
"""

import asyncio
import json
import logging
import os
import yaml
import time
import redis
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple
from urllib.parse import urlparse

from aiohttp import web

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SecurityPolicyManager:
    """Manages security policies and validation rules."""
    
    def __init__(self, policy_file: str = "/etc/security/policies.yaml"):
        self.policy_file = policy_file
        self.policies = self.load_policies()
        self.redis_client = self.init_redis()
        self.loaded_at = datetime.now()
        
    def load_policies(self) -> Dict[str, Any]:
        """Load security policies from YAML file."""
        try:
            with open(self.policy_file, 'r') as f:
                policies = yaml.safe_load(f)
                logger.info(f"Loaded security policies from {self.policy_file}")
                return policies or {}
        except Exception as e:
            logger.error(f"Failed to load security policies: {e}")
            return self.get_default_policies()
    
    def get_default_policies(self) -> Dict[str, Any]:
        """Return default security policies."""
        return {
            "version": "1.0",
            "network": {
                "allowed_protocols": ["http", "https"],
                "blocked_protocols": ["file", "javascript", "data", "vbscript"],
                "rate_limits": {"requests_per_minute": 60}
            },
            "domains": {
                "always_blocked": ["localhost", "127.0.0.1", "0.0.0.0", "::1"]
            }
        }
    
    def init_redis(self) -> Optional[redis.Redis]:
        """Initialize Redis client for rate limiting."""
        try:
            redis_host = os.getenv("REDIS_HOST", "localhost")
            redis_port = int(os.getenv("REDIS_PORT", "6379"))
            
            client = redis.Redis(
                host=redis_host,
                port=redis_port,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5
            )
            
            # Test connection
            client.ping()
            logger.info(f"Connected to Redis at {redis_host}:{redis_port}")
            return client
            
        except Exception as e:
            logger.warning(f"Redis not available: {e}")
            return None
    
    def validate_url(self, url: str, client_ip: str = "") -> Dict[str, Any]:
        """Validate URL against security policies."""
        try:
            parsed = urlparse(url)
            
            # Check protocol
            if parsed.scheme not in self.policies.get("network", {}).get("allowed_protocols", []):
                return {
                    "valid": False,
                    "reason": f"Protocol {parsed.scheme} not allowed",
                    "category": "protocol"
                }
            
            # Check blocked protocols
            if parsed.scheme in self.policies.get("network", {}).get("blocked_protocols", []):
                return {
                    "valid": False,
                    "reason": f"Protocol {parsed.scheme} is blocked",
                    "category": "protocol"
                }
            
            # Check always blocked domains
            hostname = parsed.hostname or ""
            for blocked in self.policies.get("domains", {}).get("always_blocked", []):
                if self._domain_matches(hostname, blocked):
                    return {
                        "valid": False,
                        "reason": f"Domain {hostname} is blocked",
                        "category": "domain"
                    }
            
            # Check rate limits
            if client_ip:
                rate_ok, reason = self.check_rate_limit(client_ip)
                if not rate_ok:
                    return {
                        "valid": False,
                        "reason": reason,
                        "category": "rate_limit"
                    }
            
            return {
                "valid": True,
                "reason": "URL approved",
                "category": "approved"
            }
            
        except Exception as e:
            return {
                "valid": False,
                "reason": f"Validation error: {str(e)}",
                "category": "error"
            }
    
    def _domain_matches(self, hostname: str, pattern: str) -> bool:
        """Check if hostname matches domain pattern."""
        if pattern.startswith("*."):
            # Wildcard domain
            return hostname.endswith(pattern[1:]) or hostname == pattern[2:]
        else:
            # Exact match
            return hostname == pattern
    
    def check_rate_limit(self, client_ip: str) -> Tuple[bool, str]:
        """Check rate limit for client IP."""
        if not self.redis_client:
            return True, "Rate limiting disabled"
        
        try:
            current_minute = datetime.now().strftime("%Y%m%d%H%M")
            key = f"rate_limit:{client_ip}:{current_minute}"
            
            # Get current count
            count = self.redis_client.get(key)
            if count is None:
                count = 0
                self.redis_client.setex(key, 60, 1)  # Expire in 60 seconds
            else:
                count = int(count)
                if count >= self.policies.get("network", {}).get("rate_limits", {}).get("requests_per_minute", 60):
                    return False, "Rate limit exceeded"
                
                self.redis_client.incr(key)
            
            return True, f"Requests: {count + 1}"
            
        except Exception as e:
            logger.error(f"Rate limit check failed: {e}")
            return True, "Rate limiting error"
    
    def log_security_event(self, event_type: str, details: Dict[str, Any]):
        """Log security event."""
        event = {
            "timestamp": datetime.now().isoformat(),
            "type": event_type,
            "details": details
        }
        
        logger.info(f"Security event: {event_type} - {json.dumps(details)}")
        
        # Store in Redis if available
        if self.redis_client:
            try:
                key = f"security_event:{datetime.now().strftime('%Y%m%d')}:{int(time.time())}"
                self.redis_client.rpush("security_events", json.dumps(event))
                self.redis_client.expire(key, 86400)  # Keep for 24 hours
            except Exception as e:
                logger.error(f"Failed to store security event: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get security service statistics."""
        stats = {
            "status": "running",
            "policies_loaded": self.loaded_at.isoformat(),
            "uptime": str(datetime.now() - self.loaded_at),
            "redis_available": self.redis_client is not None
        }
        
        if self.redis_client:
            try:
                stats["total_events"] = self.redis_client.llen("security_events")
                stats["memory_used"] = self.redis_client.info("memory").get("used_memory_human", "unknown")
            except Exception as e:
                stats["redis_error"] = str(e)
        
        return stats


class SecurityService:
    """HTTP API service for security management."""
    
    def __init__(self):
        self.policy_manager = SecurityPolicyManager()
        self.app = web.Application()
        self.setup_routes()
    
    def setup_routes(self):
        """Setup API routes."""
        self.app.router.add_get('/health', self.handle_health)
        self.app.router.add_get('/stats', self.handle_stats)
        self.app.router.add_post('/validate', self.handle_validate)
        self.app.router.add_get('/policies', self.handle_get_policies)
        self.app.router.put('/policies', self.handle_update_policies)
        self.app.router.add_get('/events', self.handle_get_events)
    
    async def handle_health(self, request):
        """Health check endpoint."""
        return web.json_response({
            "status": "healthy",
            "service": "security-service",
            "timestamp": datetime.now().isoformat()
        })
    
    async def handle_stats(self, request):
        """Get service statistics."""
        stats = self.policy_manager.get_stats()
        return web.json_response(stats)
    
    async def handle_validate(self, request):
        """Validate URL against security policies."""
        try:
            data = await request.json()
            url = data.get("url", "")
            client_ip = request.remote or ""
            
            result = self.policy_manager.validate_url(url, client_ip)
            
            # Log validation event
            self.policy_manager.log_security_event("url_validation", {
                "url": url,
                "client_ip": client_ip,
                "result": result
            })
            
            return web.json_response(result)
            
        except json.JSONDecodeError:
            return web.json_response({
                "valid": False,
                "reason": "Invalid JSON",
                "category": "error"
            }, status=400)
        except Exception as e:
            return web.json_response({
                "valid": False,
                "reason": f"Server error: {str(e)}",
                "category": "error"
            }, status=500)
    
    async def handle_get_policies(self, request):
        """Get current security policies."""
        return web.json_response(self.policy_manager.policies)
    
    async def handle_update_policies(self, request):
        """Update security policies (admin only)."""
        # TODO: Add authentication
        try:
            data = await request.json()
            
            # Validate policy structure
            if not isinstance(data, dict):
                return web.json_response({"error": "Invalid policy format"}, status=400)
            
            # Save to file
            with open(self.policy_manager.policy_file, 'w') as f:
                yaml.dump(data, f, default_flow_style=False)
            
            # Reload policies
            self.policy_manager.policies = self.policy_manager.load_policies()
            
            return web.json_response({
                "success": True,
                "message": "Policies updated",
                "loaded_at": self.policy_manager.loaded_at.isoformat()
            })
            
        except Exception as e:
            return web.json_response({"error": str(e)}, status=500)
    
    async def handle_get_events(self, request):
        """Get security events."""
        limit = int(request.query.get("limit", "100"))
        
        events = []
        if self.policy_manager.redis_client:
            try:
                event_data = self.policy_manager.redis_client.lrange("security_events", -limit, -1)
                events = [json.loads(e) for e in event_data]
            except Exception as e:
                logger.error(f"Failed to get events: {e}")
        
        return web.json_response({
            "count": len(events),
            "events": events
        })
    
    async def start(self, host: str = "0.0.0.0", port: int = 8081):
        """Start the security service."""
        runner = web.AppRunner(self.app)
        await runner.setup()
        
        site = web.TCPSite(runner, host, port)
        await site.start()
        
        logger.info(f"Security service started on http://{host}:{port}")
        return runner


async def main():
    """Main entry point."""
    service = SecurityService()
    
    host = os.getenv("SECURITY_SERVICE_HOST", "0.0.0.0")
    port = int(os.getenv("SECURITY_SERVICE_PORT", "8081"))
    
    runner = await service.start(host, port)
    
    try:
        # Keep service running
        await asyncio.Future()
    except KeyboardInterrupt:
        logger.info("Shutting down security service...")
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        exit(1)