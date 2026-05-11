import json
import os
import uuid
from datetime import datetime
from typing import List, Dict

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "history_db.json")

class HistoryService:
    def __init__(self):
        self.db_path = DB_PATH
        self._ensure_db()

    def _ensure_db(self):
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        if not os.path.exists(self.db_path):
            with open(self.db_path, "w", encoding="utf-8") as f:
                json.dump([], f)

    def _load_db(self) -> List[Dict]:
        try:
            with open(self.db_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []

    def _save_db(self, data: List[Dict]):
        with open(self.db_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)

    def save_scan(self, user: dict, filename: str, result: dict):
        db = self._load_db()
        
        # Extract basic info
        ocr = result.get("ocr_data", {})
        dec = result.get("final_decision", {})
        
        name = ocr.get("name") or "Unknown"
        inst = ocr.get("university") or "Unknown"
        degree = ocr.get("degree") or "Unknown"
        status = dec.get("final_status", "review") # genuine, fake, review
        conf = dec.get("confidence", 0.0) * 100
        
        # Build record
        record = {
            "id": str(uuid.uuid4()),
            "uploader_email": user.get("email", "guest") if user else "guest",
            "uploader_name": user.get("name", "Guest") if user else "Guest",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "filename": filename,
            "extracted_name": name,
            "institution": inst,
            "degree": degree,
            "status": status,
            "confidence": round(conf, 1),
            "reasons": dec.get("reasons", [])
        }
        
        db.insert(0, record) # Prepend
        self._save_db(db)
        return record

    def get_history(self, user: dict = None) -> List[Dict]:
        db = self._load_db()
        if user and user.get("role") != "admin":
            db = [r for r in db if r.get("uploader_email") == user.get("email")]
        return db

    def get_stats(self, user: dict = None) -> Dict:
        db = self.get_history(user)
        total = len(db)
        genuine = sum(1 for r in db if r["status"] == "genuine")
        fake = sum(1 for r in db if r["status"] == "fake")
        review = sum(1 for r in db if r["status"] == "review")
        
        return {
            "total": total,
            "genuine": genuine,
            "fake": fake,
            "review": review,
            "genuine_percent": round((genuine / total * 100), 1) if total > 0 else 0.0,
            "fake_percent": round((fake / total * 100), 1) if total > 0 else 0.0,
            "review_percent": round((review / total * 100), 1) if total > 0 else 0.0,
        }
