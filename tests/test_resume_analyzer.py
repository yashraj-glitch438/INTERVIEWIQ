"""Tests for PDF Resume upload, parsing, structured extraction, and resume-based interviews."""

from __future__ import annotations

import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from google import genai

from app import create_app
from app.extensions import db
from app.models import Resume, ResumeDetail


def _build_minimal_pdf(text: str) -> bytes:
    """Create a valid single-page PDF containing extractable text for pypdf."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream_data = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("latin-1")
        + stream_data
        + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("latin-1"))
    buf.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return buf.getvalue()


@pytest.fixture()
def app_with_tmp_uploads(tmp_path):
    app = create_app("testing")
    app.config["UPLOAD_FOLDER"] = str(tmp_path / "resumes")
    app.config["GEMINI_API_KEY"] = "AIzaSyResumeFakeTestKey"
    app.config["GEMINI_MODEL"] = "gemini-2.5-flash"
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


def _register(client, email="resume_user@example.edu"):
    return client.post(
        "/api/auth/register",
        json={
            "full_name": "Neha Kulkarni",
            "email": email,
            "password": "StrongPassword123!",
            "target_role": "Full-Stack Engineer",
        },
    )


def test_resume_upload_validation_and_missing_key(tmp_path):
    app = create_app("testing")
    app.config["UPLOAD_FOLDER"] = str(tmp_path / "resumes")
    app.config["GEMINI_API_KEY"] = None
    with app.app_context():
        db.create_all()
        with app.test_client() as client:
            _register(client)

            # Status reports missing key clearly
            st = client.get("/api/resumes/status").get_json()
            assert st["gemini_configured"] is False

            # Unsupported extension rejected
            bad_ext = client.post(
                "/api/resumes/upload",
                data={"resume": (io.BytesIO(b"hello"), "malware.exe")},
                content_type="multipart/form-data",
            )
            assert bad_ext.status_code == 400

            # Missing GEMINI_API_KEY returns 503 on valid PDF extension
            pdf_bytes = _build_minimal_pdf("Python Flask MySQL Software Engineer Intern")
            no_key = client.post(
                "/api/resumes/upload",
                data={"resume": (io.BytesIO(pdf_bytes), "cv.pdf")},
                content_type="multipart/form-data",
            )
            assert no_key.status_code == 503
            assert "GEMINI_API_KEY" in no_key.get_json()["error"]
        db.session.remove()
        db.drop_all()


def test_pdf_resume_extraction_questions_and_interview_bridge(app_with_tmp_uploads, monkeypatch):
    analysis_response = {
        "candidate_name": "Neha Kulkarni",
        "candidate_email": "neha@example.edu",
        "phone": "555-0101",
        "summary_text": "CS undergrad experienced with Python, Flask, MySQL, and distributed caching.",
        "skills": ["Python", "Flask", "MySQL", "Bootstrap 5", "Redis"],
        "education": [{"degree": "B.Tech Computer Science", "institution": "NIT Pune", "year": "2026", "details": "GPA 9.1"}],
        "projects": [{"name": "INTERVIEWIQ", "tech_stack": ["Flask", "MySQL", "Gemini API"], "highlights": ["Built adaptive mock interview engine"]}],
        "experience": [{"role": "Backend Intern", "company": "FinCloud", "duration": "Summer 2025", "highlights": ["Reduced SQL query latency by 35%"]}],
        "certifications": ["AWS Cloud Practitioner"],
        "ats_score": 89,
        "matched_keywords": ["Python", "Flask", "MySQL"],
        "missing_keywords": ["Docker", "Kubernetes"],
        "improvement_suggestions": ["Add Docker containerization metrics to your deployment bullets."],
        "interview_questions": [
            {
                "topic": "SQL Latency Optimization",
                "difficulty": "Medium",
                "question_text": "At FinCloud you reduced SQL query latency by 35%. Walk through how you diagnosed the slow queries and indexed them.",
                "rationale": "Validates claimed internship performance impact.",
            },
            {
                "topic": "Flask Architecture",
                "difficulty": "Medium",
                "question_text": "In your INTERVIEWIQ project, how did you structure Flask blueprints and prevent SQL injection?",
                "rationale": "Tests architecture depth on listed project.",
            },
        ],
    }

    regen_response = {
        "questions": [
            {
                "topic": "Redis Caching",
                "difficulty": "Hard",
                "question_text": "How would you handle cache invalidation for Redis in your listed backend projects?",
                "rationale": "Probes listed Redis skill.",
            }
        ]
    }

    first_interview_q = {
        "topic": "FinCloud SQL Optimization",
        "question_text": "Based on your FinCloud internship resume entry, how did you profile and fix slow SQL queries?",
        "expected_rubric": {"key_points": ["EXPLAIN", "indexes", "query rewrite"]},
    }

    mock_queue = [analysis_response, regen_response, first_interview_q]
    captured_prompts: list[str] = []

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            captured_prompts.append(contents)
            return SimpleNamespace(text=json.dumps(mock_queue.pop(0)))

    class FakeClient:
        def __init__(self, api_key):
            self.models = FakeModels()

    monkeypatch.setattr(genai, "Client", FakeClient)

    with app_with_tmp_uploads.test_client() as client:
        _register(client)

        # Fake PDF magic bytes rejected
        fake_pdf = client.post(
            "/api/resumes/upload",
            data={"resume": (io.BytesIO(b"not a real pdf"), "fake.pdf")},
            content_type="multipart/form-data",
        )
        assert fake_pdf.status_code == 400

        # Real PDF upload -> extracts text via pypdf, calls Gemini, persists Resume + ResumeDetail
        pdf_bytes = _build_minimal_pdf(
            "Neha Kulkarni Python Flask MySQL Redis Backend Intern at FinCloud B.Tech NIT Pune"
        )
        up = client.post(
            "/api/resumes/upload",
            data={
                "resume": (io.BytesIO(pdf_bytes), "neha_cv.pdf"),
                "target_role": "Backend Engineer",
                "job_description": "Python, Flask, MySQL, Docker",
            },
            content_type="multipart/form-data",
        )
        assert up.status_code == 201
        res_data = up.get_json()["resume"]
        resume_id = res_data["id"]

        assert res_data["ats_score"] == 89
        assert "Python" in res_data["details"]["skills"]
        assert res_data["details"]["education"][0]["institution"] == "NIT Pune"
        assert res_data["details"]["projects"][0]["name"] == "INTERVIEWIQ"
        assert res_data["details"]["experience"][0]["company"] == "FinCloud"
        assert len(res_data["analysis"]["interview_questions"]) == 2
        assert Resume.query.count() == 1
        assert ResumeDetail.query.count() == 1

        # Regenerate fresh resume-based questions
        regen = client.post(f"/api/resumes/{resume_id}/questions", json={"count": 3})
        assert regen.status_code == 200
        assert len(regen.get_json()["interview_questions"]) == 1

        # Start resume-based AI interview linked to resume_id
        iv = client.post(
            "/api/interviews/start",
            json={
                "category": "Backend",
                "interview_type": "resume_based",
                "difficulty": "Medium",
                "total_questions": 2,
                "resume_id": resume_id,
            },
        )
        assert iv.status_code == 201
        assert "FinCloud" in captured_prompts[-1]

        # Cross-user IDOR isolation
        client.post("/api/auth/logout")
        _register(client, email="attacker@example.edu")
        assert client.get(f"/api/resumes/{resume_id}").status_code == 404
        assert client.delete(f"/api/resumes/{resume_id}").status_code == 404

        # Owner deletes resume -> DB row + stored file removed
        client.post("/api/auth/logout")
        client.post(
            "/api/auth/login",
            json={"email": "resume_user@example.edu", "password": "StrongPassword123!"},
        )
        stored_name = db.session.get(Resume, resume_id).stored_filename
        stored_path = Path(app_with_tmp_uploads.config["UPLOAD_FOLDER"]) / stored_name
        assert stored_path.is_file()

        del_res = client.delete(f"/api/resumes/{resume_id}")
        assert del_res.status_code == 200
        assert not stored_path.exists()
        assert Resume.query.count() == 0
        assert ResumeDetail.query.count() == 0
