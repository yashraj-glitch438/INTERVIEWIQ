"""Comprehensive tests for Modules 1-4: Landing, Login, Registration, and Student Dashboard."""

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


def _register_user(client, email="student1@example.edu", password="StrongPassword123!"):
    return client.post(
        "/api/auth/register",
        json={
            "full_name": "Priya Nair",
            "email": email,
            "password": password,
            "target_role": "Full-Stack Engineer",
            "experience_level": "Final Year / New Grad",
            "university": "State Technical University",
        },
    )


def test_module_1_landing_page(client):
    res = client.get("/")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "bootstrap@5.3.3" in html
    assert "INTERVIEW" in html
    assert "Precision AI Coaching" in html
    assert 'id="landingNavbar"' in html
    assert 'data-track="swe"' in html
    assert 'href="/register"' in html
    assert 'href="/login"' in html


def test_module_2_and_3_login_and_registration(client):
    # Pages render with Bootstrap 5 and shared auth layout
    login_html = client.get("/login").get_data(as_text=True)
    assert "bootstrap@5.3.3" in login_html
    assert 'id="login-form"' in login_html
    assert 'id="demo-login-btn"' in login_html

    reg_html = client.get("/register").get_data(as_text=True)
    assert "bootstrap@5.3.3" in reg_html
    assert 'id="register-form"' in reg_html
    assert 'id="strength-bars"' in reg_html

    # Registration validation errors
    bad_email = client.post(
        "/api/auth/register",
        json={"full_name": "Alex", "email": "not-an-email", "password": "StrongPassword123!"},
    )
    assert bad_email.status_code == 400

    weak_pw = client.post(
        "/api/auth/register",
        json={"full_name": "Alex", "email": "alex@example.edu", "password": "short"},
    )
    assert weak_pw.status_code == 400

    # Successful registration
    reg = _register_user(client)
    assert reg.status_code == 201
    assert reg.get_json()["redirect"] == "/dashboard"

    # Duplicate email returns 409
    dup = _register_user(client)
    assert dup.status_code == 409

    # Logout and test login errors + valid login
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401

    wrong_pw = client.post(
        "/api/auth/login",
        json={"email": "student1@example.edu", "password": "WrongPassword999"},
    )
    assert wrong_pw.status_code == 401

    ok_login = client.post(
        "/api/auth/login",
        json={
            "email": "student1@example.edu",
            "password": "StrongPassword123!",
            "remember_me": True,
        },
    )
    assert ok_login.status_code == 200
    assert ok_login.get_json()["user"]["full_name"] == "Priya Nair"
    assert client.get("/api/auth/me").status_code == 200


def test_module_4_student_dashboard_and_isolation(client):
    dash_html = client.get("/dashboard").get_data(as_text=True)
    assert "bootstrap@5.3.3" in dash_html
    assert 'id="dashSidebar"' in dash_html
    assert 'id="practiceModal"' in dash_html
    assert 'id="goal-create-form"' in dash_html

    # Register student 1 and check overview
    assert _register_user(client, email="s1@example.edu").status_code == 201
    overview = client.get("/api/dashboard/overview")
    assert overview.status_code == 200
    data = overview.get_json()
    assert data["stats"]["total_interviews"] == 2
    assert len(data["skills"]) == 5
    assert len(data["goals"]) == 3

    # Create a new study milestone
    bad_goal = client.post("/api/dashboard/goals", json={"title": "ab"})
    assert bad_goal.status_code == 400

    created_goal = client.post(
        "/api/dashboard/goals",
        json={"title": "Review Graph Dijkstra patterns", "track": "DSA Coding", "due_label": "Tomorrow"},
    )
    assert created_goal.status_code == 201
    new_goal_id = created_goal.get_json()["goal"]["id"]

    # Toggle created milestone
    toggled = client.post("/api/dashboard/goals/toggle", json={"goal_id": new_goal_id})
    assert toggled.status_code == 200
    assert toggled.get_json()["completed"] is True

    # Create quick practice session
    session_res = client.post(
        "/api/dashboard/sessions",
        json={"title": "Rate Limiter Design", "category": "System Design", "difficulty": "Hard"},
    )
    assert session_res.status_code == 201
    assert session_res.get_json()["session"]["title"] == "Rate Limiter Design"

    # Cross-user ownership isolation check (IDOR protection)
    client.post("/api/auth/logout")
    assert _register_user(client, email="s2@example.edu").status_code == 201

    other_toggle = client.post("/api/dashboard/goals/toggle", json={"goal_id": new_goal_id})
    assert other_toggle.status_code == 404

    other_delete = client.delete(f"/api/dashboard/goals/{new_goal_id}")
    assert other_delete.status_code == 404

    # Switch back to student 1 and delete their milestone cleanly
    client.post("/api/auth/logout")
    client.post(
        "/api/auth/login",
        json={"email": "s1@example.edu", "password": "StrongPassword123!"},
    )
    deleted = client.delete(f"/api/dashboard/goals/{new_goal_id}")
    assert deleted.status_code == 200
    assert deleted.get_json()["deleted"] is True
