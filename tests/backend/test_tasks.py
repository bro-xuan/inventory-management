"""
Tests for the in-memory tasks endpoints used by the Tasks modal.
"""
import pytest

import main


@pytest.fixture(autouse=True)
def clear_tasks():
    main.tasks.clear()
    yield
    main.tasks.clear()


NEW_TASK = {"title": "Check Q4 stock", "priority": "high", "dueDate": "2025-10-08"}


class TestTasks:
    def test_list_starts_empty(self, client):
        response = client.get("/api/tasks")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_prepends_with_string_id(self, client):
        first = client.post("/api/tasks", json=NEW_TASK).json()
        second = client.post("/api/tasks", json={**NEW_TASK, "title": "Second"}).json()
        assert isinstance(first["id"], str) and first["status"] == "pending"
        assert [t["id"] for t in client.get("/api/tasks").json()] == [second["id"], first["id"]]

    def test_toggle_flips_status(self, client):
        task = client.post("/api/tasks", json=NEW_TASK).json()
        assert client.patch(f"/api/tasks/{task['id']}").json()["status"] == "completed"
        assert client.patch(f"/api/tasks/{task['id']}").json()["status"] == "pending"

    def test_delete_removes_task(self, client):
        task = client.post("/api/tasks", json=NEW_TASK).json()
        assert client.delete(f"/api/tasks/{task['id']}").status_code == 200
        assert client.get("/api/tasks").json() == []

    def test_unknown_task_returns_404(self, client):
        assert client.patch("/api/tasks/nope").status_code == 404
        assert client.delete("/api/tasks/nope").status_code == 404

    def test_validation(self, client):
        assert client.post("/api/tasks", json={**NEW_TASK, "title": ""}).status_code == 422
        assert client.post("/api/tasks", json={**NEW_TASK, "priority": "urgent"}).status_code == 422
