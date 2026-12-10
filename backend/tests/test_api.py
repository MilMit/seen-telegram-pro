"""Integration tests for FastAPI REST endpoints."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.app.main import create_app


def test_api_health_proxies_and_campaigns(tmp_path: Path) -> None:
    proxy_file = tmp_path / "proxies.txt"
    proxy_file.write_text("127.0.0.1:8080\nsocks5://127.0.0.1:1080\n", encoding="utf-8")

    app = create_app(proxies_file=proxy_file, static_dir=tmp_path / "no_static")
    with TestClient(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        assert res.json()["status"] == "ok"

        proxies_res = client.get("/api/proxies")
        assert proxies_res.status_code == 200
        assert proxies_res.json()["summary"]["total"] == 2

        imp_res = client.post(
            "/api/proxies/import",
            json={"raw_text": "192.168.1.1:3128", "default_protocol": "http"},
        )
        assert imp_res.status_code == 200
        assert imp_res.json()["added"] == 1
        assert imp_res.json()["total"] == 3

        with patch(
            "backend.app.core.engine.send_single_view",
            new=AsyncMock(return_value=(True, 20, "OK")),
        ):
            c_res = client.post(
                "/api/campaigns",
                json={
                    "target": "https://t.me/demo_chan/10",
                    "speed_profile": "turbo",
                    "concurrency": 10,
                },
            )
            assert c_res.status_code == 200
            cid = c_res.json()["id"]

            exp_json = client.get(f"/api/campaigns/{cid}/export?fmt=json")
            assert exp_json.status_code == 200
            exp_csv = client.get(f"/api/campaigns/{cid}/export?fmt=csv")
            assert exp_csv.status_code == 200

        ov = client.get("/api/overview")
        assert ov.status_code == 200
        assert ov.json()["total_campaigns"] == 1
