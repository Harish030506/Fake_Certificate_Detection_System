'''Binary Classifier Service
--------------------------------
Provides a lightweight XGBoost‑based binary model that predicts whether a certificate is *genuine* (0) or *fake* (1) using the same feature set already produced by the OCR / CV / NLP pipeline.

If the model file does not exist, a synthetic dummy model is trained automatically so the service works out‑of‑the‑box.
'''

import os
import logging
import numpy as np
import pickle

logger = logging.getLogger(__name__)

class BinaryClassifier:
    """Train (if needed) and load a binary XGBoost model.

    Prediction returns a dict: {
        "label": "genuine" | "fake",
        "confidence": <float 0-1>
    }
    """
    def __init__(self, model_path: str = "models/binary_xgb.pkl"):
        self.model_path = model_path
        self._model = None
        os.makedirs(os.path.dirname(self.model_path) or ".", exist_ok=True)
        if not os.path.exists(self.model_path):
            self._train_dummy_model()

    def _train_dummy_model(self):
        """
        [DEPRECATED] Creates a dummy dataset and trains a dummy model.
        In production, we must rely on a model trained on real telemetry data.
        """
        logger.error(
            "Production Error: Missing trained XGBoost model at %s. "
            "Please run 'train_xgboost.py' with real telemetry data to create the model.", 
            self.model_path
        )
        raise RuntimeError(f"Missing trained model at {self.model_path}. Dummy generation is disabled in production.")

    def _load_model(self):
        if self._model is not None:
            return
        try:
            with open(self.model_path, "rb") as f:
                self._model = pickle.load(f)
        except Exception as e:
            logger.error("Failed to load binary XGBoost model: %s", e)
            self._model = None

    def predict(self, features: list) -> dict:
        """Predict genuineness.

        Parameters
        ----------
        features: list of 7 floats in the order described above.

        Returns
        -------
        dict with keys ``label`` ("genuine" or "fake") and ``confidence`` (0‑1).
        """
        self._load_model()
        if self._model is None:
            raise RuntimeError("Binary classifier model is unavailable.")
        X = np.array([features])
        prob_fake = float(self._model.predict_proba(X)[0][1])
        label = "fake" if prob_fake >= 0.5 else "genuine"
        confidence = prob_fake if label == "fake" else 1 - prob_fake
        return {"label": label, "confidence": round(confidence, 3)}

def get_binary_classifier() -> BinaryClassifier:
    return BinaryClassifier()
