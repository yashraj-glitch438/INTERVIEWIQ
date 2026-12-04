"""Performance dashboard routes and APIs."""

from __future__ import annotations

from flask import Blueprint, render_template, request
from flask_login import current_user

from app.services.analytics_service import (
    create_milestone,
    create_quick_practice_session,
    delete_milestone,
    get_dashboard_overview,
    toggle_milestone,
)
from app.utils.decorators import api_login_required
from app.utils.responses import error_response, success_response

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.get("/dashboard")
@dashboard_bp.get("/dashboard.html")
def dashboard_page():
    """Render the student performance dashboard."""
    return render_template("dashboard.html")


@dashboard_bp.get("/api/dashboard")
@dashboard_bp.get("/api/dashboard/overview")
@api_login_required
def dashboard_overview_api():
    """Return KPIs, skills, recent sessions, and milestones for the active user."""
    data = get_dashboard_overview(current_user)
    return success_response(data, 200)


@dashboard_bp.post("/api/dashboard/goals")
@api_login_required
def create_goal_api():
    """Create a new study milestone for the authenticated student."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("Invalid JSON payload", 400)

    title = str(payload.get("title") or "").strip()
    track = str(payload.get("track") or "General").strip()
    due_label = str(payload.get("due_label") or "This week").strip()

    if len(title) < 3:
        return error_response("Milestone title must be at least 3 characters.", 400)
    if len(title) > 200:
        return error_response("Milestone title must be 200 characters or fewer.", 400)

    goal = create_milestone(current_user.id, title=title, track=track, due_label=due_label)
    return success_response({"goal": goal}, 201)


@dashboard_bp.post("/api/dashboard/goals/toggle")
@api_login_required
def toggle_goal_api():
    """Toggle a study milestone's completion state."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("Invalid JSON payload", 400)

    try:
        goal_id = int(payload.get("goal_id", 0))
    except (TypeError, ValueError):
        return error_response("Invalid goal_id", 400)

    completed = toggle_milestone(current_user.id, goal_id)
    if completed is None:
        return error_response("Goal not found", 404)

    return success_response({"goal_id": goal_id, "completed": completed}, 200)


@dashboard_bp.delete("/api/dashboard/goals/<int:goal_id>")
@api_login_required
def delete_goal_api(goal_id: int):
    """Delete a study milestone owned by the authenticated student."""
    removed = delete_milestone(current_user.id, goal_id)
    if not removed:
        return error_response("Goal not found", 404)
    return success_response({"deleted": True, "goal_id": goal_id}, 200)


@dashboard_bp.post("/api/dashboard/sessions")
@api_login_required
def create_practice_session_api():
    """Create a quick-practice mock session from the dashboard launcher."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("Invalid JSON payload", 400)

    title = str(payload.get("title") or "").strip()
    category = str(payload.get("category") or "DSA Coding").strip()
    difficulty = str(payload.get("difficulty") or "Medium").strip()

    if len(title) < 3:
        return error_response("Session title must be at least 3 characters.", 400)

    session_item = create_quick_practice_session(
        current_user,
        title=title,
        category=category,
        difficulty=difficulty,
    )
    return success_response({"session": session_item}, 201)
