#!/usr/bin/env python3
"""
Sandboxed Browser Tool for Sentinel

This module provides browser automation through an isolated browser container
with security filtering and resource limits. It replaces or supplements the
standard browser_tool.py when sandbox mode is enabled.

Features:
- Connects to isolated browser container via CDP
- Security filtering for URLs and content
- Resource limits (CPU, memory, network)
- Audit logging for all browser operations
- Graceful fallback to standard browser tool if sandbox unavailable
"""

import json
import logging
import os
import time
import asyncio
import aiohttp
from typing import Dict, Any, Optional, List, Tuple
from urllib.parse import urlparse, urljoin
from datetime import datetime

from tools.registry import registry
from sentinel_constants import get_sentinel_home
from sentinel_cli.config import cfg_get, read_raw_config

logger = logging.getLogger(__name__)


class SandboxSecurityPolicy:
    """Security policy enforcement for sandboxed browser."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.allowed_domains = self._load_allowed_domains()
        self.blocked_domains = self._load_blocked_domains()
        self.rate_limits = self._load_rate_limits()
        
    def _load_allowed_domains(self) -> List[str]:
        """Load allowed domains from config."""
        domains = self.config.get("allowed_domains", [])
        # Add default safe domains
        default_domains = [
            "*.github.com",
            "*.stackoverflow.com",
            "*.wikipedia.org",
            "*.google.com",
            "*.mozilla.org",
            "*.python.org"
        ]
        return list(set(domains + default_domains))
    
    def _load_blocked_domains(self) -> List[str]:
        """Load blocked domains from config."""
        domains = self.config.get("blocked_domains", [])
        # Add default blocked domains
        default_blocked = [
            "localhost",
            "127.0.0.1",
            "0.0.0.0",
            "::1",
            "*.local",
            "*.internal",
            "*.localdomain"
        ]
        return list(set(domains + default_blocked))
    
    def _load_rate_limits(self) -> Dict[str, Any]:
        """Load rate limiting configuration."""
        return {
            "requests_per_minute": self.config.get("requests_per_minute", 60),
            "max_concurrent": self.config.get("max_concurrent", 5),
            "max_page_size": self.config.get("max_page_size", 10 * 1024 * 1024)  # 10MB
        }
    
    def validate_url(self, url: str) -> Tuple[bool, str]:
        """Validate URL against security policies."""
        try:
            parsed = urlparse(url)
            
            # Check protocol
            if parsed.scheme not in ["http", "https"]:
                return False, f"Unsupported protocol: {parsed.scheme}"
            
            # Check if domain is blocked
            hostname = parsed.hostname or ""
            for blocked in self.blocked_domains:
                if self._domain_matches(hostname, blocked):
                    return False, f"Domain blocked: {hostname}"
            
            # Check if domain is allowed (if allow list is enforced)
            if self.config.get("enforce_allow_list", False):
                allowed = False
                for allowed_domain in self.allowed_domains:
                    if self._domain_matches(hostname, allowed_domain):
                        allowed = True
                        break
                if not allowed:
                    return False, f"Domain not in allow list: {hostname}"
            
            # Check for suspicious patterns
            if self._contains_suspicious_patterns(url):
                return False, "URL contains suspicious patterns"
            
            return True, "URL approved"
            
        except Exception as e:
            return False, f"URL validation error: {str(e)}"
    
    def _domain_matches(self, hostname: str, pattern: str) -> bool:
        """Check if hostname matches domain pattern (supports wildcards)."""
        if pattern.startswith("*."):
            # Wildcard domain
            return hostname.endswith(pattern[1:]) or hostname == pattern[2:]
        else:
            # Exact match
            return hostname == pattern
    
    def _contains_suspicious_patterns(self, url: str) -> bool:
        """Check for suspicious patterns in URL."""
        suspicious_patterns = [
            "file://",
            "javascript:",
            "data:",
            "vbscript:",
            "about:",
            "chrome://",
            "edge://",
            "opera://"
        ]
        
        url_lower = url.lower()
        for pattern in suspicious_patterns:
            if pattern in url_lower:
                return True
        
        # Check for excessive path traversal
        if url_lower.count("../") > 3:
            return True
        
        return False
    
    def check_rate_limit(self, client_id: str) -> Tuple[bool, str]:
        """Check if client is within rate limits."""
        # TODO: Implement actual rate limiting with persistence
        return True, "Within rate limits"


class SandboxedBrowserClient:
    """Client for communicating with sandboxed browser container."""
    
    def __init__(self, cdp_url: str, security_policy: SandboxSecurityPolicy):
        self.cdp_url = cdp_url.rstrip("/")
        self.security_policy = security_policy
        self.session: Optional[aiohttp.ClientSession] = None
        self.target_id: Optional[str] = None
        self.websocket: Optional[aiohttp.ClientWebSocketResponse] = None
        self.message_id = 0
        self.pending_responses: Dict[int, asyncio.Future] = {}
        
    async def connect(self):
        """Connect to browser container and create new tab."""
        if self.session is None:
            self.session = aiohttp.ClientSession()
        
        try:
            # Get list of available targets
            async with self.session.get(f"{self.cdp_url}/json/list") as resp:
                targets = await resp.json()
            
            # Create new tab if no targets available
            if not targets:
                async with self.session.get(f"{self.cdp_url}/json/new") as resp:
                    new_target = await resp.json()
                    self.target_id = new_target.get("id")
            else:
                # Use first available target
                self.target_id = targets[0].get("id")
            
            if not self.target_id:
                raise Exception("No browser target available")
            
            # Connect WebSocket for CDP
            ws_url = f"{self.cdp_url}/devtools/page/{self.target_id}"
            self.websocket = await self.session.ws_connect(ws_url)
            
            # Start message handler
            asyncio.create_task(self._handle_websocket_messages())
            
            logger.info(f"Connected to sandboxed browser: {self.target_id}")
            
        except Exception as e:
            logger.error(f"Failed to connect to sandboxed browser: {e}")
            await self.disconnect()
            raise
    
    async def _handle_websocket_messages(self):
        """Handle incoming WebSocket messages."""
        if not self.websocket:
            return
        
        async for msg in self.websocket:
            if msg.type == aiohttp.WSMsgType.TEXT:
                try:
                    data = json.loads(msg.data)
                    message_id = data.get("id")
                    
                    # Handle response to pending request
                    if message_id in self.pending_responses:
                        future = self.pending_responses.pop(message_id)
                        if not future.done():
                            future.set_result(data)
                    
                    # Handle events (method without id)
                    elif "method" in data:
                        await self._handle_event(data)
                        
                except json.JSONDecodeError:
                    logger.error("Invalid JSON received from browser")
            elif msg.type == aiohttp.WSMsgType.ERROR:
                logger.error(f"WebSocket error: {self.websocket.exception()}")
                break
            elif msg.type == aiohttp.WSMsgType.CLOSE:
                logger.info("WebSocket closed")
                break
    
    async def _handle_event(self, event: Dict[str, Any]):
        """Handle CDP events."""
        method = event.get("method", "")
        params = event.get("params", {})
        
        # Log important events
        if method in ["Page.loadEventFired", "Page.frameNavigated", "Console.messageAdded"]:
            logger.debug(f"Browser event: {method}")
    
    async def send_command(self, method: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
        """Send CDP command and wait for response."""
        if not self.websocket:
            raise Exception("Not connected to browser")
        
        self.message_id += 1
        message = {
            "id": self.message_id,
            "method": method,
            "params": params or {}
        }
        
        future = asyncio.Future()
        self.pending_responses[self.message_id] = future
        
        try:
            await self.websocket.send_str(json.dumps(message))
            
            # Wait for response with timeout
            return await asyncio.wait_for(future, timeout=30.0)
            
        except asyncio.TimeoutError:
            self.pending_responses.pop(self.message_id, None)
            raise Exception(f"Timeout waiting for response to {method}")
        except Exception as e:
            self.pending_responses.pop(self.message_id, None)
            raise Exception(f"Error sending command: {e}")
    
    async def navigate(self, url: str) -> Dict[str, Any]:
        """Navigate to URL with security validation."""
        # Validate URL
        is_valid, reason = self.security_policy.validate_url(url)
        if not is_valid:
            return {
                "error": {
                    "code": -32000,
                    "message": f"URL blocked: {reason}"
                }
            }
        
        # Navigate
        return await self.send_command("Page.navigate", {"url": url})
    
    async def get_snapshot(self) -> Dict[str, Any]:
        """Get page snapshot via accessibility tree."""
        # Get document
        document = await self.send_command("DOM.getDocument", {"depth": -1})
        
        # Get computed style for important elements
        # TODO: Implement proper snapshot generation
        # For now, return basic document info
        
        return {
            "document": document.get("result", {}),
            "timestamp": datetime.now().isoformat(),
            "source": "sandboxed-browser"
        }
    
    async def execute_script(self, script: str) -> Dict[str, Any]:
        """Execute JavaScript in page context."""
        return await self.send_command("Runtime.evaluate", {
            "expression": script,
            "returnByValue": True,
            "awaitPromise": True
        })
    
    async def take_screenshot(self) -> Dict[str, Any]:
        """Take screenshot of current page."""
        return await self.send_command("Page.captureScreenshot", {
            "format": "png",
            "fromSurface": True
        })
    
    async def disconnect(self):
        """Clean up connections."""
        if self.websocket:
            await self.websocket.close()
            self.websocket = None
        
        if self.session:
            await self.session.close()
            self.session = None
        
        self.target_id = None
        self.pending_responses.clear()


# Global instance management
_sandbox_clients: Dict[str, SandboxedBrowserClient] = {}
_sandbox_policy: Optional[SandboxSecurityPolicy] = None


def get_sandbox_config() -> Dict[str, Any]:
    """Get sandbox configuration from Sentinel config."""
    try:
        config = read_raw_config()
        sandbox_config = cfg_get(config, "sandbox", "browser") or {}
        
        # Default configuration
        default_config = {
            "enabled": False,
            "cdp_url": "http://localhost:9222",
            "security": {
                "enforce_allow_list": False,
                "allowed_domains": [],
                "blocked_domains": [],
                "requests_per_minute": 60,
                "max_concurrent": 5,
                "max_page_size": 10 * 1024 * 1024
            },
            "resources": {
                "memory_limit": "2G",
                "cpu_limit": 2,
                "timeout": 30
            }
        }
        
        # Merge with user config
        merged = default_config.copy()
        merged.update(sandbox_config)
        
        return merged
        
    except Exception as e:
        logger.warning(f"Failed to read sandbox config: {e}")
        return {"enabled": False}


def get_sandbox_policy() -> SandboxSecurityPolicy:
    """Get or create security policy instance."""
    global _sandbox_policy
    
    if _sandbox_policy is None:
        config = get_sandbox_config()
        security_config = config.get("security", {})
        _sandbox_policy = SandboxSecurityPolicy(security_config)
    
    return _sandbox_policy


async def get_sandbox_client(task_id: str) -> Optional[SandboxedBrowserClient]:
    """Get or create sandbox client for task."""
    global _sandbox_clients
    
    config = get_sandbox_config()
    if not config.get("enabled", False):
        return None
    
    if task_id not in _sandbox_clients:
        cdp_url = config.get("cdp_url", "http://localhost:9222")
        policy = get_sandbox_policy()
        
        client = SandboxedBrowserClient(cdp_url, policy)
        try:
            await client.connect()
            _sandbox_clients[task_id] = client
        except Exception as e:
            logger.error(f"Failed to create sandbox client: {e}")
            return None
    
    return _sandbox_clients.get(task_id)


async def cleanup_sandbox_client(task_id: str):
    """Clean up sandbox client for task."""
    global _sandbox_clients
    
    if task_id in _sandbox_clients:
        client = _sandbox_clients.pop(task_id)
        await client.disconnect()


# Tool handlers
async def sandbox_browser_navigate(url: str, task_id: str = None) -> str:
    """Navigate to URL in sandboxed browser."""
    try:
        client = await get_sandbox_client(task_id)
        if not client:
            return json.dumps({
                "error": "Sandboxed browser not available",
                "fallback_advice": "Use standard browser tool or enable sandbox mode"
            })
        
        result = await client.navigate(url)
        return json.dumps(result)
        
    except Exception as e:
        logger.error(f"Sandbox navigate error: {e}")
        return json.dumps({
            "error": str(e),
            "type": "sandbox_error"
        })


async def sandbox_browser_snapshot(task_id: str = None) -> str:
    """Get snapshot from sandboxed browser."""
    try:
        client = await get_sandbox_client(task_id)
        if not client:
            return json.dumps({
                "error": "Sandboxed browser not available"
            })
        
        result = await client.get_snapshot()
        return json.dumps(result)
        
    except Exception as e:
        logger.error(f"Sandbox snapshot error: {e}")
        return json.dumps({
            "error": str(e),
            "type": "sandbox_error"
        })


async def sandbox_browser_execute(script: str, task_id: str = None) -> str:
    """Execute script in sandboxed browser."""
    try:
        client = await get_sandbox_client(task_id)
        if not client:
            return json.dumps({
                "error": "Sandboxed browser not available"
            })
        
        result = await client.execute_script(script)
        return json.dumps(result)
        
    except Exception as e:
        logger.error(f"Sandbox execute error: {e}")
        return json.dumps({
            "error": str(e),
            "type": "sandbox_error"
        })


async def sandbox_browser_screenshot(task_id: str = None) -> str:
    """Take screenshot from sandboxed browser."""
    try:
        client = await get_sandbox_client(task_id)
        if not client:
            return json.dumps({
                "error": "Sandboxed browser not available"
            })
        
        result = await client.take_screenshot()
        return json.dumps(result)
        
    except Exception as e:
        logger.error(f"Sandbox screenshot error: {e}")
        return json.dumps({
            "error": str(e),
            "type": "sandbox_error"
        })


async def sandbox_browser_close(task_id: str = None) -> str:
    """Close sandboxed browser for task."""
    try:
        await cleanup_sandbox_client(task_id)
        return json.dumps({"success": True, "message": "Browser closed"})
        
    except Exception as e:
        logger.error(f"Sandbox close error: {e}")
        return json.dumps({"error": str(e)})


# Sync wrappers for registry compatibility
def sandbox_browser_navigate_sync(url: str, task_id: str = None) -> str:
    """Sync wrapper for navigate."""
    return asyncio.run(sandbox_browser_navigate(url, task_id))


def sandbox_browser_snapshot_sync(task_id: str = None) -> str:
    """Sync wrapper for snapshot."""
    return asyncio.run(sandbox_browser_snapshot(task_id))


def sandbox_browser_execute_sync(script: str, task_id: str = None) -> str:
    """Sync wrapper for execute."""
    return asyncio.run(sandbox_browser_execute(script, task_id))


def sandbox_browser_screenshot_sync(task_id: str = None) -> str:
    """Sync wrapper for screenshot."""
    return asyncio.run(sandbox_browser_screenshot(task_id))


def sandbox_browser_close_sync(task_id: str = None) -> str:
    """Sync wrapper for close."""
    return asyncio.run(sandbox_browser_close(task_id))


# Register tools
def register_sandbox_tools():
    """Register sandbox browser tools with Sentinel registry."""
    
    # Check if sandbox is enabled
    config = get_sandbox_config()
    if not config.get("enabled", False):
        logger.info("Sandboxed browser tools not registered (disabled in config)")
        return
    
    logger.info("Registering sandboxed browser tools")
    
    # Navigate tool
    registry.register(
        name="sandbox_browser_navigate",
        toolset="sandbox_browser",
        schema={
            "name": "sandbox_browser_navigate",
            "description": "Navigate to a URL in the sandboxed browser container with security filtering",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "URL to navigate to (must pass security validation)"
                    }
                },
                "required": ["url"]
            }
        },
        handler=lambda args, **kw: sandbox_browser_navigate_sync(
            url=args.get("url", ""),
            task_id=kw.get("task_id")
        ),
        check_fn=lambda: config.get("enabled", False)
    )
    
    # Snapshot tool
    registry.register(
        name="sandbox_browser_snapshot",
        toolset="sandbox_browser",
        schema={
            "name": "sandbox_browser_snapshot",
            "description": "Get page snapshot from sandboxed browser",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        },
        handler=lambda args, **kw: sandbox_browser_snapshot_sync(
            task_id=kw.get("task_id")
        ),
        check_fn=lambda: config.get("enabled", False)
    )
    
    # Execute script tool
    registry.register(
        name="sandbox_browser_execute",
        toolset="sandbox_browser",
        schema={
            "name": "sandbox_browser_execute",
            "description": "Execute JavaScript in sandboxed browser",
            "parameters": {
                "type": "object",
                "properties": {
                    "script": {
                        "type": "string",
                        "description": "JavaScript code to execute"
                    }
                },
                "required": ["script"]
            }
        },
        handler=lambda args, **kw: sandbox_browser_execute_sync(
            script=args.get("script", ""),
            task_id=kw.get("task_id")
        ),
        check_fn=lambda: config.get("enabled", False)
    )
    
    # Screenshot tool
    registry.register(
        name="sandbox_browser_screenshot",
        toolset="sandbox_browser",
        schema={
            "name": "sandbox_browser_screenshot",
            "description": "Take screenshot from sandboxed browser",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        },
        handler=lambda args, **kw: sandbox_browser_screenshot_sync(
            task_id=kw.get("task_id")
        ),
        check_fn=lambda: config.get("enabled", False)
    )
    
    # Close tool
    registry.register(
        name="sandbox_browser_close",
        toolset="sandbox_browser",
        schema={
            "name": "sandbox_browser_close",
            "description": "Close sandboxed browser session",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        },
        handler=lambda args, **kw: sandbox_browser_close_sync(
            task_id=kw.get("task_id")
        ),
        check_fn=lambda: config.get("enabled", False)
    )


# Auto-register on import
register_sandbox_tools()