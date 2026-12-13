"""Loads bundled Ansible playbooks from backend/netscope/playbooks/."""
from pathlib import Path

PLAYBOOK_DIR = Path(__file__).resolve().parent.parent / "playbooks"


def load_playbooks() -> dict[str, str]:
    result: dict[str, str] = {}
    if PLAYBOOK_DIR.exists():
        for path in sorted(PLAYBOOK_DIR.glob("*.yml")):
            result[path.name] = path.read_text(encoding="utf-8")
    return result


PLAYBOOKS: dict[str, str] = load_playbooks()
