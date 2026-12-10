"""Async Telegram Post View Engine with retries, jitter, speed profiles, and channel watching."""

from __future__ import annotations

import asyncio
import random
import re
import time
from typing import Callable, List, Optional, Tuple

import aiohttp
from aiohttp_socks import ProxyConnector

from .models import ProxyItem, SpeedProfile
from .proxy_manager import ProxyManager
from .user_agents import get_random_user_agent

_VIEW_KEY_RE = re.compile(r'data-view="([^"]+)"')
_CHANNEL_POST_RE = re.compile(r'data-post="[^/]+/(\d+)"')
_TG_VIEWS_RE = re.compile(r'tgme_widget_message_views">([^<]+)<')

SPEED_DELAY_RANGES = {
    SpeedProfile.SLOW: (0.8, 2.0),
    SpeedProfile.NORMAL: (0.15, 0.6),
    SpeedProfile.TURBO: (0.0, 0.05),
}


async def send_single_view(
    channel: str,
    post_id: int,
    proxy: ProxyItem,
    timeout_sec: float = 15.0,
) -> Tuple[bool, int, str]:
    """Send a single view for (channel, post_id) via proxy.

    Returns:
        (success, latency_ms, detail_message)
    """
    start = time.perf_counter()
    embed_url = f"https://t.me/{channel}/{post_id}?embed=1"
    ua = get_random_user_agent()

    try:
        connector = ProxyConnector.from_url(proxy.url)
        timeout = aiohttp.ClientTimeout(total=timeout_sec)
        jar = aiohttp.CookieJar(unsafe=True)
        async with aiohttp.ClientSession(connector=connector, timeout=timeout, cookie_jar=jar) as session:
            embed_headers = {
                "User-Agent": ua,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            }
            async with session.get(embed_url, headers=embed_headers) as resp:
                if resp.status != 200:
                    return False, 0, f"HTTP {resp.status} on embed"
                body = await resp.text()
                cookies_dict = {k: v.value for k, v in jar.filter_cookies(resp.url).items()}
                if "stel_ssid" not in cookies_dict and "stel_ssid" not in resp.headers.get("set-cookie", ""):
                    return False, 0, "Missing stel_ssid cookie"

                key_match = _VIEW_KEY_RE.search(body)
                if not key_match:
                    return False, 0, "Missing data-view key"
                view_key = key_match.group(1)

            view_url = f"https://t.me/v/?views={view_key}"
            headers = {
                "x-requested-with": "XMLHttpRequest",
                "user-agent": ua,
                "referer": embed_url,
                "origin": "https://t.me",
                "accept": "*/*",
                "accept-language": "en-US,en;q=0.9",
                "sec-fetch-site": "same-origin",
                "sec-fetch-mode": "cors",
                "sec-fetch-dest": "empty",
            }
            async with session.get(view_url, headers=headers) as vresp:
                latency_ms = int((time.perf_counter() - start) * 1000)
                vbody = (await vresp.text()).strip().lower()
                if vresp.status == 200 and vbody == "true":
                    return True, latency_ms, "OK"
                return False, latency_ms, f"HTTP {vresp.status} ({vbody[:40] or 'empty'})"
    except asyncio.TimeoutError:
        return False, 0, "Timeout"
    except Exception as exc:
        return False, 0, str(exc)[:120]


def _parse_tg_count(raw: str) -> Optional[int]:
    txt = raw.strip().upper().replace(",", "")
    if not txt:
        return None
    try:
        if txt.endswith("K"):
            return int(float(txt[:-1]) * 1000)
        if txt.endswith("M"):
            return int(float(txt[:-1]) * 1_000_000)
        return int(txt)
    except ValueError:
        return None


async def fetch_post_view_count(channel: str, post_id: int, timeout_sec: float = 10.0) -> Optional[int]:
    """Fetch the real public view counter shown on https://t.me/<channel>/<post_id>?embed=1."""
    url = f"https://t.me/{channel}/{post_id}?embed=1"
    try:
        timeout = aiohttp.ClientTimeout(total=timeout_sec)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url, headers={"User-Agent": get_random_user_agent()}) as resp:
                if resp.status != 200:
                    return None
                html = await resp.text()
                m = _TG_VIEWS_RE.search(html)
                return _parse_tg_count(m.group(1)) if m else None
    except Exception:
        return None


async def fetch_latest_channel_posts(channel: str, timeout_sec: float = 12.0) -> List[int]:
    """Fetch visible post IDs from https://t.me/s/<channel> for Auto-Watcher mode."""
    url = f"https://t.me/s/{channel}"
    timeout = aiohttp.ClientTimeout(total=timeout_sec)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(url, headers={"User-Agent": get_random_user_agent()}) as resp:
            if resp.status != 200:
                return []
            html = await resp.text()
            ids = [int(m.group(1)) for m in _CHANNEL_POST_RE.finditer(html)]
            return sorted(set(ids))


async def execute_view_batch(
    channel: str,
    post_id: int,
    proxies: List[ProxyItem],
    proxy_manager: ProxyManager,
    concurrency: int,
    speed_profile: SpeedProfile,
    max_retries: int,
    pause_event: asyncio.Event,
    stop_event: asyncio.Event,
    on_attempt: Optional[Callable[[bool, ProxyItem, int, int, str], None]] = None,
) -> Tuple[int, int]:
    """Run a batch of views for a single post across given proxies.

    `pause_event` is set when running, cleared when paused.
    `stop_event` is set when stopped.
    """
    sem = asyncio.Semaphore(max(1, concurrency))
    min_delay, max_delay = SPEED_DELAY_RANGES[speed_profile]
    sent = 0
    failed = 0
    lock = asyncio.Lock()

    async def _worker(proxy: ProxyItem) -> None:
        nonlocal sent, failed
        if stop_event.is_set():
            return
        await pause_event.wait()
        if stop_event.is_set():
            return

        if max_delay > 0:
            await asyncio.sleep(random.uniform(min_delay, max_delay))

        async with sem:
            if stop_event.is_set():
                return
            await pause_event.wait()

            ok = False
            latency = 0
            detail = ""
            for attempt in range(max_retries + 1):
                if stop_event.is_set():
                    return
                ok, latency, detail = await send_single_view(channel, post_id, proxy)
                if ok:
                    break
                if attempt < max_retries:
                    await asyncio.sleep(min(2.0 * (2**attempt), 6.0))

            await proxy_manager.record_result(proxy.id, ok, latency if ok else None)

            async with lock:
                if ok:
                    sent += 1
                else:
                    failed += 1

            if on_attempt:
                on_attempt(ok, proxy, post_id, latency, detail)

    await asyncio.gather(*(_worker(p) for p in proxies))
    return sent, failed
