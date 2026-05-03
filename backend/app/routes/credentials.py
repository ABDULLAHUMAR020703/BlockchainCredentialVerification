"""
Credential CRUD endpoints -- issue, list, revoke.
"""

import logging
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse

from app.config import settings
from app.deps.auth import require_roles
from app.models.user import User
from app.schemas.credential import CredentialCreate, CredentialResponse, MLExplanation
from app.services import storage_service as cred_store
from app.services.blockchain_service import BlockchainService, BlockchainConfigurationError
from app.services.credential_hash import (
    PAYLOAD_MISSING_FOR_VERIFICATION,
    build_commitment_dict,
    credential_hash_hex,
    generate_credential_hash,
    recomputed_hash_from_ipfs,
    retrieve_credential_storage_raw,
)
from app.services import audit_service
from app.services.ai_service import get_risk_level, resolve_credential_issuance
from app.services.ipfs_storage_service import StorageService, get_storage_service
from app.services.ml_service import MLService

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("", response_model=CredentialResponse, status_code=201)
async def issue_credential(
    payload: CredentialCreate,
    storage: StorageService = Depends(get_storage_service),
    current_user: User = Depends(require_roles("issuer")),
):
    """Issue a new credential -- applies ML fraud detection, pins to IPFS, and records on-chain."""
    ml_service = MLService()
    ml_data = {
        "gpa": payload.gpa or 0.0,
        "degree_duration": payload.degree_duration or 0,
        "enrollment_year": payload.enrollment_year or 2020,
        "graduation_year": payload.graduation_year or 2024,
        "institution_freq": payload.institution_freq or 1,
    }

    ml_result = ml_service.score_credential(ml_data)
    risk_score = float(ml_result["fraud_probability"])
    expl = dict(ml_result.get("ml_explanation") or {})

    issuance = resolve_credential_issuance(risk_score)
    risk_band = issuance["risk_band"]
    expl["risk_level"] = risk_band

    if issuance["http_reject"]:
        expl["status"] = "rejected"
        logger.warning(
            "Credential issuance rejected fraud_score=%.4f risk_level=%s decision=rejected holder=%s reasons=%s",
            risk_score,
            risk_band,
            payload.holder_address,
            expl.get("reasons", []),
        )
        audit_service.append_audit_log(
            audit_service.EVENT_FRAUD_DETECTED,
            user_id=current_user.id,
            credential_id=None,
            fraud_score=risk_score,
            risk_level=risk_band,
            tx_hash=None,
            status="rejected",
            extra={"holder_address": payload.holder_address},
        )
        return JSONResponse(
            status_code=403,
            content={
                "error": "Fraud risk in high-risk band; issuance rejected",
                "ml_risk_score": round(risk_score, 4),
                "fraud_score": round(risk_score, 4),
                "risk_level": risk_band,
                "status": "rejected",
                "reasons": expl.get("reasons", []),
            },
        )

    credential_status = issuance["credential_status"]
    decision = "accepted" if credential_status == "verified" else "flagged"
    logger.info(
        "Credential issuance ML fraud_score=%.4f risk_level=%s decision=%s status=%s holder=%s",
        risk_score,
        risk_band,
        decision,
        credential_status,
        payload.holder_address,
    )

    issued_payload = payload.model_dump()
    upload_result = storage.upload_json(issued_payload, name=payload.title)
    ipfs_hash = upload_result["cid"]

    commitment_data = build_commitment_dict(issued_payload, ipfs_hash)
    commitment = generate_credential_hash(commitment_data)
    on_chain_hex = credential_hash_hex(commitment_data)

    try:
        bc = BlockchainService()
        tx_hash = bc.issue_credential(commitment)
    except BlockchainConfigurationError as e:
        logger.error("Blockchain not operational: %s", e)
        raise HTTPException(
            status_code=500,
            detail=f"Blockchain service unavailable (registry not configured or RPC unreachable): {e}",
        ) from e
    except Exception as e:
        logger.exception("On-chain issuance failed")
        raise HTTPException(status_code=502, detail=f"Blockchain transaction failed: {e}") from e

    record = {
        "issuer_id": current_user.id,
        "holder_address": payload.holder_address,
        "credential_type": payload.credential_type,
        "title": payload.title,
        "description": payload.description,
        "ipfs_hash": ipfs_hash,
        "on_chain_hash": on_chain_hex,
        "tx_hash": tx_hash,
        "ml_risk_score": risk_score,
        "status": credential_status,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "payload": issued_payload,
    }
    saved = cred_store.save_credential(record)
    expl["status"] = credential_status
    audit_service.append_audit_log(
        audit_service.EVENT_CREDENTIAL_ISSUED,
        user_id=current_user.id,
        credential_id=int(saved["id"]),
        fraud_score=risk_score,
        risk_level=risk_band,
        tx_hash=str(tx_hash),
        status="success",
        extra={"credential_status": credential_status},
    )
    out = dict(saved)
    out["ml_explanation"] = MLExplanation.model_validate(expl)
    return CredentialResponse.model_validate(out)


@router.get("", response_model=List[CredentialResponse])
async def list_credentials(skip: int = 0, limit: int = 20):
    """List all credentials with pagination."""
    rows = cred_store.list_credentials(skip=skip, limit=limit)
    return [CredentialResponse.model_validate(r) for r in rows]


@router.get("/{id}")
async def get_credential(
    id: int,
    storage: StorageService = Depends(get_storage_service),
):
    """
    Verify using the same commitment rule as issuance: recompute keccak256 from IPFS
    payload + CID, then query the registry (no DB status / stored hash for validity).
    """
    cred = cred_store.get_credential_by_id(id)
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found")

    if not cred.get("ipfs_hash"):
        raise HTTPException(
            status_code=400,
            detail="Credential has no IPFS reference; cannot recompute commitment hash.",
        )

    try:
        credential_hash = recomputed_hash_from_ipfs(
            cred["ipfs_hash"],
            lambda c: retrieve_credential_storage_raw(cred, storage, id, c),
        )
    except ValueError as exc:
        if str(exc) == PAYLOAD_MISSING_FOR_VERIFICATION:
            raise HTTPException(status_code=400, detail=PAYLOAD_MISSING_FOR_VERIFICATION) from exc
        logger.warning("Could not recompute hash from storage: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="Could not load credential payload from storage for verification.",
        ) from exc
    except Exception as exc:
        logger.warning("Could not recompute hash from storage: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="Could not load credential payload from storage for verification.",
        ) from exc

    try:
        bc = BlockchainService()
        on_chain_valid = bc.verify_credential(credential_hash)
    except BlockchainConfigurationError as e:
        raise HTTPException(
            status_code=500,
            detail=f"Blockchain service unavailable (registry not configured or RPC unreachable): {e}",
        ) from e
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e)) from e

    return {
        "is_valid": on_chain_valid,
        "on_chain_status": "valid" if on_chain_valid else "revoked",
    }


@router.post("/{id}/revoke")
async def revoke_credential(
    id: int,
    issuer: User = Depends(require_roles("issuer")),
):
    """Revoke on-chain and mark revoked in JSON storage."""
    cred = cred_store.get_credential_by_id(id)
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found")

    if not cred.get("on_chain_hash"):
        raise HTTPException(
            status_code=400,
            detail="Cannot revoke: credential has no on-chain commitment hash.",
        )

    try:
        bc = BlockchainService()
        revoke_tx = bc.revoke_credential(cred["on_chain_hash"])
    except BlockchainConfigurationError as e:
        raise HTTPException(
            status_code=500,
            detail=f"Blockchain service unavailable (registry not configured or RPC unreachable): {e}",
        ) from e
    except Exception as e:
        logger.exception("On-chain revocation failed")
        raise HTTPException(status_code=502, detail=f"Blockchain revocation failed: {e}") from e

    cred_store.update_credential(id, {"status": "revoked"})

    fs = cred.get("ml_risk_score")
    fs_f = float(fs) if fs is not None else None
    audit_service.append_audit_log(
        audit_service.EVENT_CREDENTIAL_REVOKED,
        user_id=issuer.id,
        credential_id=id,
        fraud_score=fs_f,
        risk_level=get_risk_level(fs_f) if fs_f is not None else None,
        tx_hash=str(revoke_tx),
        status="success",
    )

    return {"message": "Credential revoked", "id": id, "revoke_tx_hash": revoke_tx}
