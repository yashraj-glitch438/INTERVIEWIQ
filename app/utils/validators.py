"""Input validation helpers."""

from __future__ import annotations

import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LETTER_RE = re.compile(r"[A-Za-z]")
DIGIT_RE = re.compile(r"\d")


def is_valid_email(email: str) -> bool:
    cleaned = (email or "").strip()
    return len(cleaned) <= 255 and bool(EMAIL_RE.match(cleaned))


def validate_password_strength(password: str) -> tuple[bool, str | None]:
    """Enforce baseline password length and character diversity."""
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if len(password) > 128:
        return False, "Password must be 128 characters or fewer."
    if not LETTER_RE.search(password) or not DIGIT_RE.search(password):
        return False, "Password must include at least one letter and one number."
    return True, None
