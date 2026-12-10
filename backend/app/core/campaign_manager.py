"""Campaign orchestrator: multi-campaign execution, pause/resume/stop, Auto-Watcher, and report export."""

from __future__ import annotations

import asyncio
import csv
import io
import json
import uuid
from collections import deque
from datetime import datetime, timezone
from typing import Any, Callable, Coroutine, Deque, Dict, List, Optional

from .engine import execute_view_batch, fetch_latest_channel_posts, fetch_post_view_count
from .models import (
    Campaign,
    CampaignCreateRequest,
    CampaignStats,
    CampaignStatus,
    LogEntry,
    ProxyItem,
)
from .parser import parse_target
from .proxy_manager import ProxyManager


EventCallback = Callable[[str, Dict[str, Any]], Coroutine[Any, Any, None]]


class _CampaignRuntime:
    def __init__(self, campaign: Campaign) -> None:
        self.campaign = campaign
        self.pause_event = asyncio.Event()
        self.pause_event.set()  # not paused initially
        self.stop_event = asyncio.Event()
        self.task: Optional[asyncio.Task[None]] = None


class CampaignManager:
    """Manages multiple concurrent campaigns, live logs, and WebSocket event broadcasting."""

    def __init__(self, proxy_manager: ProxyManager) -> None:
        self.proxy_manager = proxy_manager
        self._campaigns: Dict[str, _CampaignRuntime] = {}
        self._logs: Deque[LogEntry] = deque(maxlen=500)
        self._listeners: List[EventCallback] = []
        self._lock = asyncio.Lock()

    def add_listener(self, cb: EventCallback) -> None:
        self._listeners.append(cb)

    def remove_listener(self, cb: EventCallback) -> None:
        if cb in self._listeners:
            self._listeners.remove(cb)

    async def _emit(self, event_type: str, payload: Dict[str, Any]) -> None:
        for cb in list(self._listeners):
            try:
                await cb(event_type, payload)
            except Exception:
                pass

    async def add_log(
        self,
        level: str,
        message: str,
        campaign_id: Optional[str] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> None:
        entry = LogEntry(
            level=level,
            campaign_id=campaign_id,
            message=message,
            meta=meta or {},
        )
        self._logs.append(entry)
        await self._emit("log", entry.model_dump(mode="json"))

    def get_logs(self, limit: int = 150) -> List[LogEntry]:
        items = list(self._logs)
        return items[-limit:]

    def clear_logs(self) -> None:
        self._logs.clear()

    async def list_campaigns(self) -> List[Campaign]:
        return [rt.campaign for rt in self._campaigns.values()]

    async def get_campaign(self, campaign_id: str) -> Optional[Campaign]:
        rt = self._campaigns.get(campaign_id)
        return rt.campaign if rt else None

    async def create_campaign(self, req: CampaignCreateRequest, auto_start: bool = True) -> Campaign:
        parsed = parse_target(req.target, req.post_spec)
        if parsed.is_channel_only and not req.auto_watch:
            raise ValueError("Post ID/range is required unless Auto-Watcher is enabled")

        cid = uuid.uuid4().hex[:10]
        name = (req.name or "").strip() or (
            f"@{parsed.channel} (Watcher)" if req.auto_watch else f"@{parsed.channel} ({len(parsed.posts)} posts)"
        )

        campaign = Campaign(
            id=cid,
            name=name,
            channel=parsed.channel,
            posts=parsed.posts,
            target_views_per_post=req.target_views_per_post,
            concurrency=req.concurrency,
            speed_profile=req.speed_profile,
            auto_watch=req.auto_watch,
            watch_interval_sec=req.watch_interval_sec,
            max_retries=req.max_retries,
        )
        rt = _CampaignRuntime(campaign)
        self._campaigns[cid] = rt
        await self.add_log("info", f"Campaign created: {name}", campaign_id=cid)
        await self._emit("campaign_updated", campaign.model_dump(mode="json"))

        if auto_start:
            await self.start_campaign(cid)
        return campaign

    async def start_campaign(self, campaign_id: str) -> Campaign:
        rt = self._campaigns.get(campaign_id)
        if not rt:
            raise KeyError("Campaign not found")
        if rt.task and not rt.task.done():
            return rt.campaign

        rt.stop_event.clear()
        rt.pause_event.set()
        rt.campaign.status = CampaignStatus.WATCHING if (rt.campaign.auto_watch and not rt.campaign.posts) else CampaignStatus.RUNNING
        rt.campaign.stats.started_at = datetime.now(timezone.utc)
        rt.campaign.stats.finished_at = None
        rt.task = asyncio.create_task(self._run_campaign(rt))
        await self._emit("campaign_updated", rt.campaign.model_dump(mode="json"))
        return rt.campaign

    async def pause_campaign(self, campaign_id: str) -> Campaign:
        rt = self._campaigns.get(campaign_id)
        if not rt:
            raise KeyError("Campaign not found")
        rt.pause_event.clear()
        rt.campaign.status = CampaignStatus.PAUSED
        await self.add_log("warning", f"Campaign paused: {rt.campaign.name}", campaign_id=campaign_id)
        await self._emit("campaign_updated", rt.campaign.model_dump(mode="json"))
        return rt.campaign

    async def resume_campaign(self, campaign_id: str) -> Campaign:
        rt = self._campaigns.get(campaign_id)
        if not rt:
            raise KeyError("Campaign not found")
        rt.pause_event.set()
        rt.campaign.status = CampaignStatus.RUNNING
        await self.add_log("info", f"Campaign resumed: {rt.campaign.name}", campaign_id=campaign_id)
        await self._emit("campaign_updated", rt.campaign.model_dump(mode="json"))
        return rt.campaign

    async def stop_campaign(self, campaign_id: str) -> Campaign:
        rt = self._campaigns.get(campaign_id)
        if not rt:
            raise KeyError("Campaign not found")
        rt.stop_event.set()
        rt.pause_event.set()
        rt.campaign.status = CampaignStatus.STOPPED
        rt.campaign.stats.finished_at = datetime.now(timezone.utc)
        await self.add_log("warning", f"Campaign stopped: {rt.campaign.name}", campaign_id=campaign_id)
        await self._emit("campaign_updated", rt.campaign.model_dump(mode="json"))
        return rt.campaign

    async def delete_campaign(self, campaign_id: str) -> bool:
        rt = self._campaigns.get(campaign_id)
        if not rt:
            return False
        if rt.task and not rt.task.done():
            rt.stop_event.set()
            rt.pause_event.set()
            rt.task.cancel()
        del self._campaigns[campaign_id]
        await self._emit("campaign_deleted", {"id": campaign_id})
        return True

    def _select_proxies_for_post(self, pool: List[ProxyItem], target_views: int) -> List[ProxyItem]:
        if not pool:
            return []
        if target_views <= 0:
            return pool
        selected: List[ProxyItem] = []
        while len(selected) < target_views:
            remaining = target_views - len(selected)
            selected.extend(pool[:remaining])
        return selected

    async def _run_campaign(self, rt: _CampaignRuntime) -> None:
        c = rt.campaign
        loop = asyncio.get_running_loop()

        def _update_metrics() -> None:
            stats = c.stats
            stats.attempts = stats.views_sent + stats.views_failed
            stats.success_rate = round((stats.views_sent / stats.attempts) * 100, 1) if stats.attempts else 0.0
            if stats.started_at:
                elapsed = max(0.1, (datetime.now(timezone.utc) - stats.started_at).total_seconds())
                stats.views_per_sec = round(stats.views_sent / elapsed, 2)
                if stats.total_planned > stats.attempts and stats.attempts > 0:
                    rate = stats.attempts / elapsed
                    stats.eta_seconds = round((stats.total_planned - stats.attempts) / max(rate, 0.01), 1)
                else:
                    stats.eta_seconds = 0.0

        def _on_attempt(ok: bool, proxy: ProxyItem, post_id: int, latency: int, detail: str) -> None:
            if ok:
                c.stats.views_sent += 1
            else:
                c.stats.views_failed += 1
            _update_metrics()

            if ok:
                msg = f"@{c.channel}/{post_id} ← {proxy.url} ({latency}ms)"
                lvl = "success"
            else:
                msg = f"@{c.channel}/{post_id} ✕ {proxy.url} ({detail})"
                lvl = "error"

            loop.create_task(self.add_log(lvl, msg, campaign_id=c.id))
            loop.create_task(self._emit("campaign_updated", c.model_dump(mode="json")))

        try:
            # Step 1: Process initial posts if any
            if c.posts:
                pool = await self.proxy_manager.get_usable_proxies()
                if not pool:
                    c.status = CampaignStatus.FAILED
                    await self.add_log("error", "No usable proxies available in pool", campaign_id=c.id)
                    await self._emit("campaign_updated", c.model_dump(mode="json"))
                    return

                per_post_count = c.target_views_per_post if c.target_views_per_post > 0 else len(pool)
                c.stats.total_planned = len(c.posts) * per_post_count
                if len(c.posts) == 1:
                    c.stats.initial_tg_views = await fetch_post_view_count(c.channel, c.posts[0])
                    c.stats.current_tg_views = c.stats.initial_tg_views
                await self._emit("campaign_updated", c.model_dump(mode="json"))

                for post_id in c.posts:
                    if rt.stop_event.is_set():
                        break
                    pool = await self.proxy_manager.get_usable_proxies()
                    if not pool:
                        await self.add_log("error", "All proxies became dead", campaign_id=c.id)
                        break
                    batch_proxies = self._select_proxies_for_post(pool, c.target_views_per_post)
                    await execute_view_batch(
                        channel=c.channel,
                        post_id=post_id,
                        proxies=batch_proxies,
                        proxy_manager=self.proxy_manager,
                        concurrency=c.concurrency,
                        speed_profile=c.speed_profile,
                        max_retries=c.max_retries,
                        pause_event=rt.pause_event,
                        stop_event=rt.stop_event,
                        on_attempt=_on_attempt,
                    )

            # Step 2: Auto-Watcher loop
            if c.auto_watch and not rt.stop_event.is_set():
                c.status = CampaignStatus.WATCHING
                await self.add_log("info", f"Auto-Watcher active on @{c.channel} (every {c.watch_interval_sec}s)", campaign_id=c.id)
                await self._emit("campaign_updated", c.model_dump(mode="json"))

                if c.last_watched_post is None:
                    initial_posts = await fetch_latest_channel_posts(c.channel)
                    if initial_posts:
                        c.last_watched_post = max(initial_posts)
                        await self.add_log("info", f"Watcher baseline set at post #{c.last_watched_post}", campaign_id=c.id)

                while not rt.stop_event.is_set():
                    await rt.pause_event.wait()
                    for _ in range(c.watch_interval_sec):
                        if rt.stop_event.is_set():
                            break
                        await asyncio.sleep(1)
                    if rt.stop_event.is_set():
                        break

                    latest = await fetch_latest_channel_posts(c.channel)
                    new_posts = [p for p in latest if c.last_watched_post is None or p > c.last_watched_post]
                    if new_posts:
                        c.last_watched_post = max(new_posts)
                        c.posts.extend(new_posts)
                        pool = await self.proxy_manager.get_usable_proxies()
                        if pool:
                            per_post = c.target_views_per_post if c.target_views_per_post > 0 else len(pool)
                            c.stats.total_planned += len(new_posts) * per_post
                            for post_id in new_posts:
                                if rt.stop_event.is_set():
                                    break
                                await self.add_log("info", f"New post detected: @{c.channel}/{post_id}", campaign_id=c.id)
                                batch = self._select_proxies_for_post(pool, c.target_views_per_post)
                                await execute_view_batch(
                                    channel=c.channel,
                                    post_id=post_id,
                                    proxies=batch,
                                    proxy_manager=self.proxy_manager,
                                    concurrency=c.concurrency,
                                    speed_profile=c.speed_profile,
                                    max_retries=c.max_retries,
                                    pause_event=rt.pause_event,
                                    stop_event=rt.stop_event,
                                    on_attempt=_on_attempt,
                                )

            if not rt.stop_event.is_set() and c.status != CampaignStatus.FAILED:
                c.status = CampaignStatus.COMPLETED
                c.stats.finished_at = datetime.now(timezone.utc)
                if len(c.posts) == 1:
                    c.stats.current_tg_views = await fetch_post_view_count(c.channel, c.posts[0])
                await self.add_log("success", f"Campaign completed: {c.name}", campaign_id=c.id)
        except asyncio.CancelledError:
            c.status = CampaignStatus.STOPPED
            c.stats.finished_at = datetime.now(timezone.utc)
        except Exception as exc:
            c.status = CampaignStatus.FAILED
            c.stats.finished_at = datetime.now(timezone.utc)
            await self.add_log("error", f"Campaign failed: {exc}", campaign_id=c.id)
        finally:
            _update_metrics()
            await self._emit("campaign_updated", c.model_dump(mode="json"))

    def export_campaign_json(self, campaign: Campaign) -> str:
        return json.dumps(campaign.model_dump(mode="json"), indent=2, ensure_ascii=False)

    def export_campaign_csv(self, campaign: Campaign) -> str:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "id", "name", "channel", "posts", "status",
            "views_sent", "views_failed", "success_rate", "views_per_sec",
            "started_at", "finished_at",
        ])
        writer.writerow([
            campaign.id,
            campaign.name,
            campaign.channel,
            ",".join(map(str, campaign.posts)),
            campaign.status.value,
            campaign.stats.views_sent,
            campaign.stats.views_failed,
            campaign.stats.success_rate,
            campaign.stats.views_per_sec,
            campaign.stats.started_at.isoformat() if campaign.stats.started_at else "",
            campaign.stats.finished_at.isoformat() if campaign.stats.finished_at else "",
        ])
        return buf.getvalue()
