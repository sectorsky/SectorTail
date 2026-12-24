# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests that the home address is asked for only when allowed, only from fixed services, and leaves no trace.
JA: 自宅の IP アドレスの問い合わせが、許可された場合に固定の宛先だけへ行われ、痕跡を残さないことを検証する。
"""

from __future__ import annotations

import logging

import httpx
import pytest
from models import AppSetting, AuditLog
from services import public_ip_service as service
from sqlalchemy import select

HOME = "203.0.114.7"


@pytest.fixture(autouse=True)
def _fresh_cache():
    service.clear_cache()
    yield
    service.clear_cache()


def _factory(answers: dict[str, httpx.Response | Exception], asked: list[str]):
    def handle(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        answer = answers[request.url.host]
        if isinstance(answer, Exception):
            raise answer
        return answer

    return lambda: httpx.AsyncClient(transport=httpx.MockTransport(handle), follow_redirects=False)


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (f"{HOME}\n", HOME),
        ("192.168.1.4", ""),
        ("100.64.3.3", ""),
        ("224.0.0.251", ""),
        ("2001:4860:4860::8888", ""),
        ("<html>8.8.8.8</html>", ""),
        ("８.8.8.8", ""),
        ("", ""),
    ],
)
def test_only_one_global_ipv4_address_is_accepted(body, expected):
    assert service.parse_public_ipv4(body.encode()) == expected


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "first",
    [
        httpx.ConnectTimeout("slow"),
        httpx.Response(503),
        httpx.Response(302, headers={"Location": "http://169.254.169.254/"}),
        httpx.Response(200, content=b"9" * 500),
        httpx.Response(200, content=b"10.0.0.2"),
    ],
)
async def test_an_unusable_answer_falls_through_to_the_next_service(first):
    asked: list[str] = []
    answers = {"api.ipify.org": first, "checkip.amazonaws.com": httpx.Response(200, content=HOME.encode())}
    found = await service.lookup_public_address(client_factory=_factory(answers, asked))
    assert (found.address, found.provider) == (HOME, "checkip.amazonaws.com")
    assert asked == [url for _, url in service.PROVIDERS]


@pytest.mark.asyncio
async def test_answers_are_reused_and_presses_in_a_row_ask_only_once():
    asked: list[str] = []
    factory = _factory({"api.ipify.org": httpx.Response(200, content=HOME.encode())}, asked)
    for refresh in (False, False, True, True):
        assert (await service.lookup_public_address(refresh=refresh, client_factory=factory)).address == HOME
    assert len(asked) == 1


def test_the_real_client_ignores_proxies_and_redirects(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")
    client = service._new_client()
    assert client.follow_redirects is False
    assert client.trust_env is False
    assert all(url.startswith("https://") for _, url in service.PROVIDERS)


@pytest.mark.asyncio
async def test_endpoint_returns_the_address_without_recording_it(async_client, db_session, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    factory = _factory({"api.ipify.org": httpx.Response(200, content=HOME.encode())}, [])
    monkeypatch.setattr(service.lookup_public_address, "__kwdefaults__", {"refresh": False, "client_factory": factory})
    response = await async_client.post("/api/network/public-address", json={})
    assert response.json()["address"] == HOME
    assert response.headers["cache-control"] == "no-store"
    assert HOME not in caplog.text
    stored = [row.value for row in (await db_session.execute(select(AppSetting))).scalars()]
    stored += [f"{row.target}{row.detail}" for row in (await db_session.execute(select(AuditLog))).scalars()]
    assert not any(HOME in str(value) for value in stored)


@pytest.mark.asyncio
async def test_nothing_is_asked_while_the_setting_is_off(async_client, db_session, monkeypatch):
    async def refuse(**_kwargs):
        raise AssertionError("asked although the lookup is off")

    db_session.add(AppSetting(key="network_public_ip_lookup_enabled", value="false"))
    await db_session.commit()
    monkeypatch.setattr(service, "lookup_public_address", refuse)
    response = await async_client.post("/api/network/public-address", json={"refresh": True})
    assert response.json() == {"status": "disabled", "address": "", "provider": "", "checked_at": None}


@pytest.mark.asyncio
async def test_people_who_are_not_administrators_cannot_ask(async_client, monkeypatch):
    from core.dependencies import get_current_user, require_admin
    from main import app
    from models import User

    async def refuse(**_kwargs):
        raise AssertionError("asked for someone who is not an administrator")

    monkeypatch.setattr(service, "lookup_public_address", refuse)
    app.dependency_overrides.pop(require_admin, None)
    app.dependency_overrides[get_current_user] = lambda: User(id="u1", username="helper", role="user", is_active=True)
    assert (await async_client.post("/api/network/public-address", json={})).status_code == 403


@pytest.mark.asyncio
async def test_saving_other_settings_keeps_the_choice(db_session):
    from services import port_mapping_manager as ports

    saved = await ports.save_network_settings(
        db_session, panel_upnp_enabled=False, lease_seconds=3600, public_ip_lookup_enabled=False
    )
    assert saved["public_ip_lookup_enabled"] is False
    saved = await ports.save_network_settings(db_session, panel_upnp_enabled=True, lease_seconds=100)
    assert saved == {"panel_upnp_enabled": True, "lease_seconds": 300, "public_ip_lookup_enabled": False}
