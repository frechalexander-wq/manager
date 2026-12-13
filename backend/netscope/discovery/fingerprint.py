"""Device classification and vendor-specific firmware probing."""
import re, httpx

PORT_HINTS = {
    9100: "printer", 631: "printer", 515: "printer",
    554: "camera", 8554: "camera",
    3389: "pc", 5900: "pc",
    8006: "server", 445: "pc", 548: "nas", 5000: "nas",
    1883: "iot", 8123: "iot",
}

VENDOR_HINTS = [
    (r"hewlett|hp inc|brother|canon|epson|lexmark|kyocera", "printer"),
    (r"hikvision|dahua|axis|reolink|ubiquiti.*cam", "camera"),
    (r"tp-link|tplink|omada", "ap"),
    (r"synology|qnap", "nas"),
    (r"raspberry", "pc"),
    (r"espressif|tuya|shelly|sonoff|tasmota|shenzhen", "iot"),
    (r"apple", "pc"),
    (r"vmware|proxmox|qemu|xensource", "vm"),
]


def classify(vendor: str | None, services: list[dict],
             os_family: str | None, hostname: str | None) -> str:
    v = (vendor or "").lower()
    for pat, t in VENDOR_HINTS:
        if re.search(pat, v):
            return t
    ports = {s["port"] for s in services}
    for p, t in PORT_HINTS.items():
        if p in ports:
            return t
    if os_family:
        o = os_family.lower()
        if "windows" in o:
            return "pc"
        if "linux" in o:
            return "server" if {22, 80, 443} & ports else "pc"
    if hostname and re.search(r"printer|drucker|cam|kamera", hostname.lower()):
        return "printer" if "print" in hostname.lower() else "camera"
    return "unknown"


# ── Firmware probes (variant c from the spec) ────────────────────────────
PROBES = [
    # (name, path, regex, scheme)
    ("hp_printer", "/hp/device/info_deviceStatus.html",
     r"Firmware\s*(?:Datecode|Revision)[^0-9A-Za-z]*([\w.\-]+)", "http"),
    ("brother", "/general/information.html",
     r"Main Firmware Version\s*</[^>]+>\s*<[^>]*>\s*([\w.\-]+)", "http"),
    ("ipp", "/ipp/print", r"", "http"),
    ("reolink", "/api.cgi?cmd=GetDevInfo",
     r'"firmVer"\s*:\s*"([^"]+)"', "http"),
    ("hikvision", "/ISAPI/System/deviceInfo",
     r"<firmwareVersion>([^<]+)</firmwareVersion>", "http"),
    ("dahua", "/cgi-bin/magicBox.cgi?action=getSoftwareVersion",
     r"version=([\w.\-]+)", "http"),
    ("shelly", "/shelly", r'"(?:fw|ver)"\s*:\s*"([^"]+)"', "http"),
    ("tasmota", "/cm?cmnd=Status%202",
     r'"Version"\s*:\s*"([^"]+)"', "http"),
    ("fritz", "/tr064/etc/tr64desc.xml",
     r"<modelNumber>([^<]+)</modelNumber>", "http"),
]


async def probe_firmware(ip: str, open_ports: set[int],
                         timeout: float = 4.0) -> dict | None:
    schemes = []
    if 80 in open_ports:
        schemes.append(("http", 80))
    if 443 in open_ports:
        schemes.append(("https", 443))
    if 8080 in open_ports:
        schemes.append(("http", 8080))
    if not schemes:
        return None

    async with httpx.AsyncClient(verify=False, timeout=timeout,
                                 follow_redirects=True) as c:
        for scheme, port in schemes:
            for name, path, pattern, _ in PROBES:
                if not pattern:
                    continue
                try:
                    r = await c.get(f"{scheme}://{ip}:{port}{path}")
                except Exception:
                    continue
                if r.status_code != 200:
                    continue
                m = re.search(pattern, r.text, re.I | re.S)
                if m:
                    return {"probe": name, "firmware": m.group(1).strip()}
    return None
