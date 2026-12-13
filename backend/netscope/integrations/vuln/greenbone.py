import asyncio
from gvm.connections import UnixSocketConnection
from gvm.protocols.gmp import Gmp
from gvm.transforms import EtreeCheckCommandTransform
from ..base import VulnIntegration, ConfigField, TestResult
from ..registry import register

PROFILE_CONFIGS = {
    "safe": "085569ce-73ed-11df-83c3-002264764cea",
    "full": "daba56c8-73ec-11df-a475-002264764cea",
}


@register
class GreenboneIntegration(VulnIntegration):
    name = "greenbone"
    display_name = "Greenbone / OpenVAS"
    config_fields = [
        ConfigField("socket", "gvmd socket path", "gvmd-Socket-Pfad",
                    default="/run/gvmd/gvmd.sock"),
    ]
    secret_fields = [
        ConfigField("username", "GMP user", "GMP-Benutzer", default="admin"),
        ConfigField("password", "GMP password", "GMP-Passwort", type="password"),
    ]

    def _gmp(self) -> Gmp:
        conn = UnixSocketConnection(path=self.config["socket"])
        return Gmp(connection=conn, transform=EtreeCheckCommandTransform())

    async def test(self) -> TestResult:
        def _t():
            with self._gmp() as gmp:
                gmp.authenticate(self.secrets["username"], self.secrets["password"])
                v = gmp.get_version().find("version").text
                feed = gmp.get_feeds()
                stale = [f.find("name").text for f in feed.findall("feed")
                         if f.find("currently_syncing") is not None]
                msg = f"GMP {v}"
                if stale:
                    msg += f" (feed syncing: {', '.join(stale)})"
                return TestResult(True, msg)
        return await asyncio.to_thread(_t)

    async def start_scan(self, targets: list[str], profile: str = "safe") -> str:
        def _start():
            with self._gmp() as gmp:
                gmp.authenticate(self.secrets["username"], self.secrets["password"])
                tgt = gmp.create_target(
                    name=f"netscope-{profile}-{id(targets)}",
                    hosts=targets,
                    port_range="T:1-65535" if profile == "full" else "T:1-1024",
                    alive_test="ICMP, TCP-ACK Service & ARP Ping",
                ).get("id")
                task = gmp.create_task(
                    name=f"netscope-{profile}",
                    config_id=PROFILE_CONFIGS["full"],
                    target_id=tgt,
                    scanner_id="08b69003-5fc2-4037-a479-93b440211c73",
                    preferences={
                        "safe_checks": "yes" if profile == "safe" else "no",
                        "max_checks": "2" if profile == "safe" else "10",
                        "max_hosts": "4" if profile == "safe" else "20",
                        "optimize_test": "yes",
                    },
                ).get("id")
                gmp.start_task(task)
                return task
        return await asyncio.to_thread(_start)

    async def scan_status(self, scan_id: str) -> dict:
        def _s():
            with self._gmp() as gmp:
                gmp.authenticate(self.secrets["username"], self.secrets["password"])
                t = gmp.get_task(scan_id).find("task")
                return {"status": t.find("status").text,
                        "progress": int(t.find("progress").text or 0)}
        return await asyncio.to_thread(_s)

    async def fetch_results(self, scan_id: str) -> list[dict]:
        def _f():
            with self._gmp() as gmp:
                gmp.authenticate(self.secrets["username"], self.secrets["password"])
                task = gmp.get_task(scan_id).find("task")
                rid = task.find("last_report/report").get("id")
                rep = gmp.get_report(rid, details=True,
                                     filter_string="rows=-1 min_qod=70")
                out = []
                for res in rep.iter("result"):
                    sev = float(res.findtext("severity", "0") or 0)
                    out.append({
                        "host": res.findtext("host", "").strip(),
                        "port": res.findtext("port"),
                        "identifier": res.findtext("nvt/oid"),
                        "title": res.findtext("nvt/name", "Unnamed"),
                        "description": res.findtext("description", ""),
                        "cvss": sev,
                        "severity": _sev(sev),
                        "remediation": res.findtext("nvt/solution", ""),
                        "cves": [r.get("id") for r in
                                 res.findall("nvt/refs/ref")
                                 if r.get("type") == "cve"],
                    })
                return out
        return await asyncio.to_thread(_f)


def _sev(cvss: float) -> str:
    if cvss >= 9.0:  return "critical"
    if cvss >= 7.0:  return "high"
    if cvss >= 4.0:  return "medium"
    if cvss > 0:     return "low"
    return "info"
