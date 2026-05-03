"""
Append-only JSON audit log for credential lifecycle and fraud signals.

Persists to ``{JSON_DATA_DIR}/audit_logs.json`` with the same file-lock + atomic
write pattern as other JSON stores.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import settings
from app.utils.locked_json import locked_json_array_modify, read_json_array

logger = logging.getLogger(__name__)

AUDIT_LOG_FILENAME = "audit_logs.json"

EVENT_CREDENTIAL_ISSUED = "credential_issued"
EVENT_CREDENTIAL_VERIFIED = "credential_verified"
EVENT_CREDENTIAL_REVOKED = "credential_revoked"
EVENT_FRAUD_DETECTED = "fraud_detected"


def _audit_file_path() -> Path:
    return settings.JSON_DATA_DIR / AUDIT_LOG_FILENAME


def append_audit_log(
    event: str,
    *,
    user_id: int | None = None,
    credential_id: int | None = None,
    fraud_score: float | None = None,
    risk_level: str | None = None,
    tx_hash: str | None = None,
    status: str = "success",
    extra: dict[str, Any] | None = None,
) -> None:
    """
    Append one audit record (never overwrites existing entries).

    Omitted optional fields are left out of the JSON object.
    """
    entry: dict[str, Any] = {
        "event": event,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": status,
    }
    if user_id is not None:
        entry["user_id"] = user_id
    if credential_id is not None:
        entry["credential_id"] = credential_id
    if fraud_score is not None:
        entry["fraud_score"] = round(float(fraud_score), 4)
    if risk_level is not None:
        entry["risk_level"] = risk_level
    if tx_hash is not None:
        entry["tx_hash"] = tx_hash
    if extra:
        for k, v in extra.items():
            if v is not None and k not in entry:
                entry[k] = v

    path = _audit_file_path()
    try:
        with locked_json_array_modify(path) as logs:
            logs.append(entry)
        logger.debug("Audit log appended event=%s path=%s", event, path)
    except Exception:
        logger.exception("Failed to append audit log event=%s", event)


def read_audit_logs() -> list[dict[str, Any]]:
    """Return all audit entries (newest appended last)."""
    return read_json_array(_audit_file_path())
