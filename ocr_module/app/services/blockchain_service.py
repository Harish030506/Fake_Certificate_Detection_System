"""
Blockchain Verification Service
-------------------------------
Upgraded simulating a secure ledger in `data/blockchain_db.json`.
"""

import os
import json
import hashlib
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class BlockchainService:
    def __init__(self, db_path: str = "data/blockchain_db.json"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path) or ".", exist_ok=True)
        self._ensure_db_exists()

    def _ensure_db_exists(self):
        if not os.path.exists(self.db_path):
            with open(self.db_path, "w") as f:
                json.dump({}, f)

    def generate_hash(self, text: str) -> str:
        normalized = " ".join(text.split()).strip().lower()
        return hashlib.sha256(normalized.encode('utf-8')).hexdigest()

    def verify_certificate(self, text: str) -> dict:
        if not text.strip():
            return {"verified": False, "hash": None}

        try:
            cert_hash = self.generate_hash(text)
            
            with open(self.db_path, "r") as f:
                db = json.load(f)
                
            is_verified = cert_hash in db
            
            return {
                "verified": is_verified,
                "hash": cert_hash
            }
        except Exception as e:
            logger.exception("Blockchain verification failed.")
            return {"verified": False, "hash": None}

    def add_certificate(self, text: str, issuer: str = "Unknown") -> str:
        """
        Adds a certificate hash to the JSON db simulating a blockchain transaction.
        """
        cert_hash = self.generate_hash(text)
        try:
            with open(self.db_path, "r") as f:
                db = json.load(f)
                
            db[cert_hash] = {
                "hash": cert_hash,
                "timestamp": datetime.utcnow().isoformat(),
                "issuer": issuer
            }
            
            with open(self.db_path, "w") as f:
                json.dump(db, f, indent=4)
                
            return cert_hash
        except Exception as e:
            logger.exception("Failed to add certificate to blockchain.")
            return None
