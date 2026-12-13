import httpx
from ..base import RouterIntegration, ConfigField, TestResult
from ..registry import register


@register
class OmadaIntegration(RouterIntegration):
    name = "omada"
    display_name = "TP-Link Omada Controller (v5)"
    config_fields = [
        ConfigField("base_url", "Controller URL", "Controller-URL",
                    default="https://omada.local:8043"),
        ConfigField("site", "Site name", "Site-Name", default="Default"),
        ConfigField("verify_tls", "Verify TLS", "TLS prüfen",
                    type="bool", default=False, required=False),
    ]
    secret_fields = [
        ConfigField("username", "Local user", "Lokaler Benutzer",
                    help_de="Lokaler Controller-Account, kein Cloud-Login.",
                    help_en="Local controller account, cloud logins do not work."),
        ConfigField("password", "Password", "Passwort", type="password"),
    ]

    def __init__(self, config, secrets):
        super().__init__(config, secrets)
        self._cid: str | None = None
        self._token: str | None = None
        self._client: httpx.AsyncClient | None = None

    async def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.config["base_url"].rstrip("/"),
                verify=self.config.get("verify_tls", False), timeout=20)
        return self._client

    async def _login(self) -> None:
        c = await self._http()
        self._cid = (await c.get("/api/info")).json()["result"]["omadacId"]
        r = await c.post(f"/{self._cid}/api/v2/login", json={
            "username": self.secrets["username"],
            "password": self.secrets["password"]})
        data = r.json()
        if data.get("errorCode") != 0:
            raise RuntimeError(f"Omada login failed: {data.get('msg')}")
        self._token = data["result"]["token"]
        c.headers["Csrf-Token"] = self._token

    async def _site_id(self) -> str:
        c = await self._http()
        r = await c.get(f"/{self._cid}/api/v2/users/current")
        for s in r.json()["result"].get("privilege", {}).get("sites", []):
            if s["name"] == self.config.get("site", "Default"):
                return s["key"]
        raise RuntimeError("site not found")

    async def _ensure(self) -> tuple[httpx.AsyncClient, str]:
        if not self._token:
            await self._login()
        return await self._http(), await self._site_id()

    async def test(self) -> TestResult:
        try:
            c, site = await self._ensure()
            r = await c.get(f"/{self._cid}/api/v2/sites/{site}/clients",
                            params={"currentPage": 1, "currentPageSize": 1})
            n = r.json()["result"]["totalRows"]
            return TestResult(True, f"Connected, {n} clients visible")
        except Exception as e:
            return TestResult(False, str(e))

    async def list_clients(self) -> list[dict]:
        c, site = await self._ensure()
        out, page = [], 1
        while True:
            r = await c.get(f"/{self._cid}/api/v2/sites/{site}/clients",
                            params={"currentPage": page, "currentPageSize": 100,
                                    "filters.active": "true"})
            res = r.json()["result"]
            for cl in res["data"]:
                out.append({
                    "mac": (cl.get("mac") or "").lower().replace("-", ":"),
                    "ip": cl.get("ip"),
                    "name": cl.get("name") or cl.get("hostName"),
                    "port": str(cl["port"]) if cl.get("port") else None,
                    "ssid": cl.get("ssid"),
                    "uplink": cl.get("switchMac") or cl.get("apMac"),
                    "wired": bool(cl.get("wireless") is False),
                    "rx_rate": cl.get("rxRate"), "tx_rate": cl.get("txRate"),
                })
            if page * 100 >= res["totalRows"]:
                break
            page += 1
        return out

    async def port_stats(self) -> list[dict]:
        c, site = await self._ensure()
        r = await c.get(f"/{self._cid}/api/v2/sites/{site}/switches")
        stats = []
        for sw in r.json()["result"]["data"]:
            d = await c.get(
                f"/{self._cid}/api/v2/sites/{site}/switches/{sw['mac']}/ports")
            for p in d.json()["result"]:
                stats.append({
                    "switch": sw["mac"], "port": str(p.get("port")),
                    "name": p.get("name"),
                    "link_up": p.get("portStatus", {}).get("linkStatus") == 1,
                    "speed_mbps": p.get("portStatus", {}).get("linkSpeed"),
                    "rx_bytes": p.get("portStatus", {}).get("rxRate"),
                    "tx_bytes": p.get("portStatus", {}).get("txRate"),
                })
        return stats
