"""Modern async CLI for Seen Telegram Pro (seen_v2)."""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from .app.core.campaign_manager import CampaignManager
from .app.core.models import CampaignCreateRequest, ProxyProtocol, SpeedProfile
from .app.core.proxy_manager import ProxyManager


async def _run_cli(args: argparse.Namespace) -> int:
    proxy_file = Path(args.proxies)
    pm = ProxyManager(initial_file=proxy_file if proxy_file.exists() else None)

    if args.protocol != "http" and proxy_file.exists():
        await pm.clear_all()
        await pm.import_raw(
            proxy_file.read_text(encoding="utf-8", errors="ignore"),
            default_protocol=ProxyProtocol(args.protocol),
        )

    if args.scrape:
        res = await pm.scrape_public([ProxyProtocol(args.protocol)], limit_per_source=100)
        print(f"[Scraper] fetched={res['fetched']} added={res['added']} pool={res['pool_size']}")

    if args.check:
        print("[ProxyCheck] Testing proxies...")
        summary = await pm.check_all(concurrency=args.concurrency)
        print(f"[ProxyCheck] {summary}")

    cm = CampaignManager(pm)

    async def _printer(event_type: str, payload: dict) -> None:
        if event_type == "log":
            print(f"[{payload['level'].upper()}] {payload['message']}")

    cm.add_listener(_printer)

    req = CampaignCreateRequest(
        target=args.target,
        post_spec=args.posts,
        target_views_per_post=args.views,
        concurrency=args.concurrency,
        speed_profile=SpeedProfile(args.speed),
        auto_watch=args.watch,
        watch_interval_sec=args.watch_interval,
    )
    campaign = await cm.create_campaign(req, auto_start=True)

    # Wait until finished (or Ctrl+C)
    try:
        while True:
            current = await cm.get_campaign(campaign.id)
            if not current or current.status.value in ("completed", "stopped", "failed"):
                break
            await asyncio.sleep(0.5)
    except KeyboardInterrupt:
        await cm.stop_campaign(campaign.id)

    final = await cm.get_campaign(campaign.id)
    if final:
        print(
            f"\n[Summary] status={final.status.value} sent={final.stats.views_sent} "
            f"failed={final.stats.views_failed} rate={final.stats.success_rate}%"
        )
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Seen Telegram Pro CLI")
    parser.add_argument("target", help="Channel URL, @channel, or channel/post")
    parser.add_argument("--posts", default=None, help="Post ID or range (e.g. 100-120 or 10,12)")
    parser.add_argument("--proxies", default="proxies.txt", help="Path to proxies file")
    parser.add_argument("--protocol", choices=["http", "https", "socks4", "socks5"], default="http")
    parser.add_argument("--views", type=int, default=0, help="Target views per post (0 = all proxies)")
    parser.add_argument("--concurrency", type=int, default=50)
    parser.add_argument("--speed", choices=["slow", "normal", "turbo"], default="normal")
    parser.add_argument("--check", action="store_true", help="Check proxies before running")
    parser.add_argument("--scrape", action="store_true", help="Scrape public proxies before running")
    parser.add_argument("--watch", action="store_true", help="Enable Auto-Watcher for new posts")
    parser.add_argument("--watch-interval", type=int, default=30, help="Watcher poll interval (sec)")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(_run_cli(args)))


if __name__ == "__main__":
    main()
