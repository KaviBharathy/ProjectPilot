"""Module 10: Automated Pytest Suite for Goal -> Sub-Task Tree, CRUD, Analytics & SSE."""
import json
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from main import app, ai_service


@pytest.fixture(autouse=True)
def isolated_test_db(tmp_path, monkeypatch):
    """Give each test its own isolated SQLite database file in pytest's temp directory."""
    db_file = tmp_path / "test_pilot_suite.db"
    monkeypatch.setenv("PILOT_DB_PATH", str(db_file))
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_create_subtask_under_main_goal_and_analytics_rollup(client):
    res = client.post(
        "/api/tasks",
        json={
            "title": "Implement JWT Verification",
            "description": "Validate Bearer tokens on protected routes",
            "goal_title": "User Authentication Module",
            "priority": "High",
            "status": "todo",
            "tags": ["auth", "jwt"],
        },
    )
    assert res.status_code == 201
    created = res.json()
    assert created["goal_title"] == "User Authentication Module"
    assert created["title"] == "Implement JWT Verification"

    analytics = client.get("/api/analytics").json()
    assert analytics["total_goals"] >= 2
    goal_titles = [g["goal_title"] for g in analytics["by_goal"]]
    assert "User Authentication Module" in goal_titles


def test_status_transition_updates_goal_completion(client):
    created = client.post(
        "/api/tasks",
        json={
            "title": "Build Login Endpoint",
            "goal_title": "Auth Goal",
            "priority": "Medium",
        },
    ).json()

    patch_res = client.patch(f"/api/tasks/{created['id']}/status", json={"status": "done"})
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "done"

    analytics = client.get("/api/analytics").json()
    auth_goal = next(g for g in analytics["by_goal"] if g["goal_title"] == "Auth Goal")
    assert auth_goal["completed_subtasks"] == 1
    assert auth_goal["completion_rate"] == 100.0


def test_invalid_priority_returns_422(client):
    res = client.post(
        "/api/tasks",
        json={"title": "Bad Priority", "priority": "Urgent"},
    )
    assert res.status_code == 422


def test_mocked_ai_sse_stream_links_subtasks_to_goal(client):
    fake_tokens = [
        json.dumps({
            "title": "Design SQLite Schema",
            "description": "Create tables for orders and items",
            "priority": "High",
            "due_date": "2026-11-30",
            "tags": ["sqlite"],
        })
        + "\n"
    ]

    with patch.object(ai_service, "_raw_token_stream", return_value=iter(fake_tokens)):
        res = client.post(
            "/api/pilot/stream",
            json={"goal": "E-Commerce Checkout API", "provider": "ollama"},
        )
        assert res.status_code == 200
        assert "E-Commerce Checkout API" in res.text
        assert "Design SQLite Schema" in res.text