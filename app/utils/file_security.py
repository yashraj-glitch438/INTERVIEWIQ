"""Secure file upload helpers for resume processing."""

from __future__ import annotations

import uuid
from pathlib import Path

from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename


def is_allowed_resume(filename: str, allowed_extensions: set[str]) -> bool:
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in allowed_extensions


def has_valid_magic_bytes(file_path: str | Path, ext: str) -> bool:
    """Verify file header signature matches expected PDF or DOCX format."""
    path = Path(file_path)
    if not path.is_file():
        return False
    with path.open("rb") as fh:
        header = fh.read(8)
    clean_ext = ext.lower().lstrip(".")
    if clean_ext == "pdf":
        return header.startswith(b"%PDF-")
    if clean_ext == "docx":
        return header.startswith(b"PK\x03\x04") or header.startswith(b"PK\x05\x06")
    return False


def save_resume_file(file_storage: FileStorage, upload_folder: str) -> tuple[str, str, int]:
    """Save an uploaded resume using a randomized UUID filename outside static/."""
    original_name = secure_filename(file_storage.filename or "resume.pdf")
    ext = original_name.rsplit(".", 1)[1].lower() if "." in original_name else "pdf"
    stored_name = f"{uuid.uuid4().hex}.{ext}"

    target_dir = Path(upload_folder)
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / stored_name

    file_storage.save(target_path)
    size_bytes = target_path.stat().st_size
    return original_name, stored_name, size_bytes


def delete_stored_file(upload_folder: str, stored_filename: str) -> None:
    """Safely remove a stored resume file from disk if present."""
    if not stored_filename:
        return
    base = Path(upload_folder).resolve()
    candidate = (base / Path(stored_filename).name).resolve()
    if candidate.parent == base and candidate.is_file():
        candidate.unlink(missing_ok=True)
