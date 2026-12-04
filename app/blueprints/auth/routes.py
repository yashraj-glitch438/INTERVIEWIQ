"""Authentication pages, profile settings, and JSON API routes."""

from __future__ import annotations

import os

from flask import Blueprint, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from app.extensions import db, limiter
from app.services.auth_service import (
    authenticate_student,
    change_student_password,
    register_student,
    update_student_profile,
)
from app.utils.decorators import api_login_required
from app.utils.responses import error_response, success_response
from app.utils.validators import is_valid_email, validate_password_strength

auth_bp = Blueprint("auth", __name__)


@auth_bp.get("/login")
@auth_bp.get("/login.html")
def login_page():
    """Render the student sign-in page, or redirect authenticated users to dashboard."""
    if current_user.is_authenticated:
        return redirect("/dashboard")
    return render_template("login.html")


@auth_bp.get("/register")
@auth_bp.get("/register.html")
def register_page():
    """Render the student registration page, or redirect authenticated users to dashboard."""
    if current_user.is_authenticated:
        return redirect("/dashboard")
    return render_template("register.html")


@auth_bp.get("/profile")
@login_required
def profile_page():
    """Render the authenticated student's profile and security settings page."""
    return render_template("profile.html")


@auth_bp.get("/logout")
def logout_redirect():
    """Log out via browser GET and redirect to the login page."""
    logout_user()
    return redirect(url_for("auth.login_page"))


@auth_bp.post("/api/register")
@auth_bp.post("/api/auth/register")
@limiter.limit("10 per minute")
def register_api():
    """Register a new student account and start an authenticated session."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("Invalid JSON payload", 400)

    full_name = str(payload.get("full_name") or "").strip()
    email = str(payload.get("email") or "").strip().lower()
    password = str(payload.get("password") or "")
    confirm_password = payload.get("confirm_password")
    target_role = str(payload.get("target_role") or "Software Engineer").strip()
    experience_level = str(payload.get("experience_level") or "Student / New Grad").strip()
    university = str(payload.get("university") or "").strip()

    if len(full_name) < 2 or len(full_name) > 120:
        return error_response("Please enter your full name (2 to 120 characters).", 400)
    if not is_valid_email(email):
        return error_response("Please enter a valid email address.", 400)

    ok_pw, pw_err = validate_password_strength(password)
    if not ok_pw:
        return error_response(pw_err or "Invalid password.", 400)

    if confirm_password is not None and password != str(confirm_password):
        return error_response("Passwords do not match.", 400)

    try:
        user = register_student(
            full_name=full_name,
            email=email,
            password=password,
            target_role=target_role[:120],
            experience_level=experience_level[:80],
            university=university[:160],
        )
    except IntegrityError:
        db.session.rollback()
        return error_response("An account with this email already exists.", 409)

    login_user(user, remember=True)
    return success_response({"user": user.to_dict(), "redirect": "/dashboard"}, 201)


@auth_bp.post("/api/login")
@auth_bp.post("/api/auth/login")
@limiter.limit("15 per minute")
def login_api():
    """Authenticate an existing student account."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("Invalid JSON payload", 400)

    email = str(payload.get("email") or "").strip().lower()
    password = str(payload.get("password") or "")
    remember_me = bool(payload.get("remember_me", False))

    if not is_valid_email(email) or not password:
        return error_response("Please provide a valid email and password.", 400)

    user = authenticate_student(email, password)
    if user is None:
        return error_response("Invalid email or password.", 401)

    login_user(user, remember=remember_me)
    return success_response({"user": user.to_dict(), "redirect": "/dashboard"}, 200)


@auth_bp.post("/api/logout")
@auth_bp.post("/api/auth/logout")
def logout_api():
    """Terminate the current authenticated session."""
    logout_user()
    return success_response({"ok": True, "redirect": "/login"}, 200)


@auth_bp.post("/api/demo-login")
@limiter.limit("10 per minute")
def demo_login_api():
    """Sign into the optional env-configured demo account if seeded."""
    demo_email = os.getenv("DEMO_USER_EMAIL", "").strip().lower()
    demo_password = os.getenv("DEMO_USER_PASSWORD", "").strip()
    if not demo_email or not demo_password or demo_password.startswith("replace-with-"):
        return error_response(
            "Demo account is not configured. Set DEMO_USER_EMAIL and DEMO_USER_PASSWORD in .env and run 'flask seed-demo'.",
            404,
        )

    user = authenticate_student(demo_email, demo_password)
    if user is None:
        return error_response(
            "Demo user not found yet. Run 'flask seed-demo' to create it.",
            404,
        )

    login_user(user, remember=True)
    return success_response({"user": user.to_dict(), "redirect": "/dashboard"}, 200)


@auth_bp.get("/api/me")
@auth_bp.get("/api/auth/me")
@api_login_required
def current_user_api():
    """Return the currently authenticated user profile."""
    return success_response({"user": current_user.to_dict()}, 200)


@auth_bp.patch("/api/auth/profile")
@api_login_required
def update_profile_api():
    """Update editable profile metadata for the current authenticated student."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("Invalid JSON payload", 400)

    full_name = str(payload.get("full_name") or current_user.full_name).strip()
    target_role = str(payload.get("target_role") or current_user.target_role).strip()
    experience_level = str(payload.get("experience_level") or current_user.experience_level).strip()
    university = str(payload.get("university") if "university" in payload else current_user.university).strip()

    if len(full_name) < 2 or len(full_name) > 120:
        return error_response("Full name must be between 2 and 120 characters.", 400)

    updated = update_student_profile(
        current_user,
        full_name=full_name,
        target_role=target_role,
        experience_level=experience_level,
        university=university,
    )
    return success_response({"user": updated.to_dict()}, 200)


@auth_bp.post("/api/auth/change-password")
@api_login_required
@limiter.limit("10 per minute")
def change_password_api():
    """Verify current password and update to a new hashed password."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("Invalid JSON payload", 400)

    current_pw = str(payload.get("current_password") or "")
    new_pw = str(payload.get("new_password") or "")
    confirm_pw = payload.get("confirm_password")

    if not current_pw:
        return error_response("Please enter your current password.", 400)

    ok_pw, pw_err = validate_password_strength(new_pw)
    if not ok_pw:
        return error_response(pw_err or "Invalid new password.", 400)

    if confirm_pw is not None and new_pw != str(confirm_pw):
        return error_response("New passwords do not match.", 400)

    if new_pw == current_pw:
        return error_response("New password must be different from your current password.", 400)

    changed = change_student_password(current_user, current_password=current_pw, new_password=new_pw)
    if not changed:
        return error_response("Current password is incorrect.", 401)

    return success_response({"ok": True, "message": "Password updated successfully."}, 200)
