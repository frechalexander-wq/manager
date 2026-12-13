"""Keycloak OIDC with PKCE. Falls back to local admin when OIDC is disabled."""
import time, httpx
from jose import jwt
from fastapi import Depends, HTTPException, Request, status
from ..config import get_settings

_jwks: dict | None = None
_jwks_ts: float = 0.0


async def _get_jwks() -> dict:
    global _jwks, _jwks_ts
    s = get_settings()
    if _jwks and time.time() - _jwks_ts < 3600:
        return _jwks
    async with httpx.AsyncClient(timeout=10) as c:
        meta = (await c.get(f"{s.oidc_issuer}/.well-known/openid-configuration")).json()
        _jwks = (await c.get(meta["jwks_uri"])).json()
    _jwks_ts = time.time()
    return _jwks


class Principal:
    def __init__(self, sub: str, name: str, roles: list[str]):
        self.sub, self.name, self.roles = sub, name, roles

    @property
    def is_admin(self) -> bool:
        return "netscope-emergency-admin" in self.roles

    @property
    def can_write(self) -> bool:
        return self.is_admin or "netscope-operator" in self.roles


async def current_user(request: Request) -> Principal:
    s = get_settings()
    if not s.oidc_enabled:
        return Principal("local", "local-admin", ["netscope-emergency-admin"])

    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing token")
    token = auth[7:]
    try:
        claims = jwt.decode(
            token, await _get_jwks(),
            audience=s.oidc_client_id, issuer=s.oidc_issuer,
            options={"verify_at_hash": False},
        )
    except Exception as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"invalid token: {exc}")

    roles = claims.get("realm_access", {}).get("roles", [])
    roles += claims.get("resource_access", {}).get(
        s.oidc_client_id, {}).get("roles", [])
    return Principal(claims["sub"],
                     claims.get("preferred_username", "unknown"), roles)
