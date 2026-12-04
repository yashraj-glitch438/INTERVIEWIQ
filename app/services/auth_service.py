"""Authentication and user onboarding service."""

from __future__ import annotations

from datetime import datetime, timezone

from app.extensions import db
from app.models import InterviewSession, SkillMetric, StudyMilestone, User


def register_student(
    *,
    full_name: str,
    email: str,
    password: str,
    target_role: str = "Software Engineer",
    experience_level: str = "Student / New Grad",
    university: str = "",
) -> User:
    """Create a new student account and seed starter interview activity."""
    normalized_email = email.strip().lower()
    user = User(
        full_name=full_name.strip(),
        email=normalized_email,
        target_role=target_role.strip() or "Software Engineer",
        experience_level=experience_level.strip() or "Student / New Grad",
        university=university.strip(),
        readiness_score=76,
        streak_days=1,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.flush()

    seed_starter_activity(user.id, starter=True)
    db.session.commit()
    return user


def authenticate_student(email: str, password: str) -> User | None:
    """Validate credentials and return the User if active and valid."""
    normalized_email = (email or "").strip().lower()
    user = User.query.filter_by(email=normalized_email, is_active=True).first()
    if user is None or not user.check_password(password):
        return None
    return user


def update_student_profile(
    user: User,
    *,
    full_name: str,
    target_role: str,
    experience_level: str,
    university: str,
) -> User:
    """Update editable profile metadata for an authenticated student."""
    user.full_name = full_name.strip()[:120]
    user.target_role = (target_role.strip() or "Software Engineer")[:120]
    user.experience_level = (experience_level.strip() or "Student / New Grad")[:80]
    user.university = university.strip()[:160]
    db.session.commit()
    return user


def change_student_password(user: User, *, current_password: str, new_password: str) -> bool:
    """Verify current password and persist a new salted password hash."""
    if not user.check_password(current_password):
        return False
    user.set_password(new_password)
    db.session.commit()
    return True


def seed_starter_activity(user_id: int, starter: bool = True) -> None:
    """Populate initial mock sessions, skills, and milestones for a new or demo account."""
    now = datetime.now(timezone.utc)

    if starter:
        sessions = [
            ("Behavioral & Leadership Intro", "Behavioral", "behavioral", "Beginner", 78, 20, "completed"),
            ("Arrays & Hash Maps Warmup", "DSA Coding", "technical", "Easy", 74, 25, "completed"),
        ]
        milestones = [
            ("Complete first System Design mock", "Architecture", "Due in 2 days", False),
            ("Practice 5 STAR behavioral stories", "Communication", "Due in 4 days", False),
            ("Solve 3 Medium Sliding Window problems", "DSA Coding", "This week", False),
        ]
    else:
        sessions = [
            ("Distributed Cache Design", "System Design", "system_design", "Medium", 88, 42, "completed"),
            ("Dynamic Programming & Graphs", "DSA Coding", "technical", "Hard", 82, 45, "completed"),
            ("Conflict Resolution & Ownership", "Behavioral", "behavioral", "Medium", 91, 25, "completed"),
            ("REST vs GraphQL API Tradeoffs", "Backend", "technical", "Medium", 79, 30, "completed"),
            ("React State & Rendering Perf", "Frontend", "technical", "Medium", 85, 35, "completed"),
        ]
        milestones = [
            ("Complete Mock FAANG Coding Round", "DSA Coding", "Today, 6:00 PM", False),
            ("Review System Design Rate Limiter feedback", "System Design", "Tomorrow", False),
            ("Polish 60-second elevator pitch", "Behavioral", "Completed", True),
            ("Practice SQL Query Optimization set", "Database", "Friday", False),
        ]

    for title, category, interview_type, difficulty, score, duration_mins, status in sessions:
        db.session.add(
            InterviewSession(
                user_id=user_id,
                title=title,
                category=category,
                interview_type=interview_type,
                difficulty=difficulty,
                overall_score=score,
                duration_mins=duration_mins,
                status=status,
                started_at=now,
                completed_at=now if status == "completed" else None,
            )
        )

    for title, track, due_label, completed in milestones:
        db.session.add(
            StudyMilestone(
                user_id=user_id,
                title=title,
                track=track,
                due_label=due_label,
                is_completed=completed,
                completed_at=now if completed else None,
            )
        )

    default_skills = [
        ("DSA Coding", "Technical", 78),
        ("System Design", "Architecture", 72),
        ("Behavioral", "Communication", 84),
        ("Backend / APIs", "Technical", 76),
        ("Problem Solving", "Core", 80),
    ]
    for skill_name, category, score in default_skills:
        db.session.add(
            SkillMetric(
                user_id=user_id,
                skill_name=skill_name,
                category=category,
                avg_score=score,
                attempts_count=1,
                last_practiced_at=now,
            )
        )
