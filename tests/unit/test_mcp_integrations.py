import asyncio
import pytest
from pai_mcp.integrations import available_integrations, call_readonly, call_beeper_write, SERVICES

def test_federation_scopes_and_opt_in(monkeypatch):
    monkeypatch.setenv("PAI_BOX_MCP_TOKEN", "synthetic-test-token")
    assert available_integrations(set()) == {"integrations": []}
    record = available_integrations({"box:read"})["integrations"][0]
    assert record == {"name": "box", "configured": True, "allowed_tools": ["box_list"]}
    with pytest.raises(PermissionError):
        asyncio.run(call_readonly("box", "box_list", {}, {"beeper:read"}))
    with pytest.raises(PermissionError):
        asyncio.run(call_readonly("box", "shell", {}, {"box:read"}))
    with pytest.raises(PermissionError):
        asyncio.run(call_readonly("beeper", "send_message", {}, {"beeper:read"}))
    with pytest.raises(ValueError):
        asyncio.run(call_readonly("http://untrusted.example", "box_list", {}, {"box:read"}))


def test_oracle_beeper_is_opt_in_and_has_separate_read_write_scopes(monkeypatch):
    monkeypatch.delenv("PAI_BEEPER_MCP_TOKEN", raising=False)
    assert SERVICES["beeper"][0] == "http://127.0.0.1:23374/v0/mcp"
    assert available_integrations({"beeper:read"}) == {"integrations": [{
        "name": "beeper", "configured": False,
        "allowed_tools": sorted({"get_accounts", "search", "search_chats", "get_chat",
                                  "search_messages", "list_messages", "download_attachment",
                                  "search_contacts"}),
    }]}
    write_tools = set(available_integrations({"beeper:read", "beeper:write"})["integrations"][0]["allowed_tools"])
    assert {"send_message", "upload_file", "edit_message", "start_chat"} <= write_tools
    write_only = available_integrations({"beeper:write"})["integrations"][0]["allowed_tools"]
    assert "send_message" in write_only
    assert "get_accounts" not in write_only
    with pytest.raises(PermissionError):
        asyncio.run(call_beeper_write("send_message", {"chat_id": "fixture"}, {"beeper:read"}))
    with pytest.raises(PermissionError):
        asyncio.run(call_beeper_write("delete_message", {"chat_id": "fixture"}, {"beeper:write"}))
    with pytest.raises(RuntimeError, match="Integration not configured"):
        asyncio.run(call_beeper_write("send_message", {"chat_id": "fixture"}, {"beeper:write"}))
