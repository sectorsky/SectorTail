# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: SSRF protection helpers validating storage endpoint URLs and hostnames fail-closed across protocols.
JA: ストレージ接続先 URL およびホスト名をフェイルクローズで検証し SSRF を防止するガードモジュール。
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from services.webhook_guard import is_always_blocked_ip, is_private_lan_ip

_BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata.google.internal",
        "metadata.goog",
    }
)


def _is_blocked_ip(
    ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address,
    *,
    allow_private_network: bool = False,
) -> bool:
    """
    EN: Return True if ip_obj targets always-forbidden infrastructure or disallowed private LAN ranges.
    JA: 常時禁止アドレス範囲または設定上許可されていないプライベート LAN 範囲に該当する場合 True を返す。
    """
    if is_always_blocked_ip(ip_obj):
        return True
    if not allow_private_network and is_private_lan_ip(ip_obj):
        return True
    return False


def validate_storage_host(
    host: str,
    *,
    port: int | None = None,
    allow_private_network: bool | None = None,
) -> list[str]:
    """
    EN: Validate a remote storage hostname or IP literal against loopback, metadata, DNS failure, and private LAN policies.
    JA: リモートストレージのホスト名・IP リテラルを検証し、ループバック・メタデータ・DNS解決失敗・非許可 LAN を拒否する。
    """
    from core.config import settings

    if allow_private_network is None:
        allow_private_network = bool(getattr(settings, "BACKUP_ALLOW_PRIVATE_NETWORK", False))

    cleaned = str(host or "").strip()
    if not cleaned or any(ord(c) < 32 for c in cleaned) or "@" in cleaned:
        raise ValueError("i18n:api.storage.unsafe_endpoint_url")

    normalized = cleaned.strip("[]").split("%", 1)[0].rstrip(".").lower()
    if not normalized or normalized in _BLOCKED_HOSTNAMES or normalized.endswith(".localhost"):
        raise ValueError("i18n:api.storage.unsafe_endpoint_url")

    try:
        literal_ip = ipaddress.ip_address(normalized)
    except ValueError:
        literal_ip = None

    if literal_ip is not None:
        if _is_blocked_ip(literal_ip, allow_private_network=allow_private_network):
            if is_private_lan_ip(literal_ip) and not is_always_blocked_ip(literal_ip):
                raise ValueError("i18n:backup.error_private_network_blocked")
            raise ValueError("i18n:api.storage.unsafe_endpoint_url")
        return [str(literal_ip)]

    try:
        infos = socket.getaddrinfo(normalized, port or 0, type=socket.SOCK_STREAM)
    except OSError:
        # EN: Fail closed when DNS resolution fails so unresolvable or rebinding destinations are never connected.
        # JA: DNS 解決に失敗した場合はフェイルクローズとし、未解決ホストへの接続を許容しない。
        raise ValueError("i18n:backup.error_storage_host_unresolvable") from None

    resolved_ips: list[str] = []
    for _fam, _type, _proto, _canon, sockaddr in infos:
        resolved_raw = str(sockaddr[0]).split("%", 1)[0]
        try:
            ip_obj = ipaddress.ip_address(resolved_raw)
        except ValueError:
            continue
        if _is_blocked_ip(ip_obj, allow_private_network=allow_private_network):
            if is_private_lan_ip(ip_obj) and not is_always_blocked_ip(ip_obj):
                raise ValueError("i18n:backup.error_private_network_blocked")
            raise ValueError("i18n:api.storage.unsafe_endpoint_url")
        if resolved_raw not in resolved_ips:
            resolved_ips.append(resolved_raw)

    if not resolved_ips:
        raise ValueError("i18n:backup.error_storage_host_unresolvable")
    return resolved_ips


def validate_storage_url(
    url: str,
    *,
    allow_private_network: bool | None = None,
) -> str:
    """
    EN: Validate external storage HTTP(S) endpoint URL against SSRF targets and embedded credentials.
    JA: HTTP(S) 外部ストレージ URL を検証し、資格情報埋め込み・メタデータ・ループバック・非許可 LAN を拒否する。
    """
    raw = str(url or "").strip()
    if not raw or any(ord(c) < 32 for c in raw):
        raise ValueError("i18n:api.storage.unsafe_endpoint_url")
    try:
        parsed = urlparse(raw)
    except ValueError:
        raise ValueError("i18n:api.storage.unsafe_endpoint_url") from None

    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        raise ValueError("i18n:api.storage.unsafe_endpoint_url")
    if parsed.username or parsed.password:
        raise ValueError("i18n:api.storage.unsafe_endpoint_url")

    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    validate_storage_host(
        parsed.hostname,
        port=port,
        allow_private_network=allow_private_network,
    )
    return raw
