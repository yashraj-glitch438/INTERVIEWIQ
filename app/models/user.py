"""User SQLAlchemy model."""

from __future__ import annotations

from datetime import datetime, timezone

from flask_login import UserMixin
from sqlalchemy.dialects.mysql import BIGINT as MySQLBigInt
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db

PK_BIGINT = MySQLBigInt(unsigned=True).with_variant(db.Integer, "sqlite")


class User(UserMixin, db.Model):
    """Registered student / candidate account."""

    __tablename__ = "users"

    id = db.Column(PK_BIGINT, primary_key=True, autoincrement=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    target_role = db.Column(db.String(120), nullable=False, default="Software Engineer")
    experience_level = db.Column(db.String(80), nullable=False, default="Student / New Grad")
    university = db.Column(db.String(160), nullable=False, default="")
    readiness_score = db.Column(db.SmallInteger, nullable=False, default=72)
    streak_days = db.Column(db.SmallInteger, nullable=False, default=1)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    resumes = db.relationship("Resume", back_populates="user", cascade="all, delete-orphan")
    resume_details = db.relationship(
        "ResumeDetail", back_populates="user", cascade="all, delete-orphan"
    )
    interview_sessions = db.relationship(
        "InterviewSession", back_populates="user", cascade="all, delete-orphan"
    )
    interview_results = db.relationship(
        "InterviewResult", back_populates="user", cascade="all, delete-orphan"
    )
    skill_metrics = db.relationship(
        "SkillMetric", back_populates="user", cascade="all, delete-orphan"
    )
    milestones = db.relationship(
        "StudyMilestone", back_populates="user", cascade="all, delete-orphan"
    )

    def set_password(self, raw_password: str) -> None:
        """Hash password using salted scrypt before persistence."""
        self.password_hash = generate_password_hash(raw_password, method="scrypt", salt_length=16)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "target_role": self.target_role,
            "experience_level": self.experience_level,
            "university": self.university,
            "readiness_score": self.readiness_score,
            "streak_days": self.streak_days,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
