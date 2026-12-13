from proxmoxer import ProxmoxAPI
import asyncio
from ..base import VirtIntegration, ConfigField, TestResult
from ..registry import register


@register
class ProxmoxIntegration(VirtIntegration):
    name = "proxmox"
    display_name = "Proxmox VE"
    config_fields = [
        ConfigField("host", "Host / IP", "Host / IP"),
        ConfigField("port", "Port", "Port", type="number", default=8006,
                    required=False),
        ConfigField("verify_tls", "Verify TLS", "TLS prüfen", type="bool",
                    default=False, required=False),
    ]
    secret_fields = [
        ConfigField("token_name", "API token ID", "API-Token-ID",
                    help_de="Format: netscope@pve!netscope",
                    help_en="Format: netscope@pve!netscope"),
        ConfigField("token_value", "Token secret", "Token-Secret",
                    type="password"),
    ]

    def _api(self) -> ProxmoxAPI:
        user, name = self.secrets["token_name"].split("!")
        return ProxmoxAPI(self.config["host"], port=self.config.get("port", 8006),
                          user=user, token_name=name,
                          token_value=self.secrets["token_value"],
                          verify_ssl=self.config.get("verify_tls", False))

    async def test(self) -> TestResult:
        try:
            nodes = await asyncio.to_thread(lambda: self._api().nodes.get())
            return TestResult(True, f"{len(nodes)} node(s): "
                                    + ", ".join(n["node"] for n in nodes))
        except Exception as e:
            return TestResult(False, str(e))

    async def list_guests(self) -> list[dict]:
        def _fetch():
            px, out = self._api(), []
            for res in px.cluster.resources.get(type="vm"):
                entry = {
                    "vmid": str(res["vmid"]), "name": res.get("name"),
                    "type": "vm" if res["type"] == "qemu" else "lxc",
                    "node": res["node"], "status": res["status"],
                    "maxmem": res.get("maxmem"), "cpus": res.get("maxcpu"),
                    "macs": [], "ips": [],
                }
                try:
                    node = px.nodes(res["node"])
                    api = node.qemu if res["type"] == "qemu" else node.lxc
                    cfg = api(res["vmid"]).config.get()
                    for k, v in cfg.items():
                        if k.startswith("net") and isinstance(v, str):
                            for part in v.split(","):
                                if "=" in part:
                                    key, val = part.split("=", 1)
                                    if key.lower() in ("virtio", "e1000",
                                                       "hwaddr", "vmxnet3"):
                                        entry["macs"].append(val.lower())
                    if res["type"] == "qemu" and res["status"] == "running":
                        try:
                            ifs = node.qemu(res["vmid"]).agent(
                                "network-get-interfaces").get()
                            for i in ifs.get("result", []):
                                for a in i.get("ip-addresses", []):
                                    if a["ip-address-type"] == "ipv4" \
                                            and not a["ip-address"].startswith("127."):
                                        entry["ips"].append(a["ip-address"])
                        except Exception:
                            pass
                except Exception:
                    pass
                out.append(entry)
            return out
        return await asyncio.to_thread(_fetch)

    async def guest_net_rates(self, vmid: str, timeframe: str = "hour") -> list[dict]:
        def _fetch():
            px = self._api()
            res = next(r for r in px.cluster.resources.get(type="vm")
                       if str(r["vmid"]) == str(vmid))
            node = px.nodes(res["node"])
            api = node.qemu if res["type"] == "qemu" else node.lxc
            data = api(vmid).rrddata.get(timeframe=timeframe, cf="AVERAGE")
            return [{"time": d["time"],
                     "rx_bps": (d.get("netin") or 0) * 8,
                     "tx_bps": (d.get("netout") or 0) * 8} for d in data]
        return await asyncio.to_thread(_fetch)

    async def node_updates(self) -> list[dict]:
        def _fetch():
            px, out = self._api(), []
            for n in px.nodes.get():
                try:
                    for u in px.nodes(n["node"]).apt.update.get():
                        out.append({"node": n["node"], "package": u["Package"],
                                    "current": u.get("OldVersion"),
                                    "available": u.get("Version")})
                except Exception:
                    pass
            return out
        return await asyncio.to_thread(_fetch)
