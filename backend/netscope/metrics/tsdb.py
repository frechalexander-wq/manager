"""Write/read time series. Line protocol for ingest, PromQL for reads."""
import time, httpx
from ..config import get_settings


class TSDB:
    def __init__(self, url: str | None = None):
        self.url = (url or get_settings().vm_url).rstrip("/")

    async def write(self, metric: str, labels: dict, value: float,
                    ts: float | None = None) -> None:
        tagstr = ",".join(f'{k}={_esc(v)}' for k, v in labels.items() if v)
        line = f"{metric},{tagstr} value={value} {int((ts or time.time())*1e9)}"
        async with httpx.AsyncClient(timeout=10) as c:
            await c.post(f"{self.url}/write", content=line)

    async def write_many(self, points: list[tuple[str, dict, float]]) -> None:
        now = int(time.time() * 1e9)
        body = "\n".join(
            f"{m},{','.join(f'{k}={_esc(v)}' for k,v in l.items() if v)} "
            f"value={v} {now}" for m, l, v in points)
        async with httpx.AsyncClient(timeout=20) as c:
            await c.post(f"{self.url}/write", content=body)

    async def query_range(self, promql: str, start: float, end: float,
                          step: str = "30s") -> list[dict]:
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.get(f"{self.url}/api/v1/query_range", params={
                "query": promql, "start": int(start),
                "end": int(end), "step": step})
            r.raise_for_status()
            return r.json()["data"]["result"]

    async def device_throughput(self, device_id: str, start: float,
                                end: float, step: str = "30s") -> dict:
        rx = await self.query_range(
            f'device_rx_bps{{device_id="{device_id}"}}', start, end, step)
        tx = await self.query_range(
            f'device_tx_bps{{device_id="{device_id}"}}', start, end, step)
        return {"rx": _flatten(rx), "tx": _flatten(tx)}


def _esc(v) -> str:
    return str(v).replace(" ", "\\ ").replace(",", "\\,").replace("=", "\\=")


def _flatten(series: list[dict]) -> list[dict]:
    if not series:
        return []
    return [{"t": float(t), "v": float(v)} for t, v in series[0]["values"]]
