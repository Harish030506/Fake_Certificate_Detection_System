# 🎓 Fake Certificate Detection — OCR Module

Extract structured data from certificate images and PDFs using TrOCR (primary) and Tesseract (fallback).

---

## 📁 Project Structure

```
ocr_module/
├── app/
│   ├── main.py                    # FastAPI app entry point
│   ├── api/
│   │   └── routes.py              # API endpoints
│   ├── models/
│   │   └── ocr_model.py           # TrOCR singleton model manager
│   ├── services/
│   │   ├── ocr_service.py         # Main OCR orchestration
│   │   ├── preprocessor.py        # Image preprocessing pipeline
│   │   ├── extractor.py           # Field extraction (regex + heuristics)
│   │   └── fallback_ocr.py        # Tesseract fallback
│   └── utils/
│       ├── file_utils.py          # File validation helpers
│       └── text_utils.py          # Text cleaning utilities
├── tests/
│   └── test_ocr.py                # Full test suite (pytest)
├── requirements.txt
└── README.md
```

---

## ⚙️ Prerequisites

### System packages

**Ubuntu / Debian:**
```bash
sudo apt-get update
sudo apt-get install -y \
  tesseract-ocr \
  tesseract-ocr-eng \
  poppler-utils \
  libgl1-mesa-glx \
  libglib2.0-0
```

**macOS (Homebrew):**
```bash
brew install tesseract poppler
```

**Windows:**
- Install [Tesseract for Windows](https://github.com/UB-Mannheim/tesseract/wiki)
- Install [poppler for Windows](https://github.com/oschwartz10612/poppler-windows/releases/)
- Add both to `PATH`

### Multi-language support (optional)
```bash
# e.g. Hindi support
sudo apt-get install tesseract-ocr-hin
```

---

## 🚀 Setup & Run

### 1. Clone / enter the project
```bash
cd ocr_module
```

### 2. Create virtual environment
```bash
python3.10 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
```

### 3. Install Python dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

> **GPU support:** Install the CUDA-enabled version of PyTorch from https://pytorch.org/get-started/locally/

### 4. Run the API
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

The API will be available at: **http://localhost:8000**

Interactive Swagger UI: **http://localhost:8000/docs**

---

## 🔌 API Reference

### `GET /health`
Liveness probe. Returns service status and model availability.

```bash
curl http://localhost:8000/health
```

**Response:**
```json
{
  "status": "ok",
  "trocr_model_loaded": true,
  "fallback_available": true,
  "supported_formats": ["application/pdf", "image/jpeg", "image/png", "..."]
}
```

---

### `POST /upload`
Upload a single certificate (JPG, PNG, PDF) for OCR extraction.

```bash
curl -X POST http://localhost:8000/upload \
  -F "file=@/path/to/certificate.jpg"
```

**Response:**
```json
{
  "name": "John Michael Smith",
  "university": "University Of Technology",
  "degree": "Bachelor Of Science In Computer Science",
  "marks": "8.75",
  "certificate_id": "UOT-2024-CS-00421",
  "raw_text": "UNIVERSITY OF TECHNOLOGY\n\nThis is to certify that...",
  "confidence_score": 0.82,
  "ocr_engine": "trocr",
  "page_count": 1
}
```

---

### `POST /upload/batch`
Upload up to 10 certificates at once.

```bash
curl -X POST http://localhost:8000/upload/batch \
  -F "files=@cert1.jpg" \
  -F "files=@cert2.png" \
  -F "files=@cert3.pdf"
```

**Response:**
```json
{
  "batch_results": [
    {
      "filename": "cert1.jpg",
      "status": "ok",
      "data": { "name": "...", "university": "...", ... },
      "error": null
    },
    {
      "filename": "cert2.png",
      "status": "ok",
      "data": { "name": "...", "university": "...", ... },
      "error": null
    }
  ]
}
```

---

## 🧪 Running Tests

```bash
# All tests
pytest tests/ -v

# With coverage
pip install pytest-cov
pytest tests/ -v --cov=app --cov-report=term-missing

# Single test class
pytest tests/test_ocr.py::TestFieldExtractor -v
```

---

## 🔧 Configuration

| Environment Variable | Default | Description |
|---|---|---|
| `TROCR_MODEL_ID` | `microsoft/trocr-base-printed` | HuggingFace model ID |
| `CONFIDENCE_THRESHOLD` | `0.55` | Below this, Tesseract fallback triggers |
| `TARGET_WIDTH` | `1024` | Preprocessing resize width (pixels) |
| `MAX_FILE_BYTES` | `20971520` | Max upload size (20 MB) |

---

## 🧩 Pipeline Overview

```
Upload (JPG/PNG/PDF)
       │
       ▼
  bytes_to_pil()          ← PDF → image via pdf2image / Pillow
       │
       ▼
  preprocess_image()
    ├── Resize to 1024px
    ├── Grayscale
    ├── Gaussian blur + NLM denoise
    ├── Deskew (Hough transform)
    └── CLAHE contrast enhancement
       │
       ▼
  TrOCR inference          ← microsoft/trocr-base-printed
       │
  confidence ≥ 0.55?
   YES ──────────────────► use TrOCR text
   NO                       │
       │                    │
       ▼                    │
  Tesseract fallback        │
       │                    │
       └────────────────────┘
                │
                ▼
  _postprocess()            ← clean / normalise text
                │
                ▼
  extract_fields()          ← regex + heuristics
   ├── name
   ├── university
   ├── degree
   ├── marks
   └── certificate_id
                │
                ▼
  Confidence score
   = 0.6 × OCR_conf + 0.4 × field_completeness
                │
                ▼
           JSON response
```

---

## 📋 Supported Certificate Types

- University degrees (B.Sc, B.Tech, M.Sc, M.Tech, MBA, PhD)
- Diplomas
- Professional certification documents
- Academic transcripts
- Award certificates

## 🌐 Multi-language Support

Pass a `lang` parameter in Tesseract calls. To add Hindi:
```python
tesseract_ocr(image, lang="eng+hin")
```

Install the required language pack first:
```bash
sudo apt-get install tesseract-ocr-hin
```

---

## ⚠️ Troubleshooting

| Problem | Solution |
|---|---|
| `TesseractNotFoundError` | Install tesseract-ocr and ensure it's in PATH |
| `pdf2image` error | Install `poppler-utils` (Ubuntu) or `poppler` (macOS) |
| CUDA OOM | Reduce batch size or use CPU (`torch.device("cpu")`) |
| TrOCR download slow | Model is ~1.3 GB; pre-cache with `transformers-cli download microsoft/trocr-base-printed` |
| Low confidence on printed PDFs | Try `microsoft/trocr-large-printed` in `ocr_model.py` |
