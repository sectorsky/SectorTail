# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: User session revocation management comparing token issued time against user invalidation threshold.
JA: トークン発行日時とユーザー失効基準時刻を比較してセッション失効を判定する管理サービス。
"""

from datetime import datetime, timedelta, timezone

from models import User
from sqlalchemy.ext.asyncio import AsyncSession

_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


async def invalidate_user_sessions(db: AsyncSession, user: User) -> None:
    """
    EN: Invalidate all existing sessions for user by updating token revocation timestamp threshold.
    JA: トークン失効基準時刻を更新することで、対象ユーザーの既存セッションを一括失効させる。
    """
    user.token_invalid_before = utcnow()


def is_token_revoked(claims: dict, user: User) -> bool:
    """
    EN: Determine whether JWT token claims were issued prior to revocation threshold timestamp.
    JA: JWT クレームの発行日時が失効基準時刻より前であるかを判定する。
    """
    pivot = getattr(user, "token_invalid_before", None)
    if pivot is None:
        return False
    iat_us = claims.get("iat_us")
    if iat_us is not None:
        try:
            iat_dt = _EPOCH + timedelta(microseconds=int(iat_us))
        except (TypeError, ValueError, OverflowError):
            return True
    else:
        iat = claims.get("iat")
        if iat is None:
            return True  # iat 欠落のトークンは失効基準がある場合は拒否
        try:
            iat_dt = datetime.fromtimestamp(int(iat), tz=timezone.utc)
        except (TypeError, ValueError, OverflowError):
            return True
    if pivot.tzinfo is None:
        pivot = pivot.replace(tzinfo=timezone.utc)
    return iat_dt < pivot
