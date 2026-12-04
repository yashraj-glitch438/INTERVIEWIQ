"""Main public routes and health-check endpoint."""

from __future__ import annotations

from flask import Blueprint, render_template
from sqlalchemy import text

from app.extensions import db
from app.services.gemini_client import GeminiClient
from app.utils.responses import success_response

main_bp = Blueprint("main", __name__)


@main_bp.get("/")
@main_bp.get("/index.html")
def index():
    """Render the public INTERVIEWIQ landing page."""
    return render_template("index.html")


@main_bp.get("/api/health")
def health_check():
    """Report application, database connectivity, and Gemini readiness."""
    db_status = "connected"
    try:
        db.session.execute(text("SELECT 1"))
    except Exception:
        db_status = "unavailable"

    gemini_ready = GeminiClient.from_app_config().is_configured()
    return success_response(
        {
            "status": "ok",
            "app": "INTERVIEWIQ",
            "database": db_status,
            "gemini_configured": gemini_ready,
        },
        200,
    )
