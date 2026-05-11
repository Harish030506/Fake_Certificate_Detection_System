"""
Fake Certificate Detection - OCR Module
FastAPI Application Entry Point
"""

import logging
import time
import os
from pathlib import Path
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.api.auth_routes import router as auth_router
from app.models.ocr_model import OCRModelManager

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# Load environment variables from .env if present
dotenv_path = Path(__file__).resolve().parents[1] / ".env"
if dotenv_path.exists():
    load_dotenv(dotenv_path)


# ---------------------------------------------------------------------------
# Lifespan: warm-up / teardown
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀  Starting OCR service — loading models …")
    try:
        OCRModelManager.get_instance()
        logger.info("✅  TrOCR model ready.")
    except Exception as exc:
        logger.warning("⚠️  TrOCR load failed (%s). Tesseract fallback active.", exc)
    yield
    logger.info("🛑  OCR service shutting down.")


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Certificate OCR API",
    description=(
        "Extracts structured data from certificate images/PDFs "
        "using TrOCR (primary) and Tesseract (fallback)."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # ⚠️  Open for dev — restrict to specific origins in production
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request timing middleware
# ---------------------------------------------------------------------------
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = round((time.perf_counter() - start) * 1000, 2)
    response.headers["X-Process-Time-Ms"] = str(elapsed)
    return response


# ---------------------------------------------------------------------------
# Global exception handler
# ---------------------------------------------------------------------------
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception for %s", request.url)
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "detail": str(exc)},
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
app.include_router(router)
app.include_router(auth_router, prefix="/auth", tags=["Authentication"])

# ---------------------------------------------------------------------------
# Static files (Frontend)
# ---------------------------------------------------------------------------
app.mount("/", StaticFiles(directory="../dt_frontend/Frontend", html=True), name="frontend")
