# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: User session registry tracking active sessions, revocation states, and device fingerprints.
JA: アクティブセッション、失効状態、および端末情報を追跡・管理するセッションレジストリ。
"""

from __future__ import annotations

import ipaddress
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from core.config import settings
from models import User, UserSession
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _parse_user_agent(ua: str) -> Tuple[str, str, str]:
    """
    EN: Infer (device, OS, browser) display labels from User-Agent in pure Python.
    JA: 外部ライブラリ非依存の pure Python で User-Agent から（端末・OS・ブラウザ）表示名を推定する。
    """
    ua_l = (ua or "").lower()
    if not ua_l:
        return "", "", ""
    # OS
    if "windows" in ua_l:
        os_info = "Windows"
    elif "android" in ua_l:
        os_info = "Android"
    elif "iphone" in ua_l or "ipad" in ua_l or "ipod" in ua_l:
        os_info = "iOS"
    elif "mac os" in ua_l or "macintosh" in ua_l:
        os_info = "macOS"
    elif "cros" in ua_l:
        os_info = "ChromeOS"
    elif "linux" in ua_l:
        os_info = "Linux"
    else:
        os_info = ""
    # 端末
    if "ipad" in ua_l or "tablet" in ua_l:
        device = "Tablet"
    elif "mobile" in ua_l or "iphone" in ua_l or "ipod" in ua_l:
        device = "Mobile"
    elif "android" in ua_l:
        device = "Tablet"  # Android で mobile 無しはタブレット相当
    else:
        device = "PC"
    # ブラウザ (順序重要: 派生ブラウザを先に判定する)
    if "edg/" in ua_l or "edge/" in ua_l:
        browser = "Edge"
    elif "opr/" in ua_l or "opera" in ua_l:
        browser = "Opera"
    elif "chrome/" in ua_l or "crios/" in ua_l:
        browser = "Chrome"
    elif "firefox/" in ua_l or "fxios/" in ua_l:
        browser = "Firefox"
    elif "safari/" in ua_l:
        browser = "Safari"
    else:
        browser = ""
    return device, os_info, browser


def _geo_from_ip(ip: str) -> str:
    """
    EN: Classify local/loopback IP ranges without external GeoIP dependencies; global IPs return "".
    JA: 外部 GeoIP DB を用いずローカル / ループバックアドレス区分（"LAN" / "LOOPBACK"）を判定する。
    """
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return ""
    if addr.is_loopback:
        return "LOOPBACK"
    if addr.is_private or addr.is_link_local or addr.is_reserved:
        return "LAN"
    return ""


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


async def register_session(
    db: AsyncSession,
    user: User,
    jti: str,
    *,
    ip_address: str = "",
    user_agent: str = "",
) -> UserSession:
    """
    EN: Register new user session upon successful login authentication.
    JA: ログイン成功時に新規ユーザーセッションレコードを登録する。
    """
    await purge_expired_sessions(db, user.id)
    # EN: Extract and store device/OS/browser/region metadata once on login for fast session listing.
    # JA: 一覧取得時の再解析を不要にするため、ログイン登録時点で端末・OS・ブラウザ・概算地域を解析保存する。
    device, os_info, browser = _parse_user_agent(user_agent)
    session = UserSession(
        id=str(uuid.uuid4()),
        user_id=user.id,
        jti=jti,
        ip_address=(ip_address or "")[:64],
        user_agent=(user_agent or "")[:256],
        device_info=device,
        os_info=os_info,
        browser_info=browser,
        geo_region=_geo_from_ip(ip_address),
        created_at=utcnow(),
        last_seen_at=utcnow(),
        expires_at=utcnow() + timedelta(minutes=settings.JWT_EXPIRE_MINUTES),
        revoked_at=None,
    )
    db.add(session)
    return session


async def purge_expired_sessions(db: AsyncSession, user_id: Optional[str] = None) -> None:
    """
    EN: Delete expired user session records from database to maintain table size.
    JA: データベースから期限切れのユーザーセッションレコードを削除する。
    """
    stmt = delete(UserSession).where(UserSession.expires_at <= utcnow())
    if user_id is not None:
        stmt = stmt.where(UserSession.user_id == user_id)
    try:
        await db.execute(stmt)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to purge expired sessions: %s", exc)


async def list_active_sessions(db: AsyncSession, user: User) -> List[UserSession]:
    """
    EN: Return list of active unrevoked sessions for user ordered by last touch time.
    JA: 最終アクセス順でソートされた、対象ユーザーの有効な未失効セッション一覧を返す。
    """
    await purge_expired_sessions(db, user.id)
    rows = (
        (
            await db.execute(
                select(UserSession).where(UserSession.user_id == user.id).order_by(UserSession.last_seen_at.desc())
            )
        )
        .scalars()
        .all()
    )
    now = utcnow()
    return [s for s in rows if s.revoked_at is None and (_as_utc(s.expires_at) or now) > now]


async def get_session_by_jti(
    db: AsyncSession,
    user_id: str,
    jti: str,
) -> Optional[UserSession]:
    return (
        await db.execute(
            select(UserSession).where(
                UserSession.user_id == user_id,
                UserSession.jti == jti,
            )
        )
    ).scalar_one_or_none()


async def touch_session(db: AsyncSession, session: UserSession) -> None:
    """
    EN: Update session last active timestamp, throttling updates within 60 seconds.
    JA: セッションの最終アクセス日時を更新する（60秒以内の連続更新は抑制）。
    """
    now = utcnow()
    last = _as_utc(session.last_seen_at)
    if last is not None and (now - last).total_seconds() < 60:
        return
    session.last_seen_at = now


async def revoke_session(db: AsyncSession, user: User, jti: str) -> bool:
    """
    EN: Revoke specific session by token identifier (JTI).
    JA: 指定されたトークン識別子（JTI）のセッションを失効させる。
    """
    result = await db.execute(
        update(UserSession)
        .where(
            UserSession.user_id == user.id,
            UserSession.jti == jti,
            UserSession.revoked_at.is_(None),
        )
        .values(revoked_at=utcnow())
    )
    return (result.rowcount or 0) > 0


async def revoke_other_sessions(db: AsyncSession, user: User, current_jti: str) -> int:
    """
    EN: Revoke all other active sessions for user except current session.
    JA: 現在のセッションを除き、対象ユーザーの他のすべてのアクティブセッションを失効させる。
    """
    result = await db.execute(
        update(UserSession)
        .where(
            UserSession.user_id == user.id,
            UserSession.jti != current_jti,
            UserSession.revoked_at.is_(None),
        )
        .values(revoked_at=utcnow())
    )
    return int(result.rowcount or 0)


async def list_all_active_sessions(
    db: AsyncSession,
    user_id: Optional[str] = None,
) -> List[Tuple[UserSession, str, str]]:
    """
    EN: Return list of all active sessions across users for administrative dashboard.
    JA: 管理者ダッシュボード向けに、全ユーザーのアクティブセッション一覧を返す。
    """
    await purge_expired_sessions(db)
    stmt = (
        select(UserSession, User.username, User.display_name)
        .join(User, User.id == UserSession.user_id)
        .order_by(UserSession.last_seen_at.desc())
    )
    if user_id:
        stmt = stmt.where(UserSession.user_id == user_id)
    rows = (await db.execute(stmt)).all()
    now = utcnow()
    return [
        (s, uname, dname or "")
        for s, uname, dname in rows
        if s.revoked_at is None and (_as_utc(s.expires_at) or now) > now
    ]


async def admin_revoke_session(db: AsyncSession, user_id: str, jti: str) -> bool:
    """
    EN: Revoke target session by administrative action.
    JA: 管理者操作により対象セッションを個別に失効させる。
    """
    result = await db.execute(
        update(UserSession)
        .where(
            UserSession.user_id == user_id,
            UserSession.jti == jti,
            UserSession.revoked_at.is_(None),
        )
        .values(revoked_at=utcnow())
    )
    return (result.rowcount or 0) > 0


async def revoke_all_sessions(db: AsyncSession, user_id: str) -> None:
    """
    EN: Delete all session records for target user upon credential or role changes.
    JA: 資格情報または権限変更時に対象ユーザーのセッションレコードを全削除する。
    """
    await db.execute(delete(UserSession).where(UserSession.user_id == user_id))


async def admin_revoke_all_sessions(db: AsyncSession, except_jti: str) -> int:
    """
    EN: Soft-revoke all active unrevoked sessions across users while preserving caller's active session.
    JA: 呼び出し元管理者の現在セッションを保護したまま、全ユーザーの有効なアクティブセッションを一括失効する。
    """
    await purge_expired_sessions(db)
    stmt = update(UserSession).where(UserSession.revoked_at.is_(None))
    if except_jti:
        stmt = stmt.where(UserSession.jti != except_jti)
    result = await db.execute(stmt.values(revoked_at=utcnow()))
    return int(result.rowcount or 0)


async def is_session_active(db: AsyncSession, user: User, jti: str) -> bool:
    """
    EN: Verify whether session identified by JTI is currently active and unrevoked.
    JA: 指定された JTI のセッションが現在有効かつ未失効であるかを検証する。
    """
    if not jti:
        return False
    session = await get_session_by_jti(db, user.id, jti)
    if session is None:
        return False
    if session.revoked_at is not None:
        return False
    exp = _as_utc(session.expires_at)
    if exp is not None and exp <= utcnow():
        return False
    await touch_session(db, session)
    # last_seen_at の更新を確実に永続化する (GET 系 API は commit しないため)。
    # 失敗しても認証判定自体は成功として扱う (表示用の補助情報の更新に過ぎない)。
    try:
        await db.commit()
    except Exception:  # noqa: BLE001
        pass
    return True
