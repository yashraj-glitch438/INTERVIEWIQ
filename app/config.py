"""Application configuration classes for INTERVIEWIQ."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def build_database_uri() -> str:
    """Build SQLAlchemy database URI from DATABASE_URL or DB_* environment vars."""
    explicit_url = (os.getenv("DATABASE_URL") or "").strip()
    if explicit_url:
        # Resolve relative SQLite paths (e.g. sqlite:///instance/interviewiq_dev.db) cleanly from BASE_DIR
        if explicit_url.startswith("sqlite:///") and not explicit_url.startswith("sqlite:////") and ":memory:" not in explicit_url:
            rel_path = explicit_url[len("sqlite:///"):]
            abs_path = (BASE_DIR / rel_path).resolve()
            abs_path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{abs_path.as_posix()}"
        return explicit_url

    host = (os.getenv("DB_HOST") or "127.0.0.1").strip()
    port = (os.getenv("DB_PORT") or "3306").strip()
    name = (os.getenv("DB_NAME") or "interviewiq").strip()
    user = (os.getenv("DB_USER") or "interviewiq_user").strip()
    password = os.getenv("DB_PASSWORD") or ""

    encoded_user = quote_plus(user)
    encoded_password = quote_plus(password)
    auth = f"{encoded_user}:{encoded_password}" if password else encoded_user
    return f"mysql+pymysql://{auth}@{host}:{port}/{name}?charset=utf8mb4"


class BaseConfig:
    """Shared defaults across all environments."""

    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)

    SQLALCHEMY_DATABASE_URI = build_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = (
        {"pool_pre_ping": True, "pool_recycle": 280}
        if not SQLALCHEMY_DATABASE_URI.startswith("sqlite")
        else {}
    )

    # Session & Cookie Security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _as_bool(os.getenv("SESSION_COOKIE_SECURE"), False)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"

    # Gemini AI Configuration (no hardcoded keys)
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip() or None
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    # Upload Configuration
    MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB") or "5")
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024
    UPLOAD_FOLDER = str(BASE_DIR / "uploads" / "resumes")
    ALLOWED_RESUME_EXTENSIONS = {"pdf", "docx"}

    # Rate Limiting
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI") or "memory://"


class DevelopmentConfig(BaseConfig):
    """Local development settings."""

    DEBUG = True


class TestingConfig(BaseConfig):
    """Isolated test settings."""

    TESTING = True
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URL") or "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}


class ProductionConfig(BaseConfig):
    """Hardened production settings."""

    DEBUG = False
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True

    @classmethod
    def validate(cls) -> None:
        secret = (os.getenv("SECRET_KEY") or "").strip()
        if not secret or secret.startswith("replace-with-"):
            raise RuntimeError("A strong SECRET_KEY environment variable must be set in production.")


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
