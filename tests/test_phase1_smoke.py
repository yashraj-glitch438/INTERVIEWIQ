"""Phase 1 smoke tests for INTERVIEWIQ Flask application."""

from __future__ import annotations

import pytest

from app import create_app
from app.extensions import db


@pytest.fixture()
def client():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        with app.test_client() as test_client:
            yield test_client
        db.session.remove()
        db.drop_all()


def test_health_and_pages(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ok"
    assert data["app"] == "INTERVIEWIQ"
    assert data["database"] == "connected"

    for page in ("/", "/login", "/register", "/dashboard"):
        page_res = client.get(page)
        assert page_res.status_code == 200


def test_auth_and_dashboard_flow(client):
    # Unauthenticated API returns 401 JSON
    unauth = client.get("/api/dashboard")
    assert unauth.status_code == 401

    # Register student
    reg = client.post(
        "/api/register",
        json={
            "full_name": "Jordan Lee",
            "email": "jordan.lee@example.edu",
            "password": "StrongPassword123!",
            "target_role": "Backend Engineer",
            "experience_level": "Student / New Grad",
            "university": "Tech University",
        },
    )
    assert reg.status_code == 201
    assert reg.get_json()["user"]["email"] == "jordan.lee@example.edu"

    # Dashboard loads seeded starter data
    dash = client.get("/api/dashboard")
    assert dash.status_code == 200
    payload = dash.get_json()
    assert len(payload["recent_sessions"]) >= 2
    assert len(payload["goals"]) >= 3

    # Toggle a goal
    goal_id = payload["goals"][0]["id"]
    toggle = client.post("/api/dashboard/goals/toggle", json={"goal_id": goal_id})
    assert toggle.status_code == 200
    assert toggle.get_json()["completed"] is True

    # Create quick practice session
    created = client.post(
        "/api/dashboard/sessions",
        json={
            "title": "Binary Trees & BFS Practice",
            "category": "DSA Coding",
            "difficulty": "Medium",
        },
    )
    assert created.status_code == 201
    assert created.get_json()["session"]["title"] == "Binary Trees & BFS Practice"

    # Logout clears session
    out = client.post("/api/logout")
    assert out.status_code == 200
    assert client.get("/api/me").status_code == 401
