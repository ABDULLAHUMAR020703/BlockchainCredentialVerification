"""
JSON file persistence for users (registration / JWT lookup).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from app.config import settings
from app.utils.locked_json import locked_json_array_modify, read_json_array

logger = logging.getLogger(__name__)


def _users_file() -> Path:
    return settings.JSON_DATA_DIR / "users.json"


def save_user(data: dict[str, Any]) -> dict[str, Any]:
    """Insert user with auto-increment id."""
    path = _users_file()
    saved: dict[str, Any] | None = None
    with locked_json_array_modify(path) as items:
        next_id = max((int(row["id"]) for row in items if row.get("id") is not None), default=0) + 1
        row = {**data, "id": next_id}
        items.append(row)
        saved = row
    logger.info("Saved user id=%s email=%s", saved["id"], saved.get("email"))
    return saved


def get_user_by_id(user_id: int) -> dict[str, Any] | None:
    path = _users_file()
    for row in read_json_array(path):
        if int(row.get("id", -1)) == int(user_id):
            return dict(row)
    return None


def get_user_by_email(email: str) -> dict[str, Any] | None:
    path = _users_file()
    em = email.strip().lower()
    for row in read_json_array(path):
        if str(row.get("email", "")).strip().lower() == em:
            return dict(row)
    return None


def email_exists(email: str) -> bool:
    return get_user_by_email(email) is not None


def wallet_exists(wallet_address: str) -> bool:
    path = _users_file()
    w = wallet_address.strip().lower()
    for row in read_json_array(path):
        if str(row.get("wallet_address", "")).strip().lower() == w:
            return True
    return False
