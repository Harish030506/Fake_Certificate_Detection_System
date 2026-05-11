"""
OCR Service
-----------
Orchestrates the full pipeline:
  1. Decode bytes → PIL images (PDF or image)
  2. Preprocess each image
  3. Run TrOCR (primary)
  4. If TrOCR confidence < threshold → run Tesseract (fallback)
  5. Merge multi-page text
  6. Post-process / clean text
  7. Extract structured fields
  8. Compute final confidence score
  9. Return dict matching the API schema
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, Optional, Tuple

from PIL import Image

from app.models.ocr_model import OCRModelManager
from app.services.extractor import extract_fields
from app.services.fallback_ocr import tesseract_ocr
from app.services.preprocessor import bytes_to_pil, preprocess_image

logger = logging.getLogger(__name__)

# Confidence below this → trigger Tesseract fallback
CONFIDENCE_THRESHOLD = 0.55

# Weight: OCR confidence vs field completeness
_OCR_WEIGHT = 0.6
_FIELD_WEIGHT = 0.4


class OCRService:
    """Stateless OCR orchestrator. Safe to instantiate once and reuse."""

    # ------------------------------------------------------------------ #
    #  Public API                                                          #
    # ------------------------------------------------------------------ #
    def process(self, raw_bytes: bytes, content_type: str, filename: str = "") -> Dict[str, Any]:
        """
        Full pipeline from raw file bytes to structured JSON-serialisable dict.

        Parameters
        ----------
        raw_bytes    : file content
        content_type : MIME type string ("image/jpeg", "application/pdf", …)
        filename     : original filename (used for logging only)

        Returns
        -------
        {
          "name": str,
          "university": str,
          "degree": str,
          "marks": str,
          "certificate_id": str,
          "raw_text": str,
          "confidence_score": float,
          "ocr_engine": str,    # "trocr" | "tesseract" | "hybrid"
          "page_count": int,
        }
        """
        logger.info("Processing '%s' (%s, %d bytes)", filename, content_type, len(raw_bytes))

        # Step 1 – Decode
        images = bytes_to_pil(raw_bytes, content_type)
        if not images:
            raise ValueError("No images could be extracted from the uploaded file.")

        # Step 2 – Process each page
        page_texts: list[str] = []
        page_confidences: list[float] = []
        ocr_engines_used: set[str] = set()

        for page_idx, raw_image in enumerate(images, start=1):
            logger.info("  → Page %d/%d", page_idx, len(images))
            pil_proc, _cv2_arr = preprocess_image(raw_image)
            text, confidence, engine = self._run_ocr(pil_proc)
            page_texts.append(text)
            page_confidences.append(confidence)
            ocr_engines_used.add(engine)
            logger.info("    engine=%s, confidence=%.3f, chars=%d", engine, confidence, len(text))

        # Step 3 – Merge pages
        full_text = "\n\n--- PAGE BREAK ---\n\n".join(page_texts)

        # Step 4 – Post-process text
        clean_text = _postprocess(full_text)

        # Step 5 – Extract fields
        fields = extract_fields(clean_text)

        # Step 6 – Compute final confidence
        mean_ocr_conf = sum(page_confidences) / len(page_confidences)
        field_completeness = fields.completeness_score()
        final_confidence = round(
            _OCR_WEIGHT * mean_ocr_conf + _FIELD_WEIGHT * field_completeness, 4
        )

        engine_label = (
            "hybrid" if len(ocr_engines_used) > 1
            else next(iter(ocr_engines_used), "unknown")
        )

        result = {
            **fields.to_dict(),
            "raw_text": clean_text,
            "confidence_score": final_confidence,
            "ocr_engine": engine_label,
            "page_count": len(images),
        }

        logger.info(
            "Done. engine=%s, confidence=%.3f, fields=%s",
            engine_label, final_confidence, fields.to_dict(),
        )
        return result

    # ------------------------------------------------------------------ #
    #  OCR dispatch                                                        #
    # ------------------------------------------------------------------ #
    def _run_ocr(self, image: Image.Image) -> Tuple[str, float, str]:
        """
        Try TrOCR first; fall back to Tesseract if confidence is low
        or if the model is unavailable.

        Returns (text, confidence, engine_name).
        """
        # Primary: TrOCR
        if OCRModelManager.is_loaded():
            try:
                model_mgr = OCRModelManager.get_instance()
                text, confidence = model_mgr.predict(image)

                if confidence >= CONFIDENCE_THRESHOLD and len(text) > 20:
                    return text, confidence, "trocr"

                logger.info(
                    "TrOCR rejected (conf=%.3f, chars=%d) -> falling back to Tesseract.",
                    confidence, len(text)
                )
                # Fallback
                tess_text, tess_conf = tesseract_ocr(image)
                # Pick the better result
                if len(text) <= 20 or tess_conf > confidence:
                    return tess_text, tess_conf, "tesseract"
                return text, confidence, "trocr"

            except Exception as exc:
                logger.warning("TrOCR inference failed (%s); using Tesseract.", exc)

        # Fallback only
        try:
            text, confidence = tesseract_ocr(image)
            return text, confidence, "tesseract"
        except Exception as exc:
            raise RuntimeError(f"All OCR engines failed: {exc}") from exc


# --------------------------------------------------------------------------- #
#  Post-processing                                                             #
# --------------------------------------------------------------------------- #
def _postprocess(text: str) -> str:
    """
    Clean raw OCR text:
    - Remove non-printable characters
    - Collapse excessive whitespace
    - Remove lone symbols / noise characters
    - Normalize line endings
    """
    if not text:
        return ""

    # Remove non-printable except newline / tab
    text = re.sub(r"[^\x09\x0a\x0d\x20-\x7e\xa0-\uFFFF]", " ", text)

    # Collapse runs of whitespace within lines
    lines = text.split("\n")
    cleaned_lines = []
    for line in lines:
        line = re.sub(r"[ \t]{2,}", " ", line).strip()
        # Drop lines that are purely symbols/numbers with no alphabetic content
        if line and not re.fullmatch(r"[^a-zA-Z]+", line):
            cleaned_lines.append(line)
        elif line and len(line) >= 3:
            cleaned_lines.append(line)

    # Collapse 3+ consecutive blank lines to 2
    result = "\n".join(cleaned_lines)
    result = re.sub(r"\n{3,}", "\n\n", result)

    return result.strip()
