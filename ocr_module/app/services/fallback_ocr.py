"""
Tesseract Fallback OCR
----------------------
Wraps pytesseract for use when TrOCR confidence is below threshold.
Supports multi-language (lang string passthrough) and returns
(text, confidence) consistent with the TrOCR interface.
"""

from __future__ import annotations

import logging
import os
from typing import Tuple

from PIL import Image

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Windows: point pytesseract at the default Tesseract install location.
# This is a no-op on Linux/macOS (binary not present at that path).
# ---------------------------------------------------------------------------
_WINDOWS_TESS_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
try:
    import pytesseract as _pt_check
    if os.path.isfile(_WINDOWS_TESS_PATH):
        _pt_check.pytesseract.tesseract_cmd = _WINDOWS_TESS_PATH
        logger.info("Tesseract binary set to: %s", _WINDOWS_TESS_PATH)
except ImportError:
    pass

# Default Tesseract config: OEM 3 (default), PSM 6 (uniform block of text)
_TESS_CONFIG = "--oem 3 --psm 6"

# Minimum mean word confidence from Tesseract (0–100 scale)
_MIN_WORD_CONF = 30


def tesseract_ocr(image: Image.Image, lang: str = "eng") -> Tuple[str, float]:
    """
    Run pytesseract on a PIL Image.

    Parameters
    ----------
    image : PIL.Image  (any mode; internally converted to grayscale)
    lang  : Tesseract language string, e.g. "eng", "eng+hin"

    Returns
    -------
    (text, confidence)  where confidence ∈ [0, 1].
    """
    try:
        import pytesseract  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "pytesseract is not installed: pip install pytesseract"
        ) from exc

    # Convert to grayscale for better Tesseract accuracy
    gray = image.convert("L")

    # Full OCR text
    text: str = pytesseract.image_to_string(gray, lang=lang, config=_TESS_CONFIG)
    text = text.strip()

    # Per-word confidence data
    confidence = _compute_tesseract_confidence(gray, lang)

    if not text:
        logger.warning("Tesseract returned empty text (lang=%s).", lang)

    logger.debug("Tesseract OCR complete. Confidence=%.3f, chars=%d", confidence, len(text))
    return text, confidence


def _compute_tesseract_confidence(image: Image.Image, lang: str) -> float:
    """
    Parse Tesseract's detailed data to compute mean word-level confidence.
    Returns a value in [0, 1].
    """
    try:
        import pytesseract

        data = pytesseract.image_to_data(
            image,
            lang=lang,
            config=_TESS_CONFIG,
            output_type=pytesseract.Output.DICT,
        )
        conf_values = [
            int(c)
            for c in data.get("conf", [])
            if str(c).lstrip("-").isdigit() and int(c) > 0
        ]
        if not conf_values:
            return 0.0

        mean_conf = sum(conf_values) / len(conf_values)
        return round(mean_conf / 100.0, 4)

    except Exception as exc:
        logger.debug("Could not compute Tesseract confidence: %s", exc)
        return 0.5
