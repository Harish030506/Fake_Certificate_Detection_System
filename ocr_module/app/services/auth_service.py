import json
import os
import hashlib
import random
import uuid
import logging
from typing import Optional

logger = logging.getLogger(__name__)

USERS_DB_PATH = "data/users_db.json"

class AuthService:
    def __init__(self):
        self._ensure_db()
        # In-memory store for pending OTPs and active sessions
        # Format: { "email": { "otp": "123456", "user_data": {...} } }
        self._pending_otps = {}
        # Format: { "session_token": { "email": "...", "name": "...", "role": "..." } }
        self._sessions = {}

    def _ensure_db(self):
        os.makedirs(os.path.dirname(USERS_DB_PATH), exist_ok=True)
        if not os.path.exists(USERS_DB_PATH):
            # Seed with a default admin
            default_db = {
                "admin@certguard.ai": {
                    "name": "Admin User",
                    "role": "admin",
                    "password_hash": self._hash_password("password123")
                }
            }
            with open(USERS_DB_PATH, "w") as f:
                json.dump(default_db, f, indent=4)

    def _load_db(self) -> dict:
        with open(USERS_DB_PATH, "r") as f:
            return json.load(f)

    def _save_db(self, db: dict):
        with open(USERS_DB_PATH, "w") as f:
            json.dump(db, f, indent=4)

    def _hash_password(self, password: str) -> str:
        # Using simple SHA-256 for the prototype without external dependencies
        return hashlib.sha256(password.encode('utf-8')).hexdigest()

    def signup_trigger_otp(self, email: str, name: str, password: str, role: str) -> bool:
        db = self._load_db()
        email = email.lower()
        if email in db:
            return False # User already exists
            
        # Generate 6-digit OTP
        otp = str(random.randint(100000, 999999))
        self._pending_otps[email] = {
            "otp": otp,
            "user_data": {
                "email": email,
                "name": name,
                "role": role,
                "password_hash": self._hash_password(password)
            }
        }
        
        self._send_otp_email(email, otp)
        return True

    def login(self, email: str, password: str) -> Optional[str]:
        db = self._load_db()
        email = email.lower()
        
        if email not in db:
            return None
            
        if db[email]["password_hash"] != self._hash_password(password):
            return None
            
        # Login correct, generate session token directly
        session_token = str(uuid.uuid4())
        self._sessions[session_token] = {
            "email": email,
            "name": db[email]["name"],
            "role": db[email]["role"]
        }
        return session_token

    def _send_otp_email(self, email: str, otp: str):
        """
        Sends an email with the OTP. If SMTP credentials are not set in the environment,
        it falls back to printing the OTP to the console.
        """
        smtp_user = os.getenv("SMTP_USER")
        smtp_pass = os.getenv("SMTP_PASS")
        
        if smtp_user and smtp_pass:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart
            
            try:
                msg = MIMEMultipart()
                msg['From'] = smtp_user
                msg['To'] = email
                msg['Subject'] = "Your CertGuard AI Verification Code"
                
                body = f"Welcome to CertGuard AI!\n\nYour 6-digit verification code is: {otp}\n\nPlease enter this code to complete your registration."
                msg.attach(MIMEText(body, 'plain'))
                
                # Assuming Gmail SMTP for this example
                server = smtplib.SMTP('smtp.gmail.com', 587)
                server.starttls()
                server.login(smtp_user, smtp_pass)
                text = msg.as_string()
                server.sendmail(smtp_user, email, text)
                server.quit()
                logger.info("Real OTP email sent successfully to %s", email)
                return
            except Exception as e:
                logger.error("Failed to send real OTP email: %s. Falling back to console print.", e)
        
        # Fallback to console print if no credentials or sending fails
        print("\n" + "="*50)
        print(f"[MOCK EMAIL] SENT TO: {email}")
        print(f"Your CertGuard Registration OTP is: {otp}")
        print("="*50 + "\n")
        logger.info("OTP generated and sent (mocked) to %s", email)

    def verify_otp(self, email: str, otp: str) -> Optional[str]:
        email = email.lower()
        if email not in self._pending_otps:
            return None
            
        pending = self._pending_otps[email]
        if pending["otp"] != otp:
            return None
            
        # Save the new user to the DB
        db = self._load_db()
        db[email] = {
            "name": pending["user_data"]["name"],
            "role": pending["user_data"]["role"],
            "password_hash": pending["user_data"]["password_hash"]
        }
        self._save_db(db)
        
        # Automatically log them in by generating a session token
        session_token = str(uuid.uuid4())
        self._sessions[session_token] = {
            "email": email,
            "name": pending["user_data"]["name"],
            "role": pending["user_data"]["role"]
        }
        
        # Clean up pending OTP
        del self._pending_otps[email]
        
        return session_token

    def get_user_by_token(self, token: str) -> Optional[dict]:
        return self._sessions.get(token)

    def get_all_users(self) -> list:
        db = self._load_db()
        users = []
        for email, data in db.items():
            users.append({
                "email": email,
                "name": data["name"],
                "role": data["role"]
            })
        return users
