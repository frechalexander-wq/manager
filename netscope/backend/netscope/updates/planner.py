"""Bridges jobs/API to the exec integration and parses NetScope results."""
import asyncio, json, re, datetime as dt
from sqlalchemy import select
from ..db import session_scope
from ..models import Device, UpdateState, JobRun, AuditLog
from ..integrations.registry import load_enabled
from .inventory_gen import build_inventory
from .playbooks import PLAYBOOKS

UTC = dt.timezone.utc
RESULT_RE = re.compile(r"netscope_result")


async def sync_to_executor() -> None:
    """Regenerate inventory and push playbooks. Runs after every discovery."""
    async with session_scope() as db:
        plugins = await load_enabled(db)
        ex = plugins.get("exec")
        if ex is None:
            return
        inv = await build_inventory(db)
        await ex.push_inventory(inv)
        await ex.push_playbooks(PLAYBOOKS)


async def run_job(job_id: str, playbook: str, device_ids: list[str],
                  extra_vars: dict | None = None, check_mode: bool = False,
                  user: str = "system", broadcast=None) -> dict:
    async with session_scope() as db:
        plugins = await load_enabled(db)
        ex = plugins.get("exec")
        if ex is None:
            raise RuntimeError("No execution backend configured")

        devices = (await db.execute(select(Device).where(
            Device.id.in_(device_ids)))).scalars().all()
        limit = ",".join((d.hostname or d.ip or "").split(".")[0]
                         for d in devices)

        job = JobRun(id=job_id, playbook=playbook, limit=limit,
                     check_mode=check_mode, status="running",
                     started_at=dt.datetime.now(UTC), started_by=user)
        db.add(job)
        db.add(AuditLog(actor=user, action="playbook.run",
                        target=limit, detail={"playbook": playbook,
                                              "check_mode": check_mode}))
        await db.commit()

    collected: list[dict] = []

    async def on_line(line: str):
        if broadcast:
            await broadcast(job_id, line)
        if RESULT_RE.search(line):
            parsed = _extract_result(line)
            if parsed:
                collected.append(parsed)

    try:
        result = await ex.run_playbook(playbook, limit=limit,
                                       extra_vars=extra_vars,
                                       check_mode=check_mode,
                                       on_line=on_line)
    except Exception as e:
        async with session_scope() as db:
            j = await db.get(JobRun, job_id)
            j.status, j.error = "failed", str(e)[:1000]
            j.finished_at = dt.datetime.now(UTC)
            await db.commit()
        raise

    async with session_scope() as db:
        j = await db.get(JobRun, job_id)
        j.status = "success" if result["rc"] == 0 else "failed"
        j.rc = result["rc"]
        j.recap = result["recap"]
        j.log = "\n".join(result["lines"])[-500_000:]
        j.finished_at = dt.datetime.now(UTC)

        for item in collected:
            await _apply_result(db, item)
        await db.commit()

    return result


def _extract_result(line: str) -> dict | None:
    """Ansible prints the debug msg as Python-ish dict; normalise it."""
    start = line.find("{")
    if start < 0:
        return None
    blob = line[start:]
    for candidate in (blob, blob.replace("'", '"')
                                .replace("True", "true")
                                .replace("False", "false")
                                .replace("None", "null")):
        try:
            data = json.loads(candidate)
            if "netscope_result" in data:
                return data
        except Exception:
            continue
    return None


async def _apply_result(db, item: dict) -> None:
    kind = item.get("netscope_result")
    device_id = item.get("device_id")
    if not device_id:
        return
    dev = await db.get(Device, device_id)
    if dev is None:
        return
    now = dt.datetime.now(UTC)

    if kind == "update_check":
        state = (await db.execute(select(UpdateState).where(
            UpdateState.device_id == dev.id))).scalar_one_or_none()
        if state is None:
            state = UpdateState(device_id=dev.id)
            db.add(state)
        state.manager = item.get("manager")
        state.checked_at = now
        state.read_only = bool(item.get("read_only", False))
        state.reboot_required = _truthy(item.get("reboot_required"))
        state.packages = _normalise_packages(item)
        state.pending_total = len(state.packages)
        state.pending_security = _int(item.get("pending_security"))
        if item.get("proxmox_enterprise_repo"):
            state.notes = "Enterprise repository active without subscription"
        dev.os_version = item.get("os") or dev.os_version

    elif kind == "update_apply":
        state = (await db.execute(select(UpdateState).where(
            UpdateState.device_id == dev.id))).scalar_one_or_none()
        if state:
            state.last_applied_at = now
            state.reboot_required = _truthy(item.get("reboot_required"))
            state.pending_total = 0
            state.packages = []

    elif kind == "key_deploy":
        dev.netscope_key_installed = _truthy(item.get("installed")) or \
                                     _int(item.get("key_count")) > 0

    elif kind == "iperf3_install":
        dev.iperf3_available = _truthy(item.get("available"))


def _normalise_packages(item: dict) -> list[dict]:
    out = []
    for raw in item.get("packages_raw", []) or []:
        parts = str(raw).split(";")
        if parts and parts[0]:
            out.append({"name": parts[0],
                        "available": parts[1] if len(parts) > 1 else None,
                        "repo": parts[2] if len(parts) > 2 else None})
    if item.get("windows_updates_json"):
        try:
            wu = json.loads(item["windows_updates_json"])
            wu = wu if isinstance(wu, list) else [wu]
            for u in wu:
                out.append({"name": u.get("KB") or u.get("Title"),
                            "available": u.get("Title"),
                            "repo": "windowsupdate",
                            "severity": u.get("Severity")})
        except Exception:
            pass
    if item.get("winget_raw"):
        out.extend(_parse_winget(item["winget_raw"]))
    for formula in item.get("brew_outdated", []) or []:
        out.append({"name": formula, "repo": "homebrew"})
    return out


def _parse_winget(raw: str) -> list[dict]:
    out = []
    for line in raw.splitlines():
        parts = line.split()
        if len(parts) >= 3 and "." in parts[1]:
            out.append({"name": parts[1], "available": parts[-2], "repo": "winget"})
    return out


def _truthy(val) -> bool:
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in ("true", "1", "yes")


def _int(val) -> int:
    try:
        return int(str(val).strip())
    except (ValueError, TypeError):
        return 0
