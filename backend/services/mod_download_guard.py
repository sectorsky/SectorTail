# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: SSRF-hardened mod and modpack download URL validator and redirect-verifying streaming downloader.
JA: 信頼済み Mod CDN 許可リスト、SSRF IP/DNS 検査、およびリダイレクト先再検証を行う安全な Mod/Modpack ダウンロードモジュール。
"""

from __future__ import annotations

import ipaddress
import os
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional
from urllib.parse import urljoin, urlparse

import httpx

from services.webhook_guard import _is_forbidden_ip, resolve_host_ips

TRUSTED_MOD_CDN_HOSTS: frozenset[str] = frozenset(
    {
        "cdn.modrinth.com",
        "edge.forgecdn.net",
        "mediafilez.forgecdn.net",
        "media.forgecdn.net",
        "hangar.papermc.io",
        "hangarcdn.papermc.io",
        "api.spiget.org",
        "cdn.spiget.org",
        "github.com",
        "objects.githubusercontent.com",
        "release-assets.githubusercontent.com",
    }
)

TRUSTED_MOD_CDN_SUFFIXES: tuple[str, ...] = (
    ".modrinth.com",
    ".forgecdn.net",
)

DEFAULT_MAX_MOD_DOWNLOAD_BYTES = 512 * 1024 * 1024


def is_trusted_mod_host(hostname: str) -> bool:
    """
    EN: Verify whether normalized hostname belongs to an approved Minecraft mod CDN distribution host.
    JA: 正規化済みホスト名が承認された Mod/Modpack 配布 CDN ホストであるかを検証する。
    """
    host = (hostname or "").strip().rstrip(".").lower()
    if not host:
        return False
    if host in TRUSTED_MOD_CDN_HOSTS:
        return True
    return any(host.endswith(suffix) and len(host) > len(suffix) for suffix in TRUSTED_MOD_CDN_SUFFIXES)


async def validate_mod_download_url(url: str, *, resolve_dns: bool = True) -> str:
    """
    EN: Validate mod/modpack HTTPS URL against trusted CDNs and SSRF network restrictions.
    JA: Mod/Modpack ダウンロード用 URL が信頼済み HTTPS CDN であり、内部 IP・DNS リバインディング等に該当しないことを検証する。
    """
    raw = str(url or "").strip()
    if not raw or len(raw) > 2048 or "\\" in raw or any(ord(c) < 32 for c in raw):
        raise ValueError("i18n:api.mods.invalid_download_url")

    try:
        parsed = urlparse(raw)
    except ValueError:
        raise ValueError("i18n:api.mods.invalid_download_url") from None

    if parsed.scheme.lower() != "https" or not parsed.hostname:
        raise ValueError("i18n:api.mods.invalid_download_url")
    if parsed.username or parsed.password:
        raise ValueError("i18n:api.mods.invalid_download_url")

    host = parsed.hostname.strip().rstrip(".").lower()
    if not is_trusted_mod_host(host):
        raise ValueError("i18n:api.mods.invalid_download_url")

    # EN: Block literal IPs and private/loopback/metadata DNS resolutions.
    # JA: IP リテラル指定および内部・ローカルアドレスへ解決されるドメインを拒否する。
    try:
        ip_literal = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        ip_literal = None
    if ip_literal is not None:
        raise ValueError("i18n:api.mods.invalid_download_url")

    if resolve_dns:
        ips = await resolve_host_ips(host)
        if not ips:
            raise ValueError("i18n:api.mods.invalid_download_url")
        for addr in ips:
            try:
                ip_obj = ipaddress.ip_address(str(addr).split("%", 1)[0])
            except ValueError:
                raise ValueError("i18n:api.mods.invalid_download_url") from None
            if _is_forbidden_ip(ip_obj):
                raise ValueError("i18n:api.mods.invalid_download_url")

    return raw


async def stream_mod_download(
    url: str,
    dest_path: Path,
    *,
    max_bytes: int = DEFAULT_MAX_MOD_DOWNLOAD_BYTES,
    timeout: float = 60.0,
    max_redirects: int = 5,
    headers: Optional[dict[str, str]] = None,
    on_progress: Optional[Callable[[int, int], Awaitable[None] | None]] = None,
    client_factory: Optional[Callable[..., Any]] = None,
    resolve_dns: bool = True,
) -> int:
    """
    EN: Stream a mod or modpack file to disk safely with manual redirect validation and max byte limit enforcement.
    JA: リダイレクト先の再検証および最大ダウンロードサイズ制限を行いながら Mod/Modpack をディスクへ安全にストリーム保存する。
    """
    current_url = await validate_mod_download_url(url, resolve_dns=resolve_dns)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    part_path = dest_path.with_name(f".{dest_path.name}.part")
    factory = client_factory or httpx.AsyncClient

    # EN: Use explicit redirect handling so every Location hop is re-validated against SSRF/CDN allowlists.
    # JA: 全リダイレクト先 URL に対して信頼ドメインおよび SSRF 検査を適用するため手動でリダイレクトを追跡する。
    client_kwargs: dict[str, Any] = {"timeout": timeout}
    if factory is httpx.AsyncClient:
        client_kwargs["follow_redirects"] = False

    downloaded = 0
    try:
        async with factory(**client_kwargs) as client:
            for _hop in range(max_redirects + 1):
                req_kwargs: dict[str, Any] = {}
                if headers:
                    req_kwargs["headers"] = headers
                async with client.stream("GET", current_url, **req_kwargs) as resp:
                    status_code = getattr(resp, "status_code", None)
                    if isinstance(status_code, int) and status_code in (301, 302, 303, 307, 308):
                        resp_headers = getattr(resp, "headers", None) or {}
                        location = resp_headers.get("location") or resp_headers.get("Location")
                        if not location:
                            raise ValueError("i18n:api.mods.invalid_download_url")
                        next_url = urljoin(current_url, str(location))
                        current_url = await validate_mod_download_url(next_url, resolve_dns=resolve_dns)
                        continue

                    resp.raise_for_status()
                    resp_headers = getattr(resp, "headers", None) or {}
                    raw_len = (
                        resp_headers.get("content-length")
                        if isinstance(resp_headers, dict) or hasattr(resp_headers, "get")
                        else None
                    )
                    if type(raw_len) is int:
                        total_bytes = max(0, raw_len)
                    elif isinstance(raw_len, str) and raw_len.strip().isdigit():
                        total_bytes = int(raw_len.strip())
                    else:
                        total_bytes = 0
                    if total_bytes > max_bytes:
                        raise ValueError("i18n:api.mods.download_too_large")

                    downloaded = 0
                    with open(part_path, "wb") as out:
                        async for chunk in resp.aiter_bytes(65536):
                            if not chunk:
                                continue
                            downloaded += len(chunk)
                            if downloaded > max_bytes:
                                raise ValueError("i18n:api.mods.download_too_large")
                            out.write(chunk)
                            if on_progress is not None:
                                maybe_coro = on_progress(downloaded, total_bytes)
                                if maybe_coro is not None:
                                    await maybe_coro
                    os.replace(part_path, dest_path)
                    return downloaded
            raise ValueError("i18n:api.mods.too_many_redirects")
    except Exception:
        if part_path.exists():
            try:
                part_path.unlink()
            except OSError:
                pass
        raise
