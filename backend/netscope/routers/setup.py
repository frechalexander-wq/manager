"""First-run language selection & 8-step Setup Wizard state endpoints."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from ..db import get_db
from ..models import AppSetting
from ..config import get_settings

router = APIRouter(prefix="/setup", tags=["setup"])


class SetupStateUpdate(BaseModel):
    locale: str | None = None
    timezone: str | None = None
    wizard_completed: bool | None = None


@router.get("/status")
async def setup_status(db: AsyncSession = Depends(get_db)):
    s = get_settings()
    locale_row = await db.get(AppSetting, "locale")
    wizard_row = await db.get(AppSetting, "wizard_completed")
    return {
        "locale": (locale_row.value.get("locale") if locale_row else s.default_locale) or None,
        "wizard_completed": bool(wizard_row.value.get("done")) if wizard_row else False,
        "mode": s.netscope_mode,
        "oidc_enabled": s.oidc_enabled,
        "public_url": s.public_url,
    }


@router.post("/complete")
async def update_setup(body: SetupStateUpdate, db: AsyncSession = Depends(get_db)):
    if body.locale:
        row = await db.get(AppSetting, "locale") or AppSetting(key="locale", value={})
        row.value = {"locale": body.locale}
        db.add(row)
    if body.timezone:
        row = await db.get(AppSetting, "timezone") or AppSetting(key="timezone", value={})
        row.value = {"timezone": body.timezone}
        db.add(row)
    if body.wizard_completed is not None:
        row = await db.get(AppSetting, "wizard_completed") or AppSetting(key="wizard_completed", value={})
        row.value = {"done": body.wizard_completed}
        db.add(row)
    await db.commit()
    return {"ok": True}
