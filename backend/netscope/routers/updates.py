"""Update status, Ansible job triggers (check/apply), and live WebSocket logs."""
import asyncio
import uuid
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from ..db import get_db
from ..models import Device, JobRun
from ..updates.planner import run_job, sync_to_executor
from ..auth.oidc import Principal
from ..auth.rbac import require_read, require_write

router = APIRouter(prefix="/updates", tags=["updates"])

_subscribers: dict[str, list[asyncio.Queue]] = {}


async def _broadcast(job_id: str, line: str) -> None:
    for q in list(_subscribers.get(job_id, [])):
        await q.put(line)


class UpdateTriggerRequest(BaseModel):
    device_ids: list[str]
    playbook: str
    check_mode: bool = True
    allow_reboot: bool = False
    security_only: bool = False


@router.get("/summary")
async def updates_summary(
    db: AsyncSession = Depends(get_db),
    _: Principal = Depends(require_read),
):
    stmt = select(Device).options(selectinload(Device.update_state))
    devices = (await db.execute(stmt)).scalars().all()
    items = []
    for d in devices:
        st = d.update_state
        items.append(
            {
                "device_id": str(d.id),
                "name": d.display_name or d.hostname or d.ip,
                "ip": d.ip,
                "os_family": d.os_family,
                "os_version": d.os_version,
                "managed": d.managed,
                "manager": st.manager if st else None,
                "pending_total": st.pending_total if st else 0,
                "pending_security": st.pending_security if st else 0,
                "reboot_required": st.reboot_required if st else False,
                "read_only": st.read_only if st else ((d.os_family or "").lower() in ("macos", "darwin", "mac os x")),
                "packages": st.packages if st else [],
                "checked_at": st.checked_at.isoformat() if st and st.checked_at else None,
            }
        )
    return items


@router.post("/sync-inventory")
async def sync_inventory(_: Principal = Depends(require_write)):
    await sync_to_executor()
    return {"ok": True}


@router.post("/run")
async def trigger_update_job(
    body: UpdateTriggerRequest,
    user: Principal = Depends(require_write),
):
    if not body.device_ids:
        raise HTTPException(400, "device_ids must not be empty")
    job_id = uuid.uuid4().hex[:16]
    extra = {
        "allow_reboot": body.allow_reboot,
        "security_only": body.security_only,
    }

    async def _runner():
        try:
            await run_job(
                job_id=job_id,
                playbook=body.playbook,
                device_ids=body.device_ids,
                extra_vars=extra,
                check_mode=body.check_mode,
                user=user.name,
                broadcast=_broadcast,
            )
        finally:
            await _broadcast(job_id, "__EOF__")

    asyncio.create_task(_runner())
    return {"job_id": job_id, "status": "running", "check_mode": body.check_mode}


@router.get("/jobs")
async def list_jobs(
    db: AsyncSession = Depends(get_db),
    _: Principal = Depends(require_read),
):
    rows = (
        await db.execute(select(JobRun).order_by(JobRun.started_at.desc()).limit(50))
    ).scalars().all()
    return [
        {
            "id": j.id,
            "playbook": j.playbook,
            "limit": j.limit,
            "check_mode": j.check_mode,
            "status": j.status,
            "rc": j.rc,
            "started_by": j.started_by,
            "started_at": j.started_at.isoformat() if j.started_at else None,
            "finished_at": j.finished_at.isoformat() if j.finished_at else None,
        }
        for j in rows
    ]


@router.websocket("/jobs/{job_id}/stream")
async def stream_job_logs(websocket: WebSocket, job_id: str):
    await websocket.accept()
    queue: asyncio.Queue = asyncio.Queue()
    _subscribers.setdefault(job_id, []).append(queue)
    try:
        while True:
            line = await queue.get()
            if line == "__EOF__":
                await websocket.send_text("[Job finished]")
                break
            await websocket.send_text(line)
    except WebSocketDisconnect:
        pass
    finally:
        if job_id in _subscribers and queue in _subscribers[job_id]:
            _subscribers[job_id].remove(queue)
