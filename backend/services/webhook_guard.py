# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Webhook security guard validating destinations against SSRF, private IPs, and loopback addresses.
JA: プライベート IP、ループバック、および SSRF 攻撃を防止する Webhook 送信先セキュリティ検証ガード。
"""

from __future__ import annotations

import asyncio
import ipaddress
import logging
import socket
from typing import Optional, Tuple
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

ALLOWED_SCHEMES = ("http", "https")
_MAX_URL_LENGTH = 2048
_CGNAT_NET = ipaddress.IPv4Network("100.64.0.0/10")
_NAT64_NET = ipaddress.IPv6Network("64:ff9b::/96")
_AWS_IMDS_V6 = ipaddress.IPv6Address("fd00:ec2::254")
_BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata.google.internal",
        "metadata.goog",
    }
)


def is_always_blocked_ip(ip: ipaddress._BaseAddress) -> bool:
    """
    EN: Return True for loopback, link-local metadata, multicast, reserved, unspecified, CGNAT, or encapsulated equivalents.
    JA: ループバック・リンクローカル/メタデータ・マルチキャスト・予約済み・未指定・CGNAT およびそれらのカプセル化 IP に該当する場合 True を返す。
    """
    if isinstance(ip, ipaddress.IPv6Address):
        if ip == _AWS_IMDS_V6:
            return True
        if ip.ipv4_mapped is not None and is_always_blocked_ip(ip.ipv4_mapped):
            return True
        if ip.sixtofour is not None and is_always_blocked_ip(ip.sixtofour):
            return True
        if ip.teredo is not None and (is_always_blocked_ip(ip.teredo[0]) or is_always_blocked_ip(ip.teredo[1])):
            return True
        if ip in _NAT64_NET and is_always_blocked_ip(ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)):
            return True
    if isinstance(ip, ipaddress.IPv4Address) and ip in _CGNAT_NET:
        return True
    return bool(
        ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def is_private_lan_ip(ip: ipaddress._BaseAddress) -> bool:
    """
    EN: Return True when IP belongs to a non-global private LAN address space (e.g. RFC1918 / ULA) excluding always-blocked ranges.
    JA: 常時拒否範囲を除くプライベート LAN（RFC1918 / ULA 等）や非グローバルアドレスに該当する場合 True を返す。
    """
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            return is_private_lan_ip(ip.ipv4_mapped)
        if ip.sixtofour is not None:
            return is_private_lan_ip(ip.sixtofour)
        if ip.teredo is not None:
            return is_private_lan_ip(ip.teredo[0]) or is_private_lan_ip(ip.teredo[1])
        if ip in _NAT64_NET:
            return is_private_lan_ip(ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF))
    return bool(ip.is_private or not ip.is_global)


def _is_forbidden_ip(ip: ipaddress._BaseAddress) -> bool:
    """
    EN: Check whether IP address belongs to private, loopback, CGNAT, or non-global network ranges.
    JA: 指定された IP アドレスがプライベート、ループバック、CGNAT、または非グローバル範囲に該当するか判定する。
    """
    return is_always_blocked_ip(ip) or is_private_lan_ip(ip)


def _check_host_literal_or_none(host: str) -> Optional[bool]:
    """
    EN: Check IP address literal against forbidden network rules, returning None if hostname.
    JA: ホスト名が IP リテラルの場合に禁止ネットワーク規則と照合し、ドメイン名の場合は None を返す。
    """
    try:
        ip = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return None
    return not _is_forbidden_ip(ip)


async def resolve_host_ips(host: str) -> list:
    """
    EN: Resolve all IPv4 and IPv6 addresses for hostname via DNS queries.
    JA: DNS 問い合わせによりホスト名に対応するすべての IPv4 および IPv6 アドレスを解決する。
    """
    loop = asyncio.get_running_loop()

    def _resolve() -> list:
        try:
            infos = socket.getaddrinfo(host, None)
        except OSError:
            return []
        ips = []
        for info in infos:
            sockaddr = info[4]
            if sockaddr:
                ips.append(sockaddr[0])
        return ips

    return await loop.run_in_executor(None, _resolve)


async def validate_webhook_url(url: str, *, resolve_dns: bool = True) -> Tuple[bool, str]:
    """Webhook URL を検証する。(許可可否, error_key) を返す。error_key は OK 時 ""。

    resolve_dns=False は単体テスト用 (DNS に出ない)。その場合は
    IP リテラルのみ検証し、DNS 名は「解決不能でも許可」として扱う
    (送信時に httpx が失敗するだけで SSRF にはならない、という
    テスト上の割り切り。本番経路では必ず resolve_dns=True で呼ぶ)。
    """
    url = (url or "").strip()
    if not url or len(url) > _MAX_URL_LENGTH:
        return False, "invalid_url"
    try:
        parsed = urlparse(url)
    except ValueError:
        return False, "invalid_url"
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        return False, "invalid_scheme"
    if parsed.username or parsed.password:
        return False, "userinfo_not_allowed"
    host = (parsed.hostname or "").strip().rstrip(".").lower()
    if not host:
        return False, "invalid_url"
    if host in _BLOCKED_HOSTNAMES or host.endswith(".localhost"):
        return False, "private_address"

    literal_ok = _check_host_literal_or_none(host)
    if literal_ok is True:
        return True, ""
    if literal_ok is False:
        return False, "private_address"

    # DNS 名: 解決した全アドレスを検査する (1 つでも禁止アドレスなら拒否)。
    if not resolve_dns:
        return True, ""
    ips = await resolve_host_ips(host)
    if not ips:
        # 解決できないホストへの送信は失敗するだけだが、安全側で拒否する。
        return False, "dns_unresolvable"
    for raw in ips:
        try:
            ip = ipaddress.ip_address(raw)
        except ValueError:
            return False, "private_address"
        if _is_forbidden_ip(ip):
            logger.warning("webhook URL rejected: %s resolves to private address", host)
            return False, "private_address"
    return True, ""
