import asyncio
import pytest
from pai_mcp import integrations as m

def test_requires_existing_context_scope():
    with pytest.raises(PermissionError):
        m._custom_registry_request({"client_id":"fixture","scopes":[]},"list")
    assert m.list_custom_integrations({"client_id":"fixture","scopes":[]})==[]

def test_custom_invocation_bound_to_authenticated_identity(monkeypatch):
    seen=[]
    def fake(identity,action,payload):
        seen.append((identity,action,payload))
        return {"result":"fixture"}
    monkeypatch.setattr(m,"_custom_registry_request",fake)
    identity={"client_id":"oauth-fixture","scopes":["context:read"]}
    assert asyncio.run(m.call_custom_integration(identity,"custom-docs","search",{"q":"hello"}))["result"]=="fixture"
    assert seen==[(identity,"call",{"name":"custom-docs","tool":"search","arguments":{"q":"hello"}})]
