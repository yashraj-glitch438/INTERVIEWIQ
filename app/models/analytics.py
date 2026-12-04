"""Analytics and study milestone models."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.dialects.mysql import BIGINT as MySQLBigInt

from app.extensions import db

PK_BIGINT = MySQLBigInt(unsigned=True).with_variant(db.Integer, "sqlite")


class SkillMetric(db.Model):
    """Aggregated user performance per skill/category."""

    __tablename__ = "skill_metrics"
    __table_args__ = (db.UniqueConstraint("user_id", "skill_name", name="uq_skill_metrics_user_skill"),)

    id = db.Column(PK_BIGINT, primary_key=True, autoincrement=True)
    user_id = db.Column(PK_BIGINT, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    skill_name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(80), nullable=False, default="Technical")
    avg_score = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    attempts_count = db.Column(db.Integer, nullable=False, default=0)
    last_practiced_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship("User", back_populates="skill_metrics")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.skill_name,
            "category": self.category,
            "score": round(float(self.avg_score)),
            "attempts_count": self.attempts_count,
            "last_practiced_at": self.last_practiced_at.isoformat() if self.last_practiced_at else None,
        }


class StudyMilestone(db.Model):
    """Actionable preparation goals displayed on the student dashboard."""

    __tablename__ = "study_milestones"

    id = db.Column(PK_BIGINT, primary_key=True, autoincrement=True)
    user_id = db.Column(PK_BIGINT, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    track = db.Column(db.String(80), nullable=False, default="General")
    due_label = db.Column(db.String(80), nullable=False, default="This week")
    due_date = db.Column(db.Date, nullable=True)
    is_completed = db.Column(db.Boolean, nullable=False, default=False)
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    user = db.relationship("User", back_populates="milestones")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "track": self.track,
            "due_label": self.due_label,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "completed": bool(self.is_completed),
        }
