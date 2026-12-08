# LEGACY ONLY: Pi-local hermes-test profile; production messaging belongs to Oracle.
"""Local, read-only MCP for a previously authenticated official Beeper CLI target.

No credential handling, network listener, shell invocation, or arbitrary CLI
arguments. Use the owner's existing CLI configuration and private server.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Beeper Headless")
HOME = Path.home()
CLI = HOME / ".local/share/beeper-cli-0.6.4/bin/beeper"
CONFIG = HOME / ".config/beeper-headless-test"
TARGET = "hermes-test"


def _bounded(value: str, max_len: int = 1024) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > max_len:
        raise ValueError("Invalid query or chat selector")
    return value


def _limit(limit: int) -> str:
    if not isinstance(limit, int) or not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")
    return str(limit)


def _read(*args: str):
    flags = ["--target", TARGET, "--read-only", "--json"]
    if "--" in args:
        end = args.index("--")
        cmd = [str(CLI), *args[:end], *flags, *args[end:]]
    else:
        cmd = [str(CLI), *args, *flags]
    try:
        r = subprocess.run(
            cmd, capture_output=True, text=True, timeout=30, check=False,
            env={**os.environ, "BEEPER_CLI_CONFIG_DIR": str(CONFIG)},
        )
        if r.returncode or len(r.stdout.encode()) > 96000:
            raise RuntimeError("Beeper read failed or response too large; narrow the query")
        envelope = json.loads(r.stdout)
        if not envelope.get("success"):
            raise RuntimeError("Beeper read failed")
        return envelope.get("data")
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        raise RuntimeError("Beeper read unavailable") from None


@mcp.tool()
def get_accounts() -> list:
    """List connected messaging accounts."""
    return _read("accounts", "list")


@mcp.tool()
def search_chats(query: str, limit: int = 20):
    """Find chats by title or text."""
    return _read("chats", "search", "--limit", _limit(limit), "--", _bounded(query))


@mcp.tool()
def get_chat(chatID: str):
    """Retrieve a chat's details by exact ID."""
    return _read("chats", "show", "--chat=" + _bounded(chatID))


@mcp.tool()
def list_messages(chatID: str, limit: int = 20):
    """Read recent messages in a chat."""
    return _read("messages", "list", "--chat=" + _bounded(chatID), "--limit", _limit(limit))


@mcp.tool()
def search_messages(query: str, limit: int = 20):
    """Search messages across connected accounts."""
    return _read("messages", "search", "--limit", _limit(limit), "--", _bounded(query))


if __name__ == "__main__":
    mcp.run(transport="stdio")
