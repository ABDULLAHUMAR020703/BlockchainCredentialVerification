"""
Verification endpoint -- combines on-chain check with ML fraud scoring.
"""

from fastapi import APIRouter, Depends, HTTPException

from app.config import settings
from app.deps.auth import require_roles
from app.models.user import User
from app.schemas.credential import VerificationResult
from app.services import audit_service, storage_service as cred_store
from app.services.ai_service import get_risk_level
from app.services.blockchain_service import BlockchainService, BlockchainConfigurationError
from app.services.credential_hash import (
    PAYLOAD_MISSING_FOR_VERIFICATION,
    hash_equals_hex,
    payload_from_ipfs_retrieval,
    recomputed_hash_from_ipfs,
    retrieve_credential_storage_raw,
)
from app.services.ipfs_storage_service import StorageService, get_storage_service
from app.services.ml_service import MLService

router = APIRouter()


@router.get("/{credential_id}", response_model=VerificationResult)
async def verify_credential(
    credential_id: int,
    storage: StorageService = Depends(get_storage_service),
    verifier: User = Depends(require_roles("verifier")),
):
    """
    Multi-layer verification pipeline:
    1. Fetch credential from JSON store
    2. Verify on-chain existence via smart contract
    3. Run ML fraud-detection model
    4. Return composite result
    """
    cred = cred_store.get_credential_by_id(credential_id)
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found")

    if not cred.get("on_chain_hash"):
        raise HTTPException(
            status_code=400,
            detail="Credential has no on-chain commitment; cannot verify on-chain.",
        )
    commitment_integrity: bool | None = None
    if cred.get("ipfs_hash"):
        try:
            recomputed = recomputed_hash_from_ipfs(
                cred["ipfs_hash"],
                lambda c: retrieve_credential_storage_raw(cred, storage, credential_id, c),
            )
            commitment_integrity = hash_equals_hex(recomputed, cred["on_chain_hash"])
        except ValueError as exc:
            if str(exc) == PAYLOAD_MISSING_FOR_VERIFICATION:
                raise HTTPException(status_code=400, detail=PAYLOAD_MISSING_FOR_VERIFICATION) from exc
            commitment_integrity = False
        except Exception:
            commitment_integrity = False

    try:
        bc = BlockchainService()
        on_chain_valid = bc.verify_credential(cred["on_chain_hash"])
    except BlockchainConfigurationError as e:
        raise HTTPException(
            status_code=500,
            detail=f"Blockchain service unavailable (registry not configured or RPC unreachable): {e}",
        ) from e

    ipfs_payload: dict | None = None
    if cred.get("ipfs_hash"):
        try:
            raw = retrieve_credential_storage_raw(
                cred, storage, credential_id, cred["ipfs_hash"]
            )
            ipfs_payload = payload_from_ipfs_retrieval(raw)
        except ValueError as exc:
            if str(exc) == PAYLOAD_MISSING_FOR_VERIFICATION:
                raise HTTPException(status_code=400, detail=PAYLOAD_MISSING_FOR_VERIFICATION) from exc
            ipfs_payload = None
        except Exception:
            ipfs_payload = None

    ml_features = MLService.credential_to_ml_feature_dict(cred, ipfs_payload=ipfs_payload)

    if cred.get("ml_risk_score") is not None:
        risk_score = float(cred["ml_risk_score"])
        confidence = max(risk_score, 1.0 - risk_score)
    else:
        ml = MLService()
        risk_score, confidence = ml.predict_risk(ml_features)

    storage_ok = commitment_integrity is not False
    if risk_score < 0.3 and on_chain_valid and storage_ok:
        recommendation = "approve"
    elif risk_score > 0.7 or not on_chain_valid or not storage_ok:
        recommendation = "reject"
    else:
        recommendation = "review"

    cred_store.update_credential(credential_id, {"ml_risk_score": risk_score})

    risk_band = get_risk_level(risk_score)
    tx = cred.get("tx_hash")
    audit_service.append_audit_log(
        audit_service.EVENT_CREDENTIAL_VERIFIED,
        user_id=verifier.id,
        credential_id=credential_id,
        fraud_score=risk_score,
        risk_level=risk_band,
        tx_hash=str(tx) if tx else None,
        status="success",
        extra={
            "recommendation": recommendation,
            "on_chain_verified": on_chain_valid,
            "is_valid": on_chain_valid and risk_score < 0.5 and storage_ok,
        },
    )
    if recommendation == "reject" or risk_score >= float(settings.ML_HIGH_RISK_THRESHOLD):
        audit_service.append_audit_log(
            audit_service.EVENT_FRAUD_DETECTED,
            user_id=verifier.id,
            credential_id=credential_id,
            fraud_score=risk_score,
            risk_level=risk_band,
            tx_hash=str(tx) if tx else None,
            status="flagged",
            extra={"recommendation": recommendation, "source": "verification_pipeline"},
        )

    return VerificationResult(
        credential_id=credential_id,
        is_valid=on_chain_valid and risk_score < 0.5 and storage_ok,
        on_chain_verified=on_chain_valid,
        ml_risk_score=round(risk_score, 4),
        confidence=round(confidence, 4),
        recommendation=recommendation,
        commitment_integrity=commitment_integrity,
    )
