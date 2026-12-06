"""Read-only, opt-in federation of existing MCP services, without model inference."""
from __future__ import annotations

import asyncio
import json
import os
import stat
from pathlib import Path
import httpx
from typing import Any
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

# Never accept caller-supplied URLs, headers, commands, or upstream tool aliases.
SERVICES = {
    "box": ("https://mcp.box.simular.ai/mcp", "PAI_BOX_MCP_TOKEN", "box:read", frozenset({"box_list"})),
    "beeper": ("http://127.0.0.1:23373/v0/mcp", "PAI_BEEPER_MCP_TOKEN", "beeper:read", frozenset({"get_accounts", "get_chat", "search_chats", "search_messages", "list_messages"})),
}

BEEPER_SOCKET = Path("/run/personal-ai-beeper.sock")

def _beeper_socket_ready():
    try:
        return stat.S_ISSOCK(BEEPER_SOCKET.stat().st_mode)
    except OSError:
        return False

BOX_PROBES = frozenset({"hostname", "uptime", "uname -m", "free -m"})


def available_integrations(scopes: set[str]) -> dict[str, Any]:
    return {"integrations": [
        {"name": name, "configured": (_beeper_socket_ready() if name == "beeper" else bool(os.environ.get(token_env))), "allowed_tools": sorted(tools)}
        for name, (_, token_env, scope, tools) in SERVICES.items()
        if scope in scopes or "nodes:admin" in scopes
    ]}


async def call_readonly(name: str, tool: str, arguments: dict[str, Any], scopes: set[str]) -> dict[str, Any]:
    if name not in SERVICES:
        raise ValueError("Unknown integration")
    url, token_env, scope, tools = SERVICES[name]
    if scope not in scopes and "nodes:admin" not in scopes:
        raise PermissionError("Integration scope required")
    if tool not in tools:
        raise PermissionError("Tool is not on the read-only allowlist")
    if name == "beeper":
        if not _beeper_socket_ready():
            raise RuntimeError("Headless Beeper bridge is not configured")
        request=json.dumps({"tool":tool,"arguments":arguments},ensure_ascii=False).encode()+b"\n"
        if len(request)>8192:
            raise ValueError("Integration arguments exceed 8 KiB")
        async with asyncio.timeout(35):
            reader,writer=await asyncio.open_unix_connection(str(BEEPER_SOCKET),limit=100001)
            try:
                writer.write(request)
                await writer.drain()
                raw=await reader.readline()
                response=json.loads(raw)
            finally:
                writer.close()
                await writer.wait_closed()
        if not response.get("ok"):
            raise RuntimeError("Headless Beeper read failed")
        return {"integration":name,"tool":tool,"is_error":False,"result":response["result"]}
    token = os.environ.get(token_env)
    if not token:
        raise RuntimeError("Integration not configured")
    if len(json.dumps(arguments, ensure_ascii=False).encode()) > 8192:
        raise ValueError("Integration arguments exceed 8 KiB")
    try:
        async with asyncio.timeout(35):
            async with streamablehttp_client(url, headers={"Authorization": f"Bearer {token}"}, timeout=15, sse_read_timeout=30, httpx_client_factory=lambda **kw: httpx.AsyncClient(**kw, trust_env=False, follow_redirects=False)) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    discovery = await session.list_tools()
                    if tool not in {t.name for t in discovery.tools}:
                        raise ValueError("Tool unavailable on installed upstream")
                    result = await session.call_tool(tool, arguments)
        payload = result.model_dump(mode="json", exclude_none=True)
        # Only bounded text/structured content; no session IDs, resource handles, or
        # screenshots. Private view URLs are not needed for external box inventory.
        def clean(value):
            if isinstance(value, dict):
                return {k: clean(v) for k, v in value.items() if k not in {"view_url", "mcp_url", "_meta"}}
            if isinstance(value, list):
                return [clean(v) for v in value]
            return value
        structured = payload.get("structuredContent")
        if structured is not None:
            output = clean(structured)
        elif name == "box":
            # Box text may embed private view URLs. Parse JSON or return a clear error.
            output = []
            for item in payload.get("content", []):
                if item.get("type") == "text":
                    output.append(clean(json.loads(item["text"])))
        else:
            output = [item["text"] for item in payload.get("content", []) if item.get("type") == "text"]
        if len(json.dumps(output, ensure_ascii=False).encode()) > 96000:
            raise ValueError("Result too large; narrow the query")
        return {"integration": name, "tool": tool, "is_error": bool(payload.get("isError")), "result": output}
    except (PermissionError, ValueError):
        raise
    except Exception as exc:
        # Do not leak endpoint credentials, raw headers, or remote exception text.
        raise RuntimeError(f"Upstream integration failed ({type(exc).__name__})") from None


async def call_box_probe(command: str, scopes: set[str]) -> dict[str, Any]:
    """Run one fixed non-mutating health probe on the existing Simular Box."""
    if "box:execute" not in scopes:
        raise PermissionError("Box execution scope required")
    if command not in BOX_PROBES:
        raise PermissionError("Only fixed read-only Box health probes are allowed")
    token = os.environ.get("PAI_BOX_MCP_TOKEN")
    if not token:
        raise RuntimeError("Box integration not configured")
    try:
        async with asyncio.timeout(35):
            async with streamablehttp_client(
                SERVICES["box"][0],
                headers={"Authorization": f"Bearer {token}"},
                timeout=15,
                sse_read_timeout=30,
                httpx_client_factory=lambda **kw: httpx.AsyncClient(
                    **kw, trust_env=False, follow_redirects=False
                ),
            ) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    if "shell" not in {tool.name for tool in (await session.list_tools()).tools}:
                        raise ValueError("Box shell tool is unavailable")
                    result = await session.call_tool(
                        "shell", {"box": "hermes", "command": command, "timeout_s": 15}
                    )
        payload = result.model_dump(mode="json", exclude_none=True)
        if payload.get("isError"):
            raise RuntimeError("Box probe failed")
        output = [
            item.get("text", "") for item in payload.get("content", [])
            if item.get("type") == "text"
        ]
        if len(json.dumps(output, ensure_ascii=False).encode("utf-8")) > 4096:
            raise ValueError("Box probe result exceeds the output limit")
        return {"box": "hermes", "command": command, "output": output}
    except (PermissionError, ValueError):
        raise
    except Exception as exc:
        raise RuntimeError(f"Box probe failed ({type(exc).__name__})") from None

def _custom_registry_request(identity, action, payload=None):
    """Private fixed-origin broker. Caller identity comes from the authenticated API."""
    if "context:read" not in set(identity.get("scopes", [])):
        raise PermissionError("Context read scope required")
    if action not in {"list", "call"}:
        raise ValueError("Unknown registry action")
    token_path=Path("/etc/personal-ai/mcp-registry-broker-token")
    if not token_path.is_file():
        raise RuntimeError("Custom MCP registry is not configured")
    token=token_path.read_text().strip()
    import re
    if not re.fullmatch(r"[a-f0-9]{64}",token):
        raise RuntimeError("Custom registry credential unavailable")
    request={"client_id":identity["client_id"],**(payload or {})}
    if len(json.dumps(request,ensure_ascii=False).encode())>12000:
        raise ValueError("Registry request too large")
    try:
        with httpx.Client(trust_env=False,follow_redirects=False,timeout=httpx.Timeout(60,connect=2)) as client:
            with client.stream("POST","http://127.0.0.1:18086/"+action,json=request,headers={"Authorization":"Bearer "+token}) as response:
                if response.status_code!=200:
                    raise RuntimeError("Custom integration unavailable or not authorized")
                result=bytearray()
                for chunk in response.iter_bytes():
                    result.extend(chunk)
                    if len(result)>96000:raise ValueError("Registry response exceeds limit")
                return json.loads(result)
    except httpx.HTTPError:
        raise RuntimeError("Private custom registry broker unavailable") from None

def list_custom_integrations(identity):
    if "context:read" not in set(identity.get("scopes",[])) or not Path("/etc/personal-ai/mcp-registry-broker-token").is_file():
        return []
    try:
        result=_custom_registry_request(identity,"list")
        if not isinstance(result,list):raise ValueError("Invalid custom registry inventory")
        return result
    except (RuntimeError,ValueError):
        return []

async def call_custom_integration(identity,name,tool,arguments):
    return await asyncio.to_thread(_custom_registry_request,identity,"call",{"name":name,"tool":tool,"arguments":arguments})
