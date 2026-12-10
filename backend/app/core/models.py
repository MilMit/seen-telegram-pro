"""Pydantic models and enums shared across core engine and API."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class ProxyProtocol(str, Enum):
    HTTP = "http"
    HTTPS = "https"
    SOCKS4 = "socks4"
    SOCKS5 = "socks5"


class ProxyHealth(str, Enum):
    UNTESTED = "untested"
    HEALTHY = "healthy"
    SLOW = "slow"
    DEAD = "dead"


class SpeedProfile(str, Enum):
    SLOW = "slow"
    NORMAL = "normal"
    TURBO = "turbo"


class CampaignStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    WATCHING = "watching"
    COMPLETED = "completed"
    STOPPED = "stopped"
    FAILED = "failed"


class ProxyItem(BaseModel):
    id: str
    address: str  # host:port
    protocol: ProxyProtocol = ProxyProtocol.HTTP
    health: ProxyHealth = ProxyHealth.UNTESTED
    latency_ms: Optional[int] = None
    last_checked: Optional[datetime] = None
    success_count: int = 0
    fail_count: int = 0

    @property
    def url(self) -> str:
        return f"{self.protocol.value}://{self.address}"


class ProxyImportRequest(BaseModel):
    raw_text: str
    default_protocol: ProxyProtocol = ProxyProtocol.HTTP


class ProxyScrapeRequest(BaseModel):
    protocols: List[ProxyProtocol] = Field(default_factory=lambda: [ProxyProtocol.HTTP, ProxyProtocol.SOCKS4, ProxyProtocol.SOCKS5])
    limit_per_source: int = Field(default=150, ge=10, le=1000)
    custom_urls: List[str] = Field(default_factory=list)
    default_custom_protocol: ProxyProtocol = ProxyProtocol.HTTP


class CampaignCreateRequest(BaseModel):
    name: Optional[str] = None
    target: str  # e.g. https://t.me/channel/123 or @channel
    post_spec: Optional[str] = None  # e.g. "100-110" or "12,15"
    target_views_per_post: int = Field(default=0, ge=0, le=100000, description="0 means use all healthy proxies once")
    concurrency: int = Field(default=50, ge=1, le=500)
    speed_profile: SpeedProfile = SpeedProfile.NORMAL
    auto_watch: bool = False
    watch_interval_sec: int = Field(default=30, ge=10, le=3600)
    max_retries: int = Field(default=1, ge=0, le=5)


class CampaignStats(BaseModel):
    views_sent: int = 0
    views_failed: int = 0
    attempts: int = 0
    total_planned: int = 0
    success_rate: float = 0.0
    views_per_sec: float = 0.0
    eta_seconds: Optional[float] = None
    initial_tg_views: Optional[int] = None
    current_tg_views: Optional[int] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class Campaign(BaseModel):
    id: str
    name: str
    channel: str
    posts: List[int]
    status: CampaignStatus = CampaignStatus.IDLE
    target_views_per_post: int = 0
    concurrency: int = 50
    speed_profile: SpeedProfile = SpeedProfile.NORMAL
    auto_watch: bool = False
    watch_interval_sec: int = 30
    max_retries: int = 1
    last_watched_post: Optional[int] = None
    stats: CampaignStats = Field(default_factory=CampaignStats)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class LogEntry(BaseModel):
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    level: str  # info | success | warning | error
    campaign_id: Optional[str] = None
    message: str
    meta: Dict[str, str | int | float] = Field(default_factory=dict)
