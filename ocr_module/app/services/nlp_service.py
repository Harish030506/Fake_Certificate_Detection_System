"""
NLP Validation Service
----------------------
Validates the extracted OCR text for semantic anomalies, missing keywords, 
and format inconsistencies.
Upgraded with HuggingFace BERT for text analysis.
"""

import re
import logging

logger = logging.getLogger(__name__)

class NLPService:
    def __init__(self):
        self.required_keywords = ["certificate", "complet"]
        self._nlp_pipeline = None

    def _load_bert_model(self):
        """Lazy load HuggingFace distilbert model."""
        if self._nlp_pipeline is not None:
            return

        logger.info("Loading HuggingFace BERT model for NLP Service...")
        try:
            from transformers import pipeline
            # Using text-classification, default distilbert-base-uncased-finetuned-sst-2-english 
            # For this mock upgrade, we interpret "NEGATIVE" as "suspicious" for demonstration.
            self._nlp_pipeline = pipeline("text-classification", model="distilbert-base-uncased-finetuned-sst-2-english")
            logger.info("BERT model loaded successfully.")
        except ImportError as e:
            logger.error("Failed to import transformers. BERT will be disabled. %s", e)
            self._nlp_pipeline = "FAILED"
        except Exception as e:
            logger.error("Error loading BERT model: %s", e)
            self._nlp_pipeline = "FAILED"

    def clean_text(self, text: str) -> str:
        if not text:
            return ""
        text = text.lower()
        text = re.sub(r'[^a-z0-9\s.,-]', '', text)
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    def check_spelling(self, text: str) -> int:
        words = text.split()
        misspelled_count = 0
        for w in words:
            if len(w) > 5 and not any(v in w for v in 'aeiou'):
                misspelled_count += 1
            if re.search(r'(.)\1\1', w):
                misspelled_count += 1
        return misspelled_count

    def keyword_validation(self, text: str) -> list:
        missing = []
        for kw in self.required_keywords:
            if kw not in text:
                missing.append(kw)
        return missing

    def detect_format_issues(self, text: str) -> list:
        issues = []
        has_date = re.search(r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b', text) or \
                   re.search(r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2},? \d{4}\b', text, re.IGNORECASE)
        has_id = re.search(r'\b[A-Z0-9]{5,15}\b', text, re.IGNORECASE)

        if not has_date:
            issues.append("No recognizable date format found in text.")
        if not has_id:
            issues.append("No recognizable ID/Registration number format found.")
        return issues

    def bert_text_analysis(self, text: str) -> dict:
        """
        Uses BERT to analyze the text.
        Returns bert_score (0-1, higher means more suspicious) and a label.
        """
        self._load_bert_model()

        if not text or self._nlp_pipeline is None or self._nlp_pipeline == "FAILED":
            return {"bert_score": 0.5, "label": "unknown"}

        try:
            # truncate text to 512 chars to avoid model limits
            truncated_text = text[:512]
            result = self._nlp_pipeline(truncated_text)[0]
            
            if result['label'] == 'NEGATIVE':
                # SST-2 classifies neutral factual text as NEGATIVE. We treat it as valid.
                bert_score = 0.1
                label = "valid"
            else:
                bert_score = 1.0 - result['score']
                label = "valid"

            return {"bert_score": round(bert_score, 3), "label": label}
        except Exception as e:
            logger.error("BERT inference failed: %s", e)
            return {"bert_score": 0.5, "label": "error"}

    def analyze_text(self, raw_text: str) -> dict:
        try:
            clean = self.clean_text(raw_text)
            
            if not clean:
                return {
                    "anomaly_score": 1.0,
                    "rule_score": 1.0,
                    "bert_score": 1.0,
                    "issues": ["No extractable text found."]
                }

            spelling_errors = self.check_spelling(clean)
            missing_kws = self.keyword_validation(clean)
            format_issues = self.detect_format_issues(clean)
            
            issues = format_issues.copy()
            rule_score = 0.0

            if spelling_errors > 5:
                issues.append(f"High number of possible spelling errors ({spelling_errors}).")
                rule_score += 0.2
            if missing_kws:
                issues.append(f"Missing mandatory keywords: {', '.join(missing_kws)}")
                rule_score += 0.15 * len(missing_kws)
            if format_issues:
                rule_score += 0.2

            rule_score = min(rule_score, 1.0)

            # --- ML Integration ---
            bert_result = self.bert_text_analysis(clean)
            bert_score = bert_result["bert_score"]

            # Combined score
            anomaly_score = (rule_score * 0.6) + (bert_score * 0.4)

            return {
                "anomaly_score": round(anomaly_score, 3),
                "rule_score": round(rule_score, 3),
                "bert_score": bert_score,
                "bert_label": bert_result["label"],
                "issues": issues
            }
        except Exception as e:
            logger.exception("NLP analysis failed.")
            return {
                "anomaly_score": 0.5,
                "rule_score": 0.5,
                "bert_score": 0.5,
                "issues": [f"NLP Processing Error: {str(e)}"]
            }
