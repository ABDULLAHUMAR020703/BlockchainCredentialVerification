"""
User record for JWT auth and RBAC (persisted as JSON, not ORM).
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class User(BaseModel):
    """In-memory / JSON-backed user row used by auth dependencies."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    wallet_address: str
    name: str
    email: str
    role: str
    hashed_password: str
    created_at: datetime
