"""
Cross-process safe JSON array persistence: shared lock, read without write,
modify with atomic replace on commit.
"""

from __future__ import annotations

import json
import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from filelock import FileLock

logger = logging.getLogger(__name__)


def _lock_path(file_path: Path) -> str:
    return f"{file_path}.lock"


def _parse_list(raw: str, file_path: Path) -> list[Any]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return parsed
        logger.warning("JSON store %s is not a list; treating as empty", file_path)
    except json.JSONDecodeError:
        logger.warning("Invalid JSON in %s; treating as empty", file_path)
    return []


def _load_list_unlocked(file_path: Path) -> list[Any]:
    if not file_path.exists() or file_path.stat().st_size == 0:
        return []
    raw = file_path.read_text(encoding="utf-8").strip()
    return _parse_list(raw, file_path)


def _atomic_write(file_path: Path, items: list[Any]) -> None:
    tmp = file_path.with_suffix(file_path.suffix + ".tmp")
    tmp.write_text(json.dumps(items, indent=2, default=str), encoding="utf-8")
    tmp.replace(file_path)


def read_json_array(file_path: Path, *, lock_timeout: float = 30) -> list[dict[str, Any]]:
    """Return a shallow copy of the stored list (empty if missing)."""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(_lock_path(file_path), timeout=lock_timeout):
        return [dict(row) for row in _load_list_unlocked(file_path)]


@contextmanager
def locked_json_array_modify(file_path: Path, *, lock_timeout: float = 30) -> Iterator[list]:
    """
    Load array under lock, yield for in-place mutation, then persist atomically.
    """
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(_lock_path(file_path), timeout=lock_timeout):
        items = _load_list_unlocked(file_path)
        yield items
        _atomic_write(file_path, items)
