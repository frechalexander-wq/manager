"""Direct WinRM access with NTLM (local accounts) and optional Kerberos."""
import asyncio, base64, hashlib, ssl
import winrm
from winrm.protocol import Protocol
from ..base import ConfigField, TestResult


class WinRMClient:
    """Scenario B: machines are not domain-joined, local accounts over HTTPS."""

    def __init__(self, host: str, username: str, password: str,
                 port: int = 5986, transport: str = "ntlm",
                 cert_fingerprint: str | None = None,
                 realm: str | None = None):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.transport = transport        # 'ntlm' | 'kerberos' | 'basic'
        self.cert_fingerprint = cert_fingerprint
        self.realm = realm

    # ── certificate pinning ──────────────────────────────────────────────
    async def fetch_fingerprint(self) -> str:
        """SHA-256 fingerprint of the listener certificate."""
        def _get() -> str:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            with ssl.create_connection((self.host, self.port), timeout=8) as sock:
                with ctx.wrap_socket(sock, server_hostname=self.host) as ssock:
                    der = ssock.getpeercert(binary_form=True)
            return hashlib.sha256(der).hexdigest()
        return await asyncio.to_thread(_get)

    async def verify_pin(self) -> tuple[bool, str]:
        current = await self.fetch_fingerprint()
        if self.cert_fingerprint is None:
            return True, current                      # trust on first use
        return (current == self.cert_fingerprint), current

    # ── execution ────────────────────────────────────────────────────────
    def _session(self) -> winrm.Session:
        kwargs = {
            "transport": self.transport,
            "server_cert_validation": "ignore",
            "operation_timeout_sec": 120,
            "read_timeout_sec": 150,
        }
        if self.transport == "kerberos":
            kwargs["realm"] = self.realm
            kwargs["kerberos_delegation"] = False
        return winrm.Session(
            f"https://{self.host}:{self.port}/wsman",
            auth=(self.username, self.password), **kwargs)

    async def run_ps(self, script: str) -> dict:
        def _run():
            r = self._session().run_ps(script)
            return {
                "rc": r.status_code,
                "stdout": r.std_out.decode("utf-8", "replace"),
                "stderr": r.std_err.decode("utf-8", "replace"),
            }
        return await asyncio.to_thread(_run)

    async def test(self) -> TestResult:
        ok, fp = await self.verify_pin()
        if not ok:
            return TestResult(
                False,
                f"Certificate fingerprint changed! Expected "
                f"{self.cert_fingerprint[:16]}…, got {fp[:16]}…. "
                f"Possible MITM — confirm manually before continuing.")
        try:
            r = await self.run_ps(
                "$os = Get-CimInstance Win32_OperatingSystem; "
                "\"$($os.Caption)|$($os.Version)|$($env:COMPUTERNAME)\"")
            if r["rc"] != 0:
                return TestResult(False, r["stderr"][:300] or "WinRM error")
            caption, version, name = r["stdout"].strip().split("|")
            return TestResult(True, f"{name}: {caption} ({version})",
                              data={"fingerprint": fp, "hostname": name,
                                    "os": caption, "version": version})
        except Exception as e:
            msg = str(e)
            if "401" in msg:
                msg += ("  Hint: for local accounts set "
                        "LocalAccountTokenFilterPolicy=1 (see prepare-winrm.ps1).")
            return TestResult(False, msg[:400])

    # ── helpers used by the UI ───────────────────────────────────────────
    async def quick_facts(self) -> dict:
        script = r"""
        $cs = Get-CimInstance Win32_ComputerSystem
        $os = Get-CimInstance Win32_OperatingSystem
        [PSCustomObject]@{
          Hostname   = $env:COMPUTERNAME
          Domain     = $cs.Domain
          PartOfDomain = $cs.PartOfDomain
          OS         = $os.Caption
          Build      = $os.BuildNumber
          LastBoot   = $os.LastBootUpTime
          Uptime     = ((Get-Date) - $os.LastBootUpTime).TotalHours
          Defender   = (Get-MpComputerStatus -ErrorAction SilentlyContinue).AntivirusEnabled
          Firewall   = (Get-NetFirewallProfile | Where-Object Enabled -eq $true).Count
          BitLocker  = (Get-BitLockerVolume -ErrorAction SilentlyContinue |
                        Where-Object ProtectionStatus -eq 'On').Count
        } | ConvertTo-Json -Compress
        """
        r = await self.run_ps(script)
        import json
        try:
            return json.loads(r["stdout"])
        except Exception:
            return {}

    async def start_iperf_client(self, server_ip: str, port: int = 5201,
                                 reverse: bool = False, seconds: int = 10) -> dict:
        flag = "-R" if reverse else ""
        script = f"""
        $exe = (Get-Command iperf3.exe -ErrorAction SilentlyContinue).Source
        if (-not $exe) {{
          $exe = "$env:ProgramFiles\iperf3\iperf3.exe"
          if (-not (Test-Path $exe)) {{ 'IPERF_NOT_FOUND'; exit 1 }}
        }}
        & $exe -c {server_ip} -p {port} -t {seconds} {flag} -J
        """
        return await self.run_ps(script)
