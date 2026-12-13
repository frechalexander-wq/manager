"""Scheduled jobs: discovery, metrics polling, vulnerability scans."""
import asyncio, datetime as dt, hashlib
from sqlalchemy import select
from ..db import session_scope
from ..models import Device, Service, Network, Finding, Integration
from ..discovery import nmap_scan, fingerprint, misconfig
from ..metrics.tsdb import TSDB
from ..metrics.snmp_poller import SnmpPoller
from ..integrations.registry import load_enabled
from .celery_app import app

UTC = dt.timezone.utc


# ── Discovery ────────────────────────────────────────────────────────────
@app.task(name="discovery.full")
def discovery_full():
    asyncio.run(_discovery_full())


async def _discovery_full():
    async with session_scope() as db:
        nets = (await db.execute(
            select(Network).where(Network.enabled.is_(True)))).scalars().all()
        known = {d.ip: d for d in (await db.execute(select(Device))).scalars()}
        type_hint = {ip: d.device_type for ip, d in known.items() if d.ip}

        seen_ips: set[str] = set()
        for net in nets:
            hosts = await nmap_scan.scan_network(net.cidr, type_hint)
            for h in hosts:
                seen_ips.add(h.ip)
                await _upsert_device(db, h, net)

        # mark missing devices offline, never delete
        now = dt.datetime.now(UTC)
        for ip, dev in known.items():
            if ip and ip not in seen_ips and dev.online:
                dev.online = False
                dev.last_offline = now
        await db.commit()

    await _enrich_from_integrations()
    await _run_misconfig_checks()


async def _upsert_device(db, h: nmap_scan.ScanHost, net: Network) -> Device:
    """Match on MAC first (stable), fall back to IP."""
    dev = None
    if h.mac:
        dev = (await db.execute(
            select(Device).where(Device.mac == h.mac))).scalar_one_or_none()
    if dev is None:
        dev = (await db.execute(
            select(Device).where(Device.ip == h.ip))).scalar_one_or_none()

    now = dt.datetime.now(UTC)
    if dev is None:
        dev = Device(first_seen=now)
        db.add(dev)

    dev.ip = h.ip
    dev.mac = h.mac or dev.mac
    dev.vendor = h.vendor or dev.vendor
    dev.hostname = h.hostname or dev.hostname
    dev.network_id = net.id
    dev.online = True
    dev.last_seen = now
    if h.os_family:
        dev.os_family = h.os_family
        dev.os_version = h.os_version
        dev.os_accuracy = h.os_accuracy

    # type is auto-detected unless the user pinned it
    if not dev.type_locked:
        dev.device_type = fingerprint.classify(
            dev.vendor, h.services, dev.os_family, dev.hostname)

    await db.flush()

    # replace service list
    existing = {(s.port, s.protocol): s for s in
                (await db.execute(select(Service)
                 .where(Service.device_id == dev.id))).scalars()}
    current = set()
    for s in h.services:
        key = (s["port"], s["protocol"])
        current.add(key)
        row = existing.get(key) or Service(device_id=dev.id,
                                           port=s["port"],
                                           protocol=s["protocol"])
        row.name, row.product = s.get("name"), s.get("product")
        row.version, row.cpe = s.get("version"), s.get("cpe")
        row.last_seen = now
        db.add(row)
    for key, row in existing.items():
        if key not in current:
            await db.delete(row)

    # firmware probe for unmanageable device classes
    if dev.device_type in ("printer", "camera", "iot", "ap"):
        info = await fingerprint.probe_firmware(
            dev.ip, {s["port"] for s in h.services})
        if info:
            dev.firmware_version = info["firmware"]
            dev.firmware_source = info["probe"]
            dev.firmware_checked_at = now
    return dev


# ── Enrichment from integrations ─────────────────────────────────────────
async def _enrich_from_integrations():
    async with session_scope() as db:
        plugins = await load_enabled(db)

        if router := plugins.get("router"):
            try:
                for cl in await router.list_clients():
                    if not cl.get("mac"):
                        continue
                    dev = (await db.execute(select(Device).where(
                        Device.mac == cl["mac"]))).scalar_one_or_none()
                    if dev is None:
                        continue
                    dev.switch_port = cl.get("port") or dev.switch_port
                    dev.uplink_mac = cl.get("uplink") or dev.uplink_mac
                    dev.ssid = cl.get("ssid")
                    dev.connection = "wired" if cl.get("wired") else "wireless"
                    if cl.get("name") and not dev.hostname:
                        dev.hostname = cl["name"]
            except Exception as e:
                await _log_integration_error(db, "router", e)

        if virt := plugins.get("virt"):
            try:
                for g in await virt.list_guests():
                    dev = None
                    for mac in g.get("macs", []):
                        dev = (await db.execute(select(Device).where(
                            Device.mac == mac))).scalar_one_or_none()
                        if dev:
                            break
                    if dev is None and g.get("ips"):
                        dev = (await db.execute(select(Device).where(
                            Device.ip == g["ips"][0]))).scalar_one_or_none()
                    if dev is None:
                        dev = Device(first_seen=dt.datetime.now(UTC),
                                     ip=(g.get("ips") or [None])[0],
                                     mac=(g.get("macs") or [None])[0],
                                     hostname=g.get("name"),
                                     online=g["status"] == "running")
                        db.add(dev)
                    dev.virt_type = g["type"]
                    dev.virt_vmid = g["vmid"]
                    dev.virt_node = g["node"]
                    dev.device_type = dev.device_type or "vm"
            except Exception as e:
                await _log_integration_error(db, "virt", e)

        if ident := plugins.get("identity"):
            try:
                for h in await ident.list_hosts():
                    if not h.get("hostname"):
                        continue
                    short = h["hostname"].split(".")[0]
                    dev = (await db.execute(select(Device).where(
                        Device.hostname.ilike(f"{short}%")))).scalars().first()
                    if dev:
                        dev.fqdn = h["hostname"]
                        dev.directory_managed = True
                        if h.get("description") and not dev.notes:
                            dev.notes = h["description"]
            except Exception as e:
                await _log_integration_error(db, "identity", e)

        await db.commit()


async def _log_integration_error(db, kind: str, exc: Exception):
    row = (await db.execute(select(Integration).where(
        Integration.kind == kind, Integration.enabled.is_(True)))
    ).scalars().first()
    if row:
        row.last_error = str(exc)[:500]
        row.last_error_at = dt.datetime.now(UTC)


# ── Misconfiguration checks ──────────────────────────────────────────────
@app.task(name="discovery.misconfig")
def run_misconfig():
    asyncio.run(_run_misconfig_checks())


async def _run_misconfig_checks():
    async with session_scope() as db:
        devices = (await db.execute(
            select(Device).where(Device.online.is_(True)))).scalars().all()
        for dev in devices:
            svcs = [{"port": s.port, "protocol": s.protocol, "name": s.name}
                    for s in (await db.execute(select(Service)
                              .where(Service.device_id == dev.id))).scalars()]
            try:
                results = await misconfig.check_device(dev.ip, svcs)
            except Exception:
                continue
            await _sync_findings(db, dev, results, source="builtin")
        await db.commit()


async def _sync_findings(db, dev: Device, results: list[dict], source: str):
    """Insert new findings, re-open resolved ones, close disappeared ones."""
    now = dt.datetime.now(UTC)
    existing = {f.identifier: f for f in (await db.execute(
        select(Finding).where(Finding.device_id == dev.id,
                              Finding.source == source))).scalars()}
    seen = set()
    for r in results:
        ident = r["identifier"]
        seen.add(ident)
        f = existing.get(ident)
        if f is None:
            f = Finding(device_id=dev.id, source=source, identifier=ident,
                        first_seen=now)
            db.add(f)
        f.kind = r.get("kind", "vuln")
        f.title = r["title"]
        f.title_de = r.get("title_de")
        f.severity = r["severity"]
        f.cvss = r.get("cvss")
        f.description = r.get("description")
        f.remediation = r.get("remediation")
        f.cves = r.get("cves")
        f.port = r.get("port")
        f.last_seen = now
        f.status = "open"
    for ident, f in existing.items():
        if ident not in seen and f.status == "open":
            f.status = "resolved"
            f.resolved_at = now
    dev.risk_score = _risk(await _open_findings(db, dev.id))


async def _open_findings(db, device_id) -> list[Finding]:
    return list((await db.execute(select(Finding).where(
        Finding.device_id == device_id,
        Finding.status == "open"))).scalars())


WEIGHT = {"critical": 40, "high": 15, "medium": 5, "low": 1, "info": 0}


def _risk(findings: list[Finding]) -> int:
    return min(100, sum(WEIGHT.get(f.severity, 0) for f in findings))


# ── Metrics ──────────────────────────────────────────────────────────────
@app.task(name="metrics.poll")
def metrics_poll():
    asyncio.run(_metrics_poll())


async def _metrics_poll():
    tsdb, points = TSDB(), []
    async with session_scope() as db:
        plugins = await load_enabled(db)
        devices = (await db.execute(select(Device))).scalars().all()
        by_mac = {d.mac: d for d in devices if d.mac}

        # SNMP: switch port counters
        for cfg in await _snmp_targets(db):
            try:
                poller = SnmpPoller(**cfg)
                ifaces = await poller.interfaces()
                fdb = await poller.fdb()
                mac_by_ifindex: dict[str, list[str]] = {}
                for mac, ifidx in fdb.items():
                    mac_by_ifindex.setdefault(str(ifidx), []).append(mac)

                for idx, i in ifaces.items():
                    if i["rx_bps"] is None:
                        continue
                    points.append(("switch_port_rx_bps",
                                   {"switch": cfg["host"], "ifindex": idx,
                                    "ifname": i["name"]}, i["rx_bps"]))
                    points.append(("switch_port_tx_bps",
                                   {"switch": cfg["host"], "ifindex": idx,
                                    "ifname": i["name"]}, i["tx_bps"]))
                    macs = mac_by_ifindex.get(idx, [])
                    if len(macs) == 1 and macs[0] in by_mac:
                        d = by_mac[macs[0]]
                        points.append(("device_rx_bps",
                                       {"device_id": str(d.id),
                                        "name": d.display_name}, i["rx_bps"]))
                        points.append(("device_tx_bps",
                                       {"device_id": str(d.id),
                                        "name": d.display_name}, i["tx_bps"]))
                    elif len(macs) > 1:
                        for m in macs:
                            if m in by_mac:
                                by_mac[m].port_shared = True
            except Exception as e:
                await _log_integration_error(db, "router", e)

        # Proxmox RRD for guests behind shared uplinks
        if virt := plugins.get("virt"):
            for d in devices:
                if not d.virt_vmid:
                    continue
                try:
                    rows = await virt.guest_net_rates(d.virt_vmid, "hour")
                    if rows:
                        last = rows[-1]
                        points.append(("device_rx_bps",
                                       {"device_id": str(d.id),
                                        "name": d.display_name},
                                       last["rx_bps"]))
                        points.append(("device_tx_bps",
                                       {"device_id": str(d.id),
                                        "name": d.display_name},
                                       last["tx_bps"]))
                except Exception:
                    pass

        # ICMP availability
        results = await asyncio.gather(
            *(_ping(d.ip) for d in devices if d.ip), return_exceptions=True)
        for d, res in zip([d for d in devices if d.ip], results):
            if isinstance(res, Exception) or res is None:
                points.append(("device_up", {"device_id": str(d.id)}, 0))
            else:
                points.append(("device_up", {"device_id": str(d.id)}, 1))
                points.append(("device_latency_ms",
                               {"device_id": str(d.id)}, res))
        await db.commit()

    if points:
        await tsdb.write_many(points)


async def _snmp_targets(db) -> list[dict]:
    rows = (await db.execute(select(Integration).where(
        Integration.kind == "snmp", Integration.enabled.is_(True)))).scalars()
    out = []
    for r in rows:
        s = await r.decrypted_secrets()
        out.append({"host": r.config["host"], "user": s["user"],
                    "auth_key": s["auth_key"],
                    "priv_key": s.get("priv_key") or None,
                    "port": r.config.get("port", 161)})
    return out


async def _ping(ip: str) -> float | None:
    proc = await asyncio.create_subprocess_exec(
        "ping", "-c", "1", "-W", "2", ip,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    out, _ = await proc.communicate()
    if proc.returncode != 0:
        return None
    for token in out.decode().split():
        if token.startswith("time="):
            try:
                return float(token[5:])
            except ValueError:
                return None
    return None


# ── Vulnerability scan ───────────────────────────────────────────────────
@app.task(name="vuln.scan")
def vuln_scan():
    asyncio.run(_vuln_scan())


SAFE_TYPES = {"printer", "camera", "iot", "ap", "unknown"}


async def _vuln_scan():
    async with session_scope() as db:
        plugins = await load_enabled(db)
        scanner = plugins.get("vuln")
        if scanner is None:
            return
        devices = (await db.execute(
            select(Device).where(Device.online.is_(True),
                                 Device.scan_excluded.is_(False)))).scalars().all()
        groups = {"safe": [], "full": []}
        for d in devices:
            if not d.ip:
                continue
            profile = d.scan_profile or (
                "safe" if d.device_type in SAFE_TYPES else "full")
            groups[profile].append(d.ip)

        for profile, ips in groups.items():
            if not ips:
                continue
            scan_id = await scanner.start_scan(ips, profile)
            while True:
                st = await scanner.scan_status(scan_id)
                if st["status"] in ("Done", "Stopped", "Interrupted"):
                    break
                await asyncio.sleep(30)
            results = await scanner.fetch_results(scan_id)
            by_host: dict[str, list[dict]] = {}
            for r in results:
                by_host.setdefault(r["host"], []).append(r)
            for ip, items in by_host.items():
                dev = (await db.execute(select(Device).where(
                    Device.ip == ip))).scalar_one_or_none()
                if dev:
                    await _sync_findings(db, dev, items, source=scanner.name)
        await db.commit()
