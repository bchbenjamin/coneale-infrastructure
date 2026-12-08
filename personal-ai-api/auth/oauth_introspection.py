"""Private OAuth token introspection for tokens issued by Hermes central auth.

Legacy Personal AI bearer tokens are validated first and remain unchanged.
OAuth tokens are opaque to the control plane: it asks the trusted GCP issuer over
Tailscale and fails closed if issuer, audience, owner or scopes do not match.
"""
from __future__ import annotations

import base64
import ipaddress
import json
import os
import time
import hashlib
from urllib.parse import quote
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from control_plane.authorization.scopes import EXTERNAL_BRAIN_FORBIDDEN_SCOPES, ALL_SCOPES


class OAuthIntrospectionUnavailable(Exception):
    """The trusted central issuer could not be reached safely."""


def _configured() -> tuple[str, str, str] | None:
    url = os.environ.get("PAI_OAUTH_INTROSPECTION_URL", "")
    client_id = os.environ.get("PAI_OAUTH_INTROSPECTION_ID", "")
    secret = os.environ.get("PAI_OAUTH_INTROSPECTION_SECRET", "")
    if not (url and client_id and secret):
        return None
    parsed = urlsplit(url)
    try:
        address = ipaddress.ip_address(parsed.hostname or "")
    except ValueError:
        return None
    # The introspection endpoint must be reached on the authenticated tailnet,
    # never through arbitrary user-controlled URLs or the public ingress.
    if parsed.scheme != "http" or address not in ipaddress.ip_network("100.64.0.0/10") or parsed.port != 18084 or parsed.path != '/pi/token/introspection':
        return None
    return url, client_id, secret


def introspect_oauth_token(token: str) -> dict | None:
    config = _configured()
    if (
        not config or not isinstance(token, str) or not token
        or len(token) > 8192 or any(ord(char) < 0x21 or ord(char) > 0x7e for char in token)
    ):
        return None
    url, client_id, secret = config
    basic = base64.b64encode(f"{client_id}:{secret}".encode()).decode("ascii")
    request = Request(
        url,
        data=("token=" + quote(token, safe="")).encode("ascii"),
        headers={
            "Authorization": f"Basic {basic}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        # Oracle's auth service may have a cold database connection after idle
        # periods. A two-second deadline caused occasional false 503s for valid
        # OAuth clients; keep this bounded while allowing that initialization.
        with urlopen(request, timeout=5.0) as response:
            raw = response.read(16385)
            if len(raw) > 16384:
                return None
            data = json.loads(raw)
    except HTTPError as exc:
        if exc.code in (400, 401, 403):
            return None
        raise OAuthIntrospectionUnavailable from exc
    except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise OAuthIntrospectionUnavailable from exc

    expected_issuer = os.environ.get("PAI_OAUTH_ISSUER")
    expected_audience = os.environ.get("PAI_OAUTH_AUDIENCE")
    owner_id = os.environ.get("PAI_OAUTH_OWNER_ID")
    if not expected_issuer or not expected_audience or not owner_id:
        return None
    audiences = data.get("aud")
    if isinstance(audiences, str):
        audiences = [audiences]
    if (
        data.get("active") is not True
        or data.get("iss") != expected_issuer
        or expected_audience not in (audiences or [])
        or data.get("sub") != owner_id
        or not data.get("client_id")
    ):
        return None
    try:
        if int(data.get("exp", 0)) <= int(time.time()):
            return None
    except (TypeError, ValueError):
        return None

    scopes = set(str(data.get("scope", "")).split())
    scopes.discard("openid")
    scopes.discard("offline_access")
    if not scopes.issubset(ALL_SCOPES) or scopes & EXTERNAL_BRAIN_FORBIDDEN_SCOPES:
        return None
    stable_client_id = "oauth-" + hashlib.sha256(data["client_id"].encode()).hexdigest()[:24]
    return {
        "client_id": stable_client_id,
        "client_type": "external-brain",
        "user": owner_id,
        "scopes": scopes,
        "oauth_issuer": expected_issuer,
    }
