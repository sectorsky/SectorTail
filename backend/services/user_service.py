# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: User management service providing permission hierarchy validation, protection rules, and credential checks.
JA: 権限階層バリデーション、保護ルール、および認証情報検証を提供するユーザー管理共通サービス。
"""

import re

from models import User
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

# ── 権限ポリシー定数 ────────────────────────────────────────────────
PERMISSION_MIN = 1
PERMISSION_MAX = 100
DEFAULT_USER_PERMISSION = 100  # 非 admin ユーザーの既定
ADMIN_PERMISSION = 1  # 既存 admin へのマイグレーション用
ALLOW_SAME_LEVEL_EDIT = False  # 同一レベルは自身を含め一切編集不可
# システム初期管理者 (自動作成される唯一のスーパーユーザー)。
# このユーザー名は database.create_default_admin が自動作成する。
SUPERUSER_USERNAME = "admin"

# パスワード強度の最低限ルール (パターン化し i18n キーで理由を返す)
PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 128
PASSWORD_COMMON_BLOCKLIST = {
    "password",
    "password1",
    "123456",
    "12345678",
    "qwerty",
    "letmein",
    "admin123",
    "iloveyou",
    "welcome",
    "abc123",
    "admin",
    "sectortail",
}


def effective_rank(user: User) -> int:
    """
    EN: Return numeric authority rank where lower value indicates higher privilege (admin is 0).
    JA: 権威ランク数値を返す（数値が小さいほど上位権限、admin は常に 0）。
    """
    if getattr(user, "role", "user") == "admin":
        return 0
    level = getattr(user, "permission_level", None)
    if level is None:
        level = DEFAULT_USER_PERMISSION
    return max(PERMISSION_MIN, min(PERMISSION_MAX, int(level)))


def is_admin(user: User) -> bool:
    return getattr(user, "role", "user") == "admin"


def is_superuser_admin(user: User) -> bool:
    """
    EN: Determine whether user is the system initial superuser administrator.
    JA: ユーザーがシステム初期作成のスーパーユーザー管理者であるかを判定する。
    """
    return getattr(user, "username", "") == SUPERUSER_USERNAME and is_admin(user)


def can_edit(actor: User, target: User) -> bool:
    """
    EN: Determine whether actor has permission to modify target user attributes.
    JA: 実行者が対象ユーザーの属性を編集可能であるかを判定する。
    """
    # 同一レベル (自分自身を含む) は一切編集不可。
    if target.id == actor.id:
        return False
    # 初期 admin (スーパーユーザー) は他の誰からも編集できない。
    if is_superuser_admin(target):
        return False
    if is_admin(actor):
        # 初期 admin が追加した別の admin ユーザーは編集可能。
        # 反対方向は上の is_superuser_admin(target) ガードで常に不可。
        # 追加 admin 同士 (どちらもスーパーユーザーでない) は相互編集不可。
        return is_superuser_admin(actor) or not is_admin(target)
    if is_admin(target):
        return False
    ar, tr = effective_rank(actor), effective_rank(target)
    if ar < tr:
        return True
    if ar > tr:
        return False
    return ALLOW_SAME_LEVEL_EDIT


def can_manage_lower_level(actor: User, target: User) -> bool:
    """
    EN: Check whether actor has strictly higher permission level than target.
    JA: 実行者の権限レベルが対象ユーザーより真に高いか（下位レベルか）を判定する。
    """
    if target.id == actor.id:
        return False
    # 初期 admin は MFA 運用区分変更 / 強制解除の対象にできない
    # (全ての権限を無条件に持つ特別ユーザー保護の一環)。
    if is_superuser_admin(target):
        return False
    # 初期 admin からは追加した別の admin も管理できる
    # (can_edit と同じ非対称ルール)。
    if is_superuser_admin(actor):
        return True
    return effective_rank(actor) < effective_rank(target)


async def count_admins(db: AsyncSession, only_active: bool = True) -> int:
    stmt = select(func.count()).select_from(User).where(User.role == "admin")
    if only_active:
        stmt = stmt.where(User.is_active.is_(True))
    return int((await db.execute(stmt)).scalar_one())


async def is_last_active_admin(db: AsyncSession, user: User) -> bool:
    """
    EN: Check whether specified user is the sole remaining active administrator.
    JA: 指定されたユーザーが最後のアクティブな管理者であるかを判定する。
    """
    if not is_admin(user) or not user.is_active:
        return False
    return await count_admins(db, only_active=True) <= 1


async def can_delete(actor: User, target: User, db: AsyncSession) -> tuple[bool, str | None]:
    """
    EN: Validate whether actor can delete target user, returning rejection reason key or None.
    JA: 実行者が対象ユーザーを削除可能か検証し、拒否理由 i18n キー（または None）を返す。
    """
    # EN: Superuser admin cannot be deleted; enforced centrally in the user service layer.
    # JA: 初期管理者（スーパーユーザー）の削除禁止をサービス層で一元的に強制する。
    if is_superuser_admin(target):
        return False, "users.error_cannot_delete_admin"
    if target.id == actor.id:
        return False, "users.error_cannot_self_delete"
    if not can_edit(actor, target):
        return False, "users.error_cannot_edit_privileged"
    if await is_last_active_admin(db, target):
        return False, "users.error_last_admin"
    return True, None


async def can_disable(actor: User, target: User, db: AsyncSession) -> tuple[bool, str | None]:
    """
    EN: Validate whether actor can disable target user, preventing self-disabling and last admin loss.
    JA: 実行者が対象ユーザーを無効化可能か検証し、自己無効化や最後の管理者の消失を防ぐ。
    """
    if target.id == actor.id:
        return False, "users.error_cannot_self_disable"
    if not can_edit(actor, target):
        return False, "users.error_cannot_edit_privileged"
    if await is_last_active_admin(db, target):
        return False, "users.error_last_admin"
    return True, None


def can_change_role(actor: User, target: User, new_role: str) -> tuple[bool, str | None]:
    """
    EN: Validate whether actor can change role of target user, preventing self-demotion.
    JA: 実行者が対象ユーザーのロールを変更可能か検証し、自身の管理者剥奪を防止する。
    """
    if target.id == actor.id and is_admin(actor) and new_role != "admin":
        return False, "users.error_cannot_self_demote"
    if new_role == "admin" and not is_admin(actor):
        return False, "auth.admin_required"
    if not can_edit(actor, target):
        return False, "users.error_cannot_edit_privileged"
    return True, None


def validate_permission_level(level: int) -> int | None:
    """
    EN: Validate that permission level is within permitted integer bounds [0, 100].
    JA: 権限レベルが許可範囲 [0, 100] 内の整数値であることを検証する。
    """
    if not isinstance(level, int) or isinstance(level, bool):
        return "users.error_invalid_permission"
    if level < PERMISSION_MIN or level > PERMISSION_MAX:
        return "users.error_invalid_permission"
    return None


def validate_password_strength(password: str) -> str | None:
    """
    EN: Validate password complexity against security policy requirements.
    JA: セキュリティポリシー要件に従ってパスワード強度を検証する。
    """
    if len(password) < PASSWORD_MIN_LENGTH:
        return "users.error_password_too_short"
    if len(password) > PASSWORD_MAX_LENGTH:
        return "users.error_password_too_long"
    if password.lower() in PASSWORD_COMMON_BLOCKLIST:
        return "users.error_password_common"
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "users.error_password_weak"
    return None


# EN: Accessible server scopes are managed strictly at the role level rather than per user.
# JA: アクセス可能なサーバースコープはユーザー個別ではなくロール単位でのみ管理する。
