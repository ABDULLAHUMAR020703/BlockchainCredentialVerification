"""
JWT authentication and role-based access dependencies.
"""

from typing import Callable

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError

from app.models.user import User
from app.services.user_storage_service import get_user_by_id
from app.utils.auth import decode_access_token

security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> User:
    """
    Validate Bearer JWT and return the persisted user record.

    Raises:
        HTTPException 401: missing/invalid/expired token or unknown user.
    """
    token = credentials.credentials
    try:
        payload = decode_access_token(token)
        sub = payload.get("sub")
        if sub is None:
            raise HTTPException(status_code=401, detail="Invalid token payload")
        user_id = int(sub)
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from None
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid token subject") from None

    row = get_user_by_id(user_id)
    if row is None:
        raise HTTPException(status_code=401, detail="User no longer exists")
    return User.model_validate(row)


def require_roles(*allowed_roles: str) -> Callable[..., User]:
    """
    Factory for a dependency that requires the current user to have one of the given roles.

    Raises:
        HTTPException 403: authenticated but wrong role.
    """

    allowed = frozenset(allowed_roles)

    async def _role_guard(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(
                status_code=403,
                detail=f"This action requires role: {', '.join(sorted(allowed))}",
            )
        return user

    return _role_guard
