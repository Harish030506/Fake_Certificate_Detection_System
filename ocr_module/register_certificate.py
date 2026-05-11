import sys
import os
import json
import hashlib

from app.services.ocr_service import OCRService

def register_certificate(filepath: str):
    print(f"Registering certificate: {filepath}")
    
    if not os.path.exists(filepath):
        print(f"Error: File not found - {filepath}")
        return

    # Determine content type
    ext = filepath.lower().split('.')[-1]
    if ext == 'pdf':
        content_type = "application/pdf"
    elif ext in ['jpg', 'jpeg']:
        content_type = "image/jpeg"
    elif ext == 'png':
        content_type = "image/png"
    else:
        print("Unsupported file format. Please use PDF, JPG, or PNG.")
        return

    # Read file bytes
    with open(filepath, 'rb') as f:
        raw_bytes = f.read()

    print("Running OCR to extract text...")
    ocr = OCRService()
    try:
        ocr_result = ocr.process(raw_bytes, content_type, os.path.basename(filepath))
        raw_text = ocr_result.get("raw_text", "")
    except Exception as e:
        print(f"Failed to process certificate: {e}")
        return

    if not raw_text:
        print("Warning: No text could be extracted from this certificate.")
        return

    # Calculate Hash
    cert_hash = hashlib.sha256(raw_text.encode('utf-8')).hexdigest()
    print(f"Generated SHA-256 Hash: {cert_hash}")

    # Load Database
    db_path = "data/blockchain_db.json"
    if os.path.exists(db_path):
        with open(db_path, 'r') as f:
            db = json.load(f)
    else:
        db = []

    # Update Database
    if cert_hash not in db:
        db.append(cert_hash)
        # Make sure directory exists
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        with open(db_path, 'w') as f:
            json.dump(db, f, indent=4)
        print("✅ Successfully registered the certificate on the local 'Blockchain' database!")
    else:
        print("ℹ️ This certificate is already registered in the database.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python register_certificate.py <path_to_marksheet_image_or_pdf>")
    else:
        register_certificate(sys.argv[1])
