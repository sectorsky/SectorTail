# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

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
    LOGIN_SUCCESS = "login"
    LOGOUT = "logout"
    LOGIN_FAILED = "auth.login.failed"
    LOGIN_MFA_FAILED = "auth.login.mfa_failed"
    REAUTH_SUCCESS = "auth.reauth.success"
    REAUTH_FAILED = "auth.reauth.failed"

    # MFA
    MFA_ENABLE = "mfa.enable"
    MFA_DISABLE = "mfa.disable"
    MFA_POLICY_CHANGE = "mfa.policy_change"
    MFA_FORCE_RESET = "mfa.force_reset"
    MFA_RECOVERY_USED = "mfa.recovery.used"
    MFA_RECOVERY_REGENERATE = "mfa.recovery.regenerate"

    # EN: Passkeys / WebAuthn and user login OIDC/OAuth2 SSO actions.
    # JA: Passkeys / WebAuthn およびユーザーログイン用 OIDC/OAuth2 SSO の監査アクション。
    PASSKEY_REGISTER = "passkey.register"
    PASSKEY_RENAME = "passkey.rename"
    PASSKEY_DELETE = "passkey.delete"
    PASSKEY_LOGIN_SUCCESS = "passkey.login.success"
    PASSKEY_LOGIN_FAILED = "passkey.login.failed"
    WEBAUTHN_SETTINGS_UPDATE = "webauthn.settings.update"
    SSO_PROVIDER_CREATE = "sso.provider.create"
    SSO_PROVIDER_UPDATE = "sso.provider.update"
    SSO_PROVIDER_DELETE = "sso.provider.delete"
    SSO_LINK = "sso.link"
    SSO_UNLINK = "sso.unlink"
    SSO_LOGIN_SUCCESS = "sso.login.success"
    SSO_LOGIN_FAILED = "sso.login.failed"
    SSO_JIT_PROVISION = "sso.jit_provision"

    # ユーザー
    USER_CREATE = "user.create"
    USER_UPDATE = "user.update"
    USER_DELETE = "user.delete"
    USER_DISABLE = "user.disable"
    USER_ENABLE = "user.enable"
    USER_ROLE_CHANGE = "user.role_change"
    USER_PERMISSION_LEVEL_CHANGE = "user.permission_level.change"
    USER_ROLES_UPDATE = "user.roles.update"
    USER_PASSWORD_RESET = "user.password_reset"
    USER_PASSWORD_CHANGE = "user.password_change"
    USER_GRANT_UPSERT = "user.permission_grant.upsert"
    USER_GRANT_DELETE = "user.permission_grant.delete"

    # ロール
    ROLE_CREATE = "role.create"
    ROLE_UPDATE = "role.update"
    ROLE_DELETE = "role.delete"
    ROLE_SCOPE_UPDATE = "role.server_scope.update"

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

    # サーバー (互換維持のためスネークケース形式)
    SERVER_CREATE = "server_create"
    SERVER_UPDATE = "server_update"
    SERVER_REORDER = "server_reorder"
    SERVER_GROUP_CREATE = "server_group_create"
    SERVER_GROUP_UPDATE = "server_group_update"
    SERVER_GROUP_DELETE = "server_group_delete"
    SERVER_GROUP_START = "server_group_start"
    SERVER_GROUP_STOP = "server_group_stop"
    SERVER_GROUP_RESTART = "server_group_restart"
    SERVER_DELETE = "server_delete"
    SERVER_START = "server_start"
    SERVER_STOP = "server_stop"
    SERVER_RESTART = "server_restart"
    SERVER_FORCE_KILL = "server_force_kill"
    SERVER_DOWNLOAD_CANCEL = "server_download_cancel"
    SERVER_CRASH_GUARD_OPEN = "server_crash_guard_open"
    SERVER_CRASH_GUARD_RESET = "server_crash_guard_reset"

    # セッション
    SESSION_REVOKE = "session.revoke"
    SESSION_REVOKE_OTHERS = "session.revoke_others"
    SESSION_ADMIN_REVOKE = "session.admin_revoke"
    SESSION_INVALIDATE_ALL = "session.invalidate_all"

    # 期限付き権限 (システム記録: user_id=None)
    GRANT_EXPIRE = "grant.expire"

    # EN: Cross-server file transfer lifecycle events recording initiation and final outcome.
    # JA: サーバー間ファイル転送ジョブの開始および最終結果（成功・一部失敗・全件失敗）の監査アクション。
    TRANSFER_START = "transfer.start"
    TRANSFER_COMPLETED = "transfer.completed"
    TRANSFER_PARTIAL = "transfer.partial"
    TRANSFER_FAILED = "transfer.failed"

    # EN: Alert and incident management operations.
    # JA: アラートおよびインシデント管理操作。
    ALERT_RULE_CREATE = "alert.rule.create"
    ALERT_RULE_UPDATE = "alert.rule.update"
    ALERT_RULE_DELETE = "alert.rule.delete"
    ALERT_RULE_TOGGLE = "alert.rule.toggle"

    # EN: Metrics event markers, player IP bans, file permissions, and world export/restore actions.
    # JA: メトリクスイベント記録・プレイヤーIP BAN・ファイル権限変更・ワールド出力および退避復元の監査アクション。
    METRICS_EVENT_CREATE = "metrics.event.create"
    METRICS_EVENT_DELETE = "metrics.event.delete"
    PLAYER_BAN_IP = "player.ban_ip"
    PLAYER_UNBAN_IP = "player.unban_ip"
    FILE_CHMOD = "file.chmod"
    WORLD_EXPORT = "world.export"
    WORLD_RESTORE_RESET_BACKUP = "world.restore_reset_backup"
    WORLD_RESET_RESERVED = "world.reset.reserved"
    WORLD_RESET_CANCELLED = "world.reset.cancelled"
    WORLD_RESET_COMPLETED = "world.reset.completed"
    WORLD_RESET_FAILED = "world.reset.failed"
    ALERT_INCIDENT_UPDATE = "alert.incident.update"
    ALERT_ACTION_EXECUTE = "alert.action.execute"
    ALERT_ACTION_APPROVE = "alert.action.approve"
    ALERT_ACTION_REJECT = "alert.action.reject"
    ALERT_CHANNEL_TEST = "alert.channel.test"

    # EN: System log settings management and host-trusted administrator emergency recovery.
    # JA: システムログ設定変更およびホスト操作権限による管理者緊急回復。
    ADMIN_LOGS_SETTINGS_UPDATE = "admin.logs.settings.update"
    ADMIN_EMERGENCY_RECOVERY = "admin.emergency_recovery"
    AUTH_RECOVERY_PASSWORD_EXPIRED = "auth.recovery_password.expired"

    # グローバル設定 / Discord 資格情報
    SETTINGS_UPDATE = "settings.update"
    DISCORD_CREDENTIAL_CREATE = "discord.credential.create"
    DISCORD_CREDENTIAL_UPDATE = "discord.credential.update"
    DISCORD_CREDENTIAL_DELETE = "discord.credential.delete"
    DISCORD_CREDENTIAL_TEST = "discord.credential.test"
    DISCORD_TEMPLATE_CREATE = "discord.template.create"
    DISCORD_TEMPLATE_UPDATE = "discord.template.update"
    DISCORD_TEMPLATE_DELETE = "discord.template.delete"

    # プレイヤー管理
    PLAYER_WHITELIST_ADD = "player.whitelist.add"
    PLAYER_WHITELIST_REMOVE = "player.whitelist.remove"
    PLAYER_BAN = "player.ban"
    PLAYER_UNBAN = "player.unban"
    PLAYER_OP = "player.op"
    PLAYER_DEOP = "player.deop"
    PLAYER_KICK = "player.kick"

    # オートメーション
    AUTOMATION_PROFILE_CREATE = "automation.profile.create"
    AUTOMATION_PROFILE_UPDATE = "automation.profile.update"
    AUTOMATION_PROFILE_DELETE = "automation.profile.delete"
    AUTOMATION_PROFILE_TOGGLE = "automation.profile.toggle"
    AUTOMATION_PROFILE_RUN = "automation.profile.run"
    AUTOMATION_PROFILE_DRY_RUN = "automation.profile.dry_run"

    # バックアップ / Mod
    BACKUP_PROFILE_CREATE = "backup.profile.create"
    BACKUP_PROFILE_UPDATE = "backup.profile.update"
    BACKUP_PROFILE_DELETE = "backup.profile.delete"
    BACKUP_RESTORE = "backup.restore"
    BACKUP_RESTORE_STATE_CLEAR = "backup.restore_state.clear"
    BACKUP_CONNECTION_DELETE = "backup.connection.delete"
    BACKUP_DELETE = "backup.delete"
    BACKUP_UPLOAD = "backup.upload"
    MOD_ENABLE = "mod.enable"
    MOD_DISABLE = "mod.disable"
    MOD_DELETE = "mod.delete"
    MOD_UPLOAD = "mod.upload"
    DATAPACK_UPLOAD = "datapack.upload"
    DATAPACK_ENABLE = "datapack.enable"
    DATAPACK_DISABLE = "datapack.disable"
    DATAPACK_DELETE = "datapack.delete"
    DATAPACK_INSTALL = "datapack.install"
    DATAPACK_APPLY_LIVE = "datapack.apply_live"

    # ファイル操作
    FILE_WRITE = "file.write"
    FILE_DELETE = "file.delete"
    FILE_RENAME = "file.rename"
    FILE_COPY = "file.copy"
    FILE_COMPRESS = "file.compress"
    FILE_EXTRACT = "file.extract"
    FILE_BATCH_DELETE = "file.batch_delete"

    # システム更新 / ロールバック
    SYSTEM_UPDATE_START = "system.update.start"
    SYSTEM_UPDATE_COMPLETED = "system.update.completed"
    SYSTEM_UPDATE_FAILED = "system.update.failed"
    SYSTEM_ROLLBACK_START = "system.rollback.start"
    SYSTEM_ROLLBACK_COMPLETED = "system.rollback.completed"
    SYSTEM_ROLLBACK_FAILED = "system.rollback.failed"

    # EN: Network port mapping and tunnel management audit actions.
    # JA: ネットワークポート開放および外部トンネル管理の監査アクション定数。
    NETWORK_SETTINGS_UPDATE = "network.settings.update"
    NETWORK_UPNP_SYNC = "network.upnp.sync"
    TUNNEL_BINARY_INSTALL = "network.tunnel.binary_install"
    TUNNEL_CREATE = "network.tunnel.create"
    TUNNEL_UPDATE = "network.tunnel.update"
    TUNNEL_DELETE = "network.tunnel.delete"
    TUNNEL_START = "network.tunnel.start"
    TUNNEL_STOP = "network.tunnel.stop"

    # EN: Notification cleanup audit actions for administrative deletions.
    # JA: 通知個別削除および終了済み通知一括クリアの監査アクション定数。
    NOTIFICATION_DELETE = "notification.delete"
    NOTIFICATION_CLEAR = "notification.clear"


# EN: High-risk audit actions triggering real-time security notifications to administrators.
# JA: 記録時に管理者へ通知センター経由でセキュリティ通知を送出する高危険操作アクション集合。
HIGH_RISK_ACTIONS = frozenset(
    {
        AuditAction.USER_DELETE,
        AuditAction.USER_DISABLE,
        AuditAction.USER_ROLE_CHANGE,
        AuditAction.ROLE_DELETE,
        AuditAction.DELEGATION_CREATE,
        AuditAction.DELEGATION_UPDATE,
        AuditAction.DELEGATION_DELETE,
        AuditAction.SESSION_INVALIDATE_ALL,
        AuditAction.SERVER_DELETE,
        AuditAction.SERVER_FORCE_KILL,
        AuditAction.LOGIN_FAILED,
        AuditAction.LOGIN_MFA_FAILED,
        AuditAction.REAUTH_FAILED,
        AuditAction.MFA_FORCE_RESET,
        AuditAction.ADMIN_EMERGENCY_RECOVERY,
        # EN: Automated alert response execution (including reboots) treated as high-risk operation.
        # JA: 自動対応アクションの実行（再起動を含む）は高危険度操作として通知対象に含める。
        AuditAction.ALERT_ACTION_EXECUTE,
        AuditAction.ALERT_ACTION_APPROVE,
        AuditAction.SYSTEM_UPDATE_START,
        AuditAction.SYSTEM_UPDATE_COMPLETED,
        AuditAction.SYSTEM_UPDATE_FAILED,
        AuditAction.SYSTEM_ROLLBACK_START,
        AuditAction.SYSTEM_ROLLBACK_COMPLETED,
        AuditAction.SYSTEM_ROLLBACK_FAILED,
        AuditAction.PASSKEY_DELETE,
        AuditAction.WEBAUTHN_SETTINGS_UPDATE,
        AuditAction.SSO_PROVIDER_CREATE,
        AuditAction.SSO_PROVIDER_UPDATE,
        AuditAction.SSO_PROVIDER_DELETE,
        AuditAction.SSO_LOGIN_FAILED,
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
        _one_line(str(actor_name)) if actor_name else (f"user_id:{actor_id}" if actor_id is not None else "system")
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
