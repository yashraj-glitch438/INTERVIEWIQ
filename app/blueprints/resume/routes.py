"""Resume Analyzer module blueprint routes and JSON APIs."""

from __future__ import annotations

from pathlib import Path

from flask import Blueprint, current_app, render_template, request
from flask_login import current_user, login_required

from app.extensions import db, limiter
from app.models import Resume
from app.services.gemini_client import (
    GeminiClient,
    GeminiNotConfiguredError,
    GeminiServiceError,
)
from app.services.resume_analyzer import ResumeAnalyzer
from app.services.resume_parser import extract_resume_text
from app.utils.decorators import api_login_required
from app.utils.file_security import (
    delete_stored_file,
    has_valid_magic_bytes,
    is_allowed_resume,
    save_resume_file,
)
from app.utils.responses import error_response, success_response

resume_bp = Blueprint("resume", __name__)


@resume_bp.get("/resume")
@login_required
def resume_page():
    """Render the AI Resume Analyzer page."""
    return render_template("resume_analyzer.html")


@resume_bp.get("/api/resume/status")
@resume_bp.get("/api/resumes/status")
@api_login_required
def resume_module_status():
    """Report Gemini readiness and upload constraints (never exposes API keys)."""
    client = GeminiClient.from_app_config()
    configured = client.is_configured()
    return success_response(
        {
            "gemini_configured": configured,
            "model": client.model_name,
            "max_upload_mb": current_app.config.get("MAX_UPLOAD_MB", 5),
            "allowed_extensions": sorted(current_app.config.get("ALLOWED_RESUME_EXTENSIONS", {"pdf", "docx"})),
            "message": (
                "AI Resume Analyzer is ready."
                if configured
                else "Gemini API key is not configured. Set GEMINI_API_KEY in your .env file on the server."
            ),
        },
        200,
    )


@resume_bp.get("/api/resumes")
@api_login_required
def list_resumes_api():
    """List uploaded resumes and extracted details for the current student."""
    resumes = (
        Resume.query.filter_by(user_id=current_user.id)
        .order_by(Resume.id.desc())
        .limit(20)
        .all()
    )
    return success_response({"resumes": [r.to_dict() for r in resumes]}, 200)


@resume_bp.get("/api/resumes/<int:resume_id>")
@api_login_required
def get_resume_api(resume_id: int):
    """Fetch a single resume analysis owned by the current student."""
    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first()
    if resume is None:
        return error_response("Resume not found.", 404)
    return success_response({"resume": resume.to_dict()}, 200)


@resume_bp.post("/api/resumes/upload")
@api_login_required
@limiter.limit("15 per hour")
def upload_resume_api():
    """Upload a PDF/DOCX resume, extract structured sections, and generate interview questions."""
    if "resume" not in request.files:
        return error_response("Please select a PDF or DOCX resume file to upload.", 400)

    file_storage = request.files["resume"]
    filename = (file_storage.filename or "").strip()
    if not filename:
        return error_response("No resume file was selected.", 400)

    allowed_exts = set(current_app.config.get("ALLOWED_RESUME_EXTENSIONS", {"pdf", "docx"}))
    if not is_allowed_resume(filename, allowed_exts):
        return error_response("Unsupported file format. Please upload a .pdf or .docx resume.", 400)

    # Check Gemini configuration before persisting/parsing long-term records
    analyzer = ResumeAnalyzer()
    try:
        analyzer.gemini.ensure_configured()
    except GeminiNotConfiguredError as exc:
        return error_response(str(exc), 503)

    upload_folder = current_app.config["UPLOAD_FOLDER"]
    original_name, stored_name, size_bytes = save_resume_file(file_storage, upload_folder)
    stored_path = Path(upload_folder) / stored_name
    ext = original_name.rsplit(".", 1)[1].lower() if "." in original_name else "pdf"

    try:
        if size_bytes == 0 or not has_valid_magic_bytes(stored_path, ext):
            delete_stored_file(upload_folder, stored_name)
            return error_response(
                f"Uploaded file is not a valid {ext.upper()} document.",
                400,
            )

        extracted_text = extract_resume_text(stored_path)
        target_role = str(request.form.get("target_role") or current_user.target_role or "Software Engineer").strip()
        job_description = str(request.form.get("job_description") or "").strip()

        saved = analyzer.analyze_and_save(
            current_user,
            original_filename=original_name,
            stored_filename=stored_name,
            mime_type=file_storage.mimetype or "application/pdf",
            file_size_bytes=size_bytes,
            extracted_text=extracted_text,
            target_role=target_role,
            job_description=job_description,
        )
        return success_response({"resume": saved}, 201)
    except ValueError as exc:
        delete_stored_file(upload_folder, stored_name)
        return error_response(str(exc), 400)
    except GeminiNotConfiguredError as exc:
        delete_stored_file(upload_folder, stored_name)
        return error_response(str(exc), 503)
    except GeminiServiceError as exc:
        delete_stored_file(upload_folder, stored_name)
        current_app.logger.warning("Gemini error analyzing resume: %s", exc)
        return error_response(str(exc), 502)
    except Exception:
        delete_stored_file(upload_folder, stored_name)
        raise


@resume_bp.post("/api/resumes/<int:resume_id>/questions")
@api_login_required
@limiter.limit("20 per hour")
def regenerate_resume_questions_api(resume_id: int):
    """Generate fresh interview questions grounded in a stored resume."""
    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first()
    if resume is None:
        return error_response("Resume not found.", 404)

    payload = request.get_json(silent=True) or {}
    try:
        count = int(payload.get("count", 5))
    except (TypeError, ValueError):
        count = 5

    analyzer = ResumeAnalyzer()
    try:
        questions = analyzer.generate_resume_questions(current_user, resume, count=count)
        return success_response({"resume_id": resume.id, "interview_questions": questions}, 200)
    except GeminiNotConfiguredError as exc:
        return error_response(str(exc), 503)
    except GeminiServiceError as exc:
        return error_response(str(exc), 502)


@resume_bp.delete("/api/resumes/<int:resume_id>")
@api_login_required
def delete_resume_api(resume_id: int):
    """Delete a resume record and its stored file on disk."""
    resume = Resume.query.filter_by(id=resume_id, user_id=current_user.id).first()
    if resume is None:
        return error_response("Resume not found.", 404)

    stored_name = resume.stored_filename
    db.session.delete(resume)
    db.session.commit()
    delete_stored_file(current_app.config["UPLOAD_FOLDER"], stored_name)
    return success_response({"deleted": True, "resume_id": resume_id}, 200)
