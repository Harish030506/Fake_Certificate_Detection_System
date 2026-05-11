"""
Decision Engine Service
-----------------------
Aggregates scores using a trained XGBoost classifier to make a final determination 
on whether a certificate is genuine, fake, or suspicious.
"""

import os
import logging
import numpy as np
from app.services.binary_classifier import get_binary_classifier

logger = logging.getLogger(__name__)

class DecisionService:
    def __init__(self):
        self._binary_classifier = get_binary_classifier()

    def ml_decision(self, features: list) -> dict:
        """
        Uses the trained XGBoost model from BinaryClassifier to make a prediction.
        features: [ocr_conf, cv_score, cnn_score, nlp_score, bert_score, tmpl_score, bc_verified]
        """
        result = self._binary_classifier.predict(features)
        
        return {
            "final_status": result["label"],
            "confidence": result["confidence"]
        }

    def make_decision(
        self, 
        ocr_confidence: float, 
        cv_score: float, 
        cnn_score: float,
        nlp_score: float, 
        bert_score: float,
        template_score: float, 
        blockchain_verified: bool
    ) -> dict:
        
        reasons = []
        
        # 1. Absolute guarantee
        if blockchain_verified:
            reasons.append("Blockchain verification passed. Certificate is absolutely authentic.")
            return {
                "final_status": "genuine",
                "confidence": 1.0,
                "reasons": reasons
            }

        # 2. ML Prediction
        features = [
            ocr_confidence,
            cv_score,
            cnn_score,
            nlp_score,
            bert_score,
            template_score,
            1 if blockchain_verified else 0
        ]
        
        try:
            ml_result = self.ml_decision(features)
            final_status = ml_result["final_status"]
            confidence = ml_result["confidence"]
        except Exception as e:
            logger.warning("ML decision failed (%s), falling back to rule-based logic.", e)
            # Rule-based fallback
            total_score = (ocr_confidence * 0.2) + ((1.0 - cv_score) * 0.2) + ((1.0 - cnn_score) * 0.2) + ((1.0 - nlp_score) * 0.1) + ((1.0 - bert_score) * 0.1) + (template_score * 0.2)
            if total_score >= 0.75:
                final_status = "genuine"
            elif total_score <= 0.4:
                final_status = "fake"
            else:
                final_status = "suspicious"
            confidence = total_score

        # Add logic-based reasoning regardless of whether ML or Rule was used
        if cv_score >= 0.5:
            reasons.append(f"Visual anomalies detected (CV Fraud Score: {cv_score:.2f}).")
        if cnn_score >= 0.6:
            reasons.append(f"CNN detected structural forgery (CNN Score: {cnn_score:.2f}).")
        if nlp_score >= 0.5:
            reasons.append(f"Textual anomalies detected (NLP Score: {nlp_score:.2f}).")
        if bert_score >= 0.6:
            reasons.append(f"BERT detected suspicious context (BERT Score: {bert_score:.2f}).")
        if template_score <= 0.3:
            reasons.append(f"Poor match with official templates (Template Score: {template_score:.2f}).")

        if final_status == "genuine" and not reasons:
            reasons.append("All checks passed successfully.")

        # Insert a high-level summary explanation at the beginning
        if final_status == "fake":
            summary = f"The Binary Classifier predicts this certificate is FAKE with {confidence*100:.1f}% confidence based on the following anomaly scores:"
        elif final_status == "suspicious":
            summary = f"The system marked this certificate as SUSPICIOUS (Confidence: {confidence*100:.1f}%) and requires manual review due to:"
        else:
            summary = f"The AI verified this certificate as GENUINE with {confidence*100:.1f}% confidence. No significant anomalies detected."
            
        reasons.insert(0, summary)

        return {
            "final_status": final_status,
            "confidence": round(confidence, 3),
            "reasons": reasons
        }
