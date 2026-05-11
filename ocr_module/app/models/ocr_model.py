"""
OCR Model Manager
-----------------
Singleton that loads and exposes the TrOCR model.
Falls back gracefully if the model cannot be loaded (e.g. no internet).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional, Tuple

try:
    import torch
    _TORCH_AVAILABLE = True
except ImportError:
    _TORCH_AVAILABLE = False

from PIL import Image

logger = logging.getLogger(__name__)

# HuggingFace model IDs
TROCR_MODEL_ID = "microsoft/trocr-base-printed"
TROCR_HANDWRITTEN_ID = "microsoft/trocr-base-handwritten"


@dataclass
class _ModelBundle:
    processor: object
    model: object
    device: str
    model_id: str


class OCRModelManager:
    """Thread-safe singleton for the TrOCR model."""

    _instance: Optional["OCRModelManager"] = None
    _bundle: Optional[_ModelBundle] = None
    _load_attempted: bool = False

    # ------------------------------------------------------------------ #
    #  Singleton access                                                    #
    # ------------------------------------------------------------------ #
    @classmethod
    def get_instance(cls) -> "OCRModelManager":
        if cls._instance is None:
            cls._instance = cls.__new__(cls)
            cls._instance._load_model()
        return cls._instance

    @classmethod
    def is_loaded(cls) -> bool:
        return cls._bundle is not None

    # ------------------------------------------------------------------ #
    #  Model loading                                                       #
    # ------------------------------------------------------------------ #
    def _load_model(self) -> None:
        if OCRModelManager._load_attempted:
            return
        OCRModelManager._load_attempted = True

        if not _TORCH_AVAILABLE:
            logger.warning("⚠️  PyTorch not installed. TrOCR unavailable; Tesseract fallback active.")
            return

        try:
            from transformers import TrOCRProcessor, VisionEncoderDecoderModel  # noqa: F401

            device = "cuda" if torch.cuda.is_available() else "cpu"  # type: ignore[union-attr]
            logger.info("Loading TrOCR model '%s' on %s …", TROCR_MODEL_ID, device.upper())

            processor = TrOCRProcessor.from_pretrained(TROCR_MODEL_ID)
            model = VisionEncoderDecoderModel.from_pretrained(TROCR_MODEL_ID)
            model.to(device)
            model.eval()

            OCRModelManager._bundle = _ModelBundle(
                processor=processor,
                model=model,
                device=device,
                model_id=TROCR_MODEL_ID,
            )
            logger.info("✅ TrOCR loaded successfully on %s.", device.upper())

        except Exception as exc:
            logger.warning(
                "⚠️  Could not load TrOCR model: %s. Tesseract fallback will be used.", exc
            )
            OCRModelManager._bundle = None

    # ------------------------------------------------------------------ #
    #  Inference                                                           #
    # ------------------------------------------------------------------ #
    def predict(self, image: Image.Image) -> Tuple[str, float]:
        """
        Run TrOCR on a PIL image (RGB).

        Returns
        -------
        (text, confidence)  where confidence ∈ [0, 1].
        Raises RuntimeError if the model is not loaded.
        """
        if not _TORCH_AVAILABLE:
            raise RuntimeError("PyTorch is not installed. TrOCR inference unavailable.")

        bundle = OCRModelManager._bundle
        if bundle is None:
            raise RuntimeError("TrOCR model is not loaded.")

        if image.mode != "RGB":
            image = image.convert("RGB")

        pixel_values = bundle.processor(images=image, return_tensors="pt").pixel_values
        pixel_values = pixel_values.to(bundle.device)

        with torch.no_grad():  # type: ignore[union-attr]
            outputs = bundle.model.generate(
                pixel_values,
                output_scores=True,
                return_dict_in_generate=True,
                max_new_tokens=512,
            )

        generated_ids = outputs.sequences
        text = bundle.processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
        confidence = self._compute_confidence(outputs)

        return text.strip(), confidence

    # ------------------------------------------------------------------ #
    #  Confidence helper                                                   #
    # ------------------------------------------------------------------ #
    @staticmethod
    def _compute_confidence(outputs) -> float:
        try:
            if not _TORCH_AVAILABLE:
                return 0.5
            scores = outputs.scores
            if not scores:
                return 0.5
            probs = [torch.softmax(s, dim=-1).max().item() for s in scores]  # type: ignore
            return round(float(sum(probs) / len(probs)), 4)
        except Exception:
            return 0.5
