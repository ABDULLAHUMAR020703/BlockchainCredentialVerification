"""
Audit log read API (append-only store is written from credential / verify flows).
"""

from fastapi import APIRouter, Depends

from app.deps.auth import require_roles
from app.models.user import User
from app.services import audit_service

router = APIRouter()


@router.get("")
async def list_audit_logs(_viewer: User = Depends(require_roles("issuer", "verifier"))):
    """Return all rows from ``audit_logs.json`` (oldest first)."""
    return audit_service.read_audit_logs()
