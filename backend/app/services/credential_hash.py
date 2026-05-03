"""
Canonical credential commitment hashing.

Single source of truth for the bytes32 used on-chain, in verification, and as the
cryptographic binding to the IPFS payload (storage reference).
"""

from __future__ import annotations

import json
from typing import Any, Mapping

from web3 import Web3

# Used by routes to return HTTP 400 in mock mode when ``credentials.json`` has no ``payload``.
PAYLOAD_MISSING_FOR_VERIFICATION = "Payload missing for verification"


def _wrap_stored_payload(payload: dict) -> dict:
    """Wrap JSON-stored issuance payload so ``payload_from_ipfs_retrieval`` accepts it."""
    return {"data": dict(payload), "provider": "credentials_json"}


def retrieve_credential_storage_raw(
    cred: Mapping[str, Any],
    storage: Any,
    credential_id: int,
    cid: str,
) -> dict:
    """
    Return the same shape as ``StorageService.retrieve`` (for ``payload_from_ipfs_retrieval``).

    - ``IPFS_PROVIDER=mock``: load only from ``cred["payload"]`` in ``credentials.json`` (no IPFS /
      in-memory mock store). Raises ``ValueError(PAYLOAD_MISSING_FOR_VERIFICATION)`` if absent.
    - ``pinata``: fetch via ``storage.retrieve``; on failure fall back to ``cred["payload"]`` if present.
    """
    from app.config import settings

    print("Loading payload for credential:", credential_id)

    local = cred.get("payload")
    provider = str(settings.IPFS_PROVIDER or "mock").strip().lower()

    if provider == "mock":
        if isinstance(local, dict) and local.get("holder_address"):
            return _wrap_stored_payload(local)
        raise ValueError(PAYLOAD_MISSING_FOR_VERIFICATION)

    try:
        return storage.retrieve(cid)
    except Exception:
        if isinstance(local, dict) and local.get("holder_address"):
            return _wrap_stored_payload(local)
        raise


def canonical_json_dumps(data: Mapping[str, Any]) -> str:
    """
    Deterministic JSON string for hashing.

    - Sorted keys (canonical object ordering)
    - No insignificant whitespace (compact separators)
    - default=str for dates/decimals; UTF-8 preserved (ensure_ascii=False)
    """
    return json.dumps(dict(data), sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False)


def generate_credential_hash(data: dict) -> bytes:
    """
    Keccak-256 over the canonical UTF-8 JSON encoding of `data`.

    Returns exactly 32 bytes (EVM bytes32). Same bytes must be used for:
      - smart contract issue / verify / revoke
      - API verification and integrity checks
      - cross-checking against the IPFS document (see build_commitment_dict).
    """
    canonical = canonical_json_dumps(data)
    return bytes(Web3.keccak(text=canonical))


def credential_hash_hex(data: dict) -> str:
    """0x-prefixed hex encoding of generate_credential_hash(data)."""
    return Web3.to_hex(generate_credential_hash(data))


def build_commitment_dict(issued_payload: dict, ipfs_cid: str) -> dict:
    """
    Build the dict that is hashed for issuance.

    The IPFS CID is part of the commitment so the on-chain digest binds both the
    stored document (storage reference) and its content fingerprint location.
    """
    merged = dict(issued_payload)
    merged["ipfs_hash"] = ipfs_cid
    return merged


def payload_from_ipfs_retrieval(retrieved: Any) -> dict:
    """
    Normalise StorageService.retrieve() output to the credential JSON dict.

    - Mock provider wraps JSON in {"data": {...}, "cid", ...}
    - Pinata/gateway typically returns the credential object at the root
    """
    if not isinstance(retrieved, dict):
        raise ValueError("IPFS retrieval did not return an object")

    inner = retrieved.get("data")
    if isinstance(inner, dict):
        return dict(inner)

    if "holder_address" not in retrieved:
        raise ValueError("Credential JSON missing holder_address")

    wrapper_only = {"cid", "provider", "stored_at", "filename", "note", "gateway_url"}
    return {k: v for k, v in retrieved.items() if k not in wrapper_only}


def recomputed_hash_from_ipfs(
    ipfs_cid: str,
    retrieve_fn,
) -> bytes:
    """
    Rebuild commitment hash from live storage (same rule as issuance).

    Args:
        ipfs_cid: CID stored on the credential row
        retrieve_fn: Callable[[str], dict] e.g. lambda c: storage.retrieve(c)
    """
    raw = retrieve_fn(ipfs_cid)
    payload = payload_from_ipfs_retrieval(raw)
    commitment = build_commitment_dict(payload, ipfs_cid)
    return generate_credential_hash(commitment)


def hash_equals_hex(commitment_bytes: bytes, stored_hex: str) -> bool:
    """Constant-time friendly comparison of 32 bytes to 0x-prefixed hex commitment."""
    try:
        expected = bytes.fromhex(stored_hex[2:] if stored_hex.startswith("0x") else stored_hex)
    except ValueError:
        return False
    return len(expected) == 32 and len(commitment_bytes) == 32 and commitment_bytes == expected
