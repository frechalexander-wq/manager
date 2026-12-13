"""Plugin registry and DB-backed loader for active integrations."""
import importlib
import pkgutil
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from .base import Integration

_REGISTRY: dict[tuple[str, str], type[Integration]] = {}


def register(cls: type[Integration]) -> type[Integration]:
    _REGISTRY[(cls.category, cls.name)] = cls
    return cls


def autodiscover() -> None:
    import netscope.integrations as pkg
    for cat in ("router", "virt", "identity", "remote", "exec", "vuln"):
        try:
            mod = importlib.import_module(f"{pkg.__name__}.{cat}")
        except ModuleNotFoundError:
            continue
        for m in pkgutil.iter_modules(mod.__path__):
            importlib.import_module(f"{mod.__name__}.{m.name}")


def get(category: str, name: str) -> type[Integration]:
    return _REGISTRY[(category, name)]


def available(category: str | None = None) -> list[type[Integration]]:
    return [c for (cat, _), c in _REGISTRY.items() if category is None or cat == category]


async def load_enabled(db: AsyncSession) -> dict[str, Integration]:
    """Instantiate all enabled integrations from PostgreSQL."""
    from ..models import Integration as IntegrationModel
    rows = (
        await db.execute(select(IntegrationModel).where(IntegrationModel.enabled.is_(True)))
    ).scalars().all()
    instances: dict[str, Integration] = {}
    for row in rows:
        cls = _REGISTRY.get((row.category, row.name))
        if cls is None:
            continue
        secrets = await row.decrypted_secrets()
        instances[row.category] = cls(row.config or {}, secrets)
    return instances
