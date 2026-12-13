"""Customizable multi-view Drag & Drop dashboard persistence."""
import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ..db import get_db
from ..models import Dashboard
from ..auth.oidc import Principal
from ..auth.rbac import require_read, require_write

router = APIRouter(prefix="/dashboards", tags=["dashboards"])

DEFAULT_LAYOUT = [
    {"i": "kpi-summary", "x": 0, "y": 0, "w": 12, "h": 2, "widget": "kpi_summary", "options": {}},
    {"i": "throughput", "x": 0, "y": 2, "w": 8, "h": 4, "widget": "throughput_chart", "options": {"window": "1h"}},
    {"i": "risk-gauge", "x": 8, "y": 2, "w": 4, "h": 4, "widget": "risk_overview", "options": {}},
    {"i": "updates", "x": 0, "y": 6, "w": 6, "h": 4, "widget": "update_backlog", "options": {}},
    {"i": "devices", "x": 6, "y": 6, "w": 6, "h": 4, "widget": "device_list", "options": {}},
]


class DashboardPayload(BaseModel):
    name: str
    is_default: bool = False
    layout: list[dict]


@router.get("")
async def list_dashboards(
    db: AsyncSession = Depends(get_db),
    user: Principal = Depends(require_read),
):
    rows = (await db.execute(select(Dashboard))).scalars().all()
    if not rows:
        default_db = Dashboard(name="Main Overview", owner=user.name, is_default=True, layout=DEFAULT_LAYOUT)
        db.add(default_db)
        await db.commit()
        await db.refresh(default_db)
        rows = [default_db]
    return [
        {"id": str(r.id), "name": r.name, "is_default": r.is_default, "layout": r.layout}
        for r in rows
    ]


@router.post("")
async def create_dashboard(
    body: DashboardPayload,
    db: AsyncSession = Depends(get_db),
    user: Principal = Depends(require_write),
):
    row = Dashboard(name=body.name, owner=user.name, is_default=body.is_default, layout=body.layout)
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"id": str(row.id), "name": row.name, "is_default": row.is_default, "layout": row.layout}


@router.put("/{dashboard_id}")
async def update_dashboard(
    dashboard_id: uuid.UUID,
    body: DashboardPayload,
    db: AsyncSession = Depends(get_db),
    _: Principal = Depends(require_write),
):
    row = await db.get(Dashboard, dashboard_id)
    if not row:
        raise HTTPException(404, "Dashboard not found")
    row.name = body.name
    row.is_default = body.is_default
    row.layout = body.layout
    await db.commit()
    return {"ok": True}


@router.delete("/{dashboard_id}")
async def delete_dashboard(
    dashboard_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: Principal = Depends(require_write),
):
    row = await db.get(Dashboard, dashboard_id)
    if not row:
        raise HTTPException(404, "Dashboard not found")
    await db.delete(row)
    await db.commit()
    return {"ok": True}
