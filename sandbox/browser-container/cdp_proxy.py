#!/usr/bin/env python3
"""
CDP Proxy for sandboxed browser environment.
Provides security filtering and auditing for Chrome DevTools Protocol.
"""

import asyncio
import json
import logging
import sys
import aiohttp
from aiohttp import web
from typing import Dict, Any, Optional
import argparse
from urllib.parse import urlparse

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class CDPProxy:
    """Chrome DevTools Protocol proxy with security filtering."""
    
    def __init__(self, upstream_host: str = "localhost", upstream_port: int = 9222):
        self.upstream_url = f"http://{upstream_host}:{upstream_port}"
        self.sessions = {}
        self.security_rules = self.load_security_rules()
        
    def load_security_rules(self) -> Dict[str, Any]:
        """Load security rules for CDP filtering."""
        return {
            "blocked_domains": [
                "localhost",
                "127.0.0.1",
                "0.0.0.0",
                "::1",
                "internal.*",
                "*.local",
                "*.internal"
            ],
            "allowed_methods": [
                "Page.navigate",
                "Page.captureScreenshot",
                "Runtime.evaluate",
                "DOM.getDocument",
                "DOM.querySelector",
                "DOM.querySelectorAll",
                "Input.dispatchMouseEvent",
                "Input.dispatchKeyEvent",
                "Network.setUserAgentOverride",
                "Emulation.setDeviceMetricsOverride"
            ],
            "max_payload_size": 10 * 1024 * 1024,  # 10MB
            "rate_limit": {
                "requests_per_minute": 60,
                "max_concurrent": 5
            }
        }
    
    def validate_request(self, method: str, params: Dict[str, Any]) -> bool:
        """Validate CDP request against security rules."""
        # Check method is allowed
        if method not in self.security_rules["allowed_methods"]:
            logger.warning(f"Blocked CDP method: {method}")
            return False
        
        # Check for navigation to blocked domains
        if method == "Page.navigate":
            url = params.get("url", "")
            if self.is_blocked_url(url):
                logger.warning(f"Blocked navigation to: {url}")
                return False
        
        # Check payload size
        request_size = len(json.dumps(params))
        if request_size > self.security_rules["max_payload_size"]:
            logger.warning(f"Request too large: {request_size} bytes")
            return False
        
        return True
    
    def is_blocked_url(self, url: str) -> bool:
        """Check if URL is blocked by security rules."""
        try:
            parsed = urlparse(url)
            hostname = parsed.hostname or ""
            
            for blocked in self.security_rules["blocked_domains"]:
                if blocked.startswith("*."):
                    # Wildcard domain matching
                    if hostname.endswith(blocked[1:]) or hostname == blocked[2:]:
                        return True
                elif hostname == blocked:
                    return True
        except Exception as e:
            logger.error(f"Error parsing URL {url}: {e}")
            return True
        
        return False
    
    async def handle_websocket(self, request):
        """Handle WebSocket connection to upstream CDP endpoint."""
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        
        session_id = request.query.get("sessionId")
        target_id = request.query.get("targetId")
        
        logger.info(f"New CDP WebSocket connection: session={session_id}, target={target_id}")
        
        # Connect to upstream CDP
        upstream_ws = None
        try:
            async with aiohttp.ClientSession() as session:
                upstream_url = f"{self.upstream_url}/devtools/page/{target_id}"
                upstream_ws = await session.ws_connect(upstream_url)
                
                # Forward messages bidirectionally
                async def forward_to_upstream():
                    async for msg in ws:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            try:
                                data = json.loads(msg.data)
                                method = data.get("method", "")
                                params = data.get("params", {})
                                
                                # Validate request
                                if not self.validate_request(method, params):
                                    error_response = {
                                        "id": data.get("id"),
                                        "error": {
                                            "code": -32000,
                                            "message": "Request blocked by security policy"
                                        }
                                    }
                                    await ws.send_str(json.dumps(error_response))
                                    continue
                                
                                # Forward to upstream
                                await upstream_ws.send_str(msg.data)
                            except json.JSONDecodeError:
                                logger.error("Invalid JSON received")
                        elif msg.type == aiohttp.WSMsgType.ERROR:
                            logger.error(f"WebSocket error: {ws.exception()}")
                            break
                
                async def forward_to_client():
                    async for msg in upstream_ws:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            await ws.send_str(msg.data)
                        elif msg.type == aiohttp.WSMsgType.ERROR:
                            logger.error(f"Upstream WebSocket error: {upstream_ws.exception()}")
                            break
                
                # Run both forwarding tasks
                await asyncio.gather(
                    forward_to_upstream(),
                    forward_to_client()
                )
                
        except Exception as e:
            logger.error(f"CDP proxy error: {e}")
        finally:
            if upstream_ws:
                await upstream_ws.close()
            await ws.close()
        
        return ws
    
    async def handle_json_api(self, request):
        """Handle JSON API requests (for listing targets, etc.)."""
        path = request.path
        logger.info(f"JSON API request: {path}")
        
        # Forward to upstream
        async with aiohttp.ClientSession() as session:
            upstream_url = f"{self.upstream_url}{path}"
            
            if request.method == "GET":
                async with session.get(upstream_url) as resp:
                    data = await resp.json()
                    return web.json_response(data)
            elif request.method == "POST":
                data = await request.json()
                async with session.post(upstream_url, json=data) as resp:
                    response_data = await resp.json()
                    return web.json_response(response_data)
        
        return web.json_response({"error": "Method not allowed"}, status=405)
    
    async def health_check(self, request):
        """Health check endpoint."""
        return web.json_response({
            "status": "healthy",
            "service": "cdp-proxy",
            "upstream": self.upstream_url
        })

async def main():
    parser = argparse.ArgumentParser(description="CDP Proxy for sandboxed browser")
    parser.add_argument("--port", type=int, default=9223, help="Proxy port")
    parser.add_argument("--upstream-host", default="localhost", help="Upstream browser host")
    parser.add_argument("--upstream-port", type=int, default=9222, help="Upstream browser port")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host")
    
    args = parser.parse_args()
    
    proxy = CDPProxy(args.upstream_host, args.upstream_port)
    
    app = web.Application()
    
    # WebSocket handler for CDP
    app.router.add_route('GET', '/devtools/page/{target_id}', proxy.handle_websocket)
    
    # JSON API handlers
    app.router.add_route('*', '/json{path:.*}', proxy.handle_json_api)
    
    # Health check
    app.router.add_get('/health', proxy.health_check)
    
    # Static files (for debug)
    app.router.add_static('/static/', './static/')
    
    runner = web.AppRunner(app)
    await runner.setup()
    
    site = web.TCPSite(runner, args.host, args.port)
    await site.start()
    
    logger.info(f"CDP Proxy started on http://{args.host}:{args.port}")
    logger.info(f"Upstream browser: {proxy.upstream_url}")
    
    # Run forever
    await asyncio.Future()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("CDP Proxy shutdown")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)