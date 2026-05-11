"""
Text Utilities
--------------
Shared helpers for text cleaning and normalisation used across
the OCR pipeline.
"""

from __future__ import annotations

import re
import unicodedata


def clean_text(text: str) -> str:
    """
    General-purpose text cleaner:
    - Unicode normalisation (NFKC)
    - Strip control characters
    - Collapse whitespace
    """
    if not text:
        return ""

    # Normalise unicode (e.g. ligatures, fancy quotes)
    text = unicodedata.normalize("NFKC", text)

    # Strip control characters except tab/newline
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)

    # Collapse spaces / tabs
    text = re.sub(r"[ \t]+", " ", text)

    # Normalise line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Trim trailing spaces on each line
    lines = [ln.rstrip() for ln in text.split("\n")]
    return "\n".join(lines).strip()


def remove_special_chars(text: str, keep_chars: str = "-/.,:%@#") -> str:
    """
    Remove characters that are not alphanumeric, whitespace, or in keep_chars.
    """
    pattern = rf"[^\w\s{re.escape(keep_chars)}]"
    return re.sub(pattern, " ", text)


def normalize_spaces(text: str) -> str:
    """Collapse multiple spaces (but preserve single newlines)."""
    lines = [re.sub(r" {2,}", " ", ln).strip() for ln in text.split("\n")]
    return "\n".join(ln for ln in lines if ln)


def extract_lines_containing(text: str, keywords: list[str]) -> list[str]:
    """Return lines that contain any of the given keywords (case-insensitive)."""
    kw_lower = [k.lower() for k in keywords]
    results = []
    for line in text.splitlines():
        if any(kw in line.lower() for kw in kw_lower):
            results.append(line.strip())
    return results
