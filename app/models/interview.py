"""Interview session, question, answer, and result models."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.dialects.mysql import BIGINT as MySQLBigInt
from sqlalchemy.dialects.mysql import LONGTEXT

from app.extensions import db

PK_BIGINT = MySQLBigInt(unsigned=True).with_variant(db.Integer, "sqlite")
LONG_TEXT = LONGTEXT().with_variant(db.Text, "sqlite")


class InterviewSession(db.Model):
    """Represents a mock or AI-conducted interview session."""

    __tablename__ = "interview_sessions"

    id = db.Column(PK_BIGINT, primary_key=True, autoincrement=True)
    user_id = db.Column(PK_BIGINT, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    resume_id = db.Column(PK_BIGINT, db.ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)
    title = db.Column(db.String(180), nullable=False)
    category = db.Column(db.String(80), nullable=False, default="DSA Coding")
    interview_type = db.Column(
        db.Enum("technical", "behavioral", "system_design", "resume_based", "mixed", name="interview_type_enum"),
        nullable=False,
        default="technical",
    )
    difficulty = db.Column(db.String(40), nullable=False, default="Medium")
    status = db.Column(
        db.Enum("in_progress", "completed", "abandoned", name="interview_status_enum"),
        nullable=False,
        default="in_progress",
    )
    total_questions = db.Column(db.SmallInteger, nullable=False, default=5)
    duration_mins = db.Column(db.SmallInteger, nullable=False, default=30)
    overall_score = db.Column(db.Numeric(5, 2), nullable=True)
    summary_json = db.Column(db.JSON, nullable=True)
    started_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    completed_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship("User", back_populates="interview_sessions")
    resume = db.relationship("Resume", back_populates="interview_sessions")
    questions = db.relationship(
        "InterviewQuestion",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="InterviewQuestion.question_order",
    )
    result = db.relationship(
        "InterviewResult",
        back_populates="session",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def to_summary_dict(self) -> dict:
        status_label = {
            "in_progress": "In Progress",
            "completed": "Completed",
            "abandoned": "Abandoned",
        }.get(self.status, self.status)
        score_val = round(float(self.overall_score)) if self.overall_score is not None else 0
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "interview_type": self.interview_type,
            "difficulty": self.difficulty,
            "score": score_val,
            "duration_mins": self.duration_mins,
            "status": status_label,
            "raw_status": self.status,
            "total_questions": self.total_questions,
            "conducted_at": self.started_at.strftime("%b %d, %Y") if self.started_at else "Just now",
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


class InterviewQuestion(db.Model):
    """Individual question generated within an interview session."""

    __tablename__ = "interview_questions"
    __table_args__ = (
        db.UniqueConstraint("session_id", "question_order", name="uq_questions_session_order"),
    )

    id = db.Column(PK_BIGINT, primary_key=True, autoincrement=True)
    session_id = db.Column(
        PK_BIGINT, db.ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_order = db.Column(db.SmallInteger, nullable=False)
    topic = db.Column(db.String(120), nullable=False, default="General")
    difficulty = db.Column(db.String(40), nullable=False, default="Medium")
    question_text = db.Column(db.Text, nullable=False)
    expected_rubric_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    session = db.relationship("InterviewSession", back_populates="questions")
    answer = db.relationship(
        "InterviewAnswer", back_populates="question", uselist=False, cascade="all, delete-orphan"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "session_id": self.session_id,
            "question_order": self.question_order,
            "topic": self.topic,
            "difficulty": self.difficulty,
            "question_text": self.question_text,
            "expected_rubric": self.expected_rubric_json or {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class InterviewAnswer(db.Model):
    """Candidate response and Gemini rubric evaluation for a question."""

    __tablename__ = "interview_answers"

    id = db.Column(PK_BIGINT, primary_key=True, autoincrement=True)
    question_id = db.Column(
        PK_BIGINT, db.ForeignKey("interview_questions.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    answer_text = db.Column(LONG_TEXT, nullable=False)
    time_taken_sec = db.Column(db.Integer, nullable=False, default=0)
    score = db.Column(db.Numeric(5, 2), nullable=True)
    subscores_json = db.Column(db.JSON, nullable=True)
    strengths_json = db.Column(db.JSON, nullable=True)
    improvements_json = db.Column(db.JSON, nullable=True)
    ideal_answer = db.Column(db.Text, nullable=True)
    ai_feedback = db.Column(db.Text, nullable=True)
    evaluated_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    question = db.relationship("InterviewQuestion", back_populates="answer")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "question_id": self.question_id,
            "answer_text": self.answer_text,
            "time_taken_sec": self.time_taken_sec,
            "score": float(self.score) if self.score is not None else None,
            "subscores": self.subscores_json or {},
            "strengths": self.strengths_json or [],
            "improvements": self.improvements_json or [],
            "ideal_answer": self.ideal_answer,
            "ai_feedback": self.ai_feedback,
            "evaluated_at": self.evaluated_at.isoformat() if self.evaluated_at else None,
        }


class InterviewResult(db.Model):
    """Final aggregated interview scorecard and actionable recommendations."""

    __tablename__ = "interview_results"

    id = db.Column(PK_BIGINT, primary_key=True, autoincrement=True)
    session_id = db.Column(
        PK_BIGINT, db.ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    user_id = db.Column(PK_BIGINT, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    overall_score = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    technical_score = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    communication_score = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    problem_solving_score = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    confidence_score = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    verdict = db.Column(db.String(60), nullable=False, default="Needs Practice")
    strengths_json = db.Column(db.JSON, nullable=True)
    weaknesses_json = db.Column(db.JSON, nullable=True)
    recommendations_json = db.Column(db.JSON, nullable=True)
    summary_text = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    session = db.relationship("InterviewSession", back_populates="result")
    user = db.relationship("User", back_populates="interview_results")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "session_id": self.session_id,
            "user_id": self.user_id,
            "overall_score": float(self.overall_score),
            "technical_score": float(self.technical_score),
            "communication_score": float(self.communication_score),
            "problem_solving_score": float(self.problem_solving_score),
            "confidence_score": float(self.confidence_score),
            "verdict": self.verdict,
            "strengths": self.strengths_json or [],
            "weaknesses": self.weaknesses_json or [],
            "recommendations": self.recommendations_json or [],
            "summary_text": self.summary_text,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
