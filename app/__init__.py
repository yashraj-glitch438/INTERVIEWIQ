"""Flask application factory for INTERVIEWIQ."""

from __future__ import annotations

import os
from pathlib import Path

import click
from flask import Flask, jsonify, redirect, request
from flask_login import login_url
from sqlalchemy import inspect, text

from app.blueprints.auth import auth_bp
from app.blueprints.dashboard import dashboard_bp
from app.blueprints.interview import interview_bp
from app.blueprints.main import main_bp
from app.blueprints.resume import resume_bp
from app.config import CONFIG_MAP
from app.extensions import csrf, db, limiter, login_manager, migrate
from app.models import User
from app.services.auth_service import seed_starter_activity
from app.utils.responses import error_response


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    env_name = config_name or os.getenv("FLASK_ENV", "development").lower()
    config_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])

    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
        instance_relative_config=True,
    )
    app.config.from_object(config_cls)

    if hasattr(config_cls, "validate"):
        config_cls.validate()

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    _init_extensions(app)
    _register_blueprints(app)
    _register_error_handlers(app)
    _register_cli_commands(app)

    return app


def _init_extensions(app: Flask) -> None:
    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    limiter.init_app(app)

    login_manager.init_app(app)
    login_manager.login_view = "auth.login_page"
    login_manager.session_protection = "strong"

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    @login_manager.unauthorized_handler
    def handle_unauthorized():
        if request.path.startswith("/api/"):
            return error_response("Authentication required", 401)
        return redirect(login_url(login_manager.login_view or "auth.login_page", next_url=request.url))


def _register_blueprints(app: Flask) -> None:
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(interview_bp)
    app.register_blueprint(resume_bp)


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(400)
    def bad_request(err):
        if request.path.startswith("/api/"):
            return error_response(getattr(err, "description", "Bad request"), 400)
        return err

    @app.errorhandler(404)
    def not_found(err):
        if request.path.startswith("/api/"):
            return error_response("Endpoint not found", 404)
        return err

    @app.errorhandler(413)
    def payload_too_large(_err):
        max_mb = app.config.get("MAX_UPLOAD_MB", 5)
        if request.path.startswith("/api/"):
            return error_response(f"File exceeds maximum allowed size ({max_mb} MB).", 413)
        return jsonify({"error": "Payload too large"}), 413

    @app.errorhandler(429)
    def rate_limited(_err):
        if request.path.startswith("/api/"):
            return error_response("Too many requests. Please wait a moment and try again.", 429)
        return jsonify({"error": "Rate limit exceeded"}), 429

    @app.errorhandler(500)
    def server_error(err):
        if request.path.startswith("/api/"):
            return error_response("Internal server error", 500)
        return err


def _register_cli_commands(app: Flask) -> None:
    @app.cli.command("check-db")
    def check_db_command() -> None:
        """Verify MySQL/database connectivity."""
        try:
            db.session.execute(text("SELECT 1"))
            click.echo("Database connection OK.")
        except Exception as exc:
            click.echo(f"Database connection failed: {exc}", err=True)
            raise SystemExit(1)

    @app.cli.command("init-db")
    def init_db_command() -> None:
        """Create database tables from SQLAlchemy models."""
        db.create_all()
        click.echo("Database tables initialized successfully.")

    @app.cli.command("db-status")
    def db_status_command() -> None:
        """Inspect active database dialect, tables, and row counts."""
        dialect = db.engine.dialect.name
        inspector = inspect(db.engine)
        tables = sorted(inspector.get_table_names())
        click.echo(f"Dialect: {dialect} ({len(tables)} tables)")
        for tbl in tables:
            count = db.session.execute(text(f"SELECT COUNT(*) FROM {tbl}")).scalar_one()
            click.echo(f"  {tbl}: {count} rows")

    @app.cli.command("seed-demo")
    def seed_demo_command() -> None:
        """Seed an optional demo student account using DEMO_USER_EMAIL & DEMO_USER_PASSWORD env vars."""
        email = os.getenv("DEMO_USER_EMAIL", "").strip().lower()
        password = os.getenv("DEMO_USER_PASSWORD", "").strip()
        if not email or not password or password.startswith("replace-with-"):
            click.echo(
                "Set DEMO_USER_EMAIL and a real DEMO_USER_PASSWORD in .env before running seed-demo.",
                err=True,
            )
            raise SystemExit(1)

        existing = User.query.filter_by(email=email).first()
        if existing is not None:
            click.echo(f"Demo user '{email}' already exists.")
            return

        user = User(
            full_name="Alex Chen",
            email=email,
            target_role="Full-Stack Engineer",
            experience_level="Final Year CS Student",
            university="State Technical University",
            readiness_score=84,
            streak_days=9,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
        seed_starter_activity(user.id, starter=False)
        db.session.commit()
        click.echo(f"Seeded demo user '{email}' successfully.")
