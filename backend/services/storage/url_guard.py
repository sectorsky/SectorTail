"""
EN: SSRF protection helpers validating custom external storage endpoints while permitting self-hosted LAN addresses.
JA: 外部ストレージのカスタムエンドポイント URL を検証し、LAN 内セルフホスト接続を許可しつつループバック・メタデータ等を遮断する SSRF 対策モジュール。
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse


def _is_blocked_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """
    EN: Return True when an IP belongs to loopback, link-local metadata, multicast, or unspecified ranges.
    JA: ループバック・リンクローカル/メタデータ・マルチキャスト・未指定アドレスに該当する場合 True を返す。
    """
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped:
        ip_obj = ip_obj.ipv4_mapped
    return bool(
        ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_unspecified
    )


def validate_storage_url(url: str) -> str:
    """
    EN: Validate external storage HTTP(S) endpoint URL against SSRF targets while allowing RFC1918 LAN endpoints.
    JA: HTTP(S) 外部ストレージ URL を検証し、プライベート LAN（RFC1918）は許可しつつローカル・メタデータアドレスを拒否する。
    """
    raw = str(url or "").strip()
    if not raw:
        raise ValueError("i18n:api.storage.unsafe_endpoint_url")
    parsed = urlparse(raw)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        raise ValueError("i18n:api.storage.unsafe_endpoint_url")

    host = parsed.hostname.strip().lower()
    if host in {"localhost", "localhost.localdomain", "metadata.google.internal"} or host.endswith(".localhost"):
        raise ValueError("i18n:api.storage.unsafe_endpoint_url")

    try:
        literal_ip = ipaddress.ip_address(host)
    except ValueError:
        literal_ip = None

    if literal_ip is not None:
        if _is_blocked_ip(literal_ip):
            raise ValueError("i18n:api.storage.unsafe_endpoint_url")
        return raw

    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme.lower() == "https" else 80), type=socket.SOCK_STREAM)
    except socket.gaierror:
        # EN: Skip offline DNS failures cleanly so format validation still works cleanly.
        # JA: DNS 解決不能なテスト URL 等は接続時に処理し、形式・ローカル直打ち拒否のみここで適用する。
        return raw

    for _fam, _type, _proto, _canon, sockaddr in infos:
        resolved_raw = sockaddr[0].split("%", 1)[0]
        try:
            ip_obj = ipaddress.ip_address(resolved_raw)
        except ValueError:
            continue
        if _is_blocked_ip(ip_obj):
            raise ValueError("i18n:api.storage.unsafe_endpoint_url")

    return raw
