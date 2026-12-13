from fastapi import Depends, HTTPException, status
from .oidc import Principal, current_user


def require_read(user: Principal = Depends(current_user)) -> Principal:
    if not ({"netscope-user", "netscope-operator",
             "netscope-emergency-admin"} & set(user.roles)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "no access")
    return user


def require_write(user: Principal = Depends(current_user)) -> Principal:
    """Mutating actions: updates, reboots, remote sessions, settings."""
    if not user.can_write:
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            "read-only session — operator role required")
    return user


def require_admin(user: Principal = Depends(current_user)) -> Principal:
    if not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "admin role required")
    return user
