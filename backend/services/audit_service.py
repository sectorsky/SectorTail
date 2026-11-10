"""
EN: Centralized audit logging service recording operations to database and structured file logs.
JA: データベースおよび構造化ファイルログへ操作を記録する一元監査ログ記録サービス。
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

try:
    from fastapi import Request
except ImportError:
    Request = Any  # type: ignore[assignment,misc]

try:
    from sqlalchemy.ext.asyncio import AsyncSession
except ImportError:
    AsyncSession = Any  # type: ignore[assignment,misc]

try:
    from models import AuditLog, User
except ImportError:

    class AuditLog:  # type: ignore[no-redef]
        def __init__(self, **kwargs):
            for k, v in kwargs.items():
                setattr(self, k, v)

    User = Any  # type: ignore[assignment,misc]

try:
    from core.logging import get_logger as _get_logger
except ImportError:
    _get_logger = logging.getLogger

logger = _get_logger("audit.operations")

# ログへ出してはいけない値を示すキー名の断片 (小文字比較)。
_SENSITIVE_KEY_FRAGMENTS = (
    "password",
    "passwd",
    "token",
    "secret",
    "totp",
    "code",
    "credential",
)

_DETAIL_MAX_LEN = 1024


class AuditAction:
    """
    EN: Audit action name constants for system operations, authentication, and permission events.
    JA: システム操作、認証、および権限イベントの監査アクション名定数集。
    """

    # 認証
    LOGIN_SUCCESS = "login"  # 既存
    LOGOUT = "logout"  # 既存
    LOGIN_FAILED = "auth.login.failed"  # [今回追加] ログイン失敗
    LOGIN_MFA_FAILED = "auth.login.mfa_failed"  # [今回追加] MFA コード失敗
    REAUTH_SUCCESS = "auth.reauth.success"  # [今回追加] 再認証成功
    REAUTH_FAILED = "auth.reauth.failed"  # [今回追加] 再認証失敗

    # MFA
    MFA_ENABLE = "mfa.enable"  # [今回追加]
    MFA_DISABLE = "mfa.disable"  # [今回追加]
    MFA_POLICY_CHANGE = "mfa.policy_change"  # [今回追加] MFA 運用区分の変更
    MFA_FORCE_RESET = "mfa.force_reset"  # [今回追加] MFA の強制解除

    # ユーザー
    USER_CREATE = "user.create"  # 既存
    USER_UPDATE = "user.update"  # 既存
    USER_DELETE = "user.delete"  # 既存
    USER_DISABLE = "user.disable"  # [今回追加] 無効化
    USER_ENABLE = "user.enable"  # [今回追加] 再有効化
    USER_ROLE_CHANGE = "user.role_change"  # [今回追加] 基本区分の変更
    USER_PERMISSION_LEVEL_CHANGE = "user.permission_level.change"  # [今回追加]
    USER_ROLES_UPDATE = "user.roles.update"  # 既存 (ロール割り当て)
    USER_PASSWORD_RESET = "user.password_reset"  # 既存
    USER_PASSWORD_CHANGE = "user.password_change"  # 既存
    USER_GRANT_UPSERT = "user.permission_grant.upsert"  # 既存
    USER_GRANT_DELETE = "user.permission_grant.delete"  # 既存

    # ロール
    ROLE_CREATE = "role.create"  # 既存
    ROLE_UPDATE = "role.update"  # 既存
    ROLE_DELETE = "role.delete"  # 既存
    ROLE_SCOPE_UPDATE = "role.server_scope.update"  # 既存

    # グループ / 委任
    GROUP_CREATE = "group.create"
    GROUP_UPDATE = "group.update"
    GROUP_DELETE = "group.delete"
    GROUP_MEMBERS_UPDATE = "group.members.update"
    GROUP_ROLES_UPDATE = "group.roles.update"
    GROUP_GRANT_UPSERT = "group.permission_grant.upsert"
    GROUP_GRANT_DELETE = "group.permission_grant.delete"
    DELEGATION_CREATE = "delegation.create"
    DELEGATION_UPDATE = "delegation.update"
    DELEGATION_DELETE = "delegation.delete"

    # サーバー (既存はアンダースコア形式。互換のため維持)
    SERVER_CREATE = "server_create"
    SERVER_UPDATE = "server_update"
    SERVER_DELETE = "server_delete"
    SERVER_START = "server_start"
    SERVER_STOP = "server_stop"
    SERVER_RESTART = "server_restart"
    SERVER_FORCE_KILL = "server_force_kill"

    # セッション
    SESSION_REVOKE = "session.revoke"  # [今回追加] 個別失効
    SESSION_REVOKE_OTHERS = "session.revoke_others"  # [今回追加] 他端末一括失効
    SESSION_ADMIN_REVOKE = "session.admin_revoke"  # [今回追加] 管理者による他ユーザーセッション失効
    SESSION_INVALIDATE_ALL = "session.invalidate_all"  # [今回追加] 権限変更に伴う全失効

    # 期限付き権限 (システム記録: user_id=None)
    GRANT_EXPIRE = "grant.expire"  # [今回追加] 自動失効

    # [今回追加] サーバー間転送 (ファイル管理統合)。
    # 操作内容 (開始時) と実行結果 (完了/一部失敗/失敗) を証跡として記録する。
    TRANSFER_START = "transfer.start"  # 転送ジョブ開始
    TRANSFER_COMPLETED = "transfer.completed"  # 全件成功
    TRANSFER_PARTIAL = "transfer.partial"  # 一部失敗
    TRANSFER_FAILED = "transfer.failed"  # 全件失敗 / ジョブ異常終了

    # EN: Alert and incident management operations.
    # JA: アラートおよびインシデント管理操作。
    ALERT_RULE_CREATE = "alert.rule.create"  # ルール作成
    ALERT_RULE_UPDATE = "alert.rule.update"  # ルール編集
    ALERT_RULE_DELETE = "alert.rule.delete"  # ルール削除
    ALERT_RULE_TOGGLE = "alert.rule.toggle"  # ルール有効/無効切替
    ALERT_INCIDENT_UPDATE = "alert.incident.update"  # インシデント状態更新
    ALERT_ACTION_EXECUTE = "alert.action.execute"  # 承認済み自動対応の実行

    # システム更新 / ロールバック
    SYSTEM_UPDATE_START = "system.update.start"
    SYSTEM_UPDATE_COMPLETED = "system.update.completed"
    SYSTEM_UPDATE_FAILED = "system.update.failed"
    SYSTEM_ROLLBACK_START = "system.rollback.start"
    SYSTEM_ROLLBACK_COMPLETED = "system.rollback.completed"
    SYSTEM_ROLLBACK_FAILED = "system.rollback.failed"


# [今回追加] 高危険操作の通知対象となる監査アクション。
# これらが記録された場合は管理者へ通知センター経由で通知する。
HIGH_RISK_ACTIONS = frozenset(
    {
        AuditAction.USER_DELETE,
        AuditAction.USER_DISABLE,
        AuditAction.USER_ROLE_CHANGE,
        AuditAction.ROLE_DELETE,
        AuditAction.DELEGATION_CREATE,
        AuditAction.DELEGATION_UPDATE,
        AuditAction.DELEGATION_DELETE,
        AuditAction.SERVER_DELETE,
        AuditAction.SERVER_FORCE_KILL,
        AuditAction.LOGIN_FAILED,
        AuditAction.LOGIN_MFA_FAILED,
        AuditAction.REAUTH_FAILED,
        AuditAction.MFA_FORCE_RESET,
        # EN: Automated alert response execution (including reboots) treated as high-risk operation.
        # JA: 自動対応アクションの実行（再起動を含む）は高危険度操作として通知対象に含める。
        AuditAction.ALERT_ACTION_EXECUTE,
        AuditAction.SYSTEM_UPDATE_START,
        AuditAction.SYSTEM_UPDATE_COMPLETED,
        AuditAction.SYSTEM_UPDATE_FAILED,
        AuditAction.SYSTEM_ROLLBACK_START,
        AuditAction.SYSTEM_ROLLBACK_COMPLETED,
        AuditAction.SYSTEM_ROLLBACK_FAILED,
    }
)


def client_ip(request: Optional[Request]) -> str:
    """
    EN: Extract client IP address safely from request state or fallback safely.
    JA: リクエスト情報からクライアント IP を安全に取得する（リクエスト無指定時も安全に動作）。
    """
    if request is not None and request.client:
        return request.client.host or ""
    return ""


def _mask_value(value: Any) -> Any:
    """
    EN: Recursively traverse nested structures and mask sensitive credential fields with asterisks.
    JA: 入れ子のデータ構造を再帰的に走査し、機密キーの値をアスタリスクでマスクする。
    """
    if isinstance(value, dict):
        masked = {}
        for k, v in value.items():
            key_lower = str(k).lower()
            if any(frag in key_lower for frag in _SENSITIVE_KEY_FRAGMENTS):
                masked[k] = "***"
            else:
                masked[k] = _mask_value(v)
        return masked
    if isinstance(value, (list, tuple)):
        return [_mask_value(v) for v in value]
    return value


def sanitize_detail(detail: Any) -> str:
    """
    EN: Sanitize and serialize audit detail payload into safe JSON string with masked secrets.
    JA: 機密値を自動マスクし、監査ログ保存用の安全な JSON 文字列へシリアライズする。
    """
    if detail is None:
        return ""
    if isinstance(detail, str):
        return detail[:_DETAIL_MAX_LEN]
    try:
        return json.dumps(_mask_value(detail), ensure_ascii=False)[:_DETAIL_MAX_LEN]
    except Exception:  # noqa: BLE001
        return str(detail)[:_DETAIL_MAX_LEN]


def _one_line(value: str) -> str:
    """
    EN: Normalize newlines into spaces to ensure single-line structure in audit log files.
    JA: 改行コードを空白へ正規化し、監査ファイルログの1行構造を保証する。
    """
    return value.replace("\r\n", " ").replace("\r", " ").replace("\n", " ").strip()


def _resolve_audit_log_level(action: str) -> int:
    """
    EN: Resolve appropriate logging level according to audit action type.
    JA: 監査アクション種別に応じた適切なシステムログ出力レベルを解決する。
    """
    action_lower = (action or "").lower()
    if action_lower == AuditAction.TRANSFER_FAILED or action_lower.endswith((".error", "_error")):
        return logging.ERROR
    if any(token in action_lower for token in ("failed", "locked", "partial", "denied")):
        return logging.WARNING
    return logging.INFO


def _format_audit_log_line(
    *,
    action: str,
    actor: Optional[User],
    target: str,
    ip_address: str,
    server_id: Optional[str],
    detail: str,
) -> str:
    actor_name = getattr(actor, "username", None) if actor is not None else None
    actor_id = getattr(actor, "id", None) if actor is not None else None
    actor_label = (
        _one_line(str(actor_name))
        if actor_name
        else (f"user_id:{actor_id}" if actor_id is not None else "system")
    )
    parts = [
        f"action={_one_line(action)}",
        f"actor={actor_label}",
        f"target={_one_line(target) or '-'}",
        f"ip={_one_line(ip_address) or '-'}",
    ]
    if server_id:
        parts.append(f"server_id={_one_line(str(server_id))}")
    if detail:
        parts.append(f"detail={_one_line(detail)}")
    return "[AUDIT] " + " ".join(parts)


def record(
    db: AsyncSession,
    action: str,
    *,
    actor: Optional[User] = None,
    target: str = "",
    detail: Any = None,
    request: Optional[Request] = None,
    ip_address: Optional[str] = None,
    server_id: Optional[str] = None,
) -> AuditLog:
    """
    EN: Record single audit log event to database and structured log file.
    JA: データベースおよび構造化ログファイルへ監査ログを1件記録する。
    """
    safe_target = str(target or "")[:256]
    safe_detail = sanitize_detail(detail)
    safe_ip = (ip_address if ip_address is not None else client_ip(request))[:64]
    log_line = _format_audit_log_line(
        action=action,
        actor=actor,
        target=safe_target,
        ip_address=safe_ip,
        server_id=server_id,
        detail=safe_detail,
    )
    try:
        entry = AuditLog(
            user_id=actor.id if actor else None,
            action=action,
            target=safe_target,
            detail=safe_detail,
            ip_address=safe_ip,
            server_id=server_id,
        )
        db.add(entry)
    except Exception as exc:
        logger.error("%s db_error=%s", log_line, _one_line(str(exc)))
        raise

    logger.log(_resolve_audit_log_level(action), "%s", log_line)
    return entry
