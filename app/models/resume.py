"""Resume and ResumeDetail SQLAlchemy models."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.dialects.mysql import BIGINT as MySQLBigInt
from sqlalchemy.dialects.mysql import LONGTEXT

from app.extensions import db

PK_BIGINT = MySQLBigInt(unsigned=True).with_variant(db.Integer, "sqlite")
LONG_TEXT = LONGTEXT().with_variant(db.Text, "sqlite")


class Resume(db.Model):
    """Uploaded candidate resume and Gemini ATS analysis."""

    __tablename__ = "resumes"

    id = db.Column(PK_BIGINT, primary_key=True, autoincrement=True)
    user_id = db.Column(PK_BIGINT, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False, unique=True)
    mime_type = db.Column(db.String(120), nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=False, default=0)
    extracted_text = db.Column(LONG_TEXT, nullable=True)
    target_role = db.Column(db.String(120), nullable=False, default="Software Engineer")
    job_description = db.Column(db.Text, nullable=True)
    ats_score = db.Column(db.SmallInteger, nullable=True)
    parsed_skills_json = db.Column(db.JSON, nullable=True)
    analysis_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    user = db.relationship("User", back_populates="resumes")
    details = db.relationship(
        "ResumeDetail", back_populates="resume", uselist=False, cascade="all, delete-orphan"
    )
    interview_sessions = db.relationship("InterviewSession", back_populates="resume")

    def to_dict(self, include_text: bool = False) -> dict:
        data = {
            "id": self.id,
            "user_id": self.user_id,
            "original_filename": self.original_filename,
            "mime_type": self.mime_type,
            "file_size_bytes": self.file_size_bytes,
            "target_role": self.target_role,
            "ats_score": self.ats_score,
            "parsed_skills": self.parsed_skills_json or [],
            "analysis": self.analysis_json or {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_text:
            data["extracted_text"] = self.extracted_text
        if self.details is not None:
            data["details"] = self.details.to_dict()
        return data


class ResumeDetail(db.Model):
    """Structured extracted resume profile and ATS keyword breakdown."""

    __tablename__ = "resume_details"

    id = db.Column(PK_BIGINT, primary_key=True, autoincrement=True)
    resume_id = db.Column(
        PK_BIGINT, db.ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    user_id = db.Column(PK_BIGINT, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    candidate_name = db.Column(db.String(120), nullable=False, default="")
    candidate_email = db.Column(db.String(255), nullable=False, default="")
    phone = db.Column(db.String(40), nullable=False, default="")
    summary_text = db.Column(db.Text, nullable=True)
    education_json = db.Column(db.JSON, nullable=True)
    experience_json = db.Column(db.JSON, nullable=True)
    projects_json = db.Column(db.JSON, nullable=True)
    skills_json = db.Column(db.JSON, nullable=True)
    certifications_json = db.Column(db.JSON, nullable=True)
    ats_score = db.Column(db.SmallInteger, nullable=True)
    matched_keywords_json = db.Column(db.JSON, nullable=True)
    missing_keywords_json = db.Column(db.JSON, nullable=True)
    improvement_suggestions_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    resume = db.relationship("Resume", back_populates="details")
    user = db.relationship("User", back_populates="resume_details")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "resume_id": self.resume_id,
            "user_id": self.user_id,
            "candidate_name": self.candidate_name,
            "candidate_email": self.candidate_email,
            "phone": self.phone,
            "summary_text": self.summary_text,
            "education": self.education_json or [],
            "experience": self.experience_json or [],
            "projects": self.projects_json or [],
            "skills": self.skills_json or [],
            "certifications": self.certifications_json or [],
            "ats_score": self.ats_score,
            "matched_keywords": self.matched_keywords_json or [],
            "missing_keywords": self.missing_keywords_json or [],
            "improvement_suggestions": self.improvement_suggestions_json or [],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
