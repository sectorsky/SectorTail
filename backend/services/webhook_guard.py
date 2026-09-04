"""[第6回追加: 指示9 / セキュリティ総点検] Webhook URL の SSRF 防止ガード。

汎用 Webhook (alert_webhook_url) や Discord Webhook など、ユーザーが設定した
URL へバックエンドが HTTP POST する機能は SSRF (Server-Side Request Forgery)
の起点になり得る。本モジュールは送信前検証を一元化する。

検証内容:
  - スキームは http / https のみ許可 (file:// / gopher:// 等を拒否)。
  - ホスト名が必須。ユーザー情報 (user:pass@host) を含む URL は拒否
    (ホスト部の偽装による検証バイパスを防ぐ)。
  - ホストが IP リテラル、または DNS 解決した全アドレスが
    プライベート / ループバック / リンクローカル / マルチキャスト /
    予約済み / 未指定アドレスのいずれかに該当する場合は拒否する
    (127.0.0.0/8, 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16,
    169.254.0.0/16, ::1, fc00::/7, fe80::/10 等を網羅)。
  - DNS 再バインド対策として、送信側は httpx の follow_redirects=False を
    使い、リダイレクト先への追従 (検証済み URL から未検証 URL への脱出) を
    行わない (alert_notify.py 側で強制)。

戻り値の error_key は i18n キーの suffix であり、ルーターが
i18n:api.settings.invalid_webhook_url?reason=<error_key> として返す。

OS 依存処理なし (標準ライブラリ socket / ipaddress のみ。
Windows / Ubuntu / Termux 共通)。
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


def _is_forbidden_ip(ip: ipaddress._BaseAddress) -> bool:
    """プライベート / 特殊用途アドレスなら True (送信禁止)。"""
    return bool(
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def _check_host_literal_or_none(host: str) -> Optional[bool]:
    """ホストが IP リテラルなら許可可否を返す。DNS 名なら None。"""
    try:
        ip = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return None
    return not _is_forbidden_ip(ip)


async def resolve_host_ips(host: str) -> list:
    """ホスト名を DNS 解決し、全 IP アドレスを返す (失敗時は空リスト)。

    getaddrinfo はブロッキングのためスレッドへ逃がす (イベントループを塞がない)。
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


async def validate_webhook_url(
    url: str, *, resolve_dns: bool = True
) -> Tuple[bool, str]:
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
    host = parsed.hostname
    if not host:
        return False, "invalid_url"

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
