"""
Pydantic schemas for user endpoints.
"""

from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    wallet_address: str = Field(..., min_length=42, max_length=42)
    name: str
    email: str
    password: str = Field(..., min_length=8)
    role: str = "holder"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    wallet_address: str
    name: str
    email: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
