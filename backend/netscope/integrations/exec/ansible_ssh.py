"""Execute playbooks inside a remote Ansible host over SSH."""
import asyncio, json, shlex, uuid
import asyncssh
from ..base import ExecIntegration, ConfigField, TestResult
from ..registry import register


@register
class AnsibleSshIntegration(ExecIntegration):
    name = "ansible_ssh"
    display_name = "Ansible on a remote host (SSH)"
    config_fields = [
        ConfigField("host", "Ansible host / IP", "Ansible-Host / IP"),
        ConfigField("port", "SSH port", "SSH-Port", type="number",
                    default=22, required=False),
        ConfigField("user", "SSH user", "SSH-Benutzer", default="ansible"),
        ConfigField("remote_dir", "Working directory", "Arbeitsverzeichnis",
                    default="/opt/netscope"),
        ConfigField("inventory_path", "Inventory file", "Inventory-Datei",
                    default="/opt/netscope/inventory.yml"),
    ]
    secret_fields = [
        ConfigField("private_key", "SSH private key", "SSH-Private-Key",
                    type="textarea",
                    help_de="Key mit Zugriff auf die Ansible-LXC.",
                    help_en="Key with access to the Ansible host."),
        ConfigField("vault_password", "Ansible Vault password",
                    "Ansible-Vault-Passwort", type="password", required=False),
    ]

    async def _connect(self) -> asyncssh.SSHClientConnection:
        return await asyncssh.connect(
            self.config["host"], port=self.config.get("port", 22),
            username=self.config["user"],
            client_keys=[asyncssh.import_private_key(
                self.secrets["private_key"])],
            known_hosts=None)

    async def test(self) -> TestResult:
        try:
            async with await self._connect() as conn:
                r = await conn.run("ansible --version", check=False)
                if r.exit_status != 0:
                    return TestResult(False, "ansible not found on remote host")
                version = r.stdout.splitlines()[0]
                d = self.config["remote_dir"]
                await conn.run(f"mkdir -p {shlex.quote(d)}/playbooks "
                               f"{shlex.quote(d)}/logs", check=False)
                return TestResult(True, version)
        except Exception as e:
            return TestResult(False, str(e))

    async def push_inventory(self, inventory_yaml: str) -> None:
        async with await self._connect() as conn:
            async with conn.start_sftp_client() as sftp:
                path = self.config["inventory_path"]
                tmp = f"{path}.tmp"
                async with sftp.open(tmp, "w") as f:
                    await f.write(inventory_yaml)
                await conn.run(f"mv {shlex.quote(tmp)} {shlex.quote(path)}")

    async def push_playbooks(self, playbooks: dict[str, str]) -> None:
        """playbooks: filename -> content"""
        base = f"{self.config['remote_dir']}/playbooks"
        async with await self._connect() as conn:
            await conn.run(f"mkdir -p {shlex.quote(base)}")
            async with conn.start_sftp_client() as sftp:
                for name, content in playbooks.items():
                    async with sftp.open(f"{base}/{name}", "w") as f:
                        await f.write(content)

    async def run_playbook(self, playbook: str, limit: str | None = None,
                           extra_vars: dict | None = None,
                           check_mode: bool = False,
                           on_line=None) -> dict:
        """Stream stdout line by line through `on_line`, return summary."""
        base = self.config["remote_dir"]
        run_id = uuid.uuid4().hex[:12]
        cmd = ["ansible-playbook",
               "-i", self.config["inventory_path"],
               f"{base}/playbooks/{playbook}"]
        if limit:
            cmd += ["--limit", limit]
        if check_mode:
            cmd.append("--check")
        if extra_vars:
            cmd += ["--extra-vars", json.dumps(extra_vars)]

        env = "ANSIBLE_FORCE_COLOR=0 ANSIBLE_STDOUT_CALLBACK=default " \
              "ANSIBLE_HOST_KEY_CHECKING=False"
        full = f"{env} {' '.join(shlex.quote(c) for c in cmd)} 2>&1 " \
               f"| tee {base}/logs/{run_id}.log"

        lines: list[str] = []
        async with await self._connect() as conn:
            proc = await conn.create_process(full)
            async for line in proc.stdout:
                text = line.rstrip("\n")
                lines.append(text)
                if on_line:
                    await on_line(text)
            await proc.wait()
            rc = proc.exit_status

        return {"run_id": run_id, "rc": rc, "lines": lines,
                "recap": _parse_recap(lines),
                "changed": any(" changed:" in l for l in lines),
                "check_mode": check_mode}


def _parse_recap(lines: list[str]) -> dict:
    recap, in_recap = {}, False
    for line in lines:
        if line.startswith("PLAY RECAP"):
            in_recap = True
            continue
        if in_recap and ":" in line and "ok=" in line:
            host = line.split(":")[0].strip()
            stats = {}
            for part in line.split(":", 1)[1].split():
                if "=" in part:
                    k, v = part.split("=", 1)
                    try:
                        stats[k] = int(v)
                    except ValueError:
                        pass
            recap[host] = stats
    return recap
