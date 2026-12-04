"""Tests for Flask authentication, scrypt password hashing, profile, and session security."""

from __future__ import annotations

import pytest

from app import create_app
from app.extensions import db
from app.models import User


@pytest.fixture()
def app_ctx():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app_ctx):
    with app_ctx.test_client() as test_client:
        yield test_client


def test_scrypt_password_hashing_salted_and_verified(app_ctx):
    u1 = User(full_name="Alice One", email="alice1@example.edu")
    u2 = User(full_name="Alice Two", email="alice2@example.edu")
    u1.set_password("SecurePass2026!")
    u2.set_password("SecurePass2026!")

    assert u1.password_hash.startswith("scrypt:")
    assert u1.password_hash != "SecurePass2026!"
    assert u1.password_hash != u2.password_hash  # unique random salts
    assert u1.check_password("SecurePass2026!") is True
    assert u1.check_password("WrongPass2026!") is False


def test_registration_password_policy_and_confirm(client):
    # Missing digit
    no_digit = client.post(
        "/api/auth/register",
        json={"full_name": "Sam Lee", "email": "sam@example.edu", "password": "OnlyLettersHere"},
    )
    assert no_digit.status_code == 400

    # Password mismatch
    mismatch = client.post(
        "/api/auth/register",
        json={
            "full_name": "Sam Lee",
            "email": "sam@example.edu",
            "password": "ValidPassword1",
            "confirm_password": "DifferentPassword1",
        },
    )
    assert mismatch.status_code == 400

    # Valid registration
    ok = client.post(
        "/api/auth/register",
        json={
            "full_name": "Sam Lee",
            "email": "sam@example.edu",
            "password": "ValidPassword1",
            "confirm_password": "ValidPassword1",
        },
    )
    assert ok.status_code == 201


def test_auth_redirects_profile_and_password_rotation(client):
    # Unauthenticated /profile redirects to /login
    unauth_profile = client.get("/profile", follow_redirects=False)
    assert unauth_profile.status_code == 302
    assert "/login" in unauth_profile.headers["Location"]

    # Register and authenticate
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Maya Lin",
            "email": "maya@example.edu",
            "password": "InitialPass99!",
            "target_role": "Backend Engineer",
        },
    )
    assert reg.status_code == 201

    # Authenticated user visiting /login or /register redirects to /dashboard
    assert client.get("/login", follow_redirects=False).status_code == 302
    assert client.get("/register", follow_redirects=False).status_code == 302
    assert client.get("/profile").status_code == 200

    # Update profile metadata
    patch_res = client.patch(
        "/api/auth/profile",
        json={
            "full_name": "Maya Lin-Chen",
            "target_role": "Full-Stack Engineer",
            "experience_level": "Final Year / New Grad",
            "university": "MIT",
        },
    )
    assert patch_res.status_code == 200
    assert patch_res.get_json()["user"]["full_name"] == "Maya Lin-Chen"
    assert patch_res.get_json()["user"]["university"] == "MIT"

    # Change password with wrong current password -> 401
    bad_pw = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "NotMyPassword1",
            "new_password": "UpdatedPass2026!",
            "confirm_password": "UpdatedPass2026!",
        },
    )
    assert bad_pw.status_code == 401

    # Change password with valid current password -> 200
    ok_pw = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "InitialPass99!",
            "new_password": "UpdatedPass2026!",
            "confirm_password": "UpdatedPass2026!",
        },
    )
    assert ok_pw.status_code == 200

    # Logout via GET /logout
    out = client.get("/logout", follow_redirects=False)
    assert out.status_code == 302
    assert client.get("/api/auth/me").status_code == 401

    # Old password fails; new password succeeds
    old_login = client.post(
        "/api/auth/login",
        json={"email": "maya@example.edu", "password": "InitialPass99!"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/auth/login",
        json={"email": "maya@example.edu", "password": "UpdatedPass2026!"},
    )
    assert new_login.status_code == 200
    assert new_login.get_json()["user"]["target_role"] == "Full-Stack Engineer"
