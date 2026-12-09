import base64
import json
import uuid

import pytest

from integrations.beeper import cli_executor as m


def test_read_commands_use_fixed_target_and_reject_extra_flags():
    args = m.command("search_chats", {"query": "Jonsi; touch /tmp/no", "limit": 5})
    assert args[:3] == ["chats", "search", "--target=coneale-tasks"] or args[0:2] == ["chats", "search"]
    assert "--read-only" in args and any("touch /tmp/no" in item for item in args)
    with pytest.raises(m.RequestError):
        m.command("search_chats", {"query": "x", "target": "other"})
    with pytest.raises(m.RequestError):
        m.command("accounts_remove", {"account": "x"})


def test_write_arguments_have_a_single_private_file_placeholder():
    request_id = str(uuid.uuid4())
    msg = m.command("send_message", {"chat_id": "chat-id", "text": "safe text", "request_id": request_id})
    assert "--to=chat-id" in msg and "--message=safe text" in msg
    assert "--read-only" not in msg and "--wait" in msg
    content = base64.b64encode(b"fixture").decode()
    upload = m.command("upload_file", {"chat_id": "chat-id", "filename": "../report.pdf",
                                       "content_base64": content, "request_id": request_id,
                                       "caption": "fixture"})
    assert upload.count("--file=__CONEALE_PRIVATE_UPLOAD__") == 1
    assert "--filename=report.pdf" in upload and "--caption=fixture" in upload
    m._cli_path = lambda: "/fixed/beeper"
    actual = m._command_for_upload(upload, "/tmp/private-upload")
    assert "--file=/tmp/private-upload" in actual and "__CONEALE_PRIVATE_UPLOAD__" not in " ".join(actual)


def test_rejects_non_mxc_attachment_and_invalid_idempotency():
    with pytest.raises(m.RequestError):
        m.command("download_attachment", {"url": "https://example.org/file"})
    with pytest.raises(m.RequestError):
        m.command("send_message", {"chat_id": "c", "text": "x", "request_id": "not-a-uuid"})


def test_executor_emits_only_sanitized_errors(monkeypatch, capsys):
    monkeypatch.setattr(m, "_cli_path", lambda: "/fixed/beeper")
    monkeypatch.setattr(m.subprocess, "run", lambda *a, **k: type("R", (), {
        "returncode": 1, "stdout": b"", "stderr": b"401 token=private"})())
    with pytest.raises(m.RequestError) as error:
        m._run(["accounts", "list"])
    assert error.value.code == "unauthorized"
    assert "private" not in capsys.readouterr().out


def test_idempotency_record_does_not_store_message_body(monkeypatch, tmp_path):
    monkeypatch.setattr(m, "IDEMPOTENCY_DB", tmp_path / "state" / "ops.sqlite3")
    request_id = str(uuid.uuid4())
    args = {"chat_id": "c", "text": "private message body", "request_id": request_id}
    cached, prior, db = m._begin_idempotent("send_message", args)
    assert not cached and prior is None and db is not None
    m._finish_idempotent(db, request_id, "completed", {"status": "sent", "message_id": "m1"})
    raw = m.IDEMPOTENCY_DB.read_bytes()
    assert b"private message body" not in raw
    cached, prior, db = m._begin_idempotent("send_message", args)
    assert cached and prior == {"status": "sent", "message_id": "m1"} and db is None
    args["text"] = "different body"
    with pytest.raises(m.RequestError, match="different content"):
        m._begin_idempotent("send_message", args)
