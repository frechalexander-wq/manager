"""Lightweight alternative: match detected CPEs against the NVD 2.0 API."""
import httpx, asyncio, datetime as dt
from ..base import VulnIntegration, ConfigField, TestResult
from ..registry import register

NVD = "https://services.nvd.nist.gov/rest/json/cves/2.0"


@register
class NmapNvdIntegration(VulnIntegration):
    name = "nmap_nvd"
    display_name = "Nmap + NVD (lightweight)"
    config_fields = [
        ConfigField("cache_days", "Cache lifetime (days)", "Cache-Dauer (Tage)",
                    type="number", default=7, required=False),
    ]
    secret_fields = [
        ConfigField("api_key", "NVD API key (optional)", "NVD-API-Key (optional)",
                    type="password", required=False,
                    help_de="Ohne Key: 5 Anfragen / 30 s. Mit Key: 50 / 30 s.",
                    help_en="Without key: 5 req/30s. With key: 50 / 30s."),
    ]

    async def test(self) -> TestResult:
        try:
            async with httpx.AsyncClient(timeout=20) as c:
                r = await c.get(NVD, params={"resultsPerPage": 1},
                                headers=self._hdr())
                r.raise_for_status()
            return TestResult(True, "NVD API reachable")
        except Exception as e:
            return TestResult(False, str(e))

    def _hdr(self) -> dict:
        k = self.secrets.get("api_key")
        return {"apiKey": k} if k else {}

    async def cves_for_cpe(self, cpe: str) -> list[dict]:
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.get(NVD, params={"cpeName": cpe, "resultsPerPage": 50},
                            headers=self._hdr())
            if r.status_code == 404:
                return []
            r.raise_for_status()
            out = []
            for item in r.json().get("vulnerabilities", []):
                cve = item["cve"]
                metrics = cve.get("metrics", {})
                m = (metrics.get("cvssMetricV31") or
                     metrics.get("cvssMetricV30") or
                     metrics.get("cvssMetricV2") or [{}])[0]
                data = m.get("cvssData", {})
                out.append({
                    "identifier": cve["id"],
                    "title": cve["id"],
                    "description": next(
                        (d["value"] for d in cve["descriptions"]
                         if d["lang"] == "en"), ""),
                    "cvss": data.get("baseScore"),
                    "severity": (data.get("baseSeverity", "info")).lower(),
                })
            return out

    async def start_scan(self, targets, profile="safe"):
        return "nvd-inline"

    async def scan_status(self, scan_id):
        return {"status": "Done", "progress": 100}

    async def fetch_results(self, scan_id):
        return []
