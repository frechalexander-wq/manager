"""Built-in WebSocket-to-TCP proxy (websockify-compatible) for noVNC."""
import asyncio
from fastapi import WebSocket, WebSocketDisconnect
from ..base import RemoteIntegration, TestResult
from ..registry import register


@register
class BuiltinVncIntegration(RemoteIntegration):
    name = "builtin_vnc"
    display_name = "Built-in VNC Proxy (noVNC)"
    protocols = ["vnc"]
    config_fields = []
    secret_fields = []

    async def test(self) -> TestResult:
        return TestResult(True, "Built-in WebSocket VNC proxy ready")

    async def create_session(self, device: dict, protocol: str, creds: dict) -> dict:
        return {"mode": "ws", "protocol": "vnc", "device_id": device["id"]}


async def proxy_vnc_websocket(websocket: WebSocket, host: str, port: int = 5900) -> None:
    subprotocol = "binary" if "binary" in websocket.headers.get("sec-websocket-protocol", "") else None
    await websocket.accept(subprotocol=subprotocol)
    try:
        reader, writer = await asyncio.open_connection(host, port)
    except Exception as exc:
        await websocket.close(code=1011, reason=str(exc)[:100])
        return

    async def tcp_to_ws():
        try:
            while True:
                data = await reader.read(65536)
                if not data:
                    break
                await websocket.send_bytes(data)
        except Exception:
            pass

    async def ws_to_tcp():
        try:
            while True:
                data = await websocket.receive_bytes()
                writer.write(data)
                await writer.drain()
        except (WebSocketDisconnect, Exception):
            pass

    t1 = asyncio.create_task(tcp_to_ws())
    t2 = asyncio.create_task(ws_to_tcp())
    _, pending = await asyncio.wait([t1, t2], return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    writer.close()
