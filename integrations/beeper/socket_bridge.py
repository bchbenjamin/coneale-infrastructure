# LEGACY ONLY: Pi-local hermes-test profile; production messaging belongs to Oracle.
"""One request per systemd-activated Unix socket; fixed read-only CLI operations."""
import json
import os
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
CLI = HOME / ".local/share/beeper-cli-0.6.4/bin/beeper"
CONFIG = HOME / ".config/beeper-headless-test"

def string(value):
    if not isinstance(value, str) or not value.strip() or len(value)>1024 or "\x00" in value:
        raise ValueError("Invalid query or selector")
    return value

def command(tool, a):
    if not isinstance(a,dict):
        raise ValueError("Arguments must be an object")
    options = {"get_accounts":set(), "get_chat":{"chatID"},
        "search_chats":{"query","limit"}, "list_messages":{"chatID","limit"},
        "search_messages":{"query","limit","account"}}
    if tool not in options or set(a)-options[tool]:
        raise ValueError("Unknown tool or arguments")
    flags=["--target","hermes-test","--read-only","--json"]
    if tool=="get_accounts":return ["accounts","list",*flags]
    if tool=="get_chat":return ["chats","show","--chat="+string(a.get("chatID")),*flags]
    n=a.get("limit",20)
    if type(n) is not int or not 1<=n<=50:raise ValueError("Limit must be 1–50")
    flags+=["--limit",str(n)]
    if tool=="list_messages":return ["messages","list","--chat="+string(a.get("chatID")),*flags]
    if "account" in a: flags+=["--account="+string(a["account"])]
    return ["chats" if tool=="search_chats" else "messages","search",*flags,"--",string(a.get("query"))]

def run(tool, args):
    argv=command(tool,args)
    r=subprocess.run([str(CLI),*argv],capture_output=True,timeout=25,
        env={**os.environ,"BEEPER_CLI_CONFIG_DIR":str(CONFIG),"BEEPER_READONLY":"1"})
    if r.returncode or len(r.stdout)>96000:raise RuntimeError("Beeper read failed or response too large")
    result=json.loads(r.stdout)
    if not result.get("success"):raise RuntimeError("Beeper read failed")
    return result["data"]

def main():
    try:
        line=sys.stdin.buffer.readline(8193)
        if len(line)>8192:raise ValueError("Request too large")
        req=json.loads(line)
        result={"ok":True,"result":run(req["tool"],req["arguments"])}
        data=json.dumps(result,ensure_ascii=False).encode()
        if len(data)>100000:raise RuntimeError("Result too large")
    except Exception:
        data=b'{"ok":false,"error":"Read-only Beeper request failed; check arguments and server readiness"}'
    sys.stdout.buffer.write(data+b"\n")
    sys.stdout.buffer.flush()

if __name__=="__main__":main()
