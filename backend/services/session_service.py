"""[今回追加] セッション失効管理サービス。

JWT はステートレスのため、発行後の強制失効には「トークン発行時刻 (iat) と
ユーザーごとの失効基準時刻 (token_invalid_before) の比較」を用いる。
この基準時刻を DB (users.token_invalid_before) に永続化する方式のため、
バックエンド再起動後も失効が維持される。

無効化のトリガ:
  - ユーザーの disabled 化
  - パスワード変更 (管理者による他者変更 / 自分自身の変更)
  - ユーザー削除前
"""

from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from models import User


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


async def invalidate_user_sessions(db: AsyncSession, user: User) -> None:
    """対象ユーザーの既存セッション (発行済み JWT) を全て失効させる。

    新しい基準時刻を記録するだけで、古いトークンは get_current_user 側の
    判定で拒否されるようになる。commit は呼び出し元のトランザクションに任せる。
    """
    user.token_invalid_before = utcnow()


def is_token_revoked(claims: dict, user: User) -> bool:
    """JWT クレームが失効基準時刻より前に発行されたものかを判定する。"""
    pivot = getattr(user, "token_invalid_before", None)
    if pivot is None:
        return False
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
