"""Unit tests for parser, proxy manager, and campaign manager."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from backend.app.core.campaign_manager import CampaignManager
from backend.app.core.models import (
    CampaignCreateRequest,
    CampaignStatus,
    ProxyHealth,
    ProxyProtocol,
    SpeedProfile,
)
from backend.app.core.parser import parse_target
from backend.app.core.proxy_manager import ProxyManager


def test_parse_full_url_single_post() -> None:
    parsed = parse_target("https://t.me/aderianhome_shop/1551")
    assert parsed.channel == "aderianhome_shop"
    assert parsed.posts == [1551]
    assert not parsed.is_channel_only


def test_parse_range_and_comma() -> None:
    parsed = parse_target("t.me/my_chan/10-12")
    assert parsed.channel == "my_chan"
    assert parsed.posts == [10, 11, 12]

    parsed2 = parse_target("@my_chan", "5, 7-9, 7")
    assert parsed2.channel == "my_chan"
    assert parsed2.posts == [5, 7, 8, 9]


def test_parse_channel_only_and_invalid() -> None:
    parsed = parse_target("@news_channel")
    assert parsed.channel == "news_channel"
    assert parsed.is_channel_only

    with pytest.raises(ValueError):
        parse_target("")

    with pytest.raises(ValueError):
        parse_target("t.me/chan/20-10")


@pytest.mark.asyncio
async def test_proxy_manager_import_and_cleanup() -> None:
    pm = ProxyManager()
    raw = """
    # comment
    1.2.3.4:8080
    socks5://5.6.7.8:1080
    socks4://9.10.11.12:4145
    1.2.3.4:8080
    invalid_line
    """
    added, total = await pm.import_raw(raw, default_protocol=ProxyProtocol.HTTP)
    assert added == 3
    assert total == 3

    items = await pm.list_proxies()
    assert len(items) == 3

    # Mark one dead via 3 consecutive failures
    target_id = items[0].id
    for _ in range(3):
        await pm.record_result(target_id, ok=False)

    dead_list = await pm.list_proxies(health=ProxyHealth.DEAD)
    assert len(dead_list) == 1

    removed = await pm.remove_dead()
    assert removed == 1
    assert len(await pm.list_proxies()) == 2


@pytest.mark.asyncio
async def test_campaign_execution_with_mocked_views() -> None:
    pm = ProxyManager()
    await pm.import_raw("10.0.0.1:8080\n10.0.0.2:8080\n")

    cm = CampaignManager(pm)

    with patch(
        "backend.app.core.engine.send_single_view",
        new=AsyncMock(return_value=(True, 45, "OK")),
    ):
        req = CampaignCreateRequest(
            target="https://t.me/test_channel/100-101",
            concurrency=5,
            speed_profile=SpeedProfile.TURBO,
            max_retries=0,
        )
        campaign = await cm.create_campaign(req, auto_start=True)

        # Wait for completion
        for _ in range(40):
            current = await cm.get_campaign(campaign.id)
            if current and current.status == CampaignStatus.COMPLETED:
                break
            await asyncio.sleep(0.05)

        final = await cm.get_campaign(campaign.id)
        assert final is not None
        assert final.status == CampaignStatus.COMPLETED
        assert final.stats.views_sent == 4
        assert final.stats.views_failed == 0
        assert final.stats.success_rate == 100.0
        assert "test_channel" in cm.export_campaign_json(final)
        assert "test_channel" in cm.export_campaign_csv(final)
