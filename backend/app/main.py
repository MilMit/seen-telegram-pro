"""FastAPI application entrypoint for Seen Telegram Pro."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api.routes import ConnectionManager, build_router
from .core.campaign_manager import CampaignManager
from .core.proxy_manager import ProxyManager


def create_app(proxies_file: Path | None = None, static_dir: Path | None = None) -> FastAPI:
    app = FastAPI(
        title="Seen Telegram Pro API",
        version="2.0.0",
        description="Async Telegram Post View Engine with Proxy Hub, Auto-Watcher & WebSocket Telemetry",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    root_dir = Path(__file__).resolve().parents[2]
    default_proxies = proxies_file or (root_dir / "proxies.txt")

    proxy_manager = ProxyManager(initial_file=default_proxies)
    campaign_manager = CampaignManager(proxy_manager=proxy_manager)
    ws_manager = ConnectionManager()

    campaign_manager.add_listener(ws_manager.broadcast)

    app.state.proxy_manager = proxy_manager
    app.state.campaign_manager = campaign_manager
    app.state.ws_manager = ws_manager

    app.include_router(build_router(proxy_manager, campaign_manager, ws_manager))

    dist_dir = static_dir or (root_dir / "frontend" / "dist")
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="frontend")

    return app


app = create_app()
