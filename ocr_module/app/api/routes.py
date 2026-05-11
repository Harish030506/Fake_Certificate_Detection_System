"""
API Routes
----------
POST /upload          – single certificate upload
POST /upload/batch    – batch upload (up to 10 files)
GET  /health          – liveness probe
"""

import logging
from typing import List, Optional
from fastapi import APIRouter, File, HTTPException, UploadFile, Depends
from fastapi.responses import JSONResponse
import tempfile
import os

from app.services.ocr_service import OCRService
from app.services.cv_service import CVService
from app.services.nlp_service import NLPService
from app.services.template_service import TemplateService
from app.services.blockchain_service import BlockchainService
from app.services.decision_service import DecisionService
from app.services.preprocessor import bytes_to_pil
from app.services.history_service import HistoryService
from app.api.auth_routes import get_current_user_optional
from app.utils.file_utils import validate_file, ALLOWED_MIME_TYPES

logger = logging.getLogger(__name__)

router = APIRouter()
_ocr_service = OCRService()
_cv_service = CVService()
_nlp_service = NLPService()
_template_service = TemplateService()
_blockchain_service = BlockchainService()
_decision_service = DecisionService()
_history_service = HistoryService()


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@router.get("/health", tags=["System"])
async def health_check():
    """Liveness probe — returns service status and model availability."""
    from app.models.ocr_model import OCRModelManager

    model_ready = OCRModelManager.is_loaded()
    return {
        "status": "ok",
        "trocr_model_loaded": model_ready,
        "fallback_available": True,
        "supported_formats": list(ALLOWED_MIME_TYPES),
    }


# ---------------------------------------------------------------------------
# Single upload
# ---------------------------------------------------------------------------
@router.post("/upload", tags=["OCR"])
async def upload_certificate(
    file: UploadFile = File(...),
    user: Optional[dict] = Depends(get_current_user_optional)
):
    """
    Upload a single certificate image (JPG / PNG) or PDF.
    Executes OCR, CV, NLP, Template Matching, and Blockchain Verification
    to generate a final fraud detection decision.
    """
    logger.info("Received file: %s (%s)", file.filename, file.content_type)

    # Validate
    error = validate_file(file)
    if error:
        raise HTTPException(status_code=400, detail=error)

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    temp_path = None
    try:
        # 1. OCR processing
        ocr_result = _ocr_service.process(raw_bytes, file.content_type or "", file.filename or "")
        ocr_confidence = ocr_result.get("confidence_score", 0.0)
        raw_text = ocr_result.get("raw_text", "")

        # Extract first page as image for CV modules (works for both PDF and images)
        images = bytes_to_pil(raw_bytes, file.content_type or "")
        if not images:
            raise ValueError("No images extracted.")
            
        first_page = images[0]
        temp_fd, temp_path = tempfile.mkstemp(suffix=".jpg")
        with os.fdopen(temp_fd, 'wb') as temp_file:
            first_page.convert('RGB').save(temp_file, format='JPEG')

        # 2. CV Analysis
        cv_result = _cv_service.analyze_certificate(temp_path)

        # 3. NLP Validation
        nlp_result = _nlp_service.analyze_text(raw_text)

        # 4. Template Matching
        template_result = _template_service.match_template(temp_path)

        # 5. Blockchain Verification
        blockchain_result = _blockchain_service.verify_certificate(raw_text)

        # 6. Final Decision
        final_decision = _decision_service.make_decision(
            ocr_confidence=ocr_confidence,
            cv_score=cv_result.get("rule_score", 0.0),
            cnn_score=cv_result.get("cnn_score", 0.5),
            nlp_score=nlp_result.get("rule_score", 0.0),
            bert_score=nlp_result.get("bert_score", 0.5),
            template_score=template_result.get("similarity_score", 0.0),
            blockchain_verified=blockchain_result.get("verified", False)
        )

        final_response = {
            "ocr_data": ocr_result,
            "cv_result": cv_result,
            "nlp_result": nlp_result,
            "template_result": template_result,
            "blockchain_result": blockchain_result,
            "final_decision": final_decision
        }

        # Save to History
        _history_service.save_scan(user or {}, file.filename or "unknown", final_response)

    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Pipeline processing error")
        raise HTTPException(status_code=500, detail=f"Processing failed: {exc}") from exc
    finally:
        # Cleanup temporary file
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass

    return JSONResponse(content=final_response)


# ---------------------------------------------------------------------------
# Dashboard Analytics
# ---------------------------------------------------------------------------
from fastapi import Depends
from app.api.auth_routes import get_current_user

@router.get("/dashboard/stats", tags=["Dashboard"])
async def get_dashboard_stats(user: dict = Depends(get_current_user)):
    return _history_service.get_stats(user)

@router.get("/dashboard/history", tags=["Dashboard"])
async def get_dashboard_history(user: dict = Depends(get_current_user)):
    return {"history": _history_service.get_history(user)}

# ---------------------------------------------------------------------------
# Batch upload
# ---------------------------------------------------------------------------
@router.post("/upload/batch", tags=["OCR"])
async def upload_batch(files: List[UploadFile] = File(...)):
    """
    Upload up to 10 certificates at once.

    Returns a list of extraction results (one per file).
    """
    if len(files) > 10:
        raise HTTPException(status_code=400, detail="Maximum 10 files per batch request.")

    results = []
    for file in files:
        entry: dict = {"filename": file.filename, "status": "ok", "data": None, "error": None}
        error = validate_file(file)
        if error:
            entry["status"] = "error"
            entry["error"] = error
            results.append(entry)
            continue

        raw_bytes = await file.read()
        if not raw_bytes:
            entry["status"] = "error"
            entry["error"] = "Empty file."
            results.append(entry)
            continue

        try:
            entry["data"] = _ocr_service.process(
                raw_bytes, file.content_type or "", file.filename or ""
            )
        except Exception as exc:
            logger.warning("Batch OCR error for %s: %s", file.filename, exc)
            entry["status"] = "error"
            entry["error"] = str(exc)

        results.append(entry)

    return JSONResponse(content={"batch_results": results})
