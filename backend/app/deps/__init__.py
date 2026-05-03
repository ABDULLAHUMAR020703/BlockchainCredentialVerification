"""FastAPI dependencies (auth, etc.)."""

from app.deps.auth import get_current_user, require_roles

__all__ = ["get_current_user", "require_roles"]
