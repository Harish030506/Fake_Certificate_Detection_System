"""
Test Suite – Certificate OCR Module
=====================================
Run with:
  pytest tests/ -v

Tests cover:
  - Health endpoint
  - Field extraction logic (no model needed)
  - Preprocessing helpers
  - Text post-processing
  - API upload endpoint (mocked)
  - Batch upload endpoint (mocked)
"""

from __future__ import annotations

import io
import json
import textwrap
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont
from fastapi.testclient import TestClient

# --------------------------------------------------------------------------- #
#  App import                                                                  #
# --------------------------------------------------------------------------- #
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.main import app
from app.services.extractor import extract_fields, CertificateFields
from app.services.preprocessor import _deskew, _denoise, _resize, _clahe
from app.services.ocr_service import _postprocess
from app.utils.text_utils import clean_text, normalize_spaces, extract_lines_containing
from app.utils.file_utils import validate_file, guess_content_type

client = TestClient(app)


# =========================================================================== #
#  Fixtures                                                                    #
# =========================================================================== #
@pytest.fixture
def sample_certificate_text() -> str:
    return textwrap.dedent("""
        UNIVERSITY OF TECHNOLOGY
        Department of Computer Science

        This is to certify that John Michael Smith
        has successfully completed the requirements for the degree of

        Bachelor of Science in Computer Science

        CGPA: 8.75
        Certificate No: UOT-2024-CS-00421

        Awarded on the 15th day of June, 2024
        New Delhi, India
    """).strip()


@pytest.fixture
def blank_image() -> bytes:
    """Create a small blank white PNG in memory."""
    img = Image.new("RGB", (400, 300), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def text_image() -> bytes:
    """Create a PNG with basic certificate-like text rendered on it."""
    img = Image.new("RGB", (800, 400), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    lines = [
        "UNIVERSITY OF EXAMPLE",
        "This is to certify that Alice Johnson",
        "Bachelor of Technology in Computer Science",
        "CGPA: 9.0",
        "Certificate No: EX-2024-001",
    ]
    y = 40
    for line in lines:
        draw.text((40, y), line, fill=(0, 0, 0))
        y += 50
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# =========================================================================== #
#  1. Health endpoint                                                          #
# =========================================================================== #
class TestHealthEndpoint:
    def test_health_returns_200(self):
        response = client.get("/health")
        assert response.status_code == 200

    def test_health_response_keys(self):
        data = client.get("/health").json()
        assert "status" in data
        assert data["status"] == "ok"
        assert "fallback_available" in data
        assert data["fallback_available"] is True
        assert "supported_formats" in data

    def test_health_supported_formats_non_empty(self):
        data = client.get("/health").json()
        assert len(data["supported_formats"]) > 0


# =========================================================================== #
#  2. Field Extractor Unit Tests                                               #
# =========================================================================== #
class TestFieldExtractor:
    def test_extract_name(self, sample_certificate_text):
        fields = extract_fields(sample_certificate_text)
        assert "John" in fields.name or "Smith" in fields.name

    def test_extract_university(self, sample_certificate_text):
        fields = extract_fields(sample_certificate_text)
        assert "University" in fields.university or "Technology" in fields.university

    def test_extract_degree(self, sample_certificate_text):
        fields = extract_fields(sample_certificate_text)
        assert "Bachelor" in fields.degree or "Science" in fields.degree

    def test_extract_cgpa(self, sample_certificate_text):
        fields = extract_fields(sample_certificate_text)
        assert "8.75" in fields.marks

    def test_extract_certificate_id(self, sample_certificate_text):
        fields = extract_fields(sample_certificate_text)
        assert "UOT" in fields.certificate_id or "2024" in fields.certificate_id

    def test_empty_text_returns_empty_fields(self):
        fields = extract_fields("")
        assert fields.name == ""
        assert fields.university == ""
        assert fields.degree == ""
        assert fields.marks == ""
        assert fields.certificate_id == ""

    def test_completeness_score_full(self, sample_certificate_text):
        fields = extract_fields(sample_certificate_text)
        score = fields.completeness_score()
        assert 0.0 <= score <= 1.0
        # At least 3/5 fields should be found
        assert score >= 0.4

    def test_completeness_score_empty(self):
        fields = CertificateFields()
        assert fields.completeness_score() == 0.0

    def test_percentage_extraction(self):
        text = "The candidate scored 87.5% in the final examination."
        fields = extract_fields(text)
        assert "87.5" in fields.marks or "87" in fields.marks

    def test_gpa_extraction(self):
        text = "GPA: 3.85 out of 4.0"
        fields = extract_fields(text)
        assert "3.85" in fields.marks

    def test_cert_id_alphanumeric(self):
        text = "Certificate Number: ABC-2023-0042"
        fields = extract_fields(text)
        assert "ABC" in fields.certificate_id or "2023" in fields.certificate_id

    def test_cert_id_numeric(self):
        text = "Serial No: 123456789"
        fields = extract_fields(text)
        assert "123456789" in fields.certificate_id

    def test_degree_phd(self):
        text = "Awarded the degree of Doctor of Philosophy (PhD) in Biochemistry."
        fields = extract_fields(text)
        assert "Doctor" in fields.degree or "PhD" in fields.degree

    def test_degree_mtech(self):
        text = "This certifies that Rahul Sharma has completed M.Tech in Data Science"
        fields = extract_fields(text)
        assert "M.Tech" in fields.degree or "Data" in fields.degree

    def test_to_dict_keys(self, sample_certificate_text):
        fields = extract_fields(sample_certificate_text)
        d = fields.to_dict()
        assert set(d.keys()) == {"name", "university", "degree", "marks", "certificate_id"}


# =========================================================================== #
#  3. Preprocessing Unit Tests                                                 #
# =========================================================================== #
class TestPreprocessing:
    def _gray_array(self, width=400, height=300) -> np.ndarray:
        return (np.random.rand(height, width) * 255).astype(np.uint8)

    def test_resize_reduces_width(self):
        img = Image.new("RGB", (2000, 1000))
        resized = _resize(img, 1024)
        assert resized.size[0] == 1024
        # Aspect ratio preserved
        assert abs(resized.size[1] - 512) <= 2

    def test_resize_upscales_small_image(self):
        img = Image.new("RGB", (100, 50))
        resized = _resize(img, 1024)
        assert resized.size[0] == 1024

    def test_denoise_returns_same_shape(self):
        arr = self._gray_array()
        result = _denoise(arr)
        assert result.shape == arr.shape
        assert result.dtype == np.uint8

    def test_deskew_returns_same_shape(self):
        arr = self._gray_array()
        result = _deskew(arr)
        assert result.shape == arr.shape

    def test_clahe_returns_same_shape(self):
        arr = self._gray_array()
        result = _clahe(arr)
        assert result.shape == arr.shape
        assert result.dtype == np.uint8

    def test_preprocess_pipeline_returns_pil_and_array(self, blank_image):
        from app.services.preprocessor import preprocess_image
        img = Image.open(io.BytesIO(blank_image))
        pil_out, cv2_out = preprocess_image(img)
        assert isinstance(pil_out, Image.Image)
        assert pil_out.mode == "RGB"
        import numpy as np
        assert isinstance(cv2_out, np.ndarray)
        assert cv2_out.ndim == 3


# =========================================================================== #
#  4. Text Post-processing                                                     #
# =========================================================================== #
class TestPostprocessing:
    def test_postprocess_removes_control_chars(self):
        raw = "Hello\x00World\x07"
        result = _postprocess(raw)
        assert "\x00" not in result
        assert "\x07" not in result

    def test_postprocess_collapses_blank_lines(self):
        raw = "Line 1\n\n\n\n\nLine 2"
        result = _postprocess(raw)
        assert "\n\n\n" not in result

    def test_postprocess_empty_string(self):
        assert _postprocess("") == ""

    def test_clean_text_unicode_normalisation(self):
        text = "\ufb01nancial"  # ﬁ ligature
        result = clean_text(text)
        assert result == "financial"

    def test_normalize_spaces(self):
        text = "Hello   World\nFoo   Bar"
        result = normalize_spaces(text)
        assert "  " not in result

    def test_extract_lines_containing(self):
        text = "CGPA: 8.5\nName: Alice\nUniversity of Example"
        lines = extract_lines_containing(text, ["cgpa", "university"])
        assert any("CGPA" in l for l in lines)
        assert any("University" in l for l in lines)


# =========================================================================== #
#  5. File Validation                                                          #
# =========================================================================== #
class TestFileValidation:
    def _make_upload_file(self, filename: str, content_type: str) -> MagicMock:
        f = MagicMock()
        f.filename = filename
        f.content_type = content_type
        return f

    def test_valid_jpeg(self):
        f = self._make_upload_file("cert.jpg", "image/jpeg")
        assert validate_file(f) is None

    def test_valid_png(self):
        f = self._make_upload_file("cert.png", "image/png")
        assert validate_file(f) is None

    def test_valid_pdf(self):
        f = self._make_upload_file("cert.pdf", "application/pdf")
        assert validate_file(f) is None

    def test_invalid_mimetype(self):
        f = self._make_upload_file("cert.exe", "application/x-msdownload")
        result = validate_file(f)
        assert result is not None
        assert "Unsupported" in result

    def test_invalid_extension(self):
        f = self._make_upload_file("cert.gif", "")
        result = validate_file(f)
        assert result is not None

    def test_guess_content_type_pdf(self):
        assert guess_content_type("document.pdf") == "application/pdf"

    def test_guess_content_type_jpeg(self):
        assert guess_content_type("image.jpg") == "image/jpeg"


# =========================================================================== #
#  6. API Upload Endpoint (mocked OCR service)                                 #
# =========================================================================== #
class TestUploadEndpoint:
    _MOCK_RESULT = {
        "name": "Alice Johnson",
        "university": "University Of Example",
        "degree": "Bachelor Of Technology",
        "marks": "9.0",
        "certificate_id": "EX-2024-001",
        "raw_text": "UNIVERSITY OF EXAMPLE...",
        "confidence_score": 0.87,
        "ocr_engine": "tesseract",
        "page_count": 1,
    }

    def test_upload_jpeg_returns_200(self, text_image):
        with patch("app.api.routes._ocr_service.process", return_value=self._MOCK_RESULT):
            response = client.post(
                "/upload",
                files={"file": ("cert.jpg", text_image, "image/jpeg")},
            )
        assert response.status_code == 200

    def test_upload_response_has_required_keys(self, text_image):
        with patch("app.api.routes._ocr_service.process", return_value=self._MOCK_RESULT):
            data = client.post(
                "/upload",
                files={"file": ("cert.png", text_image, "image/png")},
            ).json()

        required = {"name", "university", "degree", "marks", "certificate_id",
                    "raw_text", "confidence_score"}
        assert required.issubset(data.keys())

    def test_upload_confidence_score_in_range(self, text_image):
        with patch("app.api.routes._ocr_service.process", return_value=self._MOCK_RESULT):
            data = client.post(
                "/upload",
                files={"file": ("cert.png", text_image, "image/png")},
            ).json()
        assert 0.0 <= data["confidence_score"] <= 1.0

    def test_upload_invalid_file_type_returns_400(self):
        response = client.post(
            "/upload",
            files={"file": ("malware.exe", b"not an image", "application/x-msdownload")},
        )
        assert response.status_code == 400

    def test_upload_empty_file_returns_400(self):
        response = client.post(
            "/upload",
            files={"file": ("cert.png", b"", "image/png")},
        )
        assert response.status_code == 400

    def test_upload_ocr_error_returns_500(self, text_image):
        with patch("app.api.routes._ocr_service.process", side_effect=Exception("OCR crash")):
            response = client.post(
                "/upload",
                files={"file": ("cert.png", text_image, "image/png")},
            )
        assert response.status_code == 500


# =========================================================================== #
#  7. Batch Upload Endpoint                                                    #
# =========================================================================== #
class TestBatchUploadEndpoint:
    _MOCK_RESULT = {
        "name": "Test User",
        "university": "Test University",
        "degree": "B.Sc",
        "marks": "80%",
        "certificate_id": "TEST-001",
        "raw_text": "...",
        "confidence_score": 0.75,
        "ocr_engine": "tesseract",
        "page_count": 1,
    }

    def test_batch_upload_single_file(self, text_image):
        with patch("app.api.routes._ocr_service.process", return_value=self._MOCK_RESULT):
            response = client.post(
                "/upload/batch",
                files=[("files", ("cert1.png", text_image, "image/png"))],
            )
        assert response.status_code == 200
        data = response.json()
        assert "batch_results" in data
        assert len(data["batch_results"]) == 1

    def test_batch_upload_result_structure(self, text_image):
        with patch("app.api.routes._ocr_service.process", return_value=self._MOCK_RESULT):
            data = client.post(
                "/upload/batch",
                files=[("files", ("cert1.png", text_image, "image/png"))],
            ).json()
        entry = data["batch_results"][0]
        assert entry["status"] == "ok"
        assert entry["data"] is not None

    def test_batch_upload_exceeds_limit_returns_400(self, text_image):
        files = [("files", (f"cert{i}.png", text_image, "image/png")) for i in range(11)]
        response = client.post("/upload/batch", files=files)
        assert response.status_code == 400

    def test_batch_upload_invalid_file_marked_error(self, text_image):
        files = [
            ("files", ("cert.png", text_image, "image/png")),
            ("files", ("bad.exe", b"bad", "application/x-msdownload")),
        ]
        with patch("app.api.routes._ocr_service.process", return_value=self._MOCK_RESULT):
            data = client.post("/upload/batch", files=files).json()

        statuses = [r["status"] for r in data["batch_results"]]
        assert "error" in statuses
        assert "ok" in statuses


# =========================================================================== #
#  Entry point (run with python tests/test_ocr.py)                            #
# =========================================================================== #
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
