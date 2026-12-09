import asyncio
import pytest
from pai_mcp import integrations as m

def test_requires_existing_context_scope():
    with pytest.raises(PermissionError):
        m._custom_registry_request({"client_id":"fixture","scopes":[]},"list")
    assert m.list_custom_integrations({"client_id":"fixture","scopes":[]})==[]

def test_registry_discovery_is_safe_when_broker_is_not_configured(monkeypatch, tmp_path):
    # Exercise the authorized discovery path even when the optional broker has
    # not been provisioned. This caught a missing Path import in production.
    monkeypatch.setattr(m, "Path", lambda _path: tmp_path / "missing-token")
    identity={"client_id":"fixture","scopes":["context:read"]}
    assert m.list_custom_integrations(identity)==[]

def test_mcp_integration_discovery_works_without_optional_broker(monkeypatch, tmp_path):
    from pai_mcp import server

    monkeypatch.setattr(m, "Path", lambda _path: tmp_path / "missing-token")
    monkeypatch.setattr(server, "client_capabilities", lambda: {
        "client_id":"fixture", "scopes":["context:read", "beeper:read"]
    })
    result=server.list_integrations()
    assert any(row["name"] == "beeper" for row in result["integrations"])

def test_custom_invocation_bound_to_authenticated_identity(monkeypatch):
    seen=[]
    def fake(identity,action,payload):
        seen.append((identity,action,payload))
        return {"result":"fixture"}
    monkeypatch.setattr(m,"_custom_registry_request",fake)
    identity={"client_id":"oauth-fixture","scopes":["context:read"]}
    assert asyncio.run(m.call_custom_integration(identity,"custom-docs","search",{"q":"hello"}))["result"]=="fixture"
    assert seen==[(identity,"call",{"name":"custom-docs","tool":"search","arguments":{"q":"hello"}})]
