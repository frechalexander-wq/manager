from sqlalchemy.ext.asyncio import AsyncSession
from .models import AuditLog


async def log(db: AsyncSession, *, actor: str, role: str | None, action: str,
              target: str | None = None, detail: dict | None = None,
              ip: str | None = None, success: bool = True) -> None:
    db.add(AuditLog(actor=actor, role=role, action=action, target=target,
                    detail=detail or {}, ip=ip, success=success))
    await db.commit()
