"""[今回追加] セッションレジストリ (アクティブセッション管理)。

従来の JWT はステートレスで「どの端末がログイン中か」を把握できなかった。
本サービスはログイン成功時に発行した JWT の jti を users とは別テーブル
(user_sessions) に記録し、以下を実現する:

  - セッション一覧 (自分のログイン中端末の表示)
  - 他端末ログアウト (jti 単位 / 一括の失効)
  - 権限変更時のセッション失効 (revoke_all_sessions で全端末を強制再ログイン)

失効判定は get_current_user (core/security.py) が毎リクエスト行う:
  1. user_sessions に jti があるか (無ければ失効 = 権限変更等による全失効)
  2. revoked_at が NULL か (個別失効 / 他端末ログアウト)
  3. expires_at が未来か

既存の token_invalid_before 方式 (services/session_service.py) も併用され、
どちらかで失効と判定されれば拒否される (二重防御)。

期限切れレコードは一覧取得 / 登録のタイミングで随時パージする
(バックグラウンドタスク不要のシンプル構成)。
"""

from __future__ import annotations

import ipaddress
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from models import User, UserSession

logger = logging.getLogger(__name__)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _parse_user_agent(ua: str) -> Tuple[str, str, str]:
    """[今回追加] User-Agent から (端末, OS, ブラウザ) を推定する (pure Python)。

    外部ライブラリに依存しないため Windows / Ubuntu / Termux で同一に動作する。
    値は表示用の固有名詞 ("Windows" / "Chrome" 等) で、言語非依存。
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
    """[今回追加] IP アドレスから概算地域コードを推定する (pure Python / 外部 DB 不使用)。

    プライベート / ループバック等は地域コード ("LAN" / "LOOPBACK") を返す。
    グローバルアドレスは GeoIP データベースを同梱していないため空文字 (= 不明) を返す
    (フロントエンド側で i18n キーに変換して表示する)。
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
    """ログイン成功時にセッションを登録する (commit は呼び出し元)。"""
    await purge_expired_sessions(db, user.id)
    # [今回追加] 端末 / OS / ブラウザ / 概算地域を登録時に解析して保存する
    # (セッション管理画面での表示用。一覧取得のたびに再解析しない)。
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
    """期限切れのセッションレコードを削除する (commit は呼び出し元)。"""
    stmt = delete(UserSession).where(UserSession.expires_at <= utcnow())
    if user_id is not None:
        stmt = stmt.where(UserSession.user_id == user_id)
    try:
        await db.execute(stmt)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to purge expired sessions: %s", exc)


async def list_active_sessions(db: AsyncSession, user: User) -> List[UserSession]:
    """自分の有効なセッション一覧 (未失効・期限内) を新しい順で返す。"""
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
    """最終確認日時を更新する (頻度抑制のため 60 秒以内の更新はスキップ)。"""
    now = utcnow()
    last = _as_utc(session.last_seen_at)
    if last is not None and (now - last).total_seconds() < 60:
        return
    session.last_seen_at = now


async def revoke_session(db: AsyncSession, user: User, jti: str) -> bool:
    """指定 jti のセッションを失効させる。対象が無ければ False。"""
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
    """現在のセッション以外を全て失効させる (他端末ログアウト)。件数を返す。"""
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
    """[今回追加] 管理者向け: 全ユーザーの有効セッション一覧 (ユーザー名同梱)。

    user_id を指定するとそのユーザーのみにフィルタする。
    管理者機能として提供するため、対象ユーザーの権限レベルによる制限は設けない。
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
    """[今回追加] 管理者による任意ユーザーのセッション個別失効。対象が無ければ False。"""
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
    """権限変更時のセッション失効: 対象ユーザーのセッションレコードを全削除する。

    レコードが存在しない jti は get_current_user 側で失効扱いとなるため、
    削除 = 全端末の強制ログアウトとなる。commit は呼び出し元に従う。
    """
    await db.execute(delete(UserSession).where(UserSession.user_id == user_id))


async def is_session_active(db: AsyncSession, user: User, jti: str) -> bool:
    """指定 jti のセッションが現在有効か (get_current_user から毎回呼ばれる)。

    ・レコード無し → False (権限変更による一括失効後の古いトークン)
    ・revoked 済み / 期限切れ → False
    レコードが存在して有効な場合のみ True。最終確認日時も更新する。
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
