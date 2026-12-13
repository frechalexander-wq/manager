"""Nmap-based discovery. Two profiles: safe (IoT/printers/cameras) and full."""
import asyncio, ipaddress, re, xml.etree.ElementTree as ET
from dataclasses import dataclass, field

PROFILES = {
    "discover":  ["-sn", "-PE", "-PS22,80,443,3389", "-PA80,443", "--max-retries", "2"],
    "safe":      ["-sT", "-Pn", "-T2", "--top-ports", "200", "-sV",
                  "--version-intensity", "2", "--max-rate", "100"],
    "full":      ["-sS", "-Pn", "-T4", "-p-", "-sV", "--version-intensity", "7",
                  "-O", "--osscan-guess"],
}

SAFE_TYPES = {"printer", "camera", "iot", "unknown"}


@dataclass
class ScanHost:
    ip: str
    mac: str | None = None
    vendor: str | None = None
    hostname: str | None = None
    state: str = "up"
    os_family: str | None = None
    os_version: str | None = None
    os_accuracy: int = 0
    services: list[dict] = field(default_factory=list)


async def _run(args: list[str]) -> str:
    proc = await asyncio.create_subprocess_exec(
        "nmap", "-oX", "-", *args,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    out, err = await proc.communicate()
    if proc.returncode not in (0, 1):
        raise RuntimeError(f"nmap failed: {err.decode()[:400]}")
    return out.decode()


def _parse(xml: str) -> list[ScanHost]:
    hosts: list[ScanHost] = []
    for h in ET.fromstring(xml).findall("host"):
        if (h.find("status") is not None
                and h.find("status").get("state") != "up"):
            continue
        host = ScanHost(ip="")
        for a in h.findall("address"):
            t = a.get("addrtype")
            if t == "ipv4":
                host.ip = a.get("addr")
            elif t == "mac":
                host.mac = (a.get("addr") or "").lower()
                host.vendor = a.get("vendor")
        hn = h.find("hostnames/hostname")
        if hn is not None:
            host.hostname = hn.get("name")

        osm = h.find("os/osmatch")
        if osm is not None:
            host.os_version = osm.get("name")
            host.os_accuracy = int(osm.get("accuracy", 0))
            cls = osm.find("osclass")
            if cls is not None:
                host.os_family = cls.get("osfamily")

        for p in h.findall("ports/port"):
            st = p.find("state")
            if st is None or st.get("state") != "open":
                continue
            svc = p.find("service")
            host.services.append({
                "port": int(p.get("portid")),
                "protocol": p.get("protocol", "tcp"),
                "name": svc.get("name") if svc is not None else None,
                "product": svc.get("product") if svc is not None else None,
                "version": svc.get("version") if svc is not None else None,
                "cpe": (svc.findtext("cpe") if svc is not None else None),
            })
        if host.ip:
            hosts.append(host)
    return hosts


async def ping_sweep(cidr: str) -> list[ScanHost]:
    return _parse(await _run(PROFILES["discover"] + [cidr]))


async def deep_scan(ip: str, profile: str = "safe") -> ScanHost | None:
    hosts = _parse(await _run(PROFILES[profile] + [ip]))
    return hosts[0] if hosts else None


async def scan_network(cidr: str, type_hint: dict[str, str],
                       concurrency: int = 8) -> list[ScanHost]:
    """Sweep, then deep-scan each host with the profile matching its type."""
    found = await ping_sweep(cidr)
    sem = asyncio.Semaphore(concurrency)

    async def one(h: ScanHost) -> ScanHost:
        async with sem:
            prof = "safe" if type_hint.get(h.ip, "unknown") in SAFE_TYPES else "full"
            detailed = await deep_scan(h.ip, prof)
            if detailed:
                detailed.mac = detailed.mac or h.mac
                detailed.vendor = detailed.vendor or h.vendor
                detailed.hostname = detailed.hostname or h.hostname
                return detailed
            return h

    return list(await asyncio.gather(*(one(h) for h in found)))
