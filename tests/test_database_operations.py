"""Comprehensive database tests for all INTERVIEWIQ tables, MySQL DDL, and init scripts."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import event, inspect
from sqlalchemy.dialects import mysql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateTable

from app import create_app
from app.extensions import db
from app.models import (
    InterviewAnswer,
    InterviewQuestion,
    InterviewResult,
    InterviewSession,
    Resume,
    ResumeDetail,
    SkillMetric,
    StudyMilestone,
    User,
)

ROOT_DIR = Path(__file__).resolve().parent.parent


@pytest.fixture()
def db_app():
    app = create_app("testing")
    with app.app_context():
        # Enable SQLite foreign key enforcement so ON DELETE CASCADE / SET NULL behave like MySQL InnoDB
        @event.listens_for(db.engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


def test_schema_sql_and_mysql_ddl_compilation(db_app):
    schema_text = (ROOT_DIR / "schema.sql").read_text(encoding="utf-8")
    expected_tables = [
        "users",
        "resumes",
        "resume_details",
        "interview_sessions",
        "interview_questions",
        "interview_answers",
        "interview_results",
        "skill_metrics",
        "study_milestones",
    ]
    for tbl in expected_tables:
        assert f"CREATE TABLE IF NOT EXISTS {tbl}" in schema_text
        assert tbl in inspect(db.engine).get_table_names()

    mysql_dialect = mysql.dialect()
    for table in db.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=mysql_dialect))
        assert "CREATE TABLE" in ddl
        assert table.name in ddl


def test_full_crud_relationships_and_cascades(db_app):
    # 1. Users CRUD
    user = User(
        full_name="Rohan Verma",
        email="rohan@example.edu",
        target_role="Backend Engineer",
        experience_level="Final Year / New Grad",
        university="IIT Delhi",
    )
    user.set_password("StrongPass2026!")
    db.session.add(user)
    db.session.commit()

    assert User.query.filter_by(email="rohan@example.edu").one().id == user.id

    # Unique email constraint
    dup_user = User(full_name="Dup", email="rohan@example.edu")
    dup_user.set_password("StrongPass2026!")
    db.session.add(dup_user)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()

    # 2. Resumes & Resume Details CRUD
    resume = Resume(
        user_id=user.id,
        original_filename="rohan_resume.pdf",
        stored_filename="uuid-rohan-resume.pdf",
        mime_type="application/pdf",
        file_size_bytes=124500,
        extracted_text="Python Flask MySQL Docker REST APIs",
        target_role="Backend Engineer",
        ats_score=86,
        parsed_skills_json=["Python", "Flask", "MySQL", "Docker"],
    )
    db.session.add(resume)
    db.session.flush()

    detail = ResumeDetail(
        resume_id=resume.id,
        user_id=user.id,
        candidate_name="Rohan Verma",
        candidate_email="rohan@example.edu",
        phone="+91-90000-00000",
        summary_text="Backend engineer focused on scalable Python/Flask microservices.",
        education_json=[{"degree": "B.Tech CS", "school": "IIT Delhi", "year": 2026}],
        experience_json=[{"role": "SWE Intern", "company": "CloudScale"}],
        projects_json=[{"name": "INTERVIEWIQ", "stack": ["Flask", "MySQL"]}],
        skills_json=["Python", "Flask", "MySQL"],
        certifications_json=["AWS Cloud Practitioner"],
        ats_score=86,
        matched_keywords_json=["Python", "Flask", "MySQL"],
        missing_keywords_json=["Kubernetes"],
        improvement_suggestions_json=["Quantify API p95 latency gains."],
    )
    db.session.add(detail)
    db.session.commit()

    assert resume.details.candidate_name == "Rohan Verma"
    assert detail.to_dict()["missing_keywords"] == ["Kubernetes"]

    # 3. Interviews, Questions, Answers, Interview Results CRUD
    session = InterviewSession(
        user_id=user.id,
        resume_id=resume.id,
        title="Backend Architecture & SQL Round",
        category="Backend",
        interview_type="resume_based",
        difficulty="Medium",
        total_questions=2,
        duration_mins=30,
        status="in_progress",
    )
    db.session.add(session)
    db.session.flush()

    q1 = InterviewQuestion(
        session_id=session.id,
        question_order=1,
        topic="MySQL Indexing",
        difficulty="Medium",
        question_text="How do composite B-Tree indexes work in MySQL InnoDB?",
        expected_rubric_json={"key_points": ["leftmost prefix", "cardinality", "covering index"]},
    )
    db.session.add(q1)
    db.session.commit()

    session_id = session.id
    user_id = user.id
    resume_id = resume.id

    # Unique (session_id, question_order) check
    q_dup = InterviewQuestion(
        session_id=session_id,
        question_order=1,
        topic="Duplicate",
        question_text="Should fail unique constraint",
    )
    db.session.add(q_dup)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()

    # Re-fetch persisted entities after rollback
    user = db.session.get(User, user_id)
    resume = db.session.get(Resume, resume_id)
    session = db.session.get(InterviewSession, session_id)
    q1 = InterviewQuestion.query.filter_by(session_id=session.id, question_order=1).one()

    a1 = InterviewAnswer(
        question_id=q1.id,
        answer_text="Composite indexes follow leftmost prefix matching and reduce disk I/O.",
        time_taken_sec=95,
        score=88.5,
        subscores_json={"technical_accuracy": 90, "clarity": 87},
        strengths_json=["Accurate leftmost-prefix explanation"],
        improvements_json=["Mention covering index optimization"],
        ideal_answer="Explain B-Tree leftmost prefix, selectivity, and covering indexes.",
        ai_feedback="Strong foundational answer.",
    )
    db.session.add(a1)

    result = InterviewResult(
        session_id=session.id,
        user_id=user.id,
        overall_score=88.5,
        technical_score=90.0,
        communication_score=87.0,
        problem_solving_score=88.0,
        confidence_score=89.0,
        verdict="Strong Hire",
        strengths_json=["Deep MySQL indexing clarity"],
        weaknesses_json=["Add query plan EXPLAIN examples"],
        recommendations_json=["Practice InnoDB lock contention scenarios"],
        summary_text="Well-structured technical round.",
    )
    session.status = "completed"
    session.overall_score = 88.5
    db.session.add(result)

    metric = SkillMetric(user_id=user.id, skill_name="MySQL", category="Database", avg_score=88.5, attempts_count=1)
    goal = StudyMilestone(user_id=user.id, title="Review EXPLAIN ANALYZE", track="Database")
    db.session.add_all([metric, goal])
    db.session.commit()

    assert session.result.verdict == "Strong Hire"
    assert q1.answer.score == 88.5
    assert result.to_dict()["overall_score"] == 88.5

    # Deleting Resume sets session.resume_id to NULL and cascades ResumeDetail
    db.session.delete(resume)
    db.session.commit()
    db.session.refresh(session)
    assert session.resume_id is None
    assert ResumeDetail.query.count() == 0

    # Deleting User cascades across sessions, questions, answers, results, metrics, milestones
    db.session.delete(user)
    db.session.commit()
    assert User.query.count() == 0
    assert InterviewSession.query.count() == 0
    assert InterviewQuestion.query.count() == 0
    assert InterviewAnswer.query.count() == 0
    assert InterviewResult.query.count() == 0
    assert SkillMetric.query.count() == 0
    assert StudyMilestone.query.count() == 0


def test_flask_db_cli_commands(db_app):
    runner = db_app.test_cli_runner()

    check_res = runner.invoke(args=["check-db"])
    assert check_res.exit_code == 0
    assert "Database connection OK." in check_res.output

    status_res = runner.invoke(args=["db-status"])
    assert status_res.exit_code == 0
    assert "interview_results" in status_res.output
    assert "resume_details" in status_res.output
