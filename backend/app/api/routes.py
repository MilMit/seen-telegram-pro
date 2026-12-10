"""FastAPI REST & WebSocket routes for Seen Telegram Pro."""

from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query, Response, WebSocket, WebSocketDisconnect

from ..core.campaign_manager import CampaignManager
from ..core.models import (
    Campaign,
    CampaignCreateRequest,
    ProxyHealth,
    ProxyImportRequest,
    ProxyProtocol,
    ProxyScrapeRequest,
)
from ..core.proxy_manager import ProxyManager


class ConnectionManager:
    """Manages active WebSocket clients and broadcasts events."""

    def __init__(self) -> None:
        self._clients: List[WebSocket] = []
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._clients.append(ws)

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            if ws in self._clients:
                self._clients.remove(ws)

    async def broadcast(self, event_type: str, data: Dict[str, Any]) -> None:
        message = {"type": event_type, "data": data}
        async with self._lock:
            clients = list(self._clients)
        for ws in clients:
            try:
                await ws.send_json(message)
            except Exception:
                await self.disconnect(ws)


def build_router(
    proxy_manager: ProxyManager,
    campaign_manager: CampaignManager,
    ws_manager: ConnectionManager,
) -> APIRouter:
    router = APIRouter()
    _check_task: Optional[asyncio.Task[None]] = None

    @router.get("/api/health")
    async def health() -> Dict[str, str]:
        return {"status": "ok"}

    # --- Dashboard / Overview ---
    @router.get("/api/overview")
    async def overview() -> Dict[str, Any]:
        campaigns = await campaign_manager.list_campaigns()
        proxy_summary = await proxy_manager.summary()
        total_sent = sum(c.stats.views_sent for c in campaigns)
        total_failed = sum(c.stats.views_failed for c in campaigns)
        total_attempts = total_sent + total_failed
        success_rate = round((total_sent / total_attempts) * 100, 1) if total_attempts else 0.0
        live_speed = round(
            sum(c.stats.views_per_sec for c in campaigns if c.status.value in ("running", "watching")),
            2,
        )
        return {
            "total_views_sent": total_sent,
            "total_views_failed": total_failed,
            "success_rate": success_rate,
            "live_views_per_sec": live_speed,
            "active_campaigns": sum(1 for c in campaigns if c.status.value in ("running", "watching")),
            "total_campaigns": len(campaigns),
            "proxies": proxy_summary,
        }

    # --- Proxies ---
    @router.get("/api/proxies")
    async def list_proxies(
        protocol: Optional[ProxyProtocol] = None,
        health_status: Optional[ProxyHealth] = Query(default=None, alias="health"),
    ) -> Dict[str, Any]:
        items = await proxy_manager.list_proxies(protocol=protocol, health=health_status)
        summary = await proxy_manager.summary()
        return {"summary": summary, "items": [p.model_dump(mode="json") for p in items]}

    @router.post("/api/proxies/import")
    async def import_proxies(req: ProxyImportRequest) -> Dict[str, int]:
        added, total = await proxy_manager.import_raw(req.raw_text, req.default_protocol)
        await campaign_manager.add_log("info", f"Imported {added} new proxies (total: {total})")
        await ws_manager.broadcast("proxies_updated", await proxy_manager.summary())
        return {"added": added, "total": total}

    @router.post("/api/proxies/scrape")
    async def scrape_proxies(req: ProxyScrapeRequest) -> Dict[str, int]:
        res = await proxy_manager.scrape_public(
            req.protocols,
            req.limit_per_source,
            req.custom_urls,
            req.default_custom_protocol,
        )
        await campaign_manager.add_log(
            "info",
            f"Scraped {res['fetched']} proxies from {res['sources_ok']}/{res['sources_total']} sources, added {res['added']} new (pool: {res['pool_size']})",
        )
        await ws_manager.broadcast("proxies_updated", await proxy_manager.summary())
        return res

    @router.post("/api/proxies/check")
    async def check_proxies(concurrency: int = Query(default=80, ge=5, le=300)) -> Dict[str, str]:
        nonlocal _check_task
        if _check_task and not _check_task.done():
            return {"status": "already_running"}

        loop = asyncio.get_running_loop()

        def _on_progress(done: int, total: int, _item: Any) -> None:
            if done % 10 == 0 or done == total:
                loop.create_task(
                    ws_manager.broadcast("proxy_check_progress", {"done": done, "total": total})
                )

        async def _run_check() -> None:
            await campaign_manager.add_log("info", "Started proxy health check...")
            summary = await proxy_manager.check_all(concurrency=concurrency, on_progress=_on_progress)
            await campaign_manager.add_log(
                "success",
                f"Proxy check finished: {summary['healthy']} healthy, {summary['slow']} slow, {summary['dead']} dead",
            )
            await ws_manager.broadcast("proxies_updated", await proxy_manager.summary())

        _check_task = asyncio.create_task(_run_check())
        return {"status": "started"}

    @router.delete("/api/proxies/dead")
    async def remove_dead_proxies() -> Dict[str, int]:
        removed = await proxy_manager.remove_dead()
        await campaign_manager.add_log("info", f"Removed {removed} dead proxies")
        await ws_manager.broadcast("proxies_updated", await proxy_manager.summary())
        return {"removed": removed}

    @router.delete("/api/proxies/{proxy_id}")
    async def delete_proxy(proxy_id: str) -> Dict[str, bool]:
        ok = await proxy_manager.delete_proxy(proxy_id)
        if not ok:
            raise HTTPException(status_code=404, detail="Proxy not found")
        await ws_manager.broadcast("proxies_updated", await proxy_manager.summary())
        return {"deleted": True}

    @router.get("/api/proxies/export")
    async def export_proxies() -> Response:
        return Response(
            content=proxy_manager.export_text(),
            media_type="text/plain",
            headers={"Content-Disposition": "attachment; filename=proxies_export.txt"},
        )

    # --- Campaigns ---
    @router.get("/api/campaigns", response_model=List[Campaign])
    async def list_campaigns() -> List[Campaign]:
        return await campaign_manager.list_campaigns()

    @router.post("/api/campaigns", response_model=Campaign)
    async def create_campaign(req: CampaignCreateRequest) -> Campaign:
        try:
            return await campaign_manager.create_campaign(req, auto_start=True)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/campaigns/{campaign_id}/pause", response_model=Campaign)
    async def pause_campaign(campaign_id: str) -> Campaign:
        try:
            return await campaign_manager.pause_campaign(campaign_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.post("/api/campaigns/{campaign_id}/resume", response_model=Campaign)
    async def resume_campaign(campaign_id: str) -> Campaign:
        try:
            return await campaign_manager.resume_campaign(campaign_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.post("/api/campaigns/{campaign_id}/stop", response_model=Campaign)
    async def stop_campaign(campaign_id: str) -> Campaign:
        try:
            return await campaign_manager.stop_campaign(campaign_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.delete("/api/campaigns/{campaign_id}")
    async def delete_campaign(campaign_id: str) -> Dict[str, bool]:
        ok = await campaign_manager.delete_campaign(campaign_id)
        if not ok:
            raise HTTPException(status_code=404, detail="Campaign not found")
        return {"deleted": True}

    @router.get("/api/campaigns/{campaign_id}/export")
    async def export_campaign(campaign_id: str, fmt: str = Query(default="json", pattern="^(json|csv)$")) -> Response:
        campaign = await campaign_manager.get_campaign(campaign_id)
        if not campaign:
            raise HTTPException(status_code=404, detail="Campaign not found")
        if fmt == "csv":
            return Response(
                content=campaign_manager.export_campaign_csv(campaign),
                media_type="text/csv",
                headers={"Content-Disposition": f"attachment; filename=campaign_{campaign_id}.csv"},
            )
        return Response(
            content=campaign_manager.export_campaign_json(campaign),
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename=campaign_{campaign_id}.json"},
        )

    # --- Logs ---
    @router.get("/api/logs")
    async def get_logs(limit: int = Query(default=150, ge=10, le=500)) -> List[Dict[str, Any]]:
        return [entry.model_dump(mode="json") for entry in campaign_manager.get_logs(limit=limit)]

    @router.delete("/api/logs")
    async def clear_logs() -> Dict[str, bool]:
        campaign_manager.clear_logs()
        return {"cleared": True}

    # --- WebSocket ---
    @router.websocket("/ws")
    async def websocket_endpoint(ws: WebSocket) -> None:
        await ws_manager.connect(ws)
        try:
            # Send initial snapshot
            await ws.send_json({
                "type": "snapshot",
                "data": {
                    "overview": await overview(),
                    "campaigns": [c.model_dump(mode="json") for c in await campaign_manager.list_campaigns()],
                    "logs": [l.model_dump(mode="json") for l in campaign_manager.get_logs(limit=100)],
                },
            })
            while True:
                # Keep connection alive; ignore client pings
                await ws.receive_text()
        except WebSocketDisconnect:
            await ws_manager.disconnect(ws)
        except Exception:
            await ws_manager.disconnect(ws)

    return router
