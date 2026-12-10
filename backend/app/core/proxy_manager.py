"""Async Proxy Manager: import, export, health check, ping, and scrape."""

from __future__ import annotations

import asyncio
import hashlib
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import aiohttp
from aiohttp_socks import ProxyConnector

from .models import ProxyHealth, ProxyItem, ProxyProtocol
from .user_agents import get_random_user_agent

_PROXY_LINE_RE = re.compile(
    r"^(?:(https?|socks4|socks5)://)?([A-Za-z0-9\.\-]+:\d{2,5})$", re.IGNORECASE
)

_IP_PORT_EXTRACT_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}:\d{2,5}\b")

# Public proxy list endpoints (used on explicit user trigger)
DEFAULT_SCRAPE_SOURCES: Dict[ProxyProtocol, Tuple[str, ...]] = {
    ProxyProtocol.HTTP: (
        "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=10000&country=all&ssl=all&anonymity=all",
        "https://cdn.jsdelivr.net/gh/proxifly/free-proxy-list@main/proxies/protocols/http/data.txt",
        "https://raw.githubusercontent.com/proxio-io/proxy-list/main/http.txt",
        "https://raw.githubusercontent.com/proxmint/free-proxy-list/main/proxies/http.txt",
        "https://raw.githubusercontent.com/proxy-free/free-proxy-list/main/http.txt",
        "https://raw.githubusercontent.com/FusionProxies/free-proxy-list/main/proxies/http.txt",
        "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt",
        "https://raw.githubusercontent.com/maximilianfeix/free-proxy-list/main/http.txt",
        "https://raw.githubusercontent.com/gproxynet/free-proxy-list/main/http.txt",
        "https://raw.githubusercontent.com/Dahono-com/free-proxy-list/main/proxies/http.txt",
        "https://raw.githubusercontent.com/hproxy-com/free-proxy-list/main/http.txt",
        "https://raw.githubusercontent.com/litportnet/free-proxy-list/main/proxies/http.txt",
        "https://raw.githubusercontent.com/MADEVAL/free-proxy-list/main/http.txt",
        "https://raw.githubusercontent.com/Thordata/awesome-free-proxy-list/main/proxies/http.txt",
        "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
        "https://raw.githubusercontent.com/iplocate/free-proxy-list/main/protocols/http.txt",
        "https://raw.githubusercontent.com/SevenworksDev/proxy-list/main/proxies/http.txt",
        "https://raw.githubusercontent.com/MuRongPIG/Proxy-Master/main/http.txt",
        "https://raw.githubusercontent.com/officialputuid/KangProxy/KangProxy/http/http.txt",
    ),
    ProxyProtocol.HTTPS: (
        "https://cdn.jsdelivr.net/gh/proxifly/free-proxy-list@main/proxies/protocols/https/data.txt",
        "https://raw.githubusercontent.com/iplocate/free-proxy-list/main/protocols/https.txt",
        "https://raw.githubusercontent.com/officialputuid/KangProxy/KangProxy/https/https.txt",
        "https://raw.githubusercontent.com/roosterkid/openproxylist/main/HTTPS_RAW.txt",
    ),
    ProxyProtocol.SOCKS4: (
        "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=socks4&timeout=10000&country=all",
        "https://cdn.jsdelivr.net/gh/proxifly/free-proxy-list@main/proxies/protocols/socks4/data.txt",
        "https://raw.githubusercontent.com/proxio-io/proxy-list/main/socks4.txt",
        "https://raw.githubusercontent.com/proxmint/free-proxy-list/main/proxies/socks4.txt",
        "https://raw.githubusercontent.com/proxy-free/free-proxy-list/main/socks4.txt",
        "https://raw.githubusercontent.com/FusionProxies/free-proxy-list/main/proxies/socks4.txt",
        "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks4.txt",
        "https://raw.githubusercontent.com/maximilianfeix/free-proxy-list/main/socks4.txt",
        "https://raw.githubusercontent.com/gproxynet/free-proxy-list/main/socks4.txt",
        "https://raw.githubusercontent.com/Dahono-com/free-proxy-list/main/proxies/socks4.txt",
        "https://raw.githubusercontent.com/hproxy-com/free-proxy-list/main/socks4.txt",
        "https://raw.githubusercontent.com/litportnet/free-proxy-list/main/proxies/socks4.txt",
        "https://raw.githubusercontent.com/MADEVAL/free-proxy-list/main/socks4.txt",
        "https://raw.githubusercontent.com/Thordata/awesome-free-proxy-list/main/proxies/socks4.txt",
        "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks4.txt",
        "https://raw.githubusercontent.com/iplocate/free-proxy-list/main/protocols/socks4.txt",
        "https://raw.githubusercontent.com/SevenworksDev/proxy-list/main/proxies/socks4.txt",
        "https://raw.githubusercontent.com/MuRongPIG/Proxy-Master/main/socks4.txt",
    ),
    ProxyProtocol.SOCKS5: (
        "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=socks5&timeout=10000&country=all",
        "https://cdn.jsdelivr.net/gh/proxifly/free-proxy-list@main/proxies/protocols/socks5/data.txt",
        "https://raw.githubusercontent.com/proxio-io/proxy-list/main/socks5.txt",
        "https://raw.githubusercontent.com/proxmint/free-proxy-list/main/proxies/socks5.txt",
        "https://raw.githubusercontent.com/proxy-free/free-proxy-list/main/socks5.txt",
        "https://raw.githubusercontent.com/FusionProxies/free-proxy-list/main/proxies/socks5.txt",
        "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks5.txt",
        "https://raw.githubusercontent.com/maximilianfeix/free-proxy-list/main/socks5.txt",
        "https://raw.githubusercontent.com/gproxynet/free-proxy-list/main/socks5.txt",
        "https://raw.githubusercontent.com/Dahono-com/free-proxy-list/main/proxies/socks5.txt",
        "https://raw.githubusercontent.com/hproxy-com/free-proxy-list/main/socks5.txt",
        "https://raw.githubusercontent.com/litportnet/free-proxy-list/main/proxies/socks5.txt",
        "https://raw.githubusercontent.com/MADEVAL/free-proxy-list/main/socks5.txt",
        "https://raw.githubusercontent.com/Thordata/awesome-free-proxy-list/main/proxies/socks5.txt",
        "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks5.txt",
        "https://raw.githubusercontent.com/iplocate/free-proxy-list/main/protocols/socks5.txt",
        "https://raw.githubusercontent.com/r00tee/Proxy-List/main/Socks5.txt",
        "https://raw.githubusercontent.com/Zaeem20/FREE_PROXIES_LIST/master/socks5.txt",
        "https://raw.githubusercontent.com/zloi-user/hideip.me/main/socks5.txt",
        "https://raw.githubusercontent.com/roosterkid/openproxylist/main/SOCKS5_RAW.txt",
        "https://raw.githubusercontent.com/hookzof/socks5_list/master/proxy.txt",
        "https://raw.githubusercontent.com/mmpx12/proxy-list/master/socks5.txt",
        "https://raw.githubusercontent.com/jetkai/proxy-list/main/online-proxies/txt/proxies-socks5.txt",
        "https://vakhov.github.io/fresh-proxy-list/socks5.txt",
        "https://raw.githubusercontent.com/ErcinDedeoglu/proxies/main/proxies/socks5.txt",
        "https://raw.githubusercontent.com/wiki/gfpcom/free-proxy-list/lists/socks5.txt",
        "https://raw.githubusercontent.com/rdavydov/proxy-list/main/proxies_anonymous/socks5.txt",
        "https://raw.githubusercontent.com/MuRongPIG/Proxy-Master/main/socks5.txt",
        "https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/socks5.txt",
        "https://raw.githubusercontent.com/HyperBeats/proxy-list/main/socks5.txt",
        "https://raw.githubusercontent.com/prxchk/proxy-list/main/socks5.txt",
        "https://raw.githubusercontent.com/B4RC0DE-TM/proxy-list/main/SOCKS5.txt",
        "https://raw.githubusercontent.com/im-razvan/proxy_list/main/socks5.txt",
        "https://raw.githubusercontent.com/TuanMinPay/live-proxy/master/socks5.txt",
        "https://raw.githubusercontent.com/saschazesiger/Free-Proxies/master/proxies/socks5.txt",
        "https://raw.githubusercontent.com/SevenworksDev/proxy-list/main/proxies/socks5.txt",
        "https://raw.githubusercontent.com/proxylist-to/proxy-list/main/socks5.txt",
    ),
}

HEALTH_CHECK_URL = "https://t.me/telegram/1?embed=1"


def _make_proxy_id(protocol: ProxyProtocol, address: str) -> str:
    return hashlib.sha1(f"{protocol.value}://{address}".encode()).hexdigest()[:12]


class ProxyManager:
    """Thread/async-safe in-memory proxy pool with file persistence and health checking."""

    def __init__(self, initial_file: Optional[Path] = None) -> None:
        self._proxies: Dict[str, ProxyItem] = {}
        self._lock = asyncio.Lock()
        self._rr_index = 0
        if initial_file and initial_file.exists():
            self.import_raw_sync(initial_file.read_text(encoding="utf-8", errors="ignore"))

    def import_raw_sync(
        self, raw_text: str, default_protocol: ProxyProtocol = ProxyProtocol.HTTP
    ) -> Tuple[int, int]:
        """Parse raw proxy lines synchronously. Returns (added, total)."""
        added = 0
        for line in raw_text.splitlines():
            cleaned = line.strip()
            if not cleaned or cleaned.startswith("#"):
                continue
            match = _PROXY_LINE_RE.match(cleaned)
            if not match:
                continue
            proto_str, address = match.group(1), match.group(2)
            protocol = ProxyProtocol(proto_str.lower()) if proto_str else default_protocol
            pid = _make_proxy_id(protocol, address)
            if pid not in self._proxies:
                self._proxies[pid] = ProxyItem(id=pid, address=address, protocol=protocol)
                added += 1
        return added, len(self._proxies)

    async def import_raw(
        self, raw_text: str, default_protocol: ProxyProtocol = ProxyProtocol.HTTP
    ) -> Tuple[int, int]:
        async with self._lock:
            return self.import_raw_sync(raw_text, default_protocol)

    async def list_proxies(
        self,
        protocol: Optional[ProxyProtocol] = None,
        health: Optional[ProxyHealth] = None,
    ) -> List[ProxyItem]:
        async with self._lock:
            items = list(self._proxies.values())
        if protocol is not None:
            items = [p for p in items if p.protocol == protocol]
        if health is not None:
            items = [p for p in items if p.health == health]
        # Sort healthy & lowest latency first
        order = {
            ProxyHealth.HEALTHY: 0,
            ProxyHealth.SLOW: 1,
            ProxyHealth.UNTESTED: 2,
            ProxyHealth.DEAD: 3,
        }
        items.sort(key=lambda p: (order[p.health], p.latency_ms if p.latency_ms is not None else 999999))
        return items

    async def get_usable_proxies(self, unique_subnets: bool = True) -> List[ProxyItem]:
        """Return non-dead proxies ordered by health and latency, optionally prioritizing unique /24 subnets."""
        async with self._lock:
            items = [p for p in self._proxies.values() if p.health != ProxyHealth.DEAD]
        order = {ProxyHealth.HEALTHY: 0, ProxyHealth.SLOW: 1, ProxyHealth.UNTESTED: 2}
        items.sort(key=lambda p: (order[p.health], p.latency_ms if p.latency_ms is not None else 999999))
        if not unique_subnets:
            return items
        seen_subnets: set[str] = set()
        diverse: List[ProxyItem] = []
        remainder: List[ProxyItem] = []
        for p in items:
            host = p.address.split(":", 1)[0]
            parts = host.split(".")
            subnet = ".".join(parts[:3]) if len(parts) == 4 else host
            if subnet not in seen_subnets:
                seen_subnets.add(subnet)
                diverse.append(p)
            else:
                remainder.append(p)
        return diverse + remainder

    async def remove_dead(self) -> int:
        async with self._lock:
            dead_ids = [pid for pid, p in self._proxies.items() if p.health == ProxyHealth.DEAD]
            for pid in dead_ids:
                del self._proxies[pid]
            return len(dead_ids)

    async def clear_all(self) -> int:
        async with self._lock:
            count = len(self._proxies)
            self._proxies.clear()
            return count

    async def delete_proxy(self, proxy_id: str) -> bool:
        async with self._lock:
            return self._proxies.pop(proxy_id, None) is not None

    async def record_result(self, proxy_id: str, ok: bool, latency_ms: Optional[int] = None) -> None:
        async with self._lock:
            item = self._proxies.get(proxy_id)
            if not item:
                return
            item.last_checked = datetime.now(timezone.utc)
            if ok:
                item.success_count += 1
                if latency_ms is not None:
                    item.latency_ms = latency_ms
                item.health = (
                    ProxyHealth.SLOW
                    if (item.latency_ms is not None and item.latency_ms > 4000)
                    else ProxyHealth.HEALTHY
                )
            else:
                item.fail_count += 1
                if item.fail_count >= 3 and item.success_count == 0:
                    item.health = ProxyHealth.DEAD
                elif item.fail_count > item.success_count + 3:
                    item.health = ProxyHealth.DEAD

    async def check_one(self, item: ProxyItem, timeout_sec: float = 8.0) -> ProxyItem:
        """Test a single proxy against Telegram's embed endpoint and measure latency."""
        start = time.perf_counter()
        ok = False
        latency_ms: Optional[int] = None
        try:
            connector = ProxyConnector.from_url(item.url)
            timeout = aiohttp.ClientTimeout(total=timeout_sec)
            async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
                async with session.get(
                    HEALTH_CHECK_URL,
                    headers={"User-Agent": get_random_user_agent()},
                ) as resp:
                    if resp.status == 200:
                        latency_ms = int((time.perf_counter() - start) * 1000)
                        ok = True
        except Exception:
            ok = False

        async with self._lock:
            stored = self._proxies.get(item.id)
            if stored:
                stored.last_checked = datetime.now(timezone.utc)
                if ok:
                    stored.latency_ms = latency_ms
                    stored.health = ProxyHealth.SLOW if (latency_ms or 0) > 4000 else ProxyHealth.HEALTHY
                    stored.success_count += 1
                else:
                    stored.health = ProxyHealth.DEAD
                    stored.fail_count += 1
                return stored
        return item

    async def check_all(
        self,
        concurrency: int = 80,
        timeout_sec: float = 8.0,
        on_progress: Optional[Callable[[int, int, ProxyItem], None]] = None,
    ) -> Dict[str, int]:
        """Concurrently check all proxies in the pool."""
        async with self._lock:
            targets = list(self._proxies.values())

        total = len(targets)
        if total == 0:
            return {"total": 0, "healthy": 0, "slow": 0, "dead": 0}

        sem = asyncio.Semaphore(max(1, concurrency))
        done = 0

        async def _worker(proxy: ProxyItem) -> None:
            nonlocal done
            async with sem:
                updated = await self.check_one(proxy, timeout_sec=timeout_sec)
            done += 1
            if on_progress:
                on_progress(done, total, updated)

        await asyncio.gather(*(_worker(p) for p in targets))

        summary = {"total": total, "healthy": 0, "slow": 0, "dead": 0}
        async with self._lock:
            for p in self._proxies.values():
                if p.health == ProxyHealth.HEALTHY:
                    summary["healthy"] += 1
                elif p.health == ProxyHealth.SLOW:
                    summary["slow"] += 1
                elif p.health == ProxyHealth.DEAD:
                    summary["dead"] += 1
        return summary

    async def scrape_public(
        self,
        protocols: Optional[List[ProxyProtocol]] = None,
        limit_per_source: int = 150,
        custom_urls: Optional[List[str]] = None,
        default_custom_protocol: ProxyProtocol = ProxyProtocol.HTTP,
    ) -> Dict[str, int]:
        """Concurrently fetch proxies from public sources & custom URLs and extract IP:PORT pairs."""
        selected = protocols or [ProxyProtocol.HTTP, ProxyProtocol.SOCKS4, ProxyProtocol.SOCKS5]
        tasks_spec: List[Tuple[ProxyProtocol, str]] = []
        for proto in selected:
            for url in DEFAULT_SCRAPE_SOURCES.get(proto, ()):
                tasks_spec.append((proto, url))
        for curl in (custom_urls or []):
            cleaned = curl.strip()
            if cleaned.startswith("http://") or cleaned.startswith("https://"):
                tasks_spec.append((default_custom_protocol, cleaned))

        added_total = 0
        fetched_total = 0
        sources_ok = 0

        timeout = aiohttp.ClientTimeout(total=12.0)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async def _fetch_one(proto: ProxyProtocol, url: str) -> Tuple[ProxyProtocol, List[str]]:
                try:
                    async with session.get(url, headers={"User-Agent": get_random_user_agent()}) as resp:
                        if resp.status != 200:
                            return proto, []
                        text = await resp.text(errors="ignore")
                        found = _IP_PORT_EXTRACT_RE.findall(text)[:limit_per_source]
                        return proto, found
                except Exception:
                    return proto, []

            results = await asyncio.gather(*(_fetch_one(p, u) for p, u in tasks_spec))

        for proto, found in results:
            if found:
                sources_ok += 1
                fetched_total += len(found)
                added, _ = await self.import_raw("\n".join(found), default_protocol=proto)
                added_total += added

        return {
            "sources_ok": sources_ok,
            "sources_total": len(tasks_spec),
            "fetched": fetched_total,
            "added": added_total,
            "pool_size": len(self._proxies),
        }

    def export_text(self) -> str:
        return "\n".join(p.url for p in self._proxies.values())

    async def summary(self) -> Dict[str, int]:
        async with self._lock:
            items = list(self._proxies.values())
        return {
            "total": len(items),
            "healthy": sum(1 for p in items if p.health == ProxyHealth.HEALTHY),
            "slow": sum(1 for p in items if p.health == ProxyHealth.SLOW),
            "untested": sum(1 for p in items if p.health == ProxyHealth.UNTESTED),
            "dead": sum(1 for p in items if p.health == ProxyHealth.DEAD),
        }
