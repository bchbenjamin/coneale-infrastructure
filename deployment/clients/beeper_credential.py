"""Validate Beeper bearer provenance before provisioning it to Oracle MCP."""
from __future__ import annotations

import datetime
from urllib.parse import urlsplit

ORACLE_BEEPER_ISSUER = "http://127.0.0.1:23374"


def issuer_matches_oracle(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = urlsplit(value)
        return (
            parsed.scheme == "http"
            and parsed.hostname == "127.0.0.1"
            and parsed.port == 23374
            and parsed.username is None
            and parsed.password is None
            and parsed.path in ("", "/")
            and not parsed.query
            and not parsed.fragment
        )
    except ValueError:
        return False


def cached_token_status(data: dict, now: float, *, leeway_seconds: int = 60) -> tuple[str | None, str]:
    """Return a usable token only when both issuer and expiry match Oracle's API."""
    token = data.get("access_token")
    if not isinstance(token, str) or not token:
        return None, "missing"
    if not issuer_matches_oracle(data.get("hermes_issuer")):
        return token, "issuer_mismatch"
    expiry = data.get("expires_at")
    if isinstance(expiry, str):
        try:
            parsed = datetime.datetime.fromisoformat(expiry.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=datetime.timezone.utc)
            expiry = parsed.timestamp()
        except ValueError:
            return None, "invalid_expiry"
    if not isinstance(expiry, (int, float)) or isinstance(expiry, bool):
        return None, "missing_expiry"
    if expiry <= now + leeway_seconds:
        return None, "expired"
    return token, "valid"


def remove_matching_env_value(text: str, key: str, value: str) -> str:
    """Remove only an exact obsolete assignment; leave all other credentials untouched."""
    import shlex

    kept: list[str] = []
    for line in text.splitlines():
        lhs, separator, rhs = line.partition("=")
        if separator and lhs.strip() == key:
            try:
                parts = shlex.split(rhs, comments=True, posix=True)
            except ValueError:
                parts = []
            if len(parts) == 1 and parts[0] == value:
                continue
        kept.append(line)
    return "\n".join(kept) + ("\n" if kept else "")


def remove_mismatched_oracle_cache(text: str, data: dict) -> tuple[str, bool]:
    """Remove only a cached token known to belong to a different Beeper issuer."""
    token, status = cached_token_status(data, now=0)
    if status != "issuer_mismatch" or not token:
        return text, False
    updated = remove_matching_env_value(text, "PAI_BEEPER_MCP_TOKEN", token)
    return updated, updated != text
