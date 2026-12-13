"""Trigger discovery, vulnerability scans, findings overview, and report export."""
import datetime as dt
import uuid
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from ..db import get_db
from ..models import Device, Finding
from ..audit import log as audit_log
from ..auth.oidc import Principal
from ..auth.rbac import require_read, require_write
from ..tasks.jobs import discovery_full, vuln_scan, run_misconfig

router = APIRouter(prefix="/scans", tags=["scans"])


@router.post("/discovery")
async def trigger_discovery(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: Principal = Depends(require_write),
):
    task = discovery_full.delay()
    await audit_log(
        db,
        actor=user.name,
        role=",".join(user.roles),
        action="scan.discovery",
        target="all",
        detail={"task_id": task.id},
        ip=request.client.host if request.client else None,
    )
    return {"task_id": task.id, "status": "queued"}


@router.post("/vuln")
async def trigger_vuln_scan(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: Principal = Depends(require_write),
):
    task = vuln_scan.delay()
    await audit_log(
        db,
        actor=user.name,
        role=",".join(user.roles),
        action="scan.vuln",
        target="all",
        detail={"task_id": task.id},
        ip=request.client.host if request.client else None,
    )
    return {"task_id": task.id, "status": "queued"}


@router.post("/misconfig")
async def trigger_misconfig(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: Principal = Depends(require_write),
):
    task = run_misconfig.delay()
    await audit_log(
        db,
        actor=user.name,
        role=",".join(user.roles),
        action="scan.misconfig",
        target="all",
        detail={"task_id": task.id},
        ip=request.client.host if request.client else None,
    )
    return {"task_id": task.id, "status": "queued"}


@router.get("/findings")
async def list_findings(
    severity: str | None = None,
    status: str = "open",
    db: AsyncSession = Depends(get_db),
    _: Principal = Depends(require_read),
):
    stmt = select(Finding).options(selectinload(Finding.device)).where(Finding.status == status)
    if severity:
        stmt = stmt.where(Finding.severity == severity)
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(f.id),
            "device_id": str(f.device_id),
            "device_name": (f.device.display_name or f.device.hostname or f.device.ip) if f.device else "",
            "device_ip": f.device.ip if f.device else "",
            "kind": f.kind,
            "source": f.source,
            "identifier": f.identifier,
            "title": f.title,
            "title_de": f.title_de,
            "severity": f.severity,
            "cvss": f.cvss,
            "port": f.port,
            "cves": f.cves or [],
            "description": f.description,
            "remediation": f.remediation,
            "status": f.status,
            "last_seen": f.last_seen.isoformat() if f.last_seen else None,
        }
        for f in rows
    ]


@router.patch("/findings/{finding_id}")
async def update_finding_status(
    finding_id: uuid.UUID,
    status: str,
    db: AsyncSession = Depends(get_db),
    _: Principal = Depends(require_write),
):
    f = await db.get(Finding, finding_id)
    if not f:
        raise HTTPException(404, "Finding not found")
    if status not in ("open", "acknowledged", "fixed", "false_positive"):
        raise HTTPException(400, "Invalid status")
    f.status = status
    await db.commit()
    return {"ok": True}


@router.get("/report")
async def export_report(
    fmt: str = "json",
    db: AsyncSession = Depends(get_db),
    _: Principal = Depends(require_read),
):
    devices = (
        await db.execute(select(Device).options(selectinload(Device.findings)))
    ).scalars().all()
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    payload = {
        "generated_at": now,
        "device_count": len(devices),
        "devices": [
            {
                "name": d.display_name or d.hostname or d.ip,
                "ip": d.ip,
                "type": d.device_type,
                "risk_score": d.risk_score,
                "open_findings": [
                    {
                        "severity": f.severity,
                        "identifier": f.identifier,
                        "title": f.title,
                        "remediation": f.remediation,
                    }
                    for f in (d.findings or [])
                    if f.status == "open"
                ],
            }
            for d in devices
        ],
    }
    if fmt == "html":
        rows_html = "".join(
            f"<tr><td>{d['name']}</td><td>{d['ip']}</td><td>{d['risk_score']}</td>"
            f"<td>{len(d['open_findings'])}</td></tr>"
            for d in payload["devices"]
        )
        html = (
            "<!doctype html><html><head><meta charset='utf-8'><title>NetScope Security Report</title>"
            "<style>body{font-family:system-ui;padding:2rem;background:#0f172a;color:#e2e8f0}"
            "table{width:100%;border-collapse:collapse;margin-top:1rem}"
            "th,td{padding:.6rem;border-bottom:1px solid #334155;text-align:left}</style></head>"
            f"<body><h1>NetScope Security Report</h1><p>Generated: {now}</p>"
            f"<table><thead><tr><th>Device</th><th>IP</th><th>Risk Score</th><th>Open Findings</th></tr></thead>"
            f"<tbody>{rows_html}</tbody></table></body></html>"
        )
        return HTMLResponse(html)
    return JSONResponse(payload)
