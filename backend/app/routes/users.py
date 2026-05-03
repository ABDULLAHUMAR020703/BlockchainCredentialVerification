"""
User registration and authentication endpoints.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from passlib.context import CryptContext

from app.schemas.user import UserCreate, UserResponse, TokenResponse
from app.services import user_storage_service as user_store
from app.utils.auth import create_access_token

router = APIRouter()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(payload: UserCreate):
    """Register a new user (issuer, verifier, or holder)."""
    if user_store.email_exists(payload.email):
        raise HTTPException(status_code=400, detail="Email already registered")
    if user_store.wallet_exists(payload.wallet_address):
        raise HTTPException(status_code=400, detail="Wallet address already registered")

    row = {
        "wallet_address": payload.wallet_address,
        "name": payload.name,
        "email": payload.email,
        "role": payload.role,
        "hashed_password": pwd_context.hash(payload.password),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    saved = user_store.save_user(row)
    return UserResponse.model_validate(saved)


@router.post("/login", response_model=TokenResponse)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """Authenticate with OAuth2 password flow (username = email) and return a JWT."""
    user = user_store.get_user_by_email(form_data.username)
    if not user or not pwd_context.verify(form_data.password, user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token(data={"sub": str(user["id"]), "role": user["role"]})
    return TokenResponse(access_token=token)
