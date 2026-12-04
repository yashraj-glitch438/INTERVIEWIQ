"""Dashboard analytics, skill aggregation, and milestone management service."""

from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db
from app.models import InterviewSession, SkillMetric, StudyMilestone, User


def get_dashboard_overview(user: User) -> dict:
    """Aggregate KPIs, skill metrics, session history, and study milestones for a user."""
    sessions = (
        InterviewSession.query.filter_by(user_id=user.id)
        .order_by(InterviewSession.id.desc())
        .all()
    )
    milestones = (
        StudyMilestone.query.filter_by(user_id=user.id)
        .order_by(StudyMilestone.is_completed.asc(), StudyMilestone.id.asc())
        .all()
    )
    stored_skills = SkillMetric.query.filter_by(user_id=user.id).all()

    session_list = [s.to_summary_dict() for s in sessions]
    goal_list = [m.to_dict() for m in milestones]

    total_interviews = len(session_list)
    total_minutes = sum(s["duration_mins"] for s in session_list)
    scored_sessions = [s["score"] for s in session_list if s["score"] > 0]
    avg_score = round(sum(scored_sessions) / len(scored_sessions)) if scored_sessions else 0

    category_alias = {
        "Backend": "Backend / APIs",
        "Frontend": "Problem Solving",
    }
    category_buckets: dict[str, list[int]] = {}
    for item in session_list:
        if item["score"] > 0:
            bucket = category_alias.get(item["category"], item["category"])
            category_buckets.setdefault(bucket, []).append(item["score"])

    if stored_skills:
        skills = []
        for metric in stored_skills:
            scores = category_buckets.get(metric.skill_name)
            val = round(sum(scores) / len(scores)) if scores else round(float(metric.avg_score))
            skills.append({"name": metric.skill_name, "score": val})
    else:
        default_skills = [
            ("DSA Coding", 78),
            ("System Design", 72),
            ("Behavioral", 84),
            ("Backend / APIs", 76),
            ("Problem Solving", 80),
        ]
        skills = [
            {
                "name": name,
                "score": round(sum(category_buckets[name]) / len(category_buckets[name]))
                if name in category_buckets
                else fallback,
            }
            for name, fallback in default_skills
        ]

    readiness = max(user.readiness_score, avg_score) if total_interviews else user.readiness_score

    return {
        "user": user.to_dict(),
        "stats": {
            "readiness_score": readiness,
            "total_interviews": total_interviews,
            "avg_score": avg_score,
            "practice_hours": round(total_minutes / 60, 1),
            "streak_days": user.streak_days,
        },
        "skills": skills,
        "recent_sessions": session_list,
        "goals": goal_list,
    }


def toggle_milestone(user_id: int, milestone_id: int) -> bool | None:
    """Toggle a user's study milestone completion flag."""
    milestone = StudyMilestone.query.filter_by(id=milestone_id, user_id=user_id).first()
    if milestone is None:
        return None
    milestone.is_completed = not milestone.is_completed
    milestone.completed_at = datetime.now(timezone.utc) if milestone.is_completed else None
    db.session.commit()
    return milestone.is_completed


def create_milestone(
    user_id: int,
    *,
    title: str,
    track: str = "General",
    due_label: str = "This week",
) -> dict:
    """Create a new personal study milestone for the student."""
    milestone = StudyMilestone(
        user_id=user_id,
        title=title.strip(),
        track=track.strip() or "General",
        due_label=due_label.strip() or "This week",
        is_completed=False,
    )
    db.session.add(milestone)
    db.session.commit()
    return milestone.to_dict()


def delete_milestone(user_id: int, milestone_id: int) -> bool:
    """Delete a study milestone owned by the given user."""
    milestone = StudyMilestone.query.filter_by(id=milestone_id, user_id=user_id).first()
    if milestone is None:
        return False
    db.session.delete(milestone)
    db.session.commit()
    return True


def create_quick_practice_session(
    user: User,
    *,
    title: str,
    category: str,
    difficulty: str,
) -> dict:
    """Create a quick-practice interview session and update the user's streak."""
    category_map = {
        "Behavioral": "behavioral",
        "System Design": "system_design",
    }
    interview_type = category_map.get(category, "technical")
    base_scores = {"Easy": 86, "Beginner": 85, "Medium": 81, "Hard": 77}
    duration = {"Easy": 25, "Beginner": 20, "Medium": 35, "Hard": 45}.get(difficulty, 30)
    score = base_scores.get(difficulty, 80)

    session = InterviewSession(
        user_id=user.id,
        title=title.strip(),
        category=category.strip(),
        interview_type=interview_type,
        difficulty=difficulty.strip(),
        overall_score=score,
        duration_mins=duration,
        status="in_progress",
    )
    db.session.add(session)

    if user.streak_days < 30:
        user.streak_days += 1

    db.session.commit()
    return session.to_summary_dict()
