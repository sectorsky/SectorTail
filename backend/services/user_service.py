"""[今回追加] ユーザー管理共通サービス。

権限レベル (permission_level) に基づく編集可否判定、最後の管理者保護、
セッション失効など、将来の権限委譲 / 個別権限でも再利用できる共通判定を
API ルータから切り離して集約する。API 直接実行でも本サービス経由で
同じ制約が必ず効く。

権限モデル:
  - permission_level は 1..100 の整数。小さいほど強い。
  - admin (role == "admin") は permission_level に関係なく最上位の特権。
  - 非 admin は admin を編集 / 削除 / パスワード変更できない。
  - 自分より強い (小さい permission_level の) 相手は編集できない。
  - 同レベル相手の編集可否は ALLOW_SAME_LEVEL_EDIT で明文化 (今回の仕様: 許可)。
"""
import re

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from models import User

# ── 権限ポリシー定数 ────────────────────────────────────────────────
PERMISSION_MIN = 1
PERMISSION_MAX = 100
DEFAULT_USER_PERMISSION = 100   # 非 admin ユーザーの既定
ADMIN_PERMISSION = 1            # 既存 admin へのマイグレーション用
ALLOW_SAME_LEVEL_EDIT = True    # [明文化] 同レベルは自身以外も編集可能

# パスワード強度の最低限ルール (パターン化し i18n キーで理由を返す)
PASSWORD_MIN_LENGTH = 6
PASSWORD_MAX_LENGTH = 128
PASSWORD_COMMON_BLOCKLIST = {
    "password", "password1", "123456", "12345678", "qwerty", "letmein",
    "admin123", "iloveyou", "welcome", "abc123", "admin", "sectortail",
}


def effective_rank(user: User) -> int:
    """小さいほど強い権威ランク。admin は常に 0 (permission_level より上位)。"""
    if getattr(user, "role", "user") == "admin":
        return 0
    level = getattr(user, "permission_level", None)
    if level is None:
        level = DEFAULT_USER_PERMISSION
    return max(PERMISSION_MIN, min(PERMISSION_MAX, int(level)))


def is_admin(user: User) -> bool:
    return getattr(user, "role", "user") == "admin"


def can_edit(actor: User, target: User) -> bool:
    """actor が target の属性を編集できるか (削除・パスワード変更にも適用)。

    仕様:
      - 非 admin は admin を編集できない。
      - admin 同士は互いに編集可能 (最後の管理者保護は別関数で担保)。
      - 非 admin 同士は「自分より強い相手」は編集不可。
      - 同レベルは ALLOW_SAME_LEVEL_EDIT に従う (今回: 許可)。
    """
    if is_admin(actor):
        return True
    if is_admin(target):
        return False
    ar, tr = effective_rank(actor), effective_rank(target)
    if ar < tr:
        return True
    if ar > tr:
        return False
    return ALLOW_SAME_LEVEL_EDIT


async def count_admins(db: AsyncSession, only_active: bool = True) -> int:
    stmt = select(func.count()).select_from(User).where(User.role == "admin")
    if only_active:
        stmt = stmt.where(User.is_active.is_(True))
    return int((await db.execute(stmt)).scalar_one())


async def is_last_active_admin(db: AsyncSession, user: User) -> bool:
    """そのユーザーが「最後のアクティブな admin」か。"""
    if not is_admin(user) or not user.is_active:
        return False
    return await count_admins(db, only_active=True) <= 1


async def can_delete(actor: User, target: User, db: AsyncSession) -> tuple[bool, str | None]:
    """削除可否。i18n キー (または None) を返す。"""
    if target.id == actor.id:
        return False, "users.error_cannot_self_delete"
    if not can_edit(actor, target):
        return False, "users.error_cannot_edit_privileged"
    if await is_last_active_admin(db, target):
        return False, "users.error_last_admin"
    return True, None


async def can_disable(actor: User, target: User, db: AsyncSession) -> tuple[bool, str | None]:
    """無効化可否。自己無効化と最後の admin 消失を防ぐ。"""
    if target.id == actor.id:
        return False, "users.error_cannot_self_disable"
    if not can_edit(actor, target):
        return False, "users.error_cannot_edit_privileged"
    if await is_last_active_admin(db, target):
        return False, "users.error_last_admin"
    return True, None


def can_change_role(actor: User, target: User, new_role: str) -> tuple[bool, str | None]:
    """管理区分 (role) 変更可否。自己の admin 剥奪は禁止。"""
    if target.id == actor.id and is_admin(actor) and new_role != "admin":
        return False, "users.error_cannot_self_demote"
    if not can_edit(actor, target):
        return False, "users.error_cannot_edit_privileged"
    return True, None


def validate_permission_level(level: int) -> int | None:
    """permission_level の範囲検証。不正なら i18n キーを返す。"""
    if not isinstance(level, int) or isinstance(level, bool):
        return "users.error_invalid_permission"
    if level < PERMISSION_MIN or level > PERMISSION_MAX:
        return "users.error_invalid_permission"
    return None


def validate_password_strength(password: str) -> str | None:
    """パスワード強度の最低限検証。最初に違反した i18n キー (または None)。"""
    if len(password) < PASSWORD_MIN_LENGTH:
        return "users.error_password_too_short"
    if len(password) > PASSWORD_MAX_LENGTH:
        return "users.error_password_too_long"
    if password.lower() in PASSWORD_COMMON_BLOCKLIST:
        return "users.error_password_common"
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "users.error_password_weak"
    return None
