"""Device inventory, service details, firmware verification, and credentials."""
import datetime as dt
import uuid
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from ..db import get_db
from ..models import Device, Credential
from ..crypto import get_store
from ..audit import log as audit_log
from ..auth.oidc import Principal
from ..auth.rbac import require_read, require_write, require_admin

router = APIRouter(prefix="/devices", tags=["devices"])


class DevicePatch(BaseModel):
    display_name: str | None = None
    device_type: str | None = None
    type_locked: bool | None = None
    managed: bool | None = None
    scan_profile: str | None = None
    scan_excluded: bool | None = None
    notes: str | None = None
    firmware_version: str | None = None
    mark_firmware_checked: bool = False


class CredentialInput(BaseModel):
    cred_type: str
    username: str
    password: str | None = None
    private_key: str | None = None
    cert_fingerprint: str | None = None


def _serialize_device(d: Device) -> dict:
    ports = sorted({s.port for s in (d.services or [])})
    return {
        "id": str(d.id),
        "hostname": d.hostname,
        "fqdn": d.fqdn,
        "display_name": d.display_name or d.hostname or d.ip,
        "ip": d.ip,
        "mac": d.mac,
        "vendor": d.vendor,
        "device_type": d.device_type,
        "type_locked": d.type_locked,
        "os_family": d.os_family,
        "os_version": d.os_version,
        "online": d.online,
        "managed": d.managed,
        "switch_port": d.switch_port,
        "connection": d.connection,
        "ssid": d.ssid,
        "virt_type": d.virt_type,
        "virt_vmid": d.virt_vmid,
        "virt_node": d.virt_node,
        "risk_score": d.risk_score,
        "firmware_version": d.firmware_version,
        "firmware_source": d.firmware_source,
        "firmware_checked_at": d.firmware_checked_at.isoformat() if d.firmware_checked_at else None,
        "last_seen": d.last_seen.isoformat() if d.last_seen else None,
        "notes": d.notes,
        "scan_profile": d.scan_profile,
        "scan_excluded": d.scan_excluded,
        "remote_capabilities": {
            "ssh": 22 in ports or (d.ssh_port in ports),
            "vnc": 5900 in ports,
            "rdp": 3389 in ports,
        },
        "services": [
            {
                "port": s.port,
                "protocol": s.protocol,
                "name": s.name,
                "product": s.product,
                "version": s.version,
            }
            for s in (d.services or [])
        ],
        "findings_open": sum(1 for f in (d.findings or []) if f.status == "open"),
        "updates": {
            "pending_total": d.update_state.pending_total,
            "pending_security": d.update_state.pending_security,
            "reboot_required": d.update_state.reboot_required,
            "read_only": d.update_state.read_only,
            "manager": d.update_state.manager,
            "checked_at": d.update_state.checked_at.isoformat() if d.update_state.checked_at else None,
            "packages": d.update_state.packages,
        }
        if d.update_state
        else None,
    }


@router.get("")
async def list_devices(
    db: AsyncSession = Depends(get_db),
    _: Principal = Depends(require_read),
):
    stmt = (
        select(Device)
        .options(
            selectinload(Device.services),
            selectinload(Device.findings),
            selectinload(Device.update_state),
        )
        .order_by(Device.online.desc(), Device.risk_score.desc())
    )
    rows = (await db.execute(stmt)).scalars().all()
    return [_serialize_device(d) for d in rows]


@router.get("/{device_id}")
async def get_device(
    device_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: Principal = Depends(require_read),
):
    stmt = (
        select(Device)
        .where(Device.id == device_id)
        .options(
            selectinload(Device.services),
            selectinload(Device.findings),
            selectinload(Device.update_state),
        )
    )
    d = (await db.execute(stmt)).scalar_one_or_none()
    if not d:
        raise HTTPException(404, "Device not found")
    data = _serialize_device(d)
    data["findings"] = [
        {
            "id": str(f.id),
            "kind": f.kind,
            "source": f.source,
            "identifier": f.identifier,
            "title": f.title,
            "title_de": f.title_de,
            "severity": f.severity,
            "cvss": f.cvss,
            "description": f.description,
            "remediation": f.remediation,
            "status": f.status,
        }
        for f in (d.findings or [])
    ]
    return data


@router.patch("/{device_id}")
async def patch_device(
    device_id: uuid.UUID,
    body: DevicePatch,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: Principal = Depends(require_write),
):
    d = await db.get(Device, device_id)
    if not d:
        raise HTTPException(404, "Device not found")
    for field, val in body.model_dump(exclude_unset=True, exclude={"mark_firmware_checked"}).items():
        setattr(d, field, val)
    if body.mark_firmware_checked:
        d.firmware_checked_at = dt.datetime.now(dt.timezone.utc)
        d.firmware_source = "manual"
    await db.commit()
    await audit_log(
        db,
        actor=user.name,
        role=",".join(user.roles),
        action="device.update",
        target=str(device_id),
        detail=body.model_dump(exclude_unset=True),
        ip=request.client.host if request.client else None,
    )
    return {"ok": True}


@router.put("/{device_id}/credentials")
async def set_credentials(
    device_id: uuid.UUID,
    body: CredentialInput,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: Principal = Depends(require_admin),
):
    d = await db.get(Device, device_id)
    if not d:
        raise HTTPException(404, "Device not found")
    store = get_store()
    secret_payload = {
        "username": body.username,
        "password": body.password,
        "private_key": body.private_key,
    }
    blob = store.encrypt_dict(secret_payload, aad=f"device:{device_id}")
    cred = (
        await db.execute(select(Credential).where(Credential.device_id == device_id))
    ).scalar_one_or_none()
    if cred is None:
        cred = Credential(device_id=device_id, cred_type=body.cred_type, username=body.username, blob=blob)
        db.add(cred)
    else:
        cred.cred_type = body.cred_type
        cred.username = body.username
        cred.blob = blob
    if body.cert_fingerprint:
        cred.cert_fingerprint = body.cert_fingerprint
    await db.commit()
    await audit_log(
        db,
        actor=user.name,
        role=",".join(user.roles),
        action="credential.set",
        target=str(device_id),
        detail={"cred_type": body.cred_type, "username": body.username},
        ip=request.client.host if request.client else None,
    )
    return {"ok": True}
