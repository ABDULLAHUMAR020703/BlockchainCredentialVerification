"""Pytest setup — isolated JSON data directory before backend imports."""

import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="trustblock_pytest_"))
os.environ["JSON_DATA_DIR"] = str(_tmp)

import pytest  # noqa: E402
