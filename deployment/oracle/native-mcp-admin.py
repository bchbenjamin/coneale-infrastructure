"""Narrow owner-admin bridge for the native Hermes profile. No arbitrary shell/config API."""
import ipaddress
import re
import secrets
import socket
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

PREFIX = "coneale-admin-"
CALLBACK = "https://coneale.bchbenjamin.in/pi/auth/connections/callback/"
SLUG = re.compile(r"[a-z][a-z0-9-]{1,31}\Z")
TOOL = re.compile(r"[A-Za-z0-9_.:-]{1,128}\Z")

def remote_url(value):
    if not isinstance(value,str) or len(value)>2048 or any(c.isspace() for c in value):
        raise ValueError("Invalid endpoint")
    u=urlsplit(value)
    if u.scheme!="https" or not u.hostname or "." not in u.hostname or u.username or u.password or u.port not in (None,443) or u.query or u.fragment:
        raise ValueError("Public HTTPS MCP endpoint required")
    rows=socket.getaddrinfo(u.hostname,443,type=socket.SOCK_STREAM)
    if not rows or any(not ipaddress.ip_address(r[4][0]).is_global for r in rows):
        raise ValueError("Non-public endpoint")
    return value

def native_name(name):
    if not isinstance(name,str) or not SLUG.fullmatch(name):
        raise ValueError("Invalid connector name")
    return PREFIX+name

def new_config(url,auth):
    if auth not in ("none","header","oauth"):
        raise ValueError("Invalid authentication type")
    cfg={"url":url,"enabled":False,"trust":"untrusted",
         "tools":{"include":[],"resources":False,"prompts":False},
         "sampling":{"enabled":False},"elicitation":{"enabled":False},
         "events":False,"coneale_managed":True,"connect_timeout":20}
    if auth=="oauth":cfg["auth"]="oauth"
    return cfg

def review_tools(inventory,reads,writes):
    if not isinstance(reads,list) or not isinstance(writes,list):
        raise ValueError("Invalid selections")
    selected=reads+writes
    if not selected or len(selected)>40 or any(not isinstance(n,str) or not TOOL.fullmatch(n) for n in selected) or len(set(selected))!=len(selected):
        raise ValueError("Select exact distinct reviewed tool names")
    lookup={r["name"]:r["read_only"] for r in inventory}
    if any(lookup.get(n) is not True for n in reads) or any(n not in lookup or lookup[n] is True for n in writes):
        raise ValueError("Tool not discovered or wrong permission class")
    return selected

class HermesBackend:
    def load(self):
        from hermes_cli.config import load_config
        return load_config()
    def save(self,cfg):
        from hermes_cli.config import save_config
        save_config(cfg)
    def bearer(self,name,value):
        from hermes_cli.mcp_config import _save_bearer_auth_token
        return _save_bearer_auth_token(name,value)
    def forget(self,name):
        from hermes_cli.config import remove_env_value
        from hermes_cli.mcp_config import _env_key_for_server
        from tools.mcp_oauth import remove_oauth_tokens
        remove_env_value(_env_key_for_server(name))
        remove_oauth_tokens(name)
    def oauth_ready(self,name):
        from hermes_cli.mcp_config import _oauth_tokens_present
        return _oauth_tokens_present(name)
    def authorize(self,name,cfg):
        from hermes_constants import get_hermes_home
        from tools.mcp_dashboard_oauth import DashboardOAuthFlow
        from hermes_cli.web_server_mcp import _run_dashboard_mcp_oauth
        flow=DashboardOAuthFlow(secrets.token_urlsafe(24),name,str(get_hermes_home()),CALLBACK+name,reconnect_live=False)
        threading.Thread(target=_run_dashboard_mcp_oauth,args=(flow,cfg),daemon=True).start()
        return flow

    def discover(self,name,cfg):
        import asyncio
        from hermes_cli.mcp_config import _resolve_mcp_server_config
        from tools.mcp_tool_loop import _ensure_mcp_loop,_run_on_mcp_loop
        from tools.mcp_tool_discovery import _connect_server
        from tools.mcp_tool_lifecycle import _stop_mcp_loop_if_idle
        from tools.mcp_tool_registration import _annotation_read_only_hint
        from tools import mcp_tool as core
        resolved=_resolve_mcp_server_config(dict(cfg,connect_timeout=20))
        async def probe():
            claimed=[]
            claim_marker=core._connect_server_claim.set(claimed.append)
            try:
                server=await asyncio.wait_for(_connect_server(name,resolved),timeout=20)
                return [{"name":t.name,"description":str(t.description or "")[:500],
                         "read_only":_annotation_read_only_hint(t)} for t in server._tools[:100]]
            finally:
                core._connect_server_claim.reset(claim_marker)
                for server in claimed:
                    await server.shutdown()
        _ensure_mcp_loop()
        try:return _run_on_mcp_loop(probe(),timeout=30)
        finally:_stop_mcp_loop_if_idle()

class Manager:
    def __init__(self,backend):
        self.backend=backend
        self.lock=threading.RLock()
        self.flow=None
        self.inventory={}
    def busy(self):
        if self.flow and not self.flow.worker_done:
            if time.time()-self.flow.created_at>600:
                self.flow.mark_error("Authorization expired",cancelled=True)
            raise ValueError("Finish or cancel active authorization first")
    def get(self,cfg,name):
        row=cfg.get("mcp_servers",{}).get(name)
        if not isinstance(row,dict) or row.get("coneale_managed") is not True:
            raise ValueError("Unknown managed native connector")
        return row
    def list(self):
        result=[]
        for name,row in self.backend.load().get("mcp_servers",{}).items():
            if name.startswith(PREFIX) and isinstance(row,dict) and row.get("coneale_managed") is True:
                result.append(dict(name=name[len(PREFIX):],url=row["url"],
                    auth=row.get("auth","header" if row.get("headers") else "none"),
                    enabled=row.get("enabled",False),tools=row.get("tools",{}).get("include",[]),
                    writes=row.get("coneale_write_tools",[])))
        return result

    def discover(self,name,row):
        remote_url(row["url"])
        if row.get("auth")=="oauth" and not self.backend.oauth_ready(name):
            raise ValueError("Authorize this connector first")
        result=self.backend.discover(name,row)
        if len(result)>100 or any(not TOOL.fullmatch(t["name"]) for t in result):
            raise ValueError("Invalid tool inventory")
        self.inventory[name]=result
        return result
    def status(self):
        if not self.flow:return {"status":"none"}
        snap=self.flow.snapshot()
        url=snap.get("authorization_url")
        if url:
            u=urlsplit(url)
            if u.scheme!="https" or not u.hostname or u.username or u.password:
                self.flow.mark_error("Unsafe authorization URL",cancelled=True)
                url=None
        return {"name":self.flow.server_name[len(PREFIX):],"status":self.flow.status,
                "authorization_url":url if self.flow.status=="authorization_required" else None}
    def callback(self,name,body):
        flow=self.flow
        if not flow or flow.server_name!=name or time.time()-flow.created_at>600 or flow.status!="authorization_required":
            raise ValueError("No pending authorization")
        flow.deliver_callback(code=body.get("code"),state=body.get("state"),error=body.get("error"),iss=body.get("iss"))
        return {"accepted":True}

    def dispatch(self,body):
        with self.lock:
            op=body.get("operation")
            if op=="list":
                return {"connections":self.list(),"flow":self.status()}
            if op=="cancel":
                if self.flow and not self.flow.worker_done:
                    self.flow.mark_error("Cancelled by owner",cancelled=True)
                return {"ok":True}
            name=native_name(body.get("name"))
            if op=="callback":
                return self.callback(name,body)
            self.busy()
            cfg=self.backend.load()
            servers=cfg.setdefault("mcp_servers",{})
            if op=="create":
                if name in servers:
                    raise ValueError("Connector already exists")
                url=remote_url(body.get("url"))
                auth=body.get("auth","none")
                row=new_config(url,auth)
                supplied=body.get("bearer","")
                if not isinstance(supplied,str) or len(supplied)>2048 or any(c in supplied for c in "\r\n\x00"):
                    raise ValueError("Invalid credential")
                if auth=="header":
                    if not supplied:raise ValueError("Bearer credential required")
                    row["headers"]=self.backend.bearer(name,supplied)
                elif supplied:raise ValueError("Unexpected credential")
                servers[name]=row
                self.backend.save(cfg)
                return {"ok":True}
            row=self.get(cfg,name)

            if op=="authorize":
                if row.get("auth")!="oauth" or row.get("enabled"):
                    raise ValueError("Disable OAuth connector before authorization")
                remote_url(row["url"])
                self.flow=self.backend.authorize(name,row)
                return {"ok":True,"flow":self.status()}
            if op=="discover":
                return {"tools":self.discover(name,row)}
            if op=="select":
                if row.get("enabled"):
                    raise ValueError("Disable connector before editing tools")
                reads=body.get("reads",[])
                writes=body.get("writes",[])
                selected=review_tools(self.discover(name,row),reads,writes)
                if writes and body.get("write_ack") is not True:
                    raise ValueError("Review and confirm write permissions")
                row["tools"]["include"]=selected
                row["coneale_write_tools"]=writes
            elif op=="enable":
                if not row.get("tools",{}).get("include"):
                    raise ValueError("Select tools before enabling")
                if row.get("coneale_write_tools") and str(cfg.get("approvals",{}).get("mode","")).lower()=="off":
                    raise ValueError("Native approvals must be enabled for writes")
                live=self.discover(name,row)
                writes=row.get("coneale_write_tools",[])
                reads=[t for t in row["tools"]["include"] if t not in writes]
                review_tools(live,reads,writes)
                row["enabled"]=True

                platforms=cfg.setdefault("platform_toolsets",{})
                telegram=platforms.get("telegram")
                if not isinstance(telegram,list) or "personal_ai" not in telegram:
                    raise ValueError("Install the native worker profile first")
                if name not in telegram:telegram.append(name)
            elif op=="disable":
                row["enabled"]=False
            elif op=="remove":
                if row.get("enabled"):
                    raise ValueError("Disable connector before removal")
                self.backend.forget(name)
                del servers[name]
                for items in cfg.get("platform_toolsets",{}).values():
                    if isinstance(items,list) and name in items:items.remove(name)
            else:
                raise ValueError("Unknown operation")
            self.backend.save(cfg)
            return {"ok":True}

def create_server(path,manager):
    import json
    from http.server import BaseHTTPRequestHandler
    from socketserver import ThreadingMixIn,UnixStreamServer
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def setup(self):
            super().setup()
            self.connection.settimeout(12)
        def reply(self,status,body):
            raw=json.dumps(body).encode()
            if len(raw)>96000:
                status,raw=400,b'{"error":"Response too large"}'
            self.send_response(status)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(raw)))
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            self.wfile.write(raw)
        def do_GET(self):
            self.reply(404,{"error":"Not found"})
        def do_POST(self):
            if self.path!="/action":
                return self.reply(404,{"error":"Not found"})
            try:
                if self.headers.get("Transfer-Encoding"):
                    raise ValueError("Unsupported body")
                size=int(self.headers.get("Content-Length","0"))
                if not 0<size<=8192:
                    return self.reply(413,{"error":"Invalid body size"})
                body=json.loads(self.rfile.read(size))
                if not isinstance(body,dict):raise ValueError("Invalid body")
                result=manager.dispatch(body)
            except Exception:
                return self.reply(400,{"error":"Native operation unavailable or invalid"})
            self.reply(200,result)
    class Server(ThreadingMixIn,UnixStreamServer):
        daemon_threads=True
    return Server(str(path),Handler)

def main():
    import os
    from hermes_constants import get_hermes_home
    if get_hermes_home()!=Path.home()/".hermes-pi":
        raise SystemExit("Run with the dedicated native Hermes profile")
    os.umask(0o077)
    path=Path("/run/coneale-native-mcp/admin.sock")
    if path.exists() or path.is_symlink():
        raise SystemExit("Unexpected existing socket; check service state")
    with create_server(path,Manager(HermesBackend())) as server:
        path.chmod(0o660)
        try:server.serve_forever()
        finally:path.unlink(missing_ok=True)

if __name__=="__main__":
    main()
