from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel
import logging
from typing import Optional
from app.services.auth_service import AuthService

logger = logging.getLogger(__name__)
router = APIRouter()
auth_service = AuthService()

# Dependency to verify token
def get_current_user(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
    token = authorization.split("Bearer ")[1]
    user = auth_service.get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    return user

def get_current_user_optional(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.split("Bearer ")[1]
    return auth_service.get_user_by_token(token)


class SignupRequest(BaseModel):
    name: str
    email: str
    password: str
    role: str

class LoginRequest(BaseModel):
    email: str
    password: str

class VerifyOTPRequest(BaseModel):
    email: str
    otp: str

@router.post("/signup")
def signup(req: SignupRequest):
    success = auth_service.signup_trigger_otp(req.email, req.name, req.password, req.role)
    if not success:
        raise HTTPException(status_code=400, detail="Email already registered")
    return {"message": "OTP sent to email. Please verify."}

@router.post("/verify-otp")
def verify_otp(req: VerifyOTPRequest):
    token = auth_service.verify_otp(req.email, req.otp)
    if not token:
        raise HTTPException(status_code=401, detail="Invalid OTP")
    
    user_data = auth_service.get_user_by_token(token)
    return {
        "token": token,
        "user": user_data
    }

@router.post("/login")
def login(req: LoginRequest):
    token = auth_service.login(req.email, req.password)
    if not token:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    user_data = auth_service.get_user_by_token(token)
    return {
        "token": token,
        "user": user_data
    }

@router.get("/me")
def get_me(user: dict = Depends(get_current_user)):
    return {"user": user}

@router.get("/users")
def get_users(user: dict = Depends(get_current_user)):
    # Optional: check if user['role'] == 'admin' here
    return {"users": auth_service.get_all_users()}
