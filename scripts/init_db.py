"""Database initialization and verification script for INTERVIEWIQ.

Supports both:
- Direct MySQL 8.0+ initialization via PyMySQL + schema.sql (--mode mysql-sql)
- SQLAlchemy ORM initialization across MySQL or SQLite (--mode orm)
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import inspect, text

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

load_dotenv(ROOT_DIR / ".env")


REQUIRED_TABLES = [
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


def apply_mysql_schema_sql(schema_path: Path) -> None:
    """Connect to MySQL server via PyMySQL and execute statements from schema.sql."""
    import pymysql

    host = (os.getenv("DB_HOST") or "127.0.0.1").strip()
    port = int((os.getenv("DB_PORT") or "3306").strip())
    user = (os.getenv("DB_USER") or "interviewiq_user").strip()
    password = os.getenv("DB_PASSWORD") or ""
    db_name = (os.getenv("DB_NAME") or "interviewiq").strip()

    raw_sql = schema_path.read_text(encoding="utf-8")
    statements = []
    current_lines: list[str] = []
    for line in raw_sql.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        current_lines.append(line)
        if stripped.endswith(";"):
            stmt = "\n".join(current_lines).rstrip(";").strip()
            if stmt:
                statements.append(stmt)
            current_lines = []

    conn = pymysql.connect(host=host, port=port, user=user, password=password, charset="utf8mb4")
    try:
        with conn.cursor() as cursor:
            for stmt in statements:
                # Honor custom DB_NAME if overridden in .env
                stmt_adjusted = stmt.replace("CREATE DATABASE IF NOT EXISTS interviewiq", f"CREATE DATABASE IF NOT EXISTS `{db_name}`")
                stmt_adjusted = stmt_adjusted.replace("USE interviewiq", f"USE `{db_name}`")
                cursor.execute(stmt_adjusted)
        conn.commit()
    finally:
        conn.close()


def init_with_sqlalchemy(seed_demo: bool = False) -> list[str]:
    """Create all ORM tables via SQLAlchemy and return verified table names."""
    from app import create_app
    from app.extensions import db
    from app.models import User
    from app.services.auth_service import seed_starter_activity

    app = create_app()
    with app.app_context():
        db.create_all()
        if seed_demo:
            email = os.getenv("DEMO_USER_EMAIL", "").strip().lower()
            password = os.getenv("DEMO_USER_PASSWORD", "").strip()
            if email and password and not password.startswith("replace-with-"):
                if User.query.filter_by(email=email).first() is None:
                    demo = User(
                        full_name="Alex Chen",
                        email=email,
                        target_role="Full-Stack Engineer",
                        experience_level="Final Year CS Student",
                        university="State Technical University",
                        readiness_score=84,
                        streak_days=9,
                    )
                    demo.set_password(password)
                    db.session.add(demo)
                    db.session.flush()
                    seed_starter_activity(demo.id, starter=False)
                    db.session.commit()

        inspector = inspect(db.engine)
        tables = sorted(inspector.get_table_names())
        db.session.execute(text("SELECT 1"))
        return tables


def verify_tables() -> tuple[str, dict[str, int]]:
    """Inspect active database dialect and return table row counts."""
    from app import create_app
    from app.extensions import db

    app = create_app()
    with app.app_context():
        dialect = db.engine.dialect.name
        inspector = inspect(db.engine)
        existing = set(inspector.get_table_names())
        counts: dict[str, int] = {}
        for tbl in REQUIRED_TABLES:
            if tbl in existing:
                row_count = db.session.execute(text(f"SELECT COUNT(*) FROM {tbl}")).scalar_one()
                counts[tbl] = int(row_count)
            else:
                counts[tbl] = -1
        return dialect, counts


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize INTERVIEWIQ MySQL/SQLAlchemy database.")
    parser.add_argument(
        "--mode",
        choices=["orm", "mysql-sql"],
        default="orm",
        help="Initialization strategy: 'orm' (SQLAlchemy create_all) or 'mysql-sql' (execute schema.sql via PyMySQL).",
    )
    parser.add_argument("--seed-demo", action="store_true", help="Seed optional demo user from .env.")
    parser.add_argument("--verify-only", action="store_true", help="Only inspect and report table status.")
    args = parser.parse_args()

    if not args.verify_only:
        if args.mode == "mysql-sql":
            schema_file = ROOT_DIR / "schema.sql"
            apply_mysql_schema_sql(schema_file)
            print(f"Applied MySQL schema from {schema_file}")
            if args.seed_demo:
                init_with_sqlalchemy(seed_demo=True)
        else:
            tables = init_with_sqlalchemy(seed_demo=args.seed_demo)
            print(f"Initialized {len(tables)} tables via SQLAlchemy ORM.")

    dialect, counts = verify_tables()
    print(f"Active database dialect: {dialect}")
    missing = [name for name, count in counts.items() if count < 0]
    for name, count in counts.items():
        status = f"{count} rows" if count >= 0 else "MISSING"
        print(f"  - {name}: {status}")

    if missing:
        print(f"ERROR: Missing required tables: {', '.join(missing)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
