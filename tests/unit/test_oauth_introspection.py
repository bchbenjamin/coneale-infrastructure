import base64
import json
import time
from urllib.error import URLError

import pytest

from personal_ai_api.auth import oauth_introspection as oauth


def setup_env(monkeypatch):
    monkeypatch.setenv("PAI_OAUTH_INTROSPECTION_URL", "http://100.86.220.83:18084/pi/token/introspection")
    monkeypatch.setenv("PAI_OAUTH_INTROSPECTION_ID", "pai-resource-server")
    monkeypatch.setenv("PAI_OAUTH_INTROSPECTION_SECRET", "fixture-secret")
    monkeypatch.setenv("PAI_OAUTH_ISSUER", "https://relay-gcp.bchbenjamin.in/pi")
    monkeypatch.setenv("PAI_OAUTH_AUDIENCE", "https://relay-gcp.bchbenjamin.in/pi/mcp/mcp")
    monkeypatch.setenv("PAI_OAUTH_OWNER_ID", "owner-fixture")


def test_oauth_token_introspection_maps_a_scoped_external_client(monkeypatch):
    setup_env(monkeypatch)
    observed_timeouts = []
    claims = {"active": True, "iss": "https://relay-gcp.bchbenjamin.in/pi",
              "aud": ["https://relay-gcp.bchbenjamin.in/pi/mcp/mcp"],
              "sub": "owner-fixture", "client_id": "https://chatgpt.com/oauth/client.json",
              "scope": "openid offline_access context:read nodes:read", "exp": int(time.time()) + 60}
    monkeypatch.setattr(oauth, "urlopen", lambda req, timeout: (observed_timeouts.append(timeout), _Response(claims))[1])
    result = oauth.introspect_oauth_token("opaque-token-01234567890123456789")
    assert result["client_type"] == "external-brain"
    assert result["user"] == "owner-fixture"
    assert result["scopes"] == {"context:read", "nodes:read"}
    assert observed_timeouts == [5.0]
    assert oauth.introspect_oauth_token("legacy.jwt.token")["scopes"] == {"context:read", "nodes:read"}
    assert oauth.introspect_oauth_token("bad\ntoken") is None
    assert oauth.introspect_oauth_token("") is None


def test_refuses_approval_admin_wrong_audience_expired_or_unknown_scope(monkeypatch):
    setup_env(monkeypatch)
    baseline = {"active": True, "iss": "https://relay-gcp.bchbenjamin.in/pi",
                "aud": "https://relay-gcp.bchbenjamin.in/pi/mcp/mcp", "sub": "owner-fixture",
                "client_id": "client", "scope": "nodes:read", "exp": int(time.time()) + 60}
    monkeypatch.setattr(oauth, "urlopen", lambda req, timeout: _Response(baseline))
    assert oauth.introspect_oauth_token("opaque-token-01234567890123456789")
    for change in [
        {"scope": "tasks:approve"}, {"scope": "nodes:admin"},
        {"scope": "bogus:admin"}, {"aud": "https://wrong.example"},
        {"exp": int(time.time()) - 1}, {"sub": "other-owner"},
        {"iss": "https://wrong.example"},
    ]:
        monkeypatch.setattr(oauth, "urlopen", lambda req, timeout, c=change: _Response({**baseline, **c}))
        assert oauth.introspect_oauth_token("opaque-token-01234567890123456789") is None


def test_rejects_non_tailnet_endpoint_and_returns_none(monkeypatch):
    setup_env(monkeypatch)
    monkeypatch.setenv("PAI_OAUTH_INTROSPECTION_URL", "http://169.254.169.254:18084/latest")
    assert oauth.introspect_oauth_token("opaque-token-01234567890123456789") is None


def test_unavailable_introspection_fails_closed(monkeypatch):
    setup_env(monkeypatch)
    def unavailable(_request, timeout):
        raise URLError("network unavailable")
    monkeypatch.setattr(oauth, "urlopen", unavailable)
    with pytest.raises(oauth.OAuthIntrospectionUnavailable):
        oauth.introspect_oauth_token("opaque-token-01234567890123456789")


class _Response:
    def __init__(self, data): self.data = json.dumps(data).encode()
    def __enter__(self): return self
    def __exit__(self, *_args): return False
    def read(self, size=-1): return self.data[:size]
