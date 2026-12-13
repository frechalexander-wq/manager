"""Integrations CRUD + test, Networks/VLANs, Profile YAML export/import, Audit log."""
import datetime as dt
import uuid
import yaml
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ..db import get_db
from ..models import Network, Integration, AuditLog, AppSetting
from ..crypto import get_store
from ..audit import log as audit_log
from ..auth.oidc import Principal
from ..auth.rbac import require_read, require_admin
from ..integrations.registry import available, get as get_plugin

router = APIRouter(prefix="/settings", tags=["settings"])


class NetworkInput(BaseModel):
    name: str
    cidr: str
    vlan_id: int | None = None
    scan_profile: str = "auto"
    enabled: bool = True


class IntegrationInput(BaseModel):
    category: str
    name: str
    enabled: bool = True
    config: dict = {}
    secrets: dict = {}


@router.get("/networks")
async def list_networks(db: AsyncSession = Depends(get_db), _: Principal = Depends(require_read)):
    rows = (await db.execute(select(Network))).scalars().all()
    return [
        {
            "id": str(n.id),
            "name": n.name,
            "cidr": n.cidr,
            "vlan_id": n.vlan_id,
            "scan_profile": n.scan_profile,
            "enabled": n.enabled,
        }
        for n in rows
    ]


@router.post("/networks")
async def add_network(
    body: NetworkInput,
    db: AsyncSession = Depends(get_db),
    _: Principal = Depends(require_admin),
):
    n = Network(**body.model_dump())
    db.add(n)
    await db.commit()
    await db.refresh(n)
    return {"id": str(n.id), **body.model_dump()}


@router.delete("/networks/{network_id}")
async def delete_network(
    network_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: Principal = Depends(require_admin),
):
    n = await db.get(Network, network_id)
    if not n:
        raise HTTPException(404, "Network not found")
    await db.delete(n)
    await db.commit()
    return {"ok": True}


@router.get("/integrations/catalog")
async def integration_catalog(_: Principal = Depends(require_read)):
    out = []
    for cls in available():
        out.append(
            {
                "category": cls.category,
                "name": cls.name,
                "display_name": cls.display_name,
                "config_fields": [f.__dict__ for f in cls.config_fields],
                "secret_fields": [f.__dict__ for f in cls.secret_fields],
            }
        )
    return out


@router.get("/integrations")
async def list_integrations(db: AsyncSession = Depends(get_db), _: Principal = Depends(require_read)):
    rows = (await db.execute(select(Integration))).scalars().all()
    return [
        {
            "id": str(r.id),
            "category": r.category,
            "name": r.name,
            "enabled": r.enabled,
            "config": r.config,
            "has_secrets": bool(r.secret_blob),
            "last_ok": r.last_ok.isoformat() if r.last_ok else None,
            "last_error": r.last_error,
        }
        for r in rows
    ]


@router.put("/integrations")
async def upsert_integration(
    body: IntegrationInput,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: Principal = Depends(require_admin),
):
    row = (
        await db.execute(
            select(Integration).where(
                Integration.category == body.category, Integration.name == body.name
            )
        )
    ).scalar_one_or_none()
    if row is None:
        row = Integration(category=body.category, kind=body.category, name=body.name)
        db.add(row)
    row.enabled = body.enabled
    row.config = body.config
    if body.secrets:
        store = get_store()
        existing = await row.decrypted_secrets()
        existing.update({k: v for k, v in body.secrets.items() if v not in (None, "")})
        row.secret_blob = store.encrypt_dict(existing, aad=f"integration:{body.category}:{body.name}")
    await db.commit()
    await audit_log(
        db,
        actor=user.name,
        role=",".join(user.roles),
        action="integration.save",
        target=f"{body.category}:{body.name}",
        ip=request.client.host if request.client else None,
    )
    return {"ok": True}


@router.post("/integrations/test")
async def test_integration(
    body: IntegrationInput,
    db: AsyncSession = Depends(get_db),
    _: Principal = Depends(require_admin),
):
    try:
        cls = get_plugin(body.category, body.name)
    except KeyError:
        raise HTTPException(404, f"Unknown plugin {body.category}/{body.name}")
    secrets = dict(body.secrets)
    if not secrets:
        row = (
            await db.execute(
                select(Integration).where(
                    Integration.category == body.category, Integration.name == body.name
                )
            )
        ).scalar_one_or_none()
        if row:
            secrets = await row.decrypted_secrets()
    plugin = cls(body.config, secrets)
    res = await plugin.test()
    return {"ok": res.ok, "message": res.message, "details": res.details}


@router.get("/profile/export")
async def export_profile(db: AsyncSession = Depends(get_db), _: Principal = Depends(require_admin)):
    """Export networks and integration configs (no secrets) as portable YAML."""
    nets = (await db.execute(select(Network))).scalars().all()
    ints = (await db.execute(select(Integration))).scalars().all()
    doc = {
        "netscope_profile": "1.0",
        "exported_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "networks": [
            {"name": n.name, "cidr": n.cidr, "vlan_id": n.vlan_id, "scan_profile": n.scan_profile}
            for n in nets
        ],
        "integrations": [
            {"category": i.category, "name": i.name, "enabled": i.enabled, "config": i.config}
            for i in ints
        ],
    }
    return PlainTextResponse(yaml.safe_dump(doc, sort_keys=False), media_type="application/x-yaml")


@router.get("/audit")
async def get_audit_log(db: AsyncSession = Depends(get_db), _: Principal = Depends(require_admin)):
    rows = (
        await db.execute(select(AuditLog).order_by(AuditLog.ts.desc()).limit(100))
    ).scalars().all()
    return [
        {
            "id": str(a.id),
            "ts": a.ts.isoformat(),
            "actor": a.actor,
            "role": a.role,
            "action": a.action,
            "target": a.target,
            "detail": a.detail,
            "ip": a.ip,
            "success": a.success,
        }
        for a in rows
    ]
