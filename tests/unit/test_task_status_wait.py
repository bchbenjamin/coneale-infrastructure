import pytest
from fastapi import HTTPException


class ChangingStore:
    def __init__(self):
        self.status = "approval_required"
        self.reads = 0

    def get_task(self, task_id):
        self.reads += 1
        return {
            "task_id": task_id,
            "client_id": "client-a",
            "scopes": [],
            "status": self.status,
            "created_at": "2026-12-09T00:00:00+00:00",
            "requires_approval": True,
            "trusted_execution": False,
        }


def test_wait_returns_when_owned_task_state_changes(monkeypatch):
    import personal_ai_api.routes.tasks as route

    store = ChangingStore()
    monkeypatch.setattr(route, "get_store", lambda: store)

    def transition(_seconds):
        store.status = "completed"

    monkeypatch.setattr(route.time, "sleep", transition)
    result = route.get_task("task-1", 2, {"client_id": "client-a", "scopes": []})
    assert result["status"] == "completed"
    assert "wait_timed_out" not in result
    assert store.reads == 2


def test_wait_times_out_with_current_state_and_enforces_bound(monkeypatch):
    import personal_ai_api.routes.tasks as route

    store = ChangingStore()
    monkeypatch.setattr(route, "get_store", lambda: store)
    now = iter((0.0, 1.0, 2.0))
    monkeypatch.setattr(route.time, "monotonic", lambda: next(now))
    monkeypatch.setattr(route.time, "sleep", lambda _seconds: None)
    result = route.get_task("task-1", 1, {"client_id": "client-a", "scopes": []})
    assert result["status"] == "approval_required"
    assert result["wait_timed_out"] is True
    with pytest.raises(HTTPException) as exc:
        route.get_task("task-1", 30.1, {"client_id": "client-a", "scopes": []})
    assert exc.value.status_code == 400


def test_wait_checks_task_ownership_before_waiting(monkeypatch):
    import personal_ai_api.routes.tasks as route

    store = ChangingStore()
    monkeypatch.setattr(route, "get_store", lambda: store)
    with pytest.raises(HTTPException) as exc:
        route.get_task("task-1", 2, {"client_id": "client-b", "scopes": []})
    assert exc.value.status_code == 403
    assert store.reads == 1
