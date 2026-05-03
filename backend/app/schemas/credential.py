"""
Pydantic schemas for credential endpoints.
"""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class MLExplanation(BaseModel):
    """Human-readable fraud scoring layer for issuance and demos."""

    fraud_score: float
    risk_level: str  # Safe | Suspicious | High Risk
    status: Optional[str] = None  # verified | flagged | rejected (403)
    reasons: list[str] = Field(default_factory=list)
    shap_used: bool = False


class CredentialCreate(BaseModel):
    holder_address: str = Field(..., min_length=42, max_length=42)
    credential_type: str
    title: str
    description: Optional[str] = None
    
    # ML features
    gpa: Optional[float] = None
    degree_duration: Optional[int] = None
    enrollment_year: Optional[int] = None
    graduation_year: Optional[int] = None
    institution_freq: Optional[int] = None


class CredentialResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    issuer_id: int
    holder_address: str
    credential_type: str
    title: str
    description: Optional[str]
    ipfs_hash: Optional[str]
    on_chain_hash: Optional[str] = None
    tx_hash: Optional[str]
    ml_risk_score: Optional[float]
    status: str
    created_at: datetime
    ml_explanation: Optional[MLExplanation] = None
    # Issuance JSON copy for mock / offline verification (optional on older rows)
    payload: Optional[dict[str, Any]] = None


class VerificationResult(BaseModel):
    credential_id: int
    is_valid: bool
    on_chain_verified: bool
    ml_risk_score: float
    confidence: float
    recommendation: str                                           # "approve" | "review" | "reject"
    commitment_integrity: Optional[bool] = None                   # IPFS payload ↔ stored hash (same keccak rule)
