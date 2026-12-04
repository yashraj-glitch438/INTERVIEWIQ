"""Centralized Google Gemini API client wrapper."""

from __future__ import annotations

import json
import re
from typing import Any

from flask import current_app


class GeminiNotConfiguredError(RuntimeError):
    """Raised when GEMINI_API_KEY is missing or uses a placeholder value."""


class GeminiServiceError(RuntimeError):
    """Raised when the upstream Gemini API request fails or returns invalid output."""


_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _is_valid_api_key(api_key: str | None) -> bool:
    if not api_key:
        return False
    cleaned = api_key.strip()
    if not cleaned or cleaned.startswith("replace-with-"):
        return False
    return True


class GeminiClient:
    """Thin wrapper around google-genai with configuration checks and structured JSON helpers."""

    def __init__(self, api_key: str | None = None, model_name: str = "gemini-2.5-flash") -> None:
        self.api_key = (api_key or "").strip() or None
        self.model_name = (model_name or "gemini-2.5-flash").strip()

    @classmethod
    def from_app_config(cls) -> "GeminiClient":
        return cls(
            api_key=current_app.config.get("GEMINI_API_KEY"),
            model_name=current_app.config.get("GEMINI_MODEL", "gemini-2.5-flash"),
        )

    def is_configured(self) -> bool:
        return _is_valid_api_key(self.api_key)

    def ensure_configured(self) -> None:
        if not self.is_configured():
            raise GeminiNotConfiguredError(
                "Gemini AI is not configured. Set a valid GEMINI_API_KEY in your .env file and restart the server."
            )

    def generate_json(
        self,
        prompt: str,
        *,
        system_instruction: str | None = None,
        response_schema: Any = None,
        temperature: float = 0.4,
    ) -> dict[str, Any]:
        """Generate structured JSON from Gemini using the server-side API key."""
        self.ensure_configured()

        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise GeminiServiceError("google-genai SDK is not installed on the server.") from exc

        config_kwargs: dict[str, Any] = {
            "response_mime_type": "application/json",
            "temperature": temperature,
        }
        if system_instruction:
            config_kwargs["system_instruction"] = system_instruction
        if response_schema is not None:
            config_kwargs["response_schema"] = response_schema

        try:
            client = genai.Client(api_key=self.api_key)
            response = client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=types.GenerateContentConfig(**config_kwargs),
            )
        except Exception as exc:
            raise GeminiServiceError(f"Gemini AI request failed: {exc}") from exc

        raw_text = (getattr(response, "text", None) or "").strip()
        if not raw_text:
            raise GeminiServiceError("Gemini AI returned an empty response.")

        cleaned = _CODE_FENCE_RE.sub("", raw_text).strip()
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise GeminiServiceError("Gemini AI returned malformed JSON output.") from exc

        if not isinstance(parsed, dict):
            raise GeminiServiceError("Gemini AI response must be a JSON object.")
        return parsed
