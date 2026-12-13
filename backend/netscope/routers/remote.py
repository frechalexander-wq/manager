"""Remote access endpoints: SSH (xterm.js WS), VNC (noVNC WS), RDP (Guacamole API)."""
import uuid
from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ..db import get_db, session_scope
from ..models import Device, Credential
from ..audit import log as audit_log
from ..auth.oidc import Principal
from ..auth.rbac import require_write
from ..integrations.registry import load_enabled
from ..integrations.remote.builtin_ssh import stream_ssh_websocket
from ..integrations.remote.builtin_vnc import proxy_vnc_websocket

router = APIRouter(prefix="/remote", tags=["remote"])


@router.post("/{device_id}/rdp")
async def open_rdp_session(
    device_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: Principal = Depends(require_write),
):
    dev = await db.get(Device, device_id)
    if not dev or not dev.ip:
        raise HTTPException(404, "Device not found")
    plugins = await load_enabled(db)
    guac = plugins.get("remote")
    if guac is None or "rdp" not in getattr(guac, "protocols", []):
        raise HTTPException(400, "Guacamole RDP integration is not configured")
    cred = (
        await db.execute(select(Credential).where(Credential.device_id == device_id))
    ).scalar_one_or_none()
    creds = cred.decrypted() if cred else {}
    session = await guac.create_session(
        {"id": str(dev.id), "ip": dev.ip, "hostname": dev.hostname}, "rdp", creds
    )
    await audit_log(
        db,
        actor=user.name,
        role=",".join(user.roles),
        action="remote.rdp",
        target=str(device_id),
        ip=request.client.host if request.client else None,
    )
    return session


@router.websocket("/ws/ssh/{device_id}")
async def ws_ssh(websocket: WebSocket, device_id: uuid.UUID):
    async with session_scope() as db:
        dev = await db.get(Device, device_id)
        if not dev or not dev.ip:
            await websocket.close(code=1008)
            return
        cred = (
            await db.execute(select(Credential).where(Credential.device_id == device_id))
        ).scalar_one_or_none()
        sec = cred.decrypted() if cred else {}
        host, port = dev.ip, dev.ssh_port or 22
        username = sec.get("username", "root")
        password = sec.get("password")
        private_key = sec.get("private_key")

    await stream_ssh_websocket(
        websocket,
        host=host,
        port=port,
        username=username,
        password=password,
        private_key=private_key,
    )


@router.websocket("/ws/vnc/{device_id}")
async def ws_vnc(websocket: WebSocket, device_id: uuid.UUID, port: int = 5900):
    async with session_scope() as db:
        dev = await db.get(Device, device_id)
        if not dev or not dev.ip:
            await websocket.close(code=1008)
            return
        host = dev.ip
    await proxy_vnc_websocket(websocket, host=host, port=port)
