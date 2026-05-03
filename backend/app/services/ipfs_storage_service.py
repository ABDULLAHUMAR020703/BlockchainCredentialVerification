"""
ipfs_storage_service.py -- IPFS / Mock storage service for credential files.

Handles uploading files (PDF, JSON) and JSON metadata to IPFS via Pinata,
with an automatic mock fallback for offline / local development.

Mode switching:
    Set IPFS_PROVIDER in your .env file:
        IPFS_PROVIDER=pinata   -> Real Pinata IPFS uploads
        IPFS_PROVIDER=mock     -> Local mock storage (no network required)

Architecture:
    This module uses the Strategy pattern. The public `StorageService` class
    delegates to either `_PinataProvider` or `_MockProvider` based on the
    IPFS_PROVIDER env var. Both providers share the same interface.

Usage in other services:
    from app.services.ipfs_storage_service import StorageService

    storage = StorageService()                       # reads provider from .env
    cid = storage.upload_file(file_bytes, filename)  # upload raw file
    cid = storage.upload_json(metadata_dict)         # upload JSON object
    data = storage.retrieve(cid)                     # fetch back by CID
    url  = storage.get_gateway_url(cid)              # public IPFS gateway link
"""

import hashlib
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import requests

from app.config import settings

logger = logging.getLogger(__name__)

# --- Allowed file types for upload validation ---
ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "application/json",
    "image/png",
    "image/jpeg",
}
MAX_FILE_SIZE_MB = 25  # Pinata free tier limit


# ===========================================================================
#  Storage Service (public API)
# ===========================================================================

class StorageService:
    """
    Unified storage interface for IPFS uploads.

    Automatically selects between Pinata (production) and Mock (development)
    based on the IPFS_PROVIDER environment variable.

    Example:
        storage = StorageService()

        # Upload a PDF file
        cid = storage.upload_file(
            file_bytes=pdf_content,
            filename="degree_certificate.pdf",
            content_type="application/pdf",
        )

        # Upload JSON metadata
        cid = storage.upload_json({
            "title": "BSc Computer Science",
            "holder": "0xABC...",
            "issued_at": "2025-06-01",
        })

        # Retrieve content
        data = storage.retrieve(cid)

        # Get public gateway URL
        url = storage.get_gateway_url(cid)
    """

    def __init__(self):
        self.provider_name = settings.IPFS_PROVIDER.lower()

        if self.provider_name == "pinata":
            self._provider = _PinataProvider()
        else:
            self._provider = _MockProvider()

        logger.info("StorageService initialised with provider: %s", self.provider_name)

    # -- File upload (PDF, images, etc.) --

    def upload_file(
        self,
        file_bytes: bytes,
        filename: str,
        content_type: str = "application/pdf",
    ) -> dict:
        """
        Upload a binary file to IPFS.

        Args:
            file_bytes:   Raw file content as bytes.
            filename:     Original filename (e.g. "diploma.pdf").
            content_type: MIME type (e.g. "application/pdf", "application/json").

        Returns:
            dict with keys:
                cid      (str):  IPFS content identifier (CID / hash)
                filename (str):  Original filename
                size     (int):  File size in bytes
                provider (str):  "pinata" or "mock"
                timestamp(str):  ISO 8601 upload timestamp
                gateway_url(str): Public URL to access the file

        Raises:
            ValueError:  If content_type is not allowed or file exceeds size limit.
            RuntimeError: If the upload to Pinata fails.
        """
        # -- Validation ------
        if content_type not in ALLOWED_CONTENT_TYPES:
            raise ValueError(
                f"Content type '{content_type}' not allowed. "
                f"Accepted: {', '.join(sorted(ALLOWED_CONTENT_TYPES))}"
            )

        size_mb = len(file_bytes) / (1024 * 1024)
        if size_mb > MAX_FILE_SIZE_MB:
            raise ValueError(
                f"File too large ({size_mb:.1f} MB). Maximum: {MAX_FILE_SIZE_MB} MB."
            )

        logger.info(
            "Uploading file: %s (%s, %.2f KB)",
            filename, content_type, len(file_bytes) / 1024,
        )

        cid = self._provider.pin_file(file_bytes, filename, content_type)

        result = {
            "cid": cid,
            "filename": filename,
            "size": len(file_bytes),
            "provider": self.provider_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "gateway_url": self.get_gateway_url(cid),
        }

        logger.info("Upload successful - CID: %s", cid)
        return result

    # -- JSON metadata upload ------

    def upload_json(self, data: dict, name: Optional[str] = None) -> dict:
        """
        Upload a JSON metadata object to IPFS.

        Args:
            data: Dictionary to be stored as JSON on IPFS.
            name: Optional human-readable name for Pinata pin metadata.

        Returns:
            dict with keys: cid, filename, size, provider, timestamp, gateway_url
        """
        json_bytes = json.dumps(data, sort_keys=True, default=str).encode("utf-8")

        logger.info(
            "Uploading JSON metadata (%d bytes, name=%s)",
            len(json_bytes), name or "unnamed",
        )

        cid = self._provider.pin_json(data, name=name)

        result = {
            "cid": cid,
            "filename": f"{name or 'metadata'}.json",
            "size": len(json_bytes),
            "provider": self.provider_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "gateway_url": self.get_gateway_url(cid),
        }

        logger.info("JSON upload successful - CID: %s", cid)
        return result

    # -- Retrieval ----------

    def retrieve(self, cid: str) -> dict:
        """
        Retrieve content from IPFS by CID.

        Args:
            cid: The IPFS content identifier.

        Returns:
            dict -- the JSON content if retrievable,
                   or a metadata stub in mock mode.
        """
        logger.info("Retrieving CID: %s", cid)
        return self._provider.retrieve(cid)

    # -- Gateway URL ----------

    @staticmethod
    def get_gateway_url(cid: str) -> str:
        """
        Build the public IPFS gateway URL for a given CID.

        Args:
            cid: The IPFS content identifier.

        Returns:
            Full URL string (e.g. "https://gateway.pinata.cloud/ipfs/QmXyz...")
        """
        base = settings.PINATA_GATEWAY_URL.rstrip("/")
        return f"{base}/{cid}"


# ===========================================================================
#  Pinata Provider (production)
# ===========================================================================

class _PinataProvider:
    """
    Handles real IPFS uploads via Pinata's API.

    API docs: https://docs.pinata.cloud/api-reference
    """

    BASE_URL = "https://api.pinata.cloud"

    def __init__(self):
        self.api_key = settings.PINATA_API_KEY
        self.secret_key = settings.PINATA_SECRET_API_KEY

        if not self.api_key or not self.secret_key:
            logger.warning(
                "Pinata API keys not configured. "
                "Set PINATA_API_KEY and PINATA_SECRET_API_KEY in .env"
            )

    @property
    def _auth_headers(self) -> dict:
        """Standard Pinata authentication headers."""
        return {
            "pinata_api_key": self.api_key,
            "pinata_secret_api_key": self.secret_key,
        }

    def pin_file(self, file_bytes: bytes, filename: str, content_type: str) -> str:
        """
        Pin a binary file to IPFS via Pinata.

        Uses the /pinning/pinFileToIPFS endpoint.
        Returns the IPFS CID (IpfsHash).
        """
        url = f"{self.BASE_URL}/pinning/pinFileToIPFS"

        # Pinata expects multipart form data
        files = {
            "file": (filename, file_bytes, content_type),
        }

        # Optional: add metadata so the pin is identifiable in the Pinata dashboard
        pinata_metadata = json.dumps({
            "name": filename,
            "keyvalues": {
                "app": "credential-verification",
                "uploaded_at": datetime.now(timezone.utc).isoformat(),
            },
        })

        data = {
            "pinataMetadata": pinata_metadata,
        }

        try:
            resp = requests.post(
                url,
                files=files,
                data=data,
                headers=self._auth_headers,
                timeout=60,
            )
            resp.raise_for_status()
            result = resp.json()
            return result["IpfsHash"]

        except requests.exceptions.RequestException as e:
            logger.error("Pinata file upload failed: %s", e)
            raise RuntimeError(f"IPFS upload failed: {e}") from e

    def pin_json(self, data: dict, name: Optional[str] = None) -> str:
        """
        Pin a JSON object to IPFS via Pinata.

        Uses the /pinning/pinJSONToIPFS endpoint.
        Returns the IPFS CID (IpfsHash).
        """
        url = f"{self.BASE_URL}/pinning/pinJSONToIPFS"

        headers = {
            **self._auth_headers,
            "Content-Type": "application/json",
        }

        payload = {
            "pinataContent": data,
            "pinataMetadata": {
                "name": name or "credential-metadata",
                "keyvalues": {
                    "app": "credential-verification",
                },
            },
        }

        try:
            resp = requests.post(
                url, json=payload, headers=headers, timeout=30,
            )
            resp.raise_for_status()
            return resp.json()["IpfsHash"]

        except requests.exceptions.RequestException as e:
            logger.error("Pinata JSON upload failed: %s", e)
            raise RuntimeError(f"IPFS upload failed: {e}") from e

    def retrieve(self, cid: str) -> dict:
        """Fetch JSON content from IPFS via the Pinata gateway."""
        url = f"{settings.PINATA_GATEWAY_URL}{cid}"
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.RequestException as e:
            logger.error("IPFS retrieval failed for CID %s: %s", cid, e)
            raise RuntimeError(f"IPFS retrieval failed: {e}") from e


# ===========================================================================
#  Mock Provider (development)
# ===========================================================================

class _MockProvider:
    """
    In-memory mock IPFS provider for local development.

    Generates deterministic CIDs from content hashes. Stores uploads
    in-memory so retrieve() works within the same process lifetime.
    No network calls required.
    """

    def __init__(self):
        # In-memory store: CID -> { content, filename, timestamp }
        self._store: dict[str, dict] = {}
        logger.info("MockProvider initialised (no IPFS network required)")

    @staticmethod
    def _generate_cid(content: bytes) -> str:
        """Generate a deterministic mock CID from content bytes."""
        digest = hashlib.sha256(content).hexdigest()
        return f"Qm{digest[:44]}"

    def pin_file(self, file_bytes: bytes, filename: str, content_type: str) -> str:
        """Store file in memory and return a mock CID."""
        cid = self._generate_cid(file_bytes)

        self._store[cid] = {
            "type": "file",
            "filename": filename,
            "content_type": content_type,
            "size": len(file_bytes),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        logger.debug("Mock pin_file: %s -> %s", filename, cid)
        return cid

    def pin_json(self, data: dict, name: Optional[str] = None) -> str:
        """Store JSON metadata in memory and return a mock CID."""
        raw = json.dumps(data, sort_keys=True, default=str).encode("utf-8")
        cid = self._generate_cid(raw)

        self._store[cid] = {
            "type": "json",
            "name": name or "metadata",
            "content": data,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        logger.debug("Mock pin_json: %s -> %s", name or "metadata", cid)
        return cid

    def retrieve(self, cid: str) -> dict:
        """Retrieve content from the in-memory store."""
        if cid in self._store:
            entry = self._store[cid]
            return {
                "cid": cid,
                "data": entry.get("content", None),
                "filename": entry.get("filename", entry.get("name", "unknown")),
                "provider": "mock",
                "stored_at": entry.get("timestamp"),
            }

        # CID not found in memory -- return a stub
        return {
            "cid": cid,
            "data": None,
            "provider": "mock",
            "note": "CID not found in mock store (may be from a previous session)",
        }


# ===========================================================================
#  Dependency injection helper for FastAPI
# ===========================================================================

def get_storage_service() -> StorageService:
    """
    FastAPI dependency that provides a StorageService instance.

    Usage in route handlers:
        from app.services.ipfs_storage_service import get_storage_service, StorageService

        @router.post("/upload")
        async def upload(
            file: UploadFile,
            storage: StorageService = Depends(get_storage_service),
        ):
            result = storage.upload_file(await file.read(), file.filename, file.content_type)
            return result
    """
    return StorageService()
