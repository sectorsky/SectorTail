"""[第6回追加: 指示3 / 監査 F-42] プレイヤー識別情報の個人情報方針。

方針 (デフォルトは集計・匿名化を優先):
  - プレイヤー名は既定では永続化しない (メモリ内スナップショットのみ、
    services/player_presence.py)。プレイヤー分析 (同時接続 / ピーク / セッション) は
    プレイヤー数の時系列のみから算出し、個人を特定する情報を DB に保存しない。
  - ハッシュ化して保持する運用を選択する場合の要件を本モジュールに定数として定義する:
      POLICY_HASH_ALGORITHM = "sha256"  (復元不能な一方向ハッシュのみ許可)
      POLICY_SALT_BYTES       = 32      (256bit ランダムソルト。secrets 生成)
      POLICY_SALT_ROTATION_DAYS = 90    (ソルトは定期的にローテーションし、
                                         ローテーション時に過去のハッシュとの
                                         突き合わせを不可能にする)
      POLICY_RETENTION_DAYS   = 30      (ハッシュ化しても保持は最小限)
    これらは「将来ハッシュ保持を実装する場合の規約」であり、現行実装では
    プレイヤー名の DB 保存は行わない (デフォルト匿名化方針をコードで強制)。
  - ユーザー (管理者アカウント) の削除・匿名化要求、監査・保持期限、
    データエクスポートの実装を提供する (指示3 の実装部分)。

実装機能:
  - anonymize_user(): ユーザー削除要求に対し、監査証跡を壊さない範囲で
    表示名を匿名化し、アカウントを無効化・認証情報を失効させる (冪等)。
  - retention_policy_document(): 上記方針を UI / レポート / ドキュメントから
    参照するための機械可読な記述を返す (i18n キーと併用)。

OS 依存処理なし (標準ライブラリのみ。Windows / Ubuntu / Termux 共通)。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

# ── プレイヤー識別情報のハッシュ保持に関する規約 (現行は DB 保存しない) ──
POLICY_HASH_ALGORITHM = "sha256"
POLICY_SALT_BYTES = 32
POLICY_SALT_ROTATION_DAYS = 90
POLICY_RETENTION_DAYS = 30
POLICY_PLAYER_NAME_STORAGE = "memory_only"  # 既定: 永続化しない

# 匿名化後の表示名プレフィックス (実名・ユーザー名を残さない)
ANONYMIZED_DISPLAY_NAME = "deleted-user"


def retention_policy_document(lang: str = "ja_JP") -> Dict[str, Any]:
    """個人情報方針を機械可読な dict で返す (設定画面・ドキュメントの単一ソース)。

    UI では返り値の i18n キー経由で説明文を表示する。値 (日数・アルゴリズム) は
    ここで一元管理し、ドキュメントと実装が乖離しないようにする。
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
    """ユーザーの削除・匿名化要求を実行する (冪等)。

    - 表示名を匿名化し、アカウントを無効化する (論理削除)。
    - パスワードハッシュと MFA シークレットを消去し、全セッションを失効させる。
    - 監査ログ (AuditLog) は証跡として残す (user_id 外部キーは維持し、
      表示名だけを匿名化する。過去の操作履歴の追跡可能性を壊さないため)。
    - 既に匿名化済みの場合は何もしない (冪等)。

    戻り値: 実施した処理のサマリー (監査ログの detail に使用)。
    """
    from sqlalchemy import update

    from models import UserSession

    changed: Dict[str, Any] = {"user_id": user.id, "anonymized": False}
    if user.display_name == ANONYMIZED_DISPLAY_NAME and not user.is_active:
        return changed  # 冪等: 二重実行しても状態は変わらない

    user.display_name = ANONYMIZED_DISPLAY_NAME
    user.is_active = False
    user.hashed_password = ""          # 認証情報を消去 (ログイン不能化)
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
