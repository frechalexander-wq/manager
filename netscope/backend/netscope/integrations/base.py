"""Plugin contracts. Every integration is optional and hot-swappable."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ConfigField:
    key: str
    label_en: str
    label_de: str
    type: str = "text"        # text | password | number | bool | select | textarea
    required: bool = True
    default: Any = None
    options: list[str] = field(default_factory=list)
    help_en: str = ""
    help_de: str = ""


@dataclass
class TestResult:
    ok: bool
    message: str
    details: dict = field(default_factory=dict)


class Integration(ABC):
    """Base for all plugins."""
    category: str = ""
    name: str = ""
    display_name: str = ""
    config_fields: list[ConfigField] = []
    secret_fields: list[ConfigField] = []

    def __init__(self, config: dict, secrets: dict):
        self.config = config
        self.secrets = secrets

    @abstractmethod
    async def test(self) -> TestResult: ...


class RouterIntegration(Integration):
    category = "router"

    @abstractmethod
    async def list_clients(self) -> list[dict]:
        """[{mac, ip, name, port, ssid, uplink, wired}]"""

    @abstractmethod
    async def port_stats(self) -> list[dict]:
        """[{port, rx_bytes, tx_bytes, speed_mbps, link_up}]"""

    async def mac_to_port(self) -> dict[str, str]:
        return {c["mac"]: c["port"] for c in await self.list_clients()
                if c.get("port")}


class VirtIntegration(Integration):
    category = "virt"

    @abstractmethod
    async def list_guests(self) -> list[dict]:
        """[{vmid, name, type, node, status, ips, mac}]"""

    @abstractmethod
    async def guest_net_rates(self, vmid: str, timeframe: str) -> list[dict]: ...


class IdentityIntegration(Integration):
    category = "identity"

    @abstractmethod
    async def list_hosts(self) -> list[dict]: ...


class RemoteIntegration(Integration):
    category = "remote"
    protocols: list[str] = []

    @abstractmethod
    async def create_session(self, device: dict, protocol: str,
                             creds: dict) -> dict:
        """Returns {url} or {ws_token}."""


class ExecIntegration(Integration):
    category = "exec"

    @abstractmethod
    async def run_playbook(self, playbook: str, hosts: list[str],
                           extra_vars: dict, check: bool,
                           on_line) -> dict: ...

    @abstractmethod
    async def write_inventory(self, inventory: dict) -> None: ...


class VulnIntegration(Integration):
    category = "vuln"

    @abstractmethod
    async def start_scan(self, targets: list[str], profile: str) -> str: ...

    @abstractmethod
    async def scan_status(self, scan_id: str) -> dict: ...

    @abstractmethod
    async def fetch_results(self, scan_id: str) -> list[dict]: ...
