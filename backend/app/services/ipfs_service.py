"""
DEPRECATED -- Use ipfs_storage_service instead.

This module is kept for backward compatibility only.
"""

import warnings

from app.services.ipfs_storage_service import StorageService

warnings.warn(
    "app.services.ipfs_service is deprecated. Import from app.services.ipfs_storage_service.",
    DeprecationWarning,
    stacklevel=2,
)


class IPFSService:
    """DEPRECATED -- backward-compatible wrapper around StorageService."""

    def __init__(self):
        self._storage = StorageService()

    def pin_json(self, data: dict) -> str:
        result = self._storage.upload_json(data)
        return result["cid"]

    def retrieve_json(self, cid: str) -> dict:
        return self._storage.retrieve(cid)
