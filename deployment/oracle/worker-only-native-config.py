"""Apply the tested worker-only native Hermes configuration, preserving unrelated settings."""
from __future__ import annotations

import argparse
import copy
import os
import tempfile
from pathlib import Path
import yaml

# Native gateways can plan and access shared state but must delegate actual work.
SAFE = ("todo", "memory", "session_search", "clarify", "personal_ai")
BLOCKED = ("terminal", "file", "browser", "computer_use", "code_execution",
           "project", "skills_hub", "delegation", "kanban", "cronjob",
           "connections", "desktop_ui", "web", "search", "browser_vault")
PLATFORMS = ("cli", "telegram", "discord", "whatsapp", "slack", "signal",
             "qqbot", "teams", "google_chat", "api_server", "api-server",
             "acp", "cron", "webhook", "gateway", "matrix", "email",
             "bluebubbles", "mattermost", "dingtalk", "feishu", "weixin",
             "wecom", "wecom-callback", "sms")

def worker_config(config: dict) -> dict:
    result = copy.deepcopy(config)
    servers = result.get("mcp_servers")
    if not isinstance(servers, dict) or not isinstance(servers.get("personal_ai"), dict):
        raise ValueError("Configured Personal AI MCP is required")
    if servers["personal_ai"].get("enabled") is False:
        raise ValueError("Personal AI MCP is disabled")
    platforms = result.setdefault("platform_toolsets", {})
    agent = result.setdefault("agent", {})
    if not isinstance(platforms, dict) or not isinstance(agent, dict):
        raise ValueError("Invalid native configuration")
    for name in set(platforms) | set(PLATFORMS):
        platforms[name] = list(SAFE)
    previous = agent.get("disabled_toolsets", [])
    if not isinstance(previous, list) or any(not isinstance(x,str) for x in previous):
        raise ValueError("Review existing disabled_toolsets before changing")
    if "personal_ai" in previous or "mcp-personal_ai" in previous:
        raise ValueError("Personal AI MCP already disabled; review owner policy")
    agent["disabled_toolsets"] = list(dict.fromkeys([*previous,*BLOCKED]))
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("config",type=Path)
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    path=args.config
    if path.is_symlink() or not path.is_file():
        raise SystemExit("Refuse unexpected configuration path")
    original=path.read_text()
    result=worker_config(yaml.safe_load(original))
    if not args.apply:
        print("Worker-only configuration validated; no file changed.")
        return
    # Caller must preserve the original file in the private rollback directory.
    fd,temp=tempfile.mkstemp(prefix=".worker-config-",dir=path.parent)
    with os.fdopen(fd,"w") as out:
        yaml.safe_dump(result,out,sort_keys=False,allow_unicode=True)
        out.flush()
        os.fsync(out.fileno())
    os.replace(temp,path)
    print("Worker-only configuration applied; no credential values displayed.")

if __name__=="__main__":
    main()
