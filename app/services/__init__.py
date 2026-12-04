"""Service layer exports."""

from app.services.analytics_service import (
    create_quick_practice_session,
    get_dashboard_overview,
    toggle_milestone,
)
from app.services.auth_service import authenticate_student, register_student, seed_starter_activity
from app.services.gemini_client import GeminiClient, GeminiNotConfiguredError

__all__ = [
    "GeminiClient",
    "GeminiNotConfiguredError",
    "authenticate_student",
    "create_quick_practice_session",
    "get_dashboard_overview",
    "register_student",
    "seed_starter_activity",
    "toggle_milestone",
]
