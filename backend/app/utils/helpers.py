"""
Miscellaneous helper functions.
"""

import hashlib
import uuid


def generate_unique_id() -> str:
    """Generate a unique identifier."""
    return str(uuid.uuid4())


def hash_data(data: str) -> str:
    """Return SHA-256 hex digest of input string."""
    return hashlib.sha256(data.encode()).hexdigest()
