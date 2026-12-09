import importlib.util
from pathlib import Path
import pytest

spec=importlib.util.spec_from_file_location("native_admin",Path(__file__).resolve().parents[2]/"deployment/oracle/native-mcp-admin.py")
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def test_registration_is_disabled_and_empty():
    row=m.new_config("https://example.com/mcp","oauth")
    assert row["enabled"] is False
    assert row["tools"]["include"]==[]
    assert row["trust"]=="untrusted"
    assert row["sampling"]["enabled"] is False
    assert row["elicitation"]["enabled"] is False
    assert row["auth"]=="oauth"

def test_selection_is_exact_and_reviewed():
    tools=[{"name":"search","read_only":True},{"name":"send","read_only":False}]
    assert m.review_tools(tools,["search"],["send"])==["search","send"]
    for reads,writes in [(["send"],[]),(["*"],[]),([],["unknown"]),(["search"],["search"])]:
        with pytest.raises(ValueError):m.review_tools(tools,reads,writes)

def test_remote_url_rejects_local_and_ambiguous(monkeypatch):
    monkeypatch.setattr(m.socket,"getaddrinfo",lambda *a,**k:[(2,1,6,"",("8.8.8.8",443))])
    assert m.remote_url("https://example.com/mcp")=="https://example.com/mcp"
    for url in ["http://example.com/mcp","https://localhost/mcp","https://user@example.com/mcp","https://example.com:1234/mcp","https://example.com/mcp?key=secret"]:
        with pytest.raises(ValueError):m.remote_url(url)
    monkeypatch.setattr(m.socket,"getaddrinfo",lambda *a,**k:[(2,1,6,"",("127.0.0.1",443))])
    with pytest.raises(ValueError):m.remote_url("https://example.com/mcp")

class FakeBackend:
    def __init__(self):
        self.cfg={"mcp_servers":{"personal_ai":{"url":"https://personal.example/mcp"}}, "platform_toolsets":{"telegram":["personal_ai"],"cli":["personal_ai"]}}
        self.deleted=[]
        self.tools=[{"name":"search","read_only":True},{"name":"send","read_only":False}]
    def load(self):
        import copy
        return copy.deepcopy(self.cfg)
    def save(self,cfg):self.cfg=cfg
    def bearer(self,name,value):return {"Authorization":"fixture header template"}
    def forget(self,name):self.deleted.append(name)
    def oauth_ready(self,name):return False
    def discover(self,name,cfg):return self.tools

@pytest.fixture
def manager(monkeypatch):
    monkeypatch.setattr(m,"remote_url",lambda u:u)
    return m.Manager(FakeBackend())

def perform(manager,op,**kwargs):
    return manager.dispatch({"operation":op,"name":"sample",**kwargs})

def test_lifecycle(manager):
    perform(manager,"create",url="https://provider.example/mcp",auth="none")
    assert manager.list()[0]["enabled"] is False
    with pytest.raises(ValueError):perform(manager,"enable")
    assert len(perform(manager,"discover")["tools"])==2
    with pytest.raises(ValueError):perform(manager,"select",reads=["search"],writes=["send"])
    perform(manager,"select",reads=["search"],writes=["send"],write_ack=True)
    perform(manager,"enable")
    assert manager.list()[0]["enabled"] is True

    assert "coneale-admin-sample" in manager.backend.cfg["platform_toolsets"]["telegram"]
    assert manager.backend.cfg["platform_toolsets"]["cli"]==["personal_ai"]
    with pytest.raises(ValueError):perform(manager,"remove")
    with pytest.raises(ValueError):perform(manager,"select",reads=["search"])
    perform(manager,"disable")
    perform(manager,"remove")
    assert list(manager.backend.cfg["mcp_servers"])==["personal_ai"]
    assert manager.backend.deleted==["coneale-admin-sample"]

def test_approval_and_drift_fail_closed(manager):
    perform(manager,"create",url="https://provider.example/mcp")
    perform(manager,"select",reads=["search"],writes=["send"],write_ack=True)
    manager.backend.cfg["approvals"]={"mode":"off"}
    with pytest.raises(ValueError):perform(manager,"enable")
    manager.backend.cfg["approvals"]={"mode":"manual"}
    manager.backend.tools=[{"name":"search","read_only":False},{"name":"send","read_only":False}]
    with pytest.raises(ValueError):perform(manager,"enable")
    assert manager.list()[0]["enabled"] is False

def test_unauthorized_oauth_and_unknown_names(manager):
    perform(manager,"create",url="https://provider.example/mcp",auth="oauth")
    with pytest.raises(ValueError):perform(manager,"discover")
    with pytest.raises(ValueError):perform(manager,"callback",code="fixture",state="wrong")
    with pytest.raises(ValueError):manager.dispatch({"operation":"remove","name":"personal_ai"})

def test_private_http_api(manager,tmp_path):
    import threading,httpx
    path=tmp_path/"admin.sock"
    with m.create_server(path,manager) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            with httpx.Client(transport=httpx.HTTPTransport(uds=str(path)),base_url="http://native") as client:
                assert client.get("/docs").status_code==404
                assert client.post("/action",json={"operation":"list"}).json()["connections"]==[]
                assert client.post("/action",json={"operation":"unknown"}).status_code==400
                assert client.post("/action",content="x"*8193).status_code==413
        finally:
            server.shutdown()
            thread.join(5)

def test_real_hermes_oauth_callback_state(manager,monkeypatch):
    import asyncio,os,sys
    source=os.environ.get("CONEALE_NATIVE_SOURCE")
    if not source:pytest.skip("Native runtime source not available")
    monkeypatch.syspath_prepend(source)
    from tools.mcp_dashboard_oauth import DashboardOAuthFlow
    flow=DashboardOAuthFlow("fixture","coneale-admin-sample","/tmp/fixture",m.CALLBACK+"coneale-admin-sample")
    asyncio.run(flow.publish_authorization_url("https://provider.example/authorize?state=nonce"))
    manager.flow=flow
    assert manager.status()["status"]=="authorization_required"
    with pytest.raises(ValueError):perform(manager,"callback",code="fixture",state="wrong")
    assert perform(manager,"callback",code="fixture",state="nonce")["accepted"]
    with pytest.raises(ValueError):perform(manager,"callback",code="fixture",state="nonce")
    assert asyncio.run(flow.wait_for_callback(timeout=1))[:2]==("fixture","nonce")
