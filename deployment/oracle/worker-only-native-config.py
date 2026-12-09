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
TELEGRAM_EXTRA = ("delegation",)
BLOCKED = ("terminal", "file", "browser", "computer_use", "code_execution",
           "project", "skills_hub", "kanban", "cronjob",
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
        platforms[name] = list(SAFE) + (list(TELEGRAM_EXTRA) if name == "telegram" else [])
    for key, row in servers.items():
        if key.startswith("coneale-admin-") and isinstance(row, dict) and row.get("coneale_managed") is True and row.get("enabled") is True:
            platforms["telegram"].append(key)
    previous = agent.get("disabled_toolsets", [])
    if not isinstance(previous, list) or any(not isinstance(x,str) for x in previous):
        raise ValueError("Review existing disabled_toolsets before changing")
    if "personal_ai" in previous or "mcp-personal_ai" in previous:
        raise ValueError("Personal AI MCP already disabled; review owner policy")
    # Telegram needs the existing persisted Hermes delegation scheduler to monitor
    # approved tasks and resume the originating conversation. Other surfaces stay
    # unable to delegate; child agents inherit the narrow Telegram toolset.
    agent["disabled_toolsets"] = list(dict.fromkeys([
        *[x for x in previous if x not in {"delegation", "mcp-delegation"}], *BLOCKED
    ]))
    delegation = result.setdefault("delegation", {})
    if not isinstance(delegation, dict):
        raise ValueError("Invalid native delegation configuration")
    delegation["auto_resume"] = True
    delegation.setdefault("auto_resume_deadline_minutes", 45)
    delegation.setdefault("max_iterations", 40)
    delegation.setdefault("max_concurrent_children", 2)
    display = result.setdefault("display", {})
    if not isinstance(display, dict):
        raise ValueError("Invalid native display configuration")
    display_platforms = display.setdefault("platforms", {})
    if not isinstance(display_platforms, dict):
        raise ValueError("Invalid native platform display configuration")
    telegram_display = display_platforms.setdefault("telegram", {})
    if not isinstance(telegram_display, dict):
        raise ValueError("Invalid Telegram display configuration")
    telegram_display.update({
        "show_reasoning": False,
        "interim_assistant_messages": False,
        "tool_progress": "new",
    })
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
