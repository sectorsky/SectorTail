# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Finds the home's global IPv4 address through well-known services when the router cannot tell. The answer locates
    the home roughly, so it stays in memory for a short time and is never written to the database or a log.
JA: ルーターから分からない場合に、公開されている確認サービスで自宅のグローバル IPv4 アドレスを調べる。おおまかな
    所在地の手がかりになるため、短時間メモリに持つだけとし、データベースやログには書き込まない。
"""

from __future__ import annotations

import asyncio
import ipaddress
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Optional

import httpx
from core.logging import get_logger

logger = get_logger(__name__)

PROVIDERS: tuple[tuple[str, str], ...] = (
    ("api.ipify.org", "https://api.ipify.org/"),
    ("checkip.amazonaws.com", "https://checkip.amazonaws.com/"),
)
CACHE_SECONDS = 600
# EN: Shortest time between requests, so repeated presses do not burden the services.
# JA: 問い合わせの最短間隔。ボタンを続けて押されても、確認サービスに負担をかけないようにする。
MIN_INTERVAL_SECONDS = 10
_TIMEOUT_SECONDS = 4.0
_MAX_BODY_BYTES = 64


@dataclass(frozen=True)
class PublicAddress:
    """
    EN: Result of a lookup; the address is empty when no service gave a usable answer.
    JA: 問い合わせの結果。使える応答が得られなかった場合、address は空になる。
    """

    address: str = ""
    provider: str = ""
    checked_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


_cached: Optional[PublicAddress] = None
_cached_at = 0.0
_lock = asyncio.Lock()


def _new_client() -> httpx.AsyncClient:
    # EN: Bound to IPv4 because friends are given an IPv4 address. Proxies from the environment are ignored: they
    #     would report the address of the proxy, not of the home.
    # JA: 友達には IPv4 アドレスを伝えるため、IPv4 で接続する。環境変数のプロキシを使うと、自宅ではなくプロキシの
    #     アドレスが返るため使用しない。
    return httpx.AsyncClient(
        transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"),
        timeout=_TIMEOUT_SECONDS,
        follow_redirects=False,
        trust_env=False,
        headers={"Accept": "text/plain"},
    )


def parse_public_ipv4(body: bytes) -> str:
    """
    EN: Return the address when the body is exactly one global IPv4 address, otherwise an empty string.
    JA: 応答がグローバル IPv4 アドレス 1 つだけの場合にそれを返し、それ以外は空文字を返す。
    """
    try:
        address = ipaddress.IPv4Address(body.decode("ascii").strip())
    except ValueError:
        return ""
    return str(address) if address.is_global and not address.is_multicast else ""


async def _ask(client: httpx.AsyncClient, url: str) -> str:
    async with client.stream("GET", url) as response:
        if response.status_code != 200:
            return ""
        body = b""
        async for chunk in response.aiter_bytes():
            body += chunk
            if len(body) > _MAX_BODY_BYTES:
                return ""
    return parse_public_ipv4(body)


async def lookup_public_address(
    *, refresh: bool = False, client_factory: Callable[[], httpx.AsyncClient] = _new_client
) -> PublicAddress:
    """
    EN: Ask the services in turn, reusing a recent answer unless a refresh is requested.
    JA: 確認サービスへ順に問い合わせる。更新を求められない限り、直近の結果を使い回す。
    """
    global _cached, _cached_at
    async with _lock:
        age = time.monotonic() - _cached_at
        reusable = MIN_INTERVAL_SECONDS if refresh or not (_cached and _cached.address) else CACHE_SECONDS
        if _cached is not None and age < reusable:
            return _cached
        result = PublicAddress()
        async with client_factory() as client:
            for name, url in PROVIDERS:
                try:
                    address = await _ask(client, url)
                except httpx.HTTPError as exc:
                    logger.info("Public address lookup through %s failed: %s", name, type(exc).__name__)
                    continue
                if address:
                    result = PublicAddress(address=address, provider=name)
                    break
                logger.info("Public address lookup through %s returned no usable answer", name)
        _cached, _cached_at = result, time.monotonic()
        return result


def clear_cache() -> None:
    """
    EN: Forget the address, for example when the lookup is turned off.
    JA: 保持しているアドレスを破棄する。問い合わせをオフにしたときなどに使う。
    """
    global _cached, _cached_at
    _cached, _cached_at = None, 0.0
