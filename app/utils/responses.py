"""Standardized JSON response helpers."""

from __future__ import annotations

from typing import Any

from flask import Response, jsonify


def success_response(data: dict[str, Any], status: int = 200) -> tuple[Response, int]:
    """Return a JSON success payload with explicit HTTP status."""
    return jsonify(data), status


def error_response(message: str, status: int = 400, details: dict[str, Any] | None = None) -> tuple[Response, int]:
    """Return a consistent JSON error payload."""
    payload: dict[str, Any] = {"error": message}
    if details:
        payload["details"] = details
    return jsonify(payload), status
