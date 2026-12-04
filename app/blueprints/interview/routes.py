"""AI Interview module blueprint routes and JSON APIs."""

from __future__ import annotations

from flask import Blueprint, current_app, render_template, request
from flask_login import current_user, login_required

from app.extensions import limiter
from app.models import InterviewSession
from app.services.gemini_client import (
    GeminiClient,
    GeminiNotConfiguredError,
    GeminiServiceError,
)
from app.services.interview_engine import InterviewEngine
from app.utils.decorators import api_login_required
from app.utils.responses import error_response, success_response

interview_bp = Blueprint("interview", __name__)


@interview_bp.get("/interview")
@interview_bp.get("/interview/<int:session_id>")
@login_required
def interview_room_page(session_id: int | None = None):
    """Render the AI Interview setup, live Q&A workspace, and final scorecard."""
    return render_template("interview_room.html", initial_session_id=session_id)


@interview_bp.get("/api/interviews/status")
@api_login_required
def interview_module_status():
    """Report whether server-side Gemini configuration is ready (never exposes keys)."""
    client = GeminiClient.from_app_config()
    configured = client.is_configured()
    return success_response(
        {
            "gemini_configured": configured,
            "model": client.model_name,
            "message": (
                "Gemini AI Interviewer is ready."
                if configured
                else "Gemini API key is not configured. Set GEMINI_API_KEY in your .env file on the server."
            ),
        },
        200,
    )


@interview_bp.get("/api/interviews")
@api_login_required
def list_interviews_api():
    """Return the authenticated student's interview sessions."""
    sessions = (
        InterviewSession.query.filter_by(user_id=current_user.id)
        .order_by(InterviewSession.id.desc())
        .limit(30)
        .all()
    )
    return success_response({"sessions": [s.to_summary_dict() for s in sessions]}, 200)


@interview_bp.post("/api/interviews/start")
@api_login_required
@limiter.limit("20 per hour")
def start_interview_api():
    """Create a new AI interview session and generate Question #1."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("Invalid JSON payload", 400)

    try:
        total_questions = int(payload.get("total_questions", 5))
    except (TypeError, ValueError):
        return error_response("total_questions must be a number.", 400)

    resume_id = payload.get("resume_id")
    if resume_id is not None:
        try:
            resume_id = int(resume_id)
        except (TypeError, ValueError):
            return error_response("Invalid resume_id.", 400)

    engine = InterviewEngine()
    try:
        state = engine.start_session(
            current_user,
            title=str(payload.get("title") or ""),
            category=str(payload.get("category") or "DSA Coding"),
            interview_type=str(payload.get("interview_type") or "technical"),
            difficulty=str(payload.get("difficulty") or "Medium"),
            total_questions=total_questions,
            focus_topic=str(payload.get("focus_topic") or ""),
            resume_id=resume_id,
        )
        return success_response(state, 201)
    except GeminiNotConfiguredError as exc:
        return error_response(str(exc), 503)
    except GeminiServiceError as exc:
        current_app.logger.warning("Gemini error starting interview: %s", exc)
        return error_response(str(exc), 502)
    except ValueError as exc:
        return error_response(str(exc), 400)


@interview_bp.get("/api/interviews/<int:session_id>")
@api_login_required
def get_interview_state_api(session_id: int):
    """Fetch a single interview session's active question, history, and result."""
    engine = InterviewEngine()
    state = engine.get_session_state(current_user, session_id)
    if state is None:
        return error_response("Interview session not found.", 404)
    return success_response(state, 200)


@interview_bp.post("/api/interviews/<int:session_id>/answer")
@api_login_required
@limiter.limit("60 per hour")
def submit_answer_api(session_id: int):
    """Evaluate a student's answer and generate the next adaptive question."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("Invalid JSON payload", 400)

    answer_text = str(payload.get("answer_text") or "")
    question_id = payload.get("question_id")
    if question_id is not None:
        try:
            question_id = int(question_id)
        except (TypeError, ValueError):
            return error_response("Invalid question_id.", 400)

    try:
        time_taken_sec = int(payload.get("time_taken_sec", 0))
    except (TypeError, ValueError):
        time_taken_sec = 0

    engine = InterviewEngine()
    try:
        result = engine.submit_answer(
            current_user,
            session_id=session_id,
            question_id=question_id,
            answer_text=answer_text,
            time_taken_sec=time_taken_sec,
        )
        return success_response(result, 200)
    except GeminiNotConfiguredError as exc:
        return error_response(str(exc), 503)
    except GeminiServiceError as exc:
        current_app.logger.warning("Gemini error evaluating answer: %s", exc)
        return error_response(str(exc), 502)
    except LookupError as exc:
        return error_response(str(exc), 404)
    except ValueError as exc:
        return error_response(str(exc), 400)


@interview_bp.post("/api/interviews/<int:session_id>/complete")
@api_login_required
def complete_interview_api(session_id: int):
    """Finalize an interview session and persist its InterviewResult scorecard."""
    engine = InterviewEngine()
    try:
        result = engine.complete_session(current_user, session_id)
        state = engine.get_session_state(current_user, session_id)
        return success_response({"result": result, "state": state}, 200)
    except LookupError as exc:
        return error_response(str(exc), 404)
    except ValueError as exc:
        return error_response(str(exc), 400)
