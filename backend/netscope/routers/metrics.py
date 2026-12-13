"""Time-series throughput, latency, and on-demand iperf3 endpoints."""
import time
import uuid
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ..db import get_db
from ..models import Device, Credential
from ..metrics.tsdb import TSDB
from ..metrics.iperf import run_speedtest
from ..audit import log as audit_log
from ..auth.oidc import Principal
from ..auth.rbac import require_read, require_write

router = APIRouter(prefix="/metrics", tags=["metrics"])


class SpeedtestRequest(BaseModel):
    server_ip: str
    seconds: int = 8
    reverse: bool = False


@router.get("/device/{device_id}/throughput")
async def device_throughput(
    device_id: str,
    window: str = "1h",
    step: str = "30s",
    _: Principal = Depends(require_read),
):
    durations = {"15m": 900, "1h": 3600, "6h": 21600, "24h": 86400, "7d": 604800}
    span = durations.get(window, 3600)
    end = time.time()
    start = end - span
    tsdb = TSDB()
    try:
        data = await tsdb.device_throughput(device_id, start, end, step=step)
    except Exception:
        data = {"rx": [], "tx": []}
    return {"device_id": device_id, "window": window, **data}


@router.get("/overview")
async def metrics_overview(
    window: str = "1h",
    _: Principal = Depends(require_read),
):
    durations = {"15m": 900, "1h": 3600, "6h": 21600, "24h": 86400}
    end = time.time()
    start = end - durations.get(window, 3600)
    tsdb = TSDB()
    try:
        rx = await tsdb.query_range("sum(device_rx_bps)", start, end, step="60s")
        tx = await tsdb.query_range("sum(device_tx_bps)", start, end, step="60s")
        rx_pts = [{"t": float(t), "v": round(float(v) / 1_000_000, 2)} for t, v in rx[0]["values"]] if rx else []
        tx_pts = [{"t": float(t), "v": round(float(v) / 1_000_000, 2)} for t, v in tx[0]["values"]] if tx else []
    except Exception:
        rx_pts, tx_pts = [], []
    return {"rx_mbps": rx_pts, "tx_mbps": tx_pts}


@router.post("/device/{device_id}/speedtest")
async def trigger_speedtest(
    device_id: uuid.UUID,
    body: SpeedtestRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: Principal = Depends(require_write),
):
    dev = await db.get(Device, device_id)
    if not dev or not dev.ip:
        raise HTTPException(404, "Device not found")
    cred = (
        await db.execute(select(Credential).where(Credential.device_id == device_id))
    ).scalar_one_or_none()
    if not cred:
        raise HTTPException(400, "No credentials stored for this device")
    sec = cred.decrypted()
    result = await run_speedtest(
        device_id=str(device_id),
        target_ip=dev.ip,
        os_family=dev.os_family,
        server_ip=body.server_ip,
        username=sec.get("username", "root"),
        password=sec.get("password"),
        private_key=sec.get("private_key"),
        seconds=body.seconds,
        reverse=body.reverse,
    )
    await audit_log(
        db,
        actor=user.name,
        role=",".join(user.roles),
        action="metrics.iperf3",
        target=str(device_id),
        detail=result,
        ip=request.client.host if request.client else None,
    )
    return result
