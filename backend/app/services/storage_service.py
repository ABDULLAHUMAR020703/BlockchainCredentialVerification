"""
JSON file persistence for issued credentials (no database).

Uses ``data/credentials.json`` (under ``JSON_DATA_DIR``) with file locking and
atomic writes — see ``app.utils.locked_json``.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from app.config import settings
from app.utils.locked_json import locked_json_array_modify, read_json_array

logger = logging.getLogger(__name__)


def _credentials_file() -> Path:
    return settings.JSON_DATA_DIR / "credentials.json"


def save_credential(data: dict[str, Any]) -> dict[str, Any]:
    """
    Append a new credential with auto-increment ``id``. Mutates a copy of ``data``;
    does not persist ``id`` from the caller.
    """
    path = _credentials_file()
    saved: dict[str, Any] | None = None
    with locked_json_array_modify(path) as items:
        next_id = max((int(row["id"]) for row in items if row.get("id") is not None), default=0) + 1
        row = {**data, "id": next_id}
        items.append(row)
        saved = row
    logger.info("Saved credential id=%s to %s", saved["id"], path)
    return saved


def get_credential_by_id(id: int) -> dict[str, Any] | None:
    """Return one credential dict or None."""
    path = _credentials_file()
    for row in read_json_array(path):
        if int(row.get("id", -1)) == int(id):
            return dict(row)
    return None


def update_credential(id: int, data: dict[str, Any]) -> dict[str, Any] | None:
    """Merge ``data`` into the row with ``id``. Returns updated row or None if missing."""
    path = _credentials_file()
    updated: dict[str, Any] | None = None
    with locked_json_array_modify(path) as items:
        for i, row in enumerate(items):
            if int(row.get("id", -1)) == int(id):
                merged = {**row, **data}
                items[i] = merged
                updated = merged
                break
    if updated:
        logger.info("Updated credential id=%s", id)
    return updated


def list_credentials(*, skip: int = 0, limit: int = 20) -> list[dict[str, Any]]:
    """Return credentials with pagination (stable order: ascending id)."""
    path = _credentials_file()
    sorted_rows = sorted(read_json_array(path), key=lambda r: int(r.get("id", 0)))
    slice_ = sorted_rows[skip : skip + limit]
    return [dict(r) for r in slice_]
