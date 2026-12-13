"""Built-in SSH WebSocket bridge for xterm.js using asyncssh."""
import asyncio
import json
import asyncssh
from fastapi import WebSocket, WebSocketDisconnect
from ..base import RemoteIntegration, ConfigField, TestResult
from ..registry import register


@register
class BuiltinSshIntegration(RemoteIntegration):
    name = "builtin_ssh"
    display_name = "Built-in SSH Terminal (xterm.js)"
    protocols = ["ssh"]
    config_fields = [
        ConfigField("default_user", "Default SSH user", "Standard-SSH-Benutzer", default="root", required=False),
    ]
    secret_fields = []

    async def test(self) -> TestResult:
        return TestResult(True, "Built-in asyncssh bridge ready")

    async def create_session(self, device: dict, protocol: str, creds: dict) -> dict:
        return {"mode": "ws", "protocol": "ssh", "device_id": device["id"]}


async def stream_ssh_websocket(
    websocket: WebSocket,
    host: str,
    port: int,
    username: str,
    password: str | None = None,
    private_key: str | None = None,
) -> None:
    await websocket.accept()
    connect_kwargs: dict = {
        "host": host,
        "port": port,
        "username": username,
        "known_hosts": None,
    }
    if private_key:
        connect_kwargs["client_keys"] = [asyncssh.import_private_key(private_key)]
    elif password:
        connect_kwargs["password"] = password

    try:
        async with asyncssh.connect(**connect_kwargs) as conn:
            process = await conn.create_process(
                term_type="xterm-256color",
                term_size=(120, 36),
                encoding=None,
            )

            async def reader():
                try:
                    while True:
                        data = await process.stdout.read(4096)
                        if not data:
                            break
                        await websocket.send_bytes(data)
                except Exception:
                    pass

            read_task = asyncio.create_task(reader())
            try:
                while True:
                    msg = await websocket.receive()
                    if "bytes" in msg and msg["bytes"]:
                        process.stdin.write(msg["bytes"])
                    elif "text" in msg and msg["text"]:
                        text = msg["text"]
                        if text.startswith("{"):
                            try:
                                payload = json.loads(text)
                                if payload.get("type") == "resize":
                                    process.change_terminal_size(
                                        int(payload.get("cols", 120)),
                                        int(payload.get("rows", 36)),
                                    )
                                    continue
                            except Exception:
                                pass
                        process.stdin.write(text.encode("utf-8"))
            except WebSocketDisconnect:
                pass
            finally:
                read_task.cancel()
                process.terminate()
    except Exception as exc:
        try:
            await websocket.send_text(f"\r\n[SSH connection error: {exc}]\r\n")
        except Exception:
            pass
        await websocket.close(code=1011)
