"""On-demand iperf3 speedtest runner (SSH for Linux/macOS, WinRM for Windows)."""
import json
import asyncssh
from ..integrations.exec.windows import WinRMClient
from .tsdb import TSDB


async def run_speedtest(
    *,
    device_id: str,
    target_ip: str,
    os_family: str | None,
    server_ip: str,
    username: str,
    password: str | None = None,
    private_key: str | None = None,
    seconds: int = 8,
    reverse: bool = False,
) -> dict:
    """Trigger an ad-hoc iperf3 run on a target device and store result in TSDB."""
    raw_json = ""
    if (os_family or "").lower().startswith("windows"):
        client = WinRMClient(target_ip, username, password or "")
        res = await client.start_iperf_client(server_ip, reverse=reverse, seconds=seconds)
        if res["rc"] != 0:
            raise RuntimeError(res["stderr"] or res["stdout"] or "iperf3 failed on Windows")
        raw_json = res["stdout"]
    else:
        flag = "-R" if reverse else ""
        connect_kwargs = {"host": target_ip, "username": username, "known_hosts": None}
        if private_key:
            connect_kwargs["client_keys"] = [asyncssh.import_private_key(private_key)]
        elif password:
            connect_kwargs["password"] = password
        async with asyncssh.connect(**connect_kwargs) as conn:
            r = await conn.run(f"iperf3 -c {server_ip} -t {seconds} {flag} -J", check=False)
            if r.exit_status != 0:
                raise RuntimeError(r.stderr or r.stdout or "iperf3 failed via SSH")
            raw_json = r.stdout

    parsed = json.loads(raw_json)
    end = parsed.get("end", {})
    sum_sent = end.get("sum_sent", {})
    sum_recv = end.get("sum_received", {})
    tx_mbps = round((sum_sent.get("bits_per_second", 0) or 0) / 1_000_000, 2)
    rx_mbps = round((sum_recv.get("bits_per_second", 0) or 0) / 1_000_000, 2)

    tsdb = TSDB()
    await tsdb.write_many([
        ("iperf_mbps", {"device_id": device_id, "direction": "tx"}, tx_mbps),
        ("iperf_mbps", {"device_id": device_id, "direction": "rx"}, rx_mbps),
    ])
    return {"device_id": device_id, "tx_mbps": tx_mbps, "rx_mbps": rx_mbps, "seconds": seconds}
