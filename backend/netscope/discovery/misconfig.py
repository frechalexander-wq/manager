"""Built-in configuration checks that need no credentials."""
import ssl, socket, asyncio

RISKY_PORTS = {
    23:   ("critical", "Telnet enabled", "Telnet aktiv",
           "Unencrypted remote administration. Disable and use SSH."),
    21:   ("medium", "FTP enabled", "FTP aktiv",
           "Plaintext credentials. Prefer SFTP/FTPS."),
    445:  ("info", "SMB exposed", "SMB erreichbar", "Check share permissions."),
    1900: ("medium", "UPnP/SSDP exposed", "UPnP/SSDP erreichbar",
           "Disable UPnP on the router unless required."),
    161:  ("medium", "SNMP exposed", "SNMP erreichbar",
           "Verify v3 with authentication is enforced."),
    3389: ("high", "RDP exposed", "RDP erreichbar",
           "Restrict to VPN, enable NLA."),
    5900: ("high", "VNC exposed", "VNC erreichbar",
           "VNC auth is weak — tunnel through SSH or VPN."),
    139:  ("medium", "NetBIOS exposed", "NetBIOS erreichbar",
           "Legacy protocol, disable if unused."),
    111:  ("medium", "RPC portmapper", "RPC-Portmapper",
           "Restrict with firewall rules."),
    2375: ("critical", "Docker API unencrypted", "Docker-API unverschlüsselt",
           "Never expose port 2375. Use a socket or TLS on 2376."),
}

WEAK_TLS = {"TLSv1", "TLSv1.1", "SSLv3"}


async def check_device(ip: str, services: list[dict]) -> list[dict]:
    findings: list[dict] = []
    ports = {s["port"] for s in services}

    for port, (sev, en, de, fix) in RISKY_PORTS.items():
        if port in ports:
            findings.append({
                "kind": "misconfig", "source": "builtin",
                "identifier": f"PORT-{port}",
                "title": en, "title_de": de, "severity": sev,
                "description": f"Port {port}/tcp is open.",
                "remediation": fix,
            })

    # SMBv1
    if 445 in ports:
        if await _smbv1(ip):
            findings.append({
                "kind": "misconfig", "source": "builtin", "identifier": "SMBV1",
                "title": "SMBv1 enabled", "title_de": "SMBv1 aktiviert",
                "severity": "critical",
                "description": "Host negotiates SMB1 (vulnerable to EternalBlue).",
                "remediation": "Disable SMB1 (Windows: Disable-WindowsOptionalFeature "
                               "-FeatureName SMB1Protocol).",
            })

    # TLS versions
    for p in (443, 8443, 8006, 5986):
        if p in ports:
            weak = await _weak_tls(ip, p)
            if weak:
                findings.append({
                    "kind": "misconfig", "source": "builtin",
                    "identifier": f"TLS-{p}",
                    "title": f"Deprecated TLS on port {p}: {', '.join(weak)}",
                    "title_de": f"Veraltetes TLS auf Port {p}: {', '.join(weak)}",
                    "severity": "medium",
                    "remediation": "Require TLS 1.2 or newer.",
                })

    # SNMP public community
    if 161 in ports and await _snmp_public(ip):
        findings.append({
            "kind": "misconfig", "source": "builtin", "identifier": "SNMP-PUBLIC",
            "title": "SNMP community 'public' accepted",
            "title_de": "SNMP-Community 'public' akzeptiert",
            "severity": "high",
            "remediation": "Switch to SNMPv3 and remove the public community.",
        })
    return findings


async def _smbv1(ip: str) -> bool:
    proc = await asyncio.create_subprocess_exec(
        "nmap", "-p445", "--script", "smb-protocols", "-Pn", ip,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    out, _ = await proc.communicate()
    return b"SMBv1" in out or b"NT LM 0.12" in out


async def _weak_tls(ip: str, port: int) -> list[str]:
    weak = []
    for proto, name in ((ssl.TLSVersion.TLSv1, "TLSv1"),
                        (ssl.TLSVersion.TLSv1_1, "TLSv1.1")):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        try:
            ctx.minimum_version = proto
            ctx.maximum_version = proto
        except ValueError:
            continue
        try:
            r, w = await asyncio.wait_for(
                asyncio.open_connection(ip, port, ssl=ctx), timeout=5)
            w.close()
            weak.append(name)
        except Exception:
            pass
    return weak


async def _snmp_public(ip: str) -> bool:
    proc = await asyncio.create_subprocess_exec(
        "snmpget", "-v2c", "-c", "public", "-t", "2", "-r", "1",
        ip, "1.3.6.1.2.1.1.1.0",
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    out, _ = await proc.communicate()
    return proc.returncode == 0 and b"STRING" in out
