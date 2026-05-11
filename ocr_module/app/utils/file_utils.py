"""
File Utilities
--------------
Validation helpers for uploaded certificate files.
"""

from __future__ import annotations

from typing import Optional
try:
    from fastapi import UploadFile
except ImportError:
    UploadFile = object  # type: ignore

# Allowed MIME types
ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/tiff",
    "image/bmp",
    "image/webp",
    "application/pdf",
}

# Max file size: 20 MB
MAX_FILE_BYTES = 20 * 1024 * 1024

# Allowed file extensions (backup check if Content-Type is unreliable)
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tiff", ".tif", ".bmp", ".webp", ".pdf"}


def validate_file(file: UploadFile) -> Optional[str]:
    """
    Validate an UploadFile object.

    Returns
    -------
    None if valid; error message string if invalid.
    """
    filename = (file.filename or "").lower()
    content_type = (file.content_type or "").lower()

    # Check Content-Type
    if content_type and content_type not in ALLOWED_MIME_TYPES:
        return (
            f"Unsupported content type '{content_type}'. "
            f"Allowed: {sorted(ALLOWED_MIME_TYPES)}"
        )

    # Check extension as fallback
    if filename:
        ext = _get_extension(filename)
        if ext not in ALLOWED_EXTENSIONS:
            return (
                f"Unsupported file extension '{ext}'. "
                f"Allowed: {sorted(ALLOWED_EXTENSIONS)}"
            )

    return None  # valid


def guess_content_type(filename: str) -> str:
    """Guess MIME type from filename extension."""
    ext = _get_extension(filename.lower())
    mapping = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".tiff": "image/tiff",
        ".tif": "image/tiff",
        ".bmp": "image/bmp",
        ".webp": "image/webp",
        ".pdf": "application/pdf",
    }
    return mapping.get(ext, "application/octet-stream")


def _get_extension(filename: str) -> str:
    """Return lowercased extension including the dot, e.g. '.pdf'."""
    if "." not in filename:
        return ""
    return "." + filename.rsplit(".", 1)[-1].lower()
