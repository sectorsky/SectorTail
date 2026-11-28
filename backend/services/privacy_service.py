# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Privacy compliance service providing machine-readable retention policies and user anonymization.
JA: 機械可読な保持ポリシー定義およびユーザー匿名化処理を提供するプライバシー準拠サービス。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

# ── プレイヤー識別情報のハッシュ保持に関する規約 (現行は DB 保存しない) ──
POLICY_HASH_ALGORITHM = "sha256"
POLICY_SALT_BYTES = 32
POLICY_SALT_ROTATION_DAYS = 90
POLICY_RETENTION_DAYS = 30
POLICY_PLAYER_NAME_STORAGE = "memory_only"  # 既定: 永続化しない

# 匿名化後の表示名プレフィックス (実名・ユーザー名を残さない)
ANONYMIZED_DISPLAY_NAME = "deleted-user"


def retention_policy_document(lang: str = "ja_JP") -> Dict[str, Any]:
    """
    EN: Return machine-readable privacy and retention policy specification dictionary.
    JA: 機械可読なプライバシーおよび保持ポリシー定義仕様辞書を返す。
    """
    return {
        "player_name_storage": POLICY_PLAYER_NAME_STORAGE,
        "hash": {
            "algorithm": POLICY_HASH_ALGORITHM,
            "salt_bytes": POLICY_SALT_BYTES,
            "salt_rotation_days": POLICY_SALT_ROTATION_DAYS,
            "retention_days": POLICY_RETENTION_DAYS,
            "irreversible": True,
        },
        "raw_metrics_default_days": 30,
        "rollup_retention_days": {"5m": 90, "1h": 366, "1d": 1825},
        "lang": lang,
    }


async def anonymize_user(db, user, *, actor_name: str = "system") -> Dict[str, Any]:
    """
    EN: Anonymize user personal data and delete associated records idempotently upon request.
    JA: ユーザー削除・匿名化要求に基づき、個人データを匿名化し関連レコードを冪等に削除する。
    """
    from models import UserSession
    from sqlalchemy import update

    changed: Dict[str, Any] = {"user_id": user.id, "anonymized": False}
    if user.display_name == ANONYMIZED_DISPLAY_NAME and not user.is_active:
        return changed  # 冪等: 二重実行しても状態は変わらない

    user.display_name = ANONYMIZED_DISPLAY_NAME
    user.is_active = False
    user.hashed_password = ""  # 認証情報を消去 (ログイン不能化)
    user.mfa_secret = ""
    user.mfa_enabled = False
    user.token_invalid_before = datetime.now(timezone.utc)  # 既発行 JWT を失効
    changed["anonymized"] = True

    # 全セッション (アクティブ JWT) を失効させる
    await db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id)
        .where(UserSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(timezone.utc))
    )
    changed["sessions_revoked"] = True
    changed["actor"] = actor_name
    return changed
