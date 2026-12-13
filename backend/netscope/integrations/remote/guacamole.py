"""Apache Guacamole REST API connector for RDP sessions."""
import base64
import httpx
from ..base import RemoteIntegration, ConfigField, TestResult
from ..registry import register


@register
class GuacamoleIntegration(RemoteIntegration):
    name = "guacamole"
    display_name = "Apache Guacamole (RDP)"
    protocols = ["rdp"]
    config_fields = [
        ConfigField("base_url", "Guacamole URL", "Guacamole-URL", default="https://guac.malex.fun"),
        ConfigField("data_source", "Data source", "Datenquelle", default="postgresql", required=False),
        ConfigField("verify_tls", "Verify TLS", "TLS prüfen", type="bool", default=True, required=False),
    ]
    secret_fields = [
        ConfigField("username", "API user", "API-Benutzer", default="guacadmin"),
        ConfigField("password", "API password", "API-Passwort", type="password"),
    ]

    async def _auth(self) -> tuple[str, str]:
        base = self.config["base_url"].rstrip("/")
        async with httpx.AsyncClient(verify=self.config.get("verify_tls", True), timeout=15) as c:
            r = await c.post(
                f"{base}/api/tokens",
                data={
                    "username": self.secrets["username"],
                    "password": self.secrets["password"],
                },
            )
            r.raise_for_status()
            payload = r.json()
            return payload["authToken"], payload.get("dataSource", self.config.get("data_source", "postgresql"))

    async def test(self) -> TestResult:
        try:
            token, ds = await self._auth()
            return TestResult(True, f"Authenticated to Guacamole (dataSource={ds})")
        except Exception as e:
            return TestResult(False, str(e))

    async def create_session(self, device: dict, protocol: str, creds: dict) -> dict:
        token, ds = await self._auth()
        base = self.config["base_url"].rstrip("/")
        conn_name = f"netscope-{device.get('hostname') or device['ip']}"
        params = {
            "hostname": device["ip"],
            "port": str(device.get("rdp_port", 3389)),
            "username": creds.get("username", ""),
            "password": creds.get("password", ""),
            "security": "any",
            "ignore-cert": "true",
            "enable-wallpaper": "true",
        }
        async with httpx.AsyncClient(verify=self.config.get("verify_tls", True), timeout=15) as c:
            r = await c.get(f"{base}/api/session/data/{ds}/connections", params={"token": token})
            r.raise_for_status()
            existing = next(
                (cid for cid, obj in r.json().items() if obj.get("name") == conn_name),
                None,
            )
            if not existing:
                cr = await c.post(
                    f"{base}/api/session/data/{ds}/connections",
                    params={"token": token},
                    json={
                        "parentIdentifier": "ROOT",
                        "name": conn_name,
                        "protocol": "rdp",
                        "parameters": params,
                        "attributes": {"max-connections": "2", "max-connections-per-user": "2"},
                    },
                )
                cr.raise_for_status()
                existing = cr.json()["identifier"]

        raw_id = f"{existing}\x00c\x00{ds}".encode("utf-8")
        client_id = base64.b64encode(raw_id).decode("ascii")
        return {
            "mode": "redirect",
            "protocol": "rdp",
            "url": f"{base}/#/client/{client_id}?token={token}",
        }
