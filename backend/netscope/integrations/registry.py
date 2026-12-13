import importlib, pkgutil
from .base import Integration

_REGISTRY: dict[tuple[str, str], type[Integration]] = {}


def register(cls: type[Integration]) -> type[Integration]:
    _REGISTRY[(cls.category, cls.name)] = cls
    return cls


def autodiscover() -> None:
    import netscope.integrations as pkg
    for cat in ("router", "virt", "identity", "remote", "exec", "vuln"):
        mod = importlib.import_module(f"{pkg.__name__}.{cat}")
        for m in pkgutil.iter_modules(mod.__path__):
            importlib.import_module(f"{mod.__name__}.{m.name}")


def get(category: str, name: str) -> type[Integration]:
    return _REGISTRY[(category, name)]


def available(category: str | None = None) -> list[type[Integration]]:
    return [c for (cat, _), c in _REGISTRY.items()
            if category is None or cat == category]
