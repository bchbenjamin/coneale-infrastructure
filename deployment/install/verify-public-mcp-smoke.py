#!/usr/bin/env python3
"""Sanitized live acceptance tests through the public Render MCP relay."""
from __future__ import annotations

import asyncio
import json
import secrets
import sys
import time
from pathlib import Path

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = "https://ai.bchbenjamin.in/_ingress/http/mcp/mcp"


def load_token(path: str) -> str:
    p = Path(path)
    if p.is_symlink() or not p.is_file() or p.stat().st_mode & 0o077:
        raise SystemExit(f"Unsafe or missing credential file: {p}")
    value = p.read_text().strip()
    if not value.startswith("pai_external-brain_"):
        raise SystemExit(f"Unexpected credential format: {p}")
    return value


async def connect(token: str):
    return streamablehttp_client(
        URL, headers={"Authorization": f"Bearer {token}"}, timeout=90,
        sse_read_timeout=90,
        httpx_client_factory=lambda **kw: httpx.AsyncClient(**kw, trust_env=False),
    )


async def call(session: ClientSession, name: str, args: dict | None = None) -> dict:
    result = await session.call_tool(name, args or {})
    if result.isError:
        raise RuntimeError(f"tool {name} returned an MCP error")
    structured = result.structuredContent
    if isinstance(structured, dict):
        return structured
    content = [item.text for item in result.content if getattr(item, "type", None) == "text"]
    if len(content) == 1:
        try:
            value = json.loads(content[0])
            if isinstance(value, dict):
                return value
        except json.JSONDecodeError:
            pass
    return {"content": content}


async def external_task(session: ClientSession) -> None:
    created = await call(session, "submit_task", {
        "node_id": "pi5", "operation": "exec", "payload": {"argv": ["hostname"]}
    })
    task_id = created.get("task_id")
    if not task_id:
        raise RuntimeError("Pi hostname task was not accepted")
    deadline = time.monotonic() + 90
    task = created
    while time.monotonic() < deadline:
        task = await call(session, "get_task", {"task_id": task_id})
        if task.get("status") in {"completed", "failed", "approval_required"}:
            break
        await asyncio.sleep(2)
    result = task.get("result") or {}
    if task.get("status") != "completed" or result.get("returncode") != 0 or "raspberrypi" not in result.get("stdout", ""):
        raise RuntimeError("Pi hostname task did not complete with the expected result")
    print("PASS public Pi MCP task execution (hostname)")


async def main(chatgpt_file: str, claude_file: str) -> None:
    chatgpt, claude = load_token(chatgpt_file), load_token(claude_file)
    async with asyncio.timeout(180):
        async with await connect(chatgpt) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = {tool.name for tool in (await session.list_tools()).tools}
                expected = {
                    "list_nodes", "get_node_status", "submit_task", "get_task", "query_context",
                    "client_capabilities", "read_context_document", "remember_context",
                    "list_integrations", "read_integration", "write_integration", "box_health_probe",
                    "list_native_conversations", "read_native_conversation",
                }
                if not expected <= tools:
                    raise RuntimeError("Public MCP tool inventory is incomplete")
                ident = await call(session, "client_capabilities")
                if ident.get("client_type") != "external-brain" or set(ident.get("scopes", [])) & {"tasks:approve", "nodes:admin"}:
                    raise RuntimeError("External credential has an unsafe identity or scope")
                print(f"PASS public authenticated MCP discovery ({len(tools)} tools; restricted identity)")

                nodes = await call(session, "list_nodes")
                if not nodes:
                    raise RuntimeError("Pi node discovery returned no data")
                print("PASS public Pi node discovery")

                await external_task(session)

                box = await call(session, "box_health_probe", {"command": "uptime"})
                if box.get("box") != "hermes":
                    raise RuntimeError("Existing hermes Box health probe failed")
                print("PASS public Simular Box health probe")

                await call(session, "read_integration", {"integration": "box", "tool": "box_list", "arguments": {}})
                print("PASS public Box read integration")

                await call(session, "read_integration", {"integration": "beeper", "tool": "get_accounts", "arguments": {}})
                print("PASS public Beeper read integration")

                history = await call(session, "list_native_conversations", {"offset": 0, "limit": 1})
                if "sessions" not in history:
                    raise RuntimeError("Native Hermes history endpoint returned an unexpected shape")
                print("PASS public Hermes session-history metadata read")

                marker = "mcp-smoke-" + secrets.token_hex(5)
                await call(session, "remember_context", {
                    "title": "Public MCP continuity check", "body": marker,
                    "owner_confirmed": True, "kind": "acceptance-test",
                })
                print("PASS public shared-context write")

        async with await connect(claude) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                found = await call(session, "query_context", {"query": marker, "limit": 5})
                if marker not in json.dumps(found):
                    raise RuntimeError("Second external client could not retrieve shared context")
                print("PASS cross-client shared-context retrieval")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: verify-public-mcp-smoke.py CHATGPT_TOKEN_FILE CLAUDE_TOKEN_FILE")
    asyncio.run(main(sys.argv[1], sys.argv[2]))
