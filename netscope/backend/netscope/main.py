from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .db import init_models
from .integrations.registry import autodiscover
from .routers import (devices, scans, metrics, updates, remote,
                      dashboards, settings as settings_router, setup)


@asynccontextmanager
async def lifespan(app: FastAPI):
    autodiscover()
    await init_models()
    yield


app = FastAPI(title="NetScope API", version="1.0.0", lifespan=lifespan)
s = get_settings()

app.add_middleware(
    CORSMiddleware, allow_origins=s.cors_origins, allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

for r in (setup, devices, scans, metrics, updates, remote,
          dashboards, settings_router):
    app.include_router(r.router, prefix="/api")


@app.get("/api/health")
async def health():
    return {"status": "ok", "mode": s.netscope_mode, "version": "1.0.0"}
