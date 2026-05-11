"""
Image Preprocessing Pipeline
-----------------------------
Steps:
1. PDF → PIL image (first page, 200 DPI)
2. Resize to a standard width while preserving aspect ratio
3. Grayscale conversion
4. Noise removal (Gaussian blur + Non-local Means)
5. Deskew (Hough transform angle correction)
6. CLAHE contrast enhancement
7. Return both the processed PIL image AND a numpy uint8 array
"""

from __future__ import annotations

import io
import logging
import math
import os
from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

# Target width in pixels after resizing
TARGET_WIDTH = 1024


# --------------------------------------------------------------------------- #
#  PDF helper                                                                  #
# --------------------------------------------------------------------------- #
def _find_poppler_path() -> Optional[str]:
    """
    Try to locate the Poppler 'bin' directory on Windows.
    Returns the path string if found, or None (pdf2image will rely on PATH).
    """
    import shutil
    # If already on PATH, no override needed
    if shutil.which("pdftoppm"):
        return None
    candidates = [
        r"C:\Users\navin\Desktop\DT\poppler\poppler-24.08.0\Library\bin",
        r"C:\poppler\Library\bin",
        r"C:\poppler\bin",
        r"C:\Program Files\poppler\Library\bin",
        r"C:\Program Files\poppler\bin",
        r"C:\Program Files (x86)\poppler\bin",
        r"C:\tools\poppler\bin",
    ]
    for path in candidates:
        if os.path.isfile(os.path.join(path, "pdftoppm.exe")):
            logger.info("Poppler found at: %s", path)
            return path
    return None


def pdf_to_images(pdf_bytes: bytes, dpi: int = 200) -> list[Image.Image]:
    """
    Convert all pages of a PDF to PIL Images using pdf2image (poppler).
    Returns a list of RGB PIL Images.
    """
    try:
        from pdf2image import convert_from_bytes  # type: ignore

        poppler_path = _find_poppler_path()
        if poppler_path:
            pages = convert_from_bytes(pdf_bytes, dpi=dpi, fmt="RGB", poppler_path=poppler_path)
        else:
            pages = convert_from_bytes(pdf_bytes, dpi=dpi, fmt="RGB")
        logger.info("PDF converted: %d page(s) at %d DPI.", len(pages), dpi)
        return pages
    except ImportError as exc:
        raise RuntimeError(
            "pdf2image / poppler not installed. "
            "Install: pip install pdf2image\n"
            "  Windows: download poppler from https://github.com/oschwartz10612/poppler-windows/releases "
            "and add its bin/ folder to your PATH.\n"
            "  Linux/macOS: sudo apt-get install poppler-utils  OR  brew install poppler"
        ) from exc
    except Exception as exc:
        raise RuntimeError(f"PDF conversion failed: {exc}") from exc


# --------------------------------------------------------------------------- #
#  Core pipeline                                                               #
# --------------------------------------------------------------------------- #
def preprocess_image(image: Image.Image) -> Tuple[Image.Image, np.ndarray]:
    """
    Full preprocessing pipeline.

    Parameters
    ----------
    image : PIL.Image  (any mode)

    Returns
    -------
    (pil_image, cv2_array)
        pil_image  – RGB PIL Image ready for TrOCR
        cv2_array  – BGR uint8 ndarray ready for Tesseract / debug
    """
    # 1. Ensure RGB
    img_rgb = image.convert("RGB")

    # 2. Resize
    img_rgb = _resize(img_rgb, TARGET_WIDTH)

    # 3. Convert to numpy (BGR for OpenCV)
    arr = cv2.cvtColor(np.array(img_rgb), cv2.COLOR_RGB2BGR)

    # 4. Grayscale
    gray = cv2.cvtColor(arr, cv2.COLOR_BGR2GRAY)

    # 5. Noise removal
    denoised = _denoise(gray)

    # 6. Deskew
    deskewed = _deskew(denoised)

    # 7. CLAHE contrast enhancement
    enhanced = _clahe(deskewed)

    # 8. Back to BGR for Tesseract / output
    bgr_out = cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)

    # 9. Convert to PIL RGB for TrOCR
    pil_out = Image.fromarray(cv2.cvtColor(bgr_out, cv2.COLOR_BGR2RGB))

    return pil_out, bgr_out


# --------------------------------------------------------------------------- #
#  Private helpers                                                             #
# --------------------------------------------------------------------------- #
def _resize(img: Image.Image, target_width: int) -> Image.Image:
    """Resize image keeping aspect ratio; upscale small images."""
    w, h = img.size
    if w == 0:
        return img
    ratio = target_width / w
    new_h = max(1, int(h * ratio))
    if ratio < 0.1 or ratio > 10:
        logger.warning("Unusual resize ratio %.2f – skipping.", ratio)
        return img
    return img.resize((target_width, new_h), Image.LANCZOS)


def _denoise(gray: np.ndarray) -> np.ndarray:
    """Apply Gaussian blur followed by Non-local Means denoising."""
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    # h=10 for luminance, keep templateWindowSize=7, searchWindowSize=21
    denoised = cv2.fastNlMeansDenoising(blurred, h=10, templateWindowSize=7, searchWindowSize=21)
    return denoised


def _deskew(gray: np.ndarray) -> np.ndarray:
    """
    Detect skew angle using the Hough line transform and rotate to correct.
    Only corrects angles in [-45°, +45°] to avoid flipping upright images.
    """
    try:
        angle = _detect_skew_angle(gray)
        if abs(angle) < 0.5:          # negligible — skip
            return gray
        if abs(angle) > 45:           # likely wrong detection — skip
            logger.debug("Skew angle %.1f° out of safe range; skipping deskew.", angle)
            return gray

        logger.debug("Deskewing by %.2f°", angle)
        (h, w) = gray.shape
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, angle, 1.0)
        rotated = cv2.warpAffine(
            gray, M, (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE,
        )
        return rotated
    except Exception as exc:
        logger.debug("Deskew failed (%s); returning original.", exc)
        return gray


def _detect_skew_angle(gray: np.ndarray) -> float:
    """Return estimated skew angle in degrees."""
    # Edge detection
    edges = cv2.Canny(gray, 50, 150, apertureSize=3)
    # Hough lines
    lines = cv2.HoughLinesP(
        edges, 1, math.pi / 180, threshold=80,
        minLineLength=gray.shape[1] // 4,
        maxLineGap=20,
    )
    if lines is None or len(lines) == 0:
        return 0.0

    angles = []
    for line in lines:
        x1, y1, x2, y2 = line[0]
        dx, dy = x2 - x1, y2 - y1
        if dx == 0:
            continue
        angle = math.degrees(math.atan2(dy, dx))
        # Keep near-horizontal lines only
        if -45 <= angle <= 45:
            angles.append(angle)

    if not angles:
        return 0.0

    # Median angle is robust to outliers
    median_angle = float(np.median(angles))
    return median_angle


def _clahe(gray: np.ndarray) -> np.ndarray:
    """Contrast Limited Adaptive Histogram Equalization."""
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(gray)


# --------------------------------------------------------------------------- #
#  Convenience: bytes → PIL                                                    #
# --------------------------------------------------------------------------- #
def bytes_to_pil(raw: bytes, content_type: str) -> list[Image.Image]:
    """
    Convert raw bytes to a list of PIL Images.
    Handles JPEG, PNG (single image) and PDF (one image per page).
    """
    ct = (content_type or "").lower()
    if "pdf" in ct:
        return pdf_to_images(raw)

    # Image
    try:
        img = Image.open(io.BytesIO(raw))
        img.load()
        return [img.convert("RGB")]
    except Exception as exc:
        raise ValueError(f"Cannot open image bytes: {exc}") from exc
