# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Backup and restore management router.
JA: バックアップおよびリストア管理ルーター。

Provides endpoints for managing backup profiles, initiating asynchronous backups,
canceling in-progress backup jobs, listing backups across local and cloud storage,
validating backup integrity/existence, and performing full server restores.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import tempfile
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Any, Optional
from urllib.parse import urlparse

from core.config import settings
from core.csrf import is_allowed_origin
from core.dependencies import DbSession
from core.i18n_helper import _i18n_param
from core.security import require_permission, require_reauth, require_server_permission
from fastapi import APIRouter, BackgroundTasks, Body, Depends, File, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from models import Backup, BackupProfile, MinecraftServer, Notification, User
from schemas import BackupProfileCreate
from services import audit_service, backup_connections, backup_fetch, backup_service, download_ticket_service
from services.audit_service import AuditAction
from services.backup_archiver import calculate_hashes, resolve_recommended_backup_targets
from services.backup_destinations import (
    DESTINATION_TYPES,
    SUPPORTED_TYPE_SET,
    build_oauth_start,
    exchange_oauth_callback,
    find_target,
    parse_targets_raw,
    peek_oauth_tokens_ref,
    pop_oauth_tokens_ref,
    refresh_oauth,
    reorder_targets,
    store_oauth_tokens_ref,
)
from services.backup_direct import DIRECT_FORMATS, supports_direct
from services.backup_fetch import ArchiveSource
from services.backup_history import join_remote
from services.backup_progress import _SubReporter
from services.backup_records import LOCAL_HELD, STATUS_RUNNING, archive_file_name, has_local_file
from services.backup_restore import read_incomplete_restore
from services.backup_runtime import (
    decrypt_file_to,
    decrypt_profile_password,
    encrypt_profile_password,
    is_encrypted_backup_file,
)
from services.backup_scope import (
    backup_area_owner,
    endpoint_identity,
    ensure_local_target_usable,
    ensure_not_foreign_area,
    is_own_backup_area,
    is_recorded_local_copy,
    local_target_path,
)
from services.backup_space import InsufficientSpaceError, ensure_space, make_work_dir
from services.backup_state import (
    BackupCancelled,
    clear_cancel_event,
    get_cancel_event,
    get_lock,
    is_job_running,
    register_cancel_event,
    request_cancel,
)
from services.notification_service import NotificationService
from services.path_safety import UnsafePathError, validate_local_backup_path
from services.storage import ADAPTERS
from services.storage_service import StorageService
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)
router = APIRouter()


_MASK_PLACEHOLDER = "••••••••"

_SECRET_KEYS = {
    "password",
    "passphrase",
    "secret_access_key",
    "access_token",
    "refresh_token",
    "client_secret",
    "private_key",
    "host_key",
    "app_secret",
    "app_password",
    "token",
}

# EN: Locale-independent canonical identifier reserved for ungrouped backups.
# JA: 未所属バックアップグループ向けのロケール非依存固定内部キー。
OTHER_PROFILE_KEY = "__other__"
LEGACY_OTHER_PROFILE_NAMES = ("その他", "Other", "Otros", "其他", "기타")


def _build_ui_targets_json(
    storage_targets_raw: str | None,
    vault_providers: set[str] | frozenset[str] = frozenset(),
) -> str:
    try:
        targets = StorageService.normalize_targets(storage_targets_raw)
    except Exception:  # noqa: BLE001
        logger.exception("failed to normalize storage_targets for UI")
        return "[]"
    ui_view: list[dict[str, Any]] = []
    for t in targets:
        creds = dict(t.get("credentials") or {})
        masked_creds: dict[str, Any] = {}
        for key, value in creds.items():
            if key in _SECRET_KEYS and value:
                masked_creds[key] = _MASK_PLACEHOLDER
            else:
                masked_creds[key] = value
        saved_secret_keys = [key for key in _SECRET_KEYS if creds.get(key)]
        storage_type = str(t.get("storage_type") or "")
        has_client_secret = bool(creds.get("client_secret"))
        vault_configured = storage_type in vault_providers
        has_access_token = bool(creds.get("access_token"))
        has_refresh_token = bool(creds.get("refresh_token"))
        ui_auth_state = t.get("auth_state") or "not_configured"
        if storage_type in {"google_drive", "onedrive", "dropbox"}:
            if has_refresh_token and has_access_token:
                ui_auth_state = "authenticated"
            elif has_access_token and not has_refresh_token:
                exp = int(creds.get("expires_at") or 0)
                if exp and exp > 0:
                    import time as _t

                    if exp < int(_t.time()) - 5:
                        ui_auth_state = "expired"
                    else:
                        ui_auth_state = "authenticated"
                else:
                    ui_auth_state = "authenticated"
            elif has_client_secret or vault_configured:
                ui_auth_state = "configured"
            else:
                ui_auth_state = "not_configured"
        ui_view.append(
            {
                "id": t.get("id"),
                "name": t.get("name"),
                "storage_type": storage_type,
                "remote_path": t.get("remote_path", ""),
                "root_path_or_id": t.get("root_path_or_id") or t.get("remote_path", ""),
                "root_display_path": t.get("root_display_path", "") or "",
                "priority": int(t.get("priority", 1)),
                "is_enabled": bool(t.get("is_enabled", True)),
                "auth_state": ui_auth_state,
                "last_test_at": t.get("last_test_at"),
                "last_test_status": t.get("last_test_status", "unknown"),
                "last_test_message": t.get("last_test_message", ""),
                "credentials": masked_creds,
                "credentials_json": json.dumps(masked_creds, ensure_ascii=False),
                "_saved_secret_keys": saved_secret_keys,
                "has_client_secret": has_client_secret,
                "vault_configured": vault_configured,
                "has_access_token": has_access_token,
                "has_refresh_token": has_refresh_token,
                "expires_at": creds.get("expires_at") or None,
            }
        )
    return json.dumps(ui_view, ensure_ascii=False)


def _resolve_oauth_ref_in_creds(
    creds: dict[str, Any],
    user_id: str | None,
    *,
    consume: bool = False,
) -> dict[str, Any]:
    """
    EN: Resolve opaque oauth_token_ref handles into decrypted OAuth credentials server-side.
    JA: 不透明な oauth_token_ref ハンドルをサーバー側のメモリ金庫から復号済み OAuth 資格情報へ解決する。
    """
    resolved_creds = dict(creds)
    if "oauth_token_ref" not in resolved_creds:
        return resolved_creds
    token_ref = str(resolved_creds.pop("oauth_token_ref") or "").strip()
    if not token_ref:
        return resolved_creds
    if not user_id:
        raise HTTPException(400, detail="i18n:backup.destination.browserTokenExpired")
    tokens = pop_oauth_tokens_ref(token_ref, user_id) if consume else peek_oauth_tokens_ref(token_ref, user_id)
    if not tokens:
        raise HTTPException(400, detail="i18n:backup.destination.browserTokenExpired")
    for field in ("access_token", "refresh_token", "token_type", "expires_at", "scope", "client_id"):
        val = tokens.get(field)
        if val not in (None, ""):
            resolved_creds[field] = val
    return resolved_creds


def _ensure_secrets_stay_on_endpoint(
    previous: dict[str, Any],
    storage_type: str,
    incoming_creds: dict[str, Any],
) -> bool:
    """
    EN: Return whether saved secrets may be reused, and demand re-entry when a masked one would go to a new endpoint.
        Otherwise anyone who can edit a profile could send a hidden password to a host of their choice.
    JA: 保存済みの秘密情報を再利用できるかを返し、伏せ字のまま別の接続先へ送られる場合は再入力を求める。
        これがないと、プロファイルを編集できる利用者が、見えないパスワードを任意のホストへ送信できてしまう。
    """
    prev_creds = previous.get("credentials") or {}
    if not prev_creds:
        return False
    prev_type = str(previous.get("storage_type") or "")
    if endpoint_identity(prev_type, prev_creds) == endpoint_identity(storage_type, incoming_creds):
        return True
    if any(incoming_creds.get(key) == _MASK_PLACEHOLDER and prev_creds.get(key) for key in _SECRET_KEYS):
        raise HTTPException(400, detail="i18n:backup.destination.secretReentryRequired")
    return False


def _restore_masked_secrets(
    incoming_targets_raw: str | None,
    existing_targets_raw: str | None,
    *,
    user_id: str | None = None,
    consume_oauth_ref: bool = True,
) -> list[dict[str, Any]]:
    incoming_items = parse_targets_raw(incoming_targets_raw) if incoming_targets_raw else []
    existing_items = StorageService.normalize_targets(existing_targets_raw)
    existing_by_id: dict[str, dict[str, Any]] = {str(item.get("id")): item for item in existing_items if item.get("id")}

    merged: list[dict[str, Any]] = []
    for inc in incoming_items:
        if not isinstance(inc, dict):
            continue
        tid = str(inc.get("id") or "")
        inc_creds_raw = inc.get("credentials") or inc.get("credentials_json") or {}
        if isinstance(inc_creds_raw, str):
            try:
                inc_creds = json.loads(inc_creds_raw) if inc_creds_raw else {}
            except json.JSONDecodeError:
                inc_creds = {}
        elif isinstance(inc_creds_raw, dict):
            inc_creds = dict(inc_creds_raw)
        else:
            inc_creds = {}

        prev = existing_by_id.get(tid) or {}
        inc_type = str(inc.get("storage_type") or inc.get("type") or "s3")
        reusable = _ensure_secrets_stay_on_endpoint(prev, inc_type, inc_creds)
        prev_creds = dict(prev.get("credentials") or {}) if reusable else {}

        inc_creds = _resolve_oauth_ref_in_creds(inc_creds, user_id, consume=consume_oauth_ref)

        def _is_blanklike(value: Any) -> bool:
            return value is None or value == "" or value == _MASK_PLACEHOLDER

        final_creds: dict[str, Any] = {}
        for k, v in inc_creds.items():
            if k in _SECRET_KEYS and _is_blanklike(v):
                if k in prev_creds and prev_creds[k]:
                    final_creds[k] = prev_creds[k]
            else:
                final_creds[k] = v
        for k, v in prev_creds.items():
            if k not in final_creds and k in _SECRET_KEYS and v:
                final_creds[k] = v
        clean_inc = {
            k: v
            for k, v in inc.items()
            if not k.startswith("_")
            and k not in {"credentials_json", "has_client_secret", "has_access_token", "has_refresh_token"}
        }
        clean_inc["credentials"] = final_creds
        merged.append(clean_inc)
    return merged


def _rewrite_targets_for_save(
    incoming_raw: Any,
    existing_raw: str | None,
    *,
    user_id: str | None = None,
) -> str:
    if incoming_raw is None:
        return "[]"
    if isinstance(incoming_raw, str):
        incoming_str = incoming_raw.strip()
        if not incoming_str:
            return "[]"
    else:
        try:
            incoming_str = json.dumps(incoming_raw, ensure_ascii=False)
        except (TypeError, ValueError):
            return "[]"
    merged = _restore_masked_secrets(incoming_str, existing_raw, user_id=user_id, consume_oauth_ref=True)
    if not merged:
        return "[]"
    normalized = StorageService.normalize_targets(merged)
    return StorageService.to_storage_json(normalized)


def _profile_to_ui_dict(
    profile: BackupProfile,
    vault_providers: set[str] | frozenset[str] = frozenset(),
    dependents: dict[str, set[str]] | None = None,
) -> dict[str, Any]:
    # EN: Backups that exist only at a destination of this profile, for the questions asked before deleting it.
    # JA: この設定の保存先にしかないバックアップ。設定や保存先を消す前の確認で使う。
    counts = {
        str(target.get("id")): (dependents or {}).get(str(target.get("id")), set())
        for target in StorageService.normalize_targets(profile.storage_targets)
    }
    data: dict[str, Any] = {
        "id": profile.id,
        "server_id": profile.server_id,
        "name": profile.name,
        "is_other_profile": _is_other_profile_name(profile.name),
        "target_include": profile.target_include or "[]",
        "target_exclude": profile.target_exclude or "[]",
        "max_keep_count": profile.max_keep_count,
        "max_keep_bytes": profile.max_keep_bytes,
        "max_keep_days": profile.max_keep_days,
        "format": profile.format,
        "compression_mode": getattr(profile, "compression_mode", "preset"),
        "compression_preset": getattr(profile, "compression_preset", "medium"),
        "compression_level": getattr(profile, "compression_level", 6),
        "pre_tasks": profile.pre_tasks or "[]",
        "post_tasks": profile.post_tasks or "[]",
        "storage_path": profile.storage_path or "",
        "storage_targets": _build_ui_targets_json(profile.storage_targets, vault_providers=vault_providers),
        "retry_limit": getattr(profile, "retry_limit", 2),
        "storage_id": getattr(profile, "storage_id", None),
        "encryption_password": _MASK_PLACEHOLDER if getattr(profile, "encryption_password", "") else "",
        "has_encryption_password": bool(getattr(profile, "encryption_password", "")),
        "remote_retention_enabled": bool(getattr(profile, "remote_retention_enabled", True)),
        "keep_local": bool(profile.keep_local),
        "write_mode": profile.write_mode,
        "direct_server_mode": profile.direct_server_mode,
        "freeze_limit_minutes": profile.freeze_limit_minutes,
        "verify_readback": bool(profile.verify_readback),
        "external_only_count": len(set().union(*counts.values())),
        "external_only_by_target": {target_id: len(ids) for target_id, ids in counts.items() if ids},
        "created_at": _iso(profile.created_at),
    }
    return data


def _is_other_profile_name(name: str | None) -> bool:
    if not name:
        return False
    if name == OTHER_PROFILE_KEY:
        return True
    return name in LEGACY_OTHER_PROFILE_NAMES


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Profile CRUD
# ---------------------------------------------------------------------------
@router.get("/{server_id}/oauth-clients")
async def list_server_oauth_clients(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.create"))],  # noqa: F821
):
    """
    EN: Return global OAuth vault metadata (without secrets) for backup destination setup.
    JA: バックアップ保存先設定向けに、シークレットを含まない OAuth クライアント金庫メタデータ一覧を返す。
    """
    from services import oauth_client_store

    clients = await oauth_client_store.list_clients(db)
    return {"clients": clients}


@router.get("/{server_id}/recommended-targets")
async def get_recommended_targets(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.create"))],  # noqa: F821
):
    """
    EN: Resolve concrete existing recommended backup target paths for the specified server directory.
    JA: 指定サーバーディレクトリ内に実在する推奨バックアップ対象パス一覧を解決して返す。
    """
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="Server not found")
    targets = await asyncio.to_thread(resolve_recommended_backup_targets, server.directory or "")
    return {"targets": targets}


@router.get("/{server_id}/profiles")
async def list_profiles(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.read"))],  # noqa: F821
):
    from services import oauth_client_store

    result = await db.execute(
        select(BackupProfile).where(BackupProfile.server_id == server_id).order_by(BackupProfile.created_at.desc())
    )
    profiles = result.scalars().all()
    vault_clients = await oauth_client_store.list_clients(db)
    vault_providers = {
        str(c.get("provider") or "")
        for c in vault_clients
        if c.get("client_id") and c.get("has_client_secret")
    }
    dependents = await backup_connections.dependents_by_target(db, server_id)
    return [_profile_to_ui_dict(p, vault_providers=vault_providers, dependents=dependents) for p in profiles]


def _enforce_admin_command_tasks(current_user: User, data: dict[str, Any]) -> bool:
    """
    EN: Restrict shell command backup hooks to administrators and report whether any command hooks are configured.
    JA: シェルコマンド型バックアップフックを管理者に限定し、コマンドフックの有無を返す。
    """
    from services.backup_runtime import parse_tasks

    has_command = False
    for field in ("pre_tasks", "post_tasks"):
        for task in parse_tasks(data.get(field)):
            if task.get("type") == "command":
                has_command = True
                if getattr(current_user, "role", "user") != "admin":
                    raise HTTPException(403, detail="i18n:api.automation.script_admin_only")
    return has_command


def _validate_profile_storage_path(data: dict[str, Any]) -> None:
    raw_sp = str(data.get("storage_path") or "").strip()
    if not raw_sp:
        data["storage_path"] = ""
        return
    try:
        resolved = validate_local_backup_path(raw_sp)
    except UnsafePathError:
        raise HTTPException(400, detail="i18n:backup.error_local_path_not_allowed") from None
    data["storage_path"] = str(resolved)


def _validate_destinations(data: dict[str, Any]) -> None:
    """
    EN: Refuse settings that would save nothing anywhere, or that ask for direct writing where it is impossible.
    JA: どこにも保存されない設定と、直接書き込みができない組み合わせの設定を拒否する。
    """
    if data["keep_local"]:
        data["write_mode"] = "staged"
        return
    targets = [t for t in StorageService.normalize_targets(data.get("storage_targets")) if t.get("is_enabled")]
    if not targets:
        raise HTTPException(400, detail="i18n:backup.error_no_destination")
    if data["write_mode"] != "direct":
        return
    if data["format"] not in DIRECT_FORMATS:
        raise HTTPException(400, detail="i18n:backup.error_direct_format")
    if not any(supports_direct(str(target.get("storage_type") or "")) for target in targets):
        raise HTTPException(400, detail="i18n:backup.error_direct_no_destination")


def _is_admin(user: User) -> bool:
    return getattr(user, "role", "user") == "admin"


async def _authorize_local_path(
    db: AsyncSession,
    current_user: User,
    server_id: str,
    raw_path: str,
    *,
    previous_path: str = "",
) -> None:
    """
    EN: Allow non-admins to choose only this server's own backup area, and nobody to choose another server's.
        A path an administrator already configured may be kept as is.
    JA: 非管理者が指定できるのは自サーバーのバックアップ領域だけとし、他サーバーの領域は誰にも許可しない。
        管理者が設定済みのパスは、変更しない限りそのまま保持できる。
    """
    if not raw_path:
        return
    try:
        resolved = validate_local_backup_path(raw_path)
        await ensure_not_foreign_area(db, server_id, resolved)
    except UnsafePathError:
        raise HTTPException(400, detail="i18n:backup.error_local_path_not_allowed") from None
    if _is_admin(current_user) or raw_path == previous_path or is_own_backup_area(resolved, server_id):
        return
    raise HTTPException(403, detail="i18n:backup.error_local_path_admin_only")


async def _authorize_profile_paths(
    db: AsyncSession,
    current_user: User,
    server_id: str,
    data: dict[str, Any],
    existing: BackupProfile | None = None,
) -> None:
    """
    EN: Apply the local path policy to the storage path and every local target of a submitted profile.
    JA: 送信されたプロファイルの保存パスと、すべての local 保存先へローカルパスの方針を適用する。
    """
    previous_targets = StorageService.normalize_targets(existing.storage_targets) if existing is not None else []
    previous_paths = {str(t.get("id") or ""): local_target_path(t) for t in previous_targets}
    await _authorize_local_path(
        db,
        current_user,
        server_id,
        str(data.get("storage_path") or ""),
        previous_path=str(getattr(existing, "storage_path", "") or ""),
    )
    for target in StorageService.normalize_targets(data.get("storage_targets")):
        await _authorize_local_path(
            db,
            current_user,
            server_id,
            local_target_path(target),
            previous_path=previous_paths.get(str(target.get("id") or ""), ""),
        )


async def _authorize_direct_local_access(
    db: AsyncSession,
    current_user: User,
    server_id: str,
    target: dict[str, Any],
) -> None:
    """
    EN: Guard endpoints that list or write arbitrary names in a local target, which may be shared between servers.
    JA: 複数サーバーで共有され得る local 保存先に対し、任意名の一覧取得や書き込みを行う API を保護する。
    """
    if not _is_admin(current_user):
        await _authorize_local_path(db, current_user, server_id, local_target_path(target))


async def _authorize_adhoc_local_access(db: AsyncSession, current_user: User, target: dict[str, Any]) -> None:
    """
    EN: Limit unsaved local targets of non-admins to backup areas of servers they may create backups for.
    JA: 非管理者の未保存 local 保存先を、バックアップ作成権限を持つサーバーの領域に限定する。
    """
    raw_path = local_target_path(target)
    if _is_admin(current_user) or not raw_path:
        return
    from services import permission_service as perms

    try:
        owner = backup_area_owner(validate_local_backup_path(raw_path))
    except UnsafePathError:
        raise HTTPException(400, detail="i18n:backup.error_local_path_not_allowed") from None
    if owner is None or not await perms.user_has_server_permission(db, current_user, "server.backup.create", owner):
        raise HTTPException(403, detail="i18n:backup.error_local_path_admin_only")
    await _authorize_local_path(db, current_user, owner, raw_path)


def _safe_upload_filename(raw_name: Optional[str]) -> str:
    """
    EN: Validate uploaded filename rejecting directory components, traversal tokens, and control characters.
    JA: アップロードされたファイル名からディレクトリ要素・トラバーサル・制御文字を排除して検証する。
    """
    from services.path_safety import UnsafePathError, resolve_within

    cleaned = (raw_name or "").replace("\\", "/").strip()
    base = os.path.basename(cleaned).strip()
    if not base or base in (".", "..") or "\x00" in base or "/" in base or "\r" in base or "\n" in base:
        raise HTTPException(400, detail="i18n:api.files.invalid_path")
    try:
        resolve_within("/tmp", base)
    except UnsafePathError:
        raise HTTPException(400, detail="i18n:api.files.invalid_path") from None
    return base


@router.post("/{server_id}/profiles")
async def create_profile(
    *,
    server_id: str,
    payload: BackupProfileCreate,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.create"))],  # noqa: F821
    x_reauth_token: Annotated[Optional[str], Header(alias="X-Reauth-Token")] = None,
):
    data = payload.model_dump()
    if _enforce_admin_command_tasks(current_user, data):
        await require_reauth(current_user=current_user, x_reauth_token=x_reauth_token)
    _validate_profile_storage_path(data)
    await _authorize_profile_paths(db, current_user, server_id, data)
    raw_pw = data.get("encryption_password") or ""
    if raw_pw == _MASK_PLACEHOLDER or not raw_pw:
        data["encryption_password"] = ""
    else:
        data["encryption_password"] = encrypt_profile_password(raw_pw)
    _validate_destinations(data)
    data["storage_targets"] = _rewrite_targets_for_save(data.get("storage_targets"), None, user_id=current_user.id)
    profile = BackupProfile(server_id=server_id, **data)
    db.add(profile)
    await db.flush()
    audit_service.record(
        db,
        AuditAction.BACKUP_PROFILE_CREATE,
        actor=current_user,
        target=profile.name,
        detail={"profile_id": profile.id},
        server_id=server_id,
    )
    await db.commit()
    await db.refresh(profile)
    return _profile_to_ui_dict(profile)


@router.patch("/{server_id}/profiles/{profile_id}")
async def update_profile(
    *,
    server_id: str,
    profile_id: str,
    payload: BackupProfileCreate,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.create"))],  # noqa: F821
    x_reauth_token: Annotated[Optional[str], Header(alias="X-Reauth-Token")] = None,
):
    profile = await _get_profile(db, server_id, profile_id)
    data = payload.model_dump()
    if _enforce_admin_command_tasks(current_user, data):
        await require_reauth(current_user=current_user, x_reauth_token=x_reauth_token)
    _validate_profile_storage_path(data)
    await _authorize_profile_paths(db, current_user, server_id, data, existing=profile)
    raw_pw = data.get("encryption_password")
    if raw_pw == _MASK_PLACEHOLDER:
        data["encryption_password"] = getattr(profile, "encryption_password", "") or ""
    elif raw_pw:
        data["encryption_password"] = encrypt_profile_password(str(raw_pw))
    else:
        data["encryption_password"] = ""
    _validate_destinations(data)
    previous = StorageService.normalize_targets(profile.storage_targets)
    data["storage_targets"] = _rewrite_targets_for_save(
        data.get("storage_targets"),
        profile.storage_targets,
        user_id=current_user.id,
    )
    for key, value in data.items():
        setattr(profile, key, value)
    current = StorageService.normalize_targets(profile.storage_targets)
    await backup_connections.retain_replaced(db, server_id, previous, current)
    audit_service.record(
        db,
        AuditAction.BACKUP_PROFILE_UPDATE,
        actor=current_user,
        target=profile.name,
        detail={"profile_id": profile.id},
        server_id=server_id,
    )
    await db.commit()
    await db.refresh(profile)
    return _profile_to_ui_dict(profile)


@router.delete("/{server_id}/profiles/{profile_id}")
async def delete_profile(
    *,
    server_id: str,
    profile_id: str,
    purge_connections: Annotated[bool, Query(description="Forget the credentials even if backups depend on them")] = False,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.delete"))],  # noqa: F821
):
    """
    EN: Delete backup settings. Connections that backups without a local copy depend on are retained, unless the caller
        asks to forget them at once.
    JA: バックアップ設定を削除する。ローカルにないバックアップが依存する接続情報は保持する。呼び出し側が指定した場合は、
        接続情報もすぐに消す。
    """
    profile = await _get_profile(db, server_id, profile_id)
    profile_name = profile.name
    retained = 0
    if not purge_connections:
        retained = await backup_connections.retain(
            db, server_id, StorageService.normalize_targets(profile.storage_targets)
        )
    # EN: Saved backups outlive their settings, so detach them before the row they refer to disappears.
    # JA: 保存済みのバックアップは設定を消しても残すため、参照先の行が消える前に関連付けを外す。
    await db.execute(
        update(Backup)
        .where(Backup.profile_id == profile_id)
        .values(profile_id=None)
        .execution_options(synchronize_session=False)
    )
    await db.delete(profile)
    audit_service.record(
        db,
        AuditAction.BACKUP_PROFILE_DELETE,
        actor=current_user,
        target=profile_name,
        detail={"profile_id": profile_id, "retained_connections": retained, "purged": purge_connections},
        server_id=server_id,
    )
    await db.commit()
    return {"message": "Deleted", "retained_connections": retained}


@router.get("/{server_id}/connections")
async def list_retained_connections(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.read"))],  # noqa: F821
):
    """
    EN: List connections that no settings use any more but some backups still need, without their credentials.
    JA: どの設定からも外れたものの、バックアップのために保持している接続情報を、認証情報を除いて一覧にする。
    """
    dependents = await backup_connections.dependents_by_target(db, server_id)
    return {
        "connections": await backup_connections.list_retained(db, server_id),
        "external_only_count": len(set().union(*dependents.values())),
    }


@router.delete("/{server_id}/connections/{connection_id}")
async def delete_retained_connection(
    *,
    server_id: str,
    connection_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.delete"))],  # noqa: F821
):
    if not await backup_connections.purge(db, server_id, connection_id):
        raise HTTPException(404, detail="i18n:backup.destination.browserDestinationNotFound")
    audit_service.record(
        db,
        AuditAction.BACKUP_CONNECTION_DELETE,
        actor=current_user,
        target=connection_id,
        server_id=server_id,
    )
    await db.commit()
    return {"message": "Deleted"}


# ---------------------------------------------------------------------------
# Backup listing, restore, upload
# ---------------------------------------------------------------------------
@router.get("/{server_id}/list")
async def list_backups(
    *,
    server_id: str,
    check_existence: Annotated[bool, Query(description="外部保存先の実存チェックを並列実行する")] = False,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.read"))],  # noqa: F821
):
    """
    EN: List backups for a server, optionally verifying existence in external storage targets.
    JA: サーバーのバックアップ一覧を取得する（オプションで外部ストレージ上の実存を確認）。
    """
    items = await backup_service.list_backups(db, server_id, check_existence=check_existence)
    return {"backups": items}


async def _find_record(db: AsyncSession, server_id: str, backup_id: Any, path: str) -> Backup | None:
    """
    EN: Find a backup of this server by ID, or by its path when the caller has no ID.
    JA: このサーバーのバックアップを ID で探す。呼び出し側に ID がない場合は、パスで探す。
    """
    query = select(Backup).where(Backup.server_id == server_id)
    if backup_id:
        record = await db.scalar(query.where(Backup.id == str(backup_id)))
        if record is None:
            raise HTTPException(404, detail="i18n:backup.preview_source_missing")
        return record
    return await db.scalar(query.where(Backup.path == path).limit(1)) if path else None


def _local_archive(server_id: str, record: Backup | None, path: str) -> Path:
    """
    EN: Return the resolved local path of an archive. Unrecorded files must lie in this server's own backup folder.
    JA: アーカイブのローカルパスを解決して返す。記録のないファイルは、このサーバー専用のバックアップフォルダに限る。
    """
    if not path or Path(path).is_symlink():
        raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
    resolved = validate_local_backup_path(path)
    if record is None and not resolved.is_relative_to((Path(settings.BACKUP_DIR) / server_id).resolve()):
        raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
    return resolved


async def _authorize_folder_copy(
    db: AsyncSession, current_user: User, server_id: str, record: Backup | None, source: ArchiveSource
) -> None:
    """
    EN: Keep reads from a local folder inside its configured root and away from other servers' backups.
    JA: フォルダの保存先からの読み取りを、設定されたルートの中に限定し、他サーバーのバックアップから遠ざける。
    """
    target = source.target or {}
    if target.get("storage_type") != "local":
        return
    root_raw = local_target_path(target)
    path_raw = source.file_id.removeprefix("file://") or join_remote(root_raw, source.name)
    if any(raw and Path(raw).is_symlink() for raw in (root_raw, path_raw)):
        raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
    path = validate_local_backup_path(path_raw)
    await ensure_not_foreign_area(db, server_id, path)
    recorded = is_recorded_local_copy(record, str(target.get("id") or ""), path)
    if root_raw:
        root = validate_local_backup_path(root_raw)
        await ensure_not_foreign_area(db, server_id, root)
        # EN: A recorded copy stays readable after the folder of the destination was changed.
        # JA: 記録済みのコピーは、保存先のフォルダを変更した後も読める。
        if not recorded and not path.is_relative_to(root):
            raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
    # EN: A shared root also holds other servers' archives, so non-admins may open only copies recorded here.
    # JA: 共有ルートには他サーバーのアーカイブも置かれるため、非管理者には記録済みのコピーだけを許可する。
    if not _is_admin(current_user) and not recorded and not is_own_backup_area(path, server_id):
        raise UnsafePathError("i18n:backup.error_local_path_not_allowed")


async def _resolve_source(
    db: AsyncSession, current_user: User, server_id: str, body: dict[str, Any], record: Backup | None
) -> ArchiveSource:
    """
    EN: Turn the requested source into an archive this user may read. Local is the default.
    JA: リクエストで指定された取り出し元を、この利用者が読めるアーカイブに変換する。省略時はローカルとする。
    """
    raw = body.get("source")
    payload = raw if isinstance(raw, dict) else {}
    backup_path = str(record.path if record is not None else body.get("path") or "")
    if (payload.get("kind") or "local") == "local":
        path = _local_archive(server_id, record, str(payload.get("remote_path") or "") if record is None else backup_path)
        return ArchiveSource(name=path.name, path=str(path), backup_id=record.id if record is not None else "")
    target_id = str(payload.get("destination_id") or payload.get("target_id") or "")
    if not target_id:
        raise HTTPException(400, detail="destination_id is required for destination source")
    if record is None and not body.get("profile_id"):
        raise HTTPException(400, detail="profile is required for destination source")
    source = await backup_service.resolve_archive(
        db,
        server_id,
        record,
        target_id,
        file_name=str(payload.get("remote_filename") or ""),
        location=str(payload.get("remote_path") or ""),
    )
    if source is None:
        raise HTTPException(404, detail="i18n:backup.destination.browserDestinationNotFound")
    await _authorize_folder_copy(db, current_user, server_id, record, source)
    return source


@router.post("/{server_id}/check-source")
async def check_backup_source(
    *,
    server_id: str,
    body: Annotated[dict, Body()] = ...,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.read"))],  # noqa: F821
):
    """
    EN: Re-verify existence and accessibility of a specific backup restore source.
    JA: 指定されたリストア元バックアップの実存およびアクセス可能性を再確認する。
    """
    record = await _find_record(db, server_id, body.get("backup_id"), str(body.get("path") or ""))
    if body.get("profile_id"):
        await _get_profile(db, server_id, str(body["profile_id"]))
    try:
        source = await _resolve_source(db, current_user, server_id, body, record)
    except UnsafePathError:
        raise HTTPException(400, detail="i18n:backup.error_local_path_not_allowed") from None
    except HTTPException as exc:
        if exc.status_code == 404:
            return {"available": False, "unavailable_reason": "disconnected", "size_bytes": None}
        raise
    if source.is_remote:
        return await backup_service.check_copy(db, server_id, source)
    exists = os.path.isfile(source.path)
    return {
        "available": exists,
        "unavailable_reason": None if exists else "missing",
        "size_bytes": os.path.getsize(source.path) if exists else None,
    }


@router.post("/{server_id}/profiles/{profile_id}/run")
async def run_profile_backup(
    *,
    server_id: str,
    profile_id: str,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.create"))],  # noqa: F821
):
    server_result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    if server_result.scalar_one_or_none() is None:
        raise HTTPException(404, detail="Server not found")
    profile = await _get_profile(db, server_id, profile_id)
    notif = await NotificationService.create(
        db,
        type="backup",
        # ハードコード英語 ("Backup: ...") を i18n キー形式へ変更。
        title=f"i18n:backup.notif_title?profile={profile.name}",
        message="i18n:backup.notif.starting",
        server_id=server_id,
        user_id=current_user.id,
    )
    # EN: Record backup start in alert event correlation.
    # JA: バックアップ開始をアラートイベント相関へ記録する。
    try:
        from services import alert_events as _aev

        await _aev.emit_event(
            _aev.EVT_BACKUP_START,
            server_id=server_id,
            label=profile.name,
            detail={"notification_id": notif.id},
        )
    except Exception:  # noqa: BLE001
        pass

    register_cancel_event(notif.id)

    async def _run() -> None:
        from database import AsyncSessionLocal
        from models import BackupProfile as ProfileModel
        from models import MinecraftServer as ServerModel

        async with AsyncSessionLocal() as session:
            profile_row = await session.execute(select(ProfileModel).where(ProfileModel.id == profile_id))
            server_row = await session.execute(select(ServerModel).where(ServerModel.id == server_id))
            fresh_profile = profile_row.scalar_one_or_none()
            fresh_server = server_row.scalar_one_or_none()
            if fresh_profile and fresh_server:
                await backup_service.execute_profile_backup(session, fresh_profile, fresh_server, notif.id)
            else:
                await NotificationService.update(
                    session,
                    notif.id,
                    status="failed",
                    message="i18n:backup.notif.failed?error=profile-or-server-not-found",
                )

    background_tasks.add_task(_run)
    return {"message": "Backup started", "notification_id": notif.id}


@router.post("/{server_id}/jobs/{notif_id}/cancel")
async def cancel_backup_job(
    *,
    server_id: str,
    notif_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.create"))],  # noqa: F821
):
    notif_row = await db.execute(
        select(Notification).where(
            Notification.id == notif_id,
            Notification.server_id == server_id,
            Notification.type.in_(("backup", "restore")),
        )
    )
    notif = notif_row.scalar_one_or_none()
    if notif is None:
        raise HTTPException(
            status_code=404,
            detail="i18n:notifications.cancel_failed_unknown_job",
        )

    if notif.status in ("success", "failed", "cancelled"):
        raise HTTPException(
            status_code=409,
            detail="i18n:notifications.cancel_failed_already_done",
        )

    if notif.type == "restore" and get_cancel_event(notif_id) is None:
        # EN: The files are being replaced already; stopping halfway would leave the server broken.
        # JA: すでにファイルの置き換えが始まっており、途中で止めるとサーバーが壊れた状態になる。
        raise HTTPException(409, detail="i18n:backup.error_restore_too_late_to_cancel")

    accepted = request_cancel(notif_id)
    if not accepted:
        raise HTTPException(
            status_code=409,
            detail="i18n:notifications.cancel_failed_unknown_job",
        )

    if notif.status != "cancelling":
        await NotificationService.update(
            db,
            notif_id,
            status="cancelling",
            message="i18n:backup.notif.cancelling",
        )

    return {
        "message": "cancellation requested",
        "notification_id": notif_id,
        "job_running": is_job_running(notif_id),
    }


# ---------------------------------------------------------------------------
# Preview / restore / server status
# ---------------------------------------------------------------------------
@router.get("/{server_id}/server-status")
async def get_server_status(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.read"))],  # noqa: F821
):
    server = await db.get(MinecraftServer, server_id)
    marker = read_incomplete_restore(server) if server is not None else {}
    # EN: The mark is also set while a restore is replacing files, which is not a problem to report.
    # JA: 印は復元がファイルを置き換えている間も付くが、その状態は問題として知らせない。
    interrupted = bool(marker) and not get_lock(server_id).locked()
    return {
        **await backup_service.check_server_running(server_id),
        "incomplete_restore": {"name": marker.get("name", ""), "backup_id": marker.get("backup_id", "")}
        if interrupted
        else None,
    }


async def _profile_of(
    db: AsyncSession, server_id: str, body: dict[str, Any], record: Backup | None
) -> BackupProfile | None:
    if body.get("profile_id"):
        return await _get_profile(db, server_id, str(body["profile_id"]))
    if record is None or not record.profile_id:
        return None
    return await db.scalar(
        select(BackupProfile).where(BackupProfile.id == record.profile_id, BackupProfile.server_id == server_id)
    )


@router.post("/{server_id}/preview")
async def preview_backup(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.read"))],  # noqa: F821
):
    """
    EN: Preview contents and metadata of an archive before initiating restore.
    JA: リストア実行前にアーカイブ内のファイル構成とメタデータをプレビューする。
    """
    record = await _find_record(db, server_id, body.get("backup_id"), str(body.get("path") or ""))
    profile = await _profile_of(db, server_id, body, record)
    try:
        source = await _resolve_source(db, current_user, server_id, body, record)
        if source.target is not None:
            await StorageService.ensure_oauth_credentials(source.target, db=db, refresh_if_expired=True)
            await backup_connections.save_refreshed_tokens(db, server_id, [source.target])
        return await backup_service.preview_backup(
            record.path if record is not None else str(body.get("path") or ""),
            server_id=server_id,
            source=source,
            decryption_password=body.get("password") or body.get("decryption_password"),
            profile=profile,
        )
    except UnsafePathError as exc:
        raise HTTPException(400, detail="i18n:backup.error_local_path_not_allowed") from exc
    except FileNotFoundError as exc:
        raise HTTPException(
            404,
            detail="i18n:backup.preview_source_missing",
        ) from exc
    except PermissionError as exc:
        raise HTTPException(400, detail="i18n:backup.preview_source_unauthorized") from exc
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        # 取得段階でのエラー (network / 認証) は一律 i18n key で返し、UI 側で切り分け。
        msg = str(exc).lower()
        if "401" in msg or "unauthor" in msg or "access_token" in msg:
            raise HTTPException(
                400,
                detail="i18n:backup.preview_source_unauthorized",
            ) from exc
        if "404" in msg or "not_found" in msg or "no such" in msg:
            raise HTTPException(
                404,
                detail="i18n:backup.preview_source_missing",
            ) from exc
        raise HTTPException(
            500,
            detail="i18n:backup.preview_source_error",
        ) from exc


@router.post("/{server_id}/restore")
async def restore_backup(
    *,
    server_id: str,
    body: dict,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.restore"))],  # noqa: F821
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="Server not found")
    record = await _find_record(db, server_id, body.get("backup_id"), str(body.get("path") or ""))
    backup_path = str(record.path if record is not None else body.get("path") or "")
    if record is not None and record.status == STATUS_RUNNING:
        raise HTTPException(409, detail="i18n:backup.error_backup_in_progress")
    options = dict(body.get("options") or {})
    if "create_safety_backup" in body and "create_safety_backup" not in options:
        options["create_safety_backup"] = bool(body.get("create_safety_backup"))
    profile = await _profile_of(db, server_id, body, record)
    try:
        source = await _resolve_source(db, current_user, server_id, body, record)
    except UnsafePathError:
        raise HTTPException(400, detail="i18n:backup.error_local_path_not_allowed") from None
    if source.target is not None:
        await StorageService.ensure_oauth_credentials(source.target, db=db, refresh_if_expired=True)
        await backup_connections.save_refreshed_tokens(db, server_id, [source.target])
    options["decryption_password"] = options.get("decryption_password") or body.get("password") or ""
    options["_profile"] = profile
    options["source"] = source
    options["protect_launch_files"] = not _is_admin(current_user)

    notif = await NotificationService.create(
        db,
        type="restore",
        # ハードコード英語 ("Restore: ...") を i18n キー形式へ変更。
        title=(
            f"i18n:backup.notif_restore_title?name={_i18n_param(source.name)}"
        ),
        message="i18n:backup.notif.restore_starting",
        server_id=server_id,
        user_id=current_user.id,
    )
    # EN: Record restore start in alert event correlation.
    # JA: リストア開始をアラートイベント相関へ記録する。
    try:
        import os as _os

        from services import alert_events as _aev

        await _aev.emit_event(
            _aev.EVT_RESTORE_START,
            server_id=server_id,
            label=_os.path.basename(backup_path),
            detail={"notification_id": notif.id},
        )
    except Exception:  # noqa: BLE001
        pass

    async def _run() -> None:
        from database import AsyncSessionLocal

        async with AsyncSessionLocal() as session:
            result_data = await backup_service.restore_backup(
                server_id,
                server.directory,
                backup_path,
                notif.id,
                options,
            )
            if result_data.get("success"):
                safety_id = result_data.get("safety_backup_id")
                if safety_id and options.get("discard_safety_copy"):
                    await _discard_safety_copy(session, server_id, str(safety_id))
                skipped = int(result_data.get("skipped_launch_files") or 0)
                await NotificationService.update(
                    session,
                    notif.id,
                    progress=100,
                    status="success",
                    message=(
                        f"i18n:backup.notif.restore_completed_launch_skipped?count={skipped}"
                        if skipped
                        else "i18n:backup.notif.restore_completed"
                    ),
                )

    audit_service.record(
        db,
        AuditAction.BACKUP_RESTORE,
        actor=current_user,
        target=os.path.basename(backup_path),
        detail={"notification_id": notif.id, "source_kind": "destination" if source.is_remote else "local"},
        server_id=server_id,
    )
    await db.commit()
    background_tasks.add_task(_run)
    return {
        "message": "Restore started",
        "notification_id": notif.id,
        "source": {
            "kind": "destination" if source.target is not None else "local",
            "storage_type": source.target.get("storage_type") if source.target is not None else "local",
        },
    }


async def _discard_safety_copy(db: AsyncSession, server_id: str, backup_id: str) -> None:
    record = await db.get(Backup, backup_id)
    if record is not None and record.server_id == server_id:
        await backup_service.delete_backup(db, record, record.path, server_id=server_id, delete_remote=True)


@router.post("/{server_id}/restore-plan")
async def plan_backup_restore(
    *,
    server_id: str,
    body: Annotated[dict, Body()] = ...,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.restore"))],  # noqa: F821
):
    """
    EN: Tell how a restore would work before it starts: fetched first, straight from the destination, or not at all.
    JA: 復元を始める前に、その方式を返す。先に取得する、保存先から直接戻す、実行できない、のいずれかになる。
    """
    record = await _find_record(db, server_id, body.get("backup_id"), str(body.get("path") or ""))
    try:
        source = await _resolve_source(db, current_user, server_id, body, record)
    except UnsafePathError:
        raise HTTPException(400, detail="i18n:backup.error_local_path_not_allowed") from None
    return await backup_service.plan_restore(server_id, source)


@router.delete("/{server_id}/restore-state")
async def clear_incomplete_restore(
    *,
    server_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.restore"))],  # noqa: F821
):
    """
    EN: Allow the server to start although a restore was cut short, for when the archive can no longer be reached.
    JA: 復元が途中で止まったサーバーの起動を許可する。アーカイブにもう届かず、復元をやり直せない場合に使う。
    """
    server = await db.get(MinecraftServer, server_id)
    if server is None:
        raise HTTPException(404, detail="Server not found")
    if get_lock(server_id).locked():
        raise HTTPException(409, detail="i18n:backup.error_backup_in_progress")
    server.incomplete_restore_json = ""
    audit_service.record(
        db, AuditAction.BACKUP_RESTORE_STATE_CLEAR, actor=current_user, target=server.name, server_id=server_id
    )
    await db.commit()
    return {"message": "Cleared"}


def _start_fetch(server_id: str, source: ArchiveSource, notif_id: str) -> Callable[[], Awaitable[None]]:
    async def _run() -> None:
        reporter = _SubReporter(None, notif_id, base=0, span=100, label_key="backup.sub.restore_fetching")
        reporter.start()
        status, message = "success", "i18n:backup.notif.fetch_done"
        try:
            await backup_fetch.fetch(server_id, source, reporter.emit)
        except BackupCancelled:
            status, message = "cancelled", "i18n:backup.notif.cancelled"
        except Exception as exc:  # noqa: BLE001
            logger.warning("Fetching backup %s failed: %s", source.name, str(exc))
            status, message = "failed", f"i18n:backup.notif.restore_fetch_failed?error={_i18n_param(str(exc))}"
        finally:
            await reporter.settle()
            clear_cancel_event(notif_id)
        progress = 100 if status == "success" else None
        await NotificationService.update(None, notif_id, status=status, message=message, progress=progress, clear_sub=True)

    return _run


@router.post("/{server_id}/fetch")
async def fetch_backup(
    *,
    server_id: str,
    body: Annotated[dict, Body()] = ...,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.read"))],  # noqa: F821
):
    """
    EN: Bring a remote archive into a temporary local file in the background, for listing or downloading it.
    JA: 中身の表示やダウンロードのために、リモートのアーカイブを一時的なローカルのファイルへバックグラウンドで取得する。
    """
    record = await _find_record(db, server_id, body.get("backup_id"), str(body.get("path") or ""))
    try:
        source = await _resolve_source(db, current_user, server_id, body, record)
    except UnsafePathError:
        raise HTTPException(400, detail="i18n:backup.error_local_path_not_allowed") from None
    if not source.is_remote:
        raise HTTPException(400, detail="i18n:backup.error_fetch_not_needed")
    state = backup_fetch.fetch_state(server_id, source)
    if state["state"] in {"ready", "running"}:
        return state
    try:
        await asyncio.to_thread(ensure_space, Path(settings.BACKUP_DIR), source.size)
    except InsufficientSpaceError as exc:
        raise HTTPException(507, detail=str(exc)) from exc
    notif = await NotificationService.create(
        db,
        type="restore",
        title=f"i18n:backup.notif_fetch_title?name={_i18n_param(source.name)}",
        message=f"i18n:backup.notif.restore_fetching?type={_i18n_param((source.target or {}).get('name') or '')}"
        f"&name={_i18n_param(source.name)}",
        server_id=server_id,
        user_id=current_user.id,
    )
    register_cancel_event(notif.id)
    background_tasks.add_task(_start_fetch(server_id, source, notif.id))
    return {**state, "state": "running", "notification_id": notif.id}


@router.post("/{server_id}/fetch-state")
async def get_fetch_state(
    *,
    server_id: str,
    body: Annotated[dict, Body()] = ...,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.read"))],  # noqa: F821
):
    record = await _find_record(db, server_id, body.get("backup_id"), str(body.get("path") or ""))
    try:
        return backup_fetch.fetch_state(server_id, await _resolve_source(db, current_user, server_id, body, record))
    except UnsafePathError:
        raise HTTPException(400, detail="i18n:backup.error_local_path_not_allowed") from None


async def _held_backup(db: AsyncSession, server_id: str, backup_id: str) -> Backup:
    record = await _find_record(db, server_id, backup_id, "")
    if record is None or record.local_state != LOCAL_HELD or record.status == STATUS_RUNNING:
        raise HTTPException(409, detail="i18n:backup.error_not_held")
    return record


@router.post("/{server_id}/held/{backup_id}/resend")
async def resend_held(
    *,
    server_id: str,
    backup_id: str,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.create"))],  # noqa: F821
):
    """
    EN: Send a backup that is held locally to the destinations of its settings again.
    JA: ローカルに一時保管しているバックアップを、設定中の保存先へもう一度送る。
    """
    record = await _held_backup(db, server_id, backup_id)
    if not record.profile_id:
        raise HTTPException(409, detail="i18n:backup.error_held_without_profile")
    notif = await NotificationService.create(
        db,
        type="backup",
        title=f"i18n:backup.notif_resend_title?name={_i18n_param(record.name)}",
        message="i18n:backup.notif.starting",
        server_id=server_id,
        user_id=current_user.id,
    )
    register_cancel_event(notif.id)

    async def _run() -> None:
        from database import AsyncSessionLocal
        from services.backup_runtime import resend_held_backup

        async with AsyncSessionLocal() as session:
            fresh = await session.get(Backup, backup_id)
            server = await session.get(MinecraftServer, server_id)
            profile = await session.get(BackupProfile, fresh.profile_id) if fresh and fresh.profile_id else None
            if fresh is None or server is None or profile is None:
                error = _i18n_param("i18n:backup.error_not_held")
                await NotificationService.update(
                    session, notif.id, status="failed", message=f"i18n:backup.notif.failed?error={error}"
                )
                return
            await resend_held_backup(session, fresh, profile, server, notif.id)

    background_tasks.add_task(_run)
    return {"message": "Sending again", "notification_id": notif.id}


@router.delete("/{server_id}/held/{backup_id}")
async def discard_held_backup(
    *,
    server_id: str,
    backup_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.delete"))],  # noqa: F821
):
    from services.backup_recovery import discard_held

    record = await _held_backup(db, server_id, backup_id)
    if get_lock(server_id).locked():
        raise HTTPException(409, detail="i18n:backup.error_backup_in_progress")
    audit_service.record(
        db,
        AuditAction.BACKUP_DELETE,
        actor=current_user,
        target=archive_file_name(record),
        detail={"held": True},
        server_id=server_id,
    )
    await discard_held(db, record)
    return {"message": "Discarded"}


@router.delete("/{server_id}/delete")
async def delete_backup_endpoint(
    *,
    server_id: str,
    body: dict,
    db: DbSession,
    delete_remote: Annotated[Optional[bool], Query()] = None,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.delete"))],  # noqa: F821
):
    """
    EN: Delete a backup. When a remote copy could not be deleted, the answer names the places in "remaining" and the
        backup stays listed; repeating the request without delete_remote removes it from the history only.
    JA: バックアップを削除する。リモートのコピーを削除できなかった場合は "remaining" に保存先の名前を返し、一覧に残す。
        delete_remote を付けずにもう一度要求すると、履歴からだけ外れる。
    """
    effective_delete_remote = bool(delete_remote) if delete_remote is not None else bool(body.get("delete_remote", False))
    record = await _find_record(db, server_id, body.get("backup_id"), str(body.get("path") or ""))
    target_path = str(record.path if record is not None else body.get("path") or "")
    if record is not None and record.status == STATUS_RUNNING:
        raise HTTPException(409, detail="i18n:backup.error_backup_in_progress")
    try:
        outcome = await backup_service.delete_backup(
            db, record, target_path, server_id=server_id, delete_remote=effective_delete_remote
        )
    except UnsafePathError:
        raise HTTPException(400, detail="i18n:backup.error_local_path_not_allowed") from None
    if outcome.success:
        audit_service.record(
            db,
            AuditAction.BACKUP_DELETE,
            actor=current_user,
            target=os.path.basename(target_path),
            detail={"delete_remote": effective_delete_remote},
            server_id=server_id,
        )
        await db.commit()
    return {"success": outcome.success, "remaining": outcome.remaining}


# ---------------------------------------------------------------------------
# 「ローカルから追加」アップロードを履歴に登録する。
# ---------------------------------------------------------------------------
async def _ensure_other_profile(db: AsyncSession, server_id: str) -> BackupProfile:
    result = await db.execute(
        select(BackupProfile).where(
            BackupProfile.server_id == server_id,
            BackupProfile.name == OTHER_PROFILE_KEY,
        )
    )
    profile = result.scalar_one_or_none()
    if profile:
        return profile

    for legacy_name in LEGACY_OTHER_PROFILE_NAMES:
        legacy_result = await db.execute(
            select(BackupProfile).where(
                BackupProfile.server_id == server_id,
                BackupProfile.name == legacy_name,
            )
        )
        legacy_profile = legacy_result.scalar_one_or_none()
        if legacy_profile:
            return legacy_profile

    profile = BackupProfile(
        server_id=server_id,
        name=OTHER_PROFILE_KEY,
        target_include="[]",
        target_exclude="[]",
        max_keep_count=0,
        max_keep_bytes=0,
        max_keep_days=0,
        format="zip",
        compression_mode="preset",
        compression_preset="medium",
        compression_level=6,
        pre_tasks="[]",
        post_tasks="[]",
        storage_path="",
        storage_targets="[]",
        retry_limit=0,
        encryption_password="",
    )
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    return profile


def _strip_enc_suffix(filename: str) -> str:
    if filename.lower().endswith(".enc"):
        return filename[:-4]
    return filename


def _detect_format_from_filename(filename: str) -> str:
    name = _strip_enc_suffix(filename).lower()
    if name.endswith(".tar.gz") or name.endswith(".tgz"):
        return "tar.gz"
    if name.endswith(".7z"):
        return "7z"
    return "zip"


def _strip_archive_ext(filename: str) -> str:
    name = _strip_enc_suffix(filename)
    for ext in (".tar.gz", ".tgz", ".7z", ".zip"):
        if name.lower().endswith(ext):
            return name[: -len(ext)]
    return name


async def _match_profile_for_filename(db: AsyncSession, server_id: str, filename: str) -> BackupProfile | None:
    base = _strip_archive_ext(filename)
    result = await db.execute(select(BackupProfile).where(BackupProfile.server_id == server_id))
    profiles = result.scalars().all()
    profiles.sort(key=lambda p: len(p.name or ""), reverse=True)
    import re

    for p in profiles:
        if not p.name:
            continue
        if _is_other_profile_name(p.name):
            continue
        if base.startswith(p.name + "_"):
            tail = base[len(p.name) + 1 :]
            if re.match(r"^\d{8}_\d{6}(_\d+)?$", tail):
                return p
    return None


@router.post("/{server_id}/upload")
async def upload_backup(
    *,
    server_id: str,
    background_tasks: BackgroundTasks,
    file: Annotated[UploadFile, File()] = ...,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.create"))],  # noqa: F821
):
    from services.path_safety import UnsafePathError, resolve_within

    safe_name = _safe_upload_filename(file.filename)
    backup_dir = os.path.join(settings.BACKUP_DIR, server_id)
    os.makedirs(backup_dir, exist_ok=True)
    try:
        file_path = str(resolve_within(backup_dir, safe_name))
    except UnsafePathError:
        raise HTTPException(400, detail="i18n:api.files.invalid_path") from None
    # EN: Reserve the name exclusively so an upload can never replace an archive that is already recorded.
    # JA: 記録済みのアーカイブがアップロードで置き換わらないよう、ファイル名を排他的に確保する。
    try:
        buffer = open(file_path, "xb")  # noqa: SIM115
    except FileExistsError:
        raise HTTPException(409, detail="i18n:backup.error_upload_name_exists") from None
    registered = False
    try:
        notif = await NotificationService.create(
            db,
            type="backup",
            title=f"i18n:backup.notif_upload_title?name={safe_name}",
            message="i18n:backup.notif.upload_start",
            server_id=server_id,
            user_id=current_user.id,
        )
    except Exception:
        buffer.close()
        Path(file_path).unlink(missing_ok=True)
        raise
    try:
        await NotificationService.update(
            db,
            notif.id,
            progress=10,
            message="i18n:backup.notif.upload_writing",
        )
        with buffer:
            shutil.copyfileobj(file.file, buffer)
        size = os.path.getsize(file_path)

        matched = await _match_profile_for_filename(db, server_id, safe_name)
        if matched is None:
            matched = await _ensure_other_profile(db, server_id)

        try:
            checksums = calculate_hashes(file_path)
        except Exception:  # noqa: BLE001
            checksums = {"md5": "", "sha256": ""}

        fmt = _detect_format_from_filename(safe_name)
        encrypted_upload = is_encrypted_backup_file(file_path)
        record = Backup(
            server_id=server_id,
            profile_id=matched.id,
            profile_name=matched.name,
            name=_strip_archive_ext(safe_name),
            path=file_path,
            format=fmt,
            size_bytes=size,
            status="done",
            checksum_md5=checksums.get("md5", ""),
            checksum_sha256=checksums.get("sha256", ""),
            checksum_verified=bool(checksums.get("md5") and checksums.get("sha256")),
            is_encrypted=encrypted_upload,
            verification_log=json.dumps({"manual_upload": True}),
        )
        db.add(record)
        audit_service.record(
            db,
            AuditAction.BACKUP_UPLOAD,
            actor=current_user,
            target=safe_name,
            detail={"size_bytes": size, "profile": matched.name, "format": fmt},
            server_id=server_id,
        )
        await db.commit()
        registered = True

        await NotificationService.update(
            db,
            notif.id,
            progress=100,
            status="success",
            message=(
                "i18n:backup.notif.upload_done?"
                f"name={safe_name}&size={size}&profile={matched.name}"
                f"&profile_key={matched.name}"
            ),
        )
    except Exception as exc:  # noqa: BLE001
        logger.error("Backup upload failed: %s", exc, exc_info=True)
        buffer.close()
        if not registered:
            Path(file_path).unlink(missing_ok=True)
        await NotificationService.update(
            db,
            notif.id,
            status="failed",
            message=f"i18n:backup.notif.upload_failed?error={exc}",
        )
        raise HTTPException(500, detail="upload failed") from exc
    return {
        "message": "Uploaded successfully",
        "path": file_path,
        "notification_id": notif.id,
    }


# ---------------------------------------------------------------------------
# Download a backup file
# ---------------------------------------------------------------------------
@router.post("/{server_id}/download-ticket")
async def create_backup_download_ticket(
    *,
    server_id: str,
    body: Annotated[dict, Body()] = ...,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.read"))],  # noqa: F821
):
    """
    EN: Issue a single-use download ticket binding server, user, target path, and optional decryption secret.
    JA: サーバー・ユーザー・対象パスおよび任意復号パスワードを紐付けたワンタイムダウンロードチケットを発行する。
    """
    record = await _find_record(db, server_id, body.get("backup_id"), str(body.get("path") or "").strip())
    try:
        if record is not None and not has_local_file(record) and isinstance(body.get("source"), dict):
            source = await _resolve_source(db, current_user, server_id, body, record)
            fetched = backup_fetch.fetched_path(server_id, source) if source.is_remote else ""
            if not fetched:
                raise HTTPException(409, detail="i18n:backup.error_fetch_first")
            resolved = Path(fetched)
        else:
            resolved = _local_archive(server_id, record, str(record.path if record else body.get("path") or "").strip())
    except UnsafePathError:
        raise HTTPException(400, detail="i18n:backup.error_local_path_not_allowed") from None
    if not resolved.is_file():
        raise HTTPException(404, detail="i18n:backup.notif.restore_file_not_found")

    decrypt = bool(body.get("decrypt", False))
    raw_pw = str(body.get("password") or "").strip()
    if decrypt:
        # EN: The browser downloads the file by itself afterwards, so a wrong password has to be reported here.
        # JA: この後のダウンロードはブラウザが単独で行うため、パスワードの誤りはここで知らせる必要がある。
        profile = await _profile_of(db, server_id, {}, record)
        password = raw_pw or decrypt_profile_password(getattr(profile, "encryption_password", "") or "")
        try:
            await asyncio.to_thread(backup_fetch.check_password, str(resolved), password)
        except ValueError as exc:
            raise HTTPException(400, detail=str(exc)) from exc
    enc_pw = encrypt_profile_password(raw_pw) if raw_pw else ""
    ticket = await download_ticket_service.create_ticket(
        current_user.id,
        server_id,
        str(resolved),
        extra={"decrypt": decrypt, "encrypted_password": enc_pw, "backup_id": record.id if record else ""},
    )
    return {"ticket": ticket["token"], "expires_at": ticket["expires_at"]}


@router.get("/{server_id}/download")
async def download_backup(
    *,
    server_id: str,
    path: Annotated[Optional[str], Query(description="Backup file path (server-side absolute path)")] = None,
    ticket: Annotated[Optional[str], Query(description="Single-use download ticket from POST /download-ticket")] = None,
    decrypt: Annotated[bool, Query(description="暗号化済みアーカイブを復号してからダウンロードする")] = False,
    password: Annotated[Optional[str], Query(description="Deprecated query password rejected for security")] = None,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.read"))],  # noqa: F821
):
    if password is not None and password != "":
        raise HTTPException(400, detail="i18n:backup.error_password_query_forbidden")

    effective_decrypt = bool(decrypt)
    ticket_pw = ""
    record: Backup | None = None
    if ticket:
        rec = await download_ticket_service.consume_ticket(ticket)
        if not rec or rec.get("server_id") != server_id or rec.get("user_id") != current_user.id:
            raise HTTPException(403, detail="i18n:backup.error_invalid_download_ticket")
        target_path = str(rec.get("path") or "")
        extra = rec.get("extra") or {}
        effective_decrypt = bool(extra.get("decrypt", False))
        enc_pw = str(extra.get("encrypted_password") or "")
        ticket_pw = decrypt_profile_password(enc_pw) if enc_pw else ""
        # EN: The ticket was issued after the access check, and its path may be a fetched temporary copy.
        # JA: チケットはアクセスの確認後に発行されており、パスは取得済みの一時的なコピーを指す場合がある。
        record = await _find_record(db, server_id, extra.get("backup_id"), "")
    else:
        if not path:
            raise HTTPException(400, detail="i18n:backup.error_local_path_not_allowed")
        target_path = path

    try:
        if ticket:
            resolved = validate_local_backup_path(target_path)
        else:
            record = await _find_record(db, server_id, None, target_path)
            resolved = _local_archive(server_id, record, target_path)
    except UnsafePathError:
        raise HTTPException(400, detail="i18n:backup.error_local_path_not_allowed") from None

    if not resolved.is_file():
        raise HTTPException(404, detail="i18n:backup.notif.restore_file_not_found")

    target_str = str(resolved)
    if effective_decrypt and is_encrypted_backup_file(target_str):
        resolved_pw = ticket_pw.strip()
        if not resolved_pw and record and record.profile_id:
            prof_row = await db.execute(
                select(BackupProfile).where(
                    BackupProfile.id == record.profile_id,
                    BackupProfile.server_id == server_id,
                )
            )
            prof = prof_row.scalar_one_or_none()
            if prof:
                resolved_pw = decrypt_profile_password(getattr(prof, "encryption_password", "") or "")
        if not resolved_pw:
            raise HTTPException(400, detail="i18n:backup.notif.decryption_password_required")
        try:
            dl_tmpdir = make_work_dir(server_id, "download")
            await asyncio.to_thread(ensure_space, dl_tmpdir, resolved.stat().st_size)
        except InsufficientSpaceError as exc:
            shutil.rmtree(dl_tmpdir, ignore_errors=True)
            raise HTTPException(507, detail=str(exc)) from exc
        dl_filename = _strip_enc_suffix(resolved.name) or "archive.zip"
        dec_path = os.path.join(dl_tmpdir, dl_filename)
        try:
            await asyncio.to_thread(decrypt_file_to, target_str, dec_path, resolved_pw)
        except ValueError as exc:
            shutil.rmtree(dl_tmpdir, ignore_errors=True)
            raise HTTPException(400, detail=str(exc)) from exc
        except Exception as exc:
            shutil.rmtree(dl_tmpdir, ignore_errors=True)
            raise HTTPException(400, detail="i18n:backup.notif.decryption_failed") from exc
        background_tasks.add_task(shutil.rmtree, dl_tmpdir, True)
        return FileResponse(dec_path, filename=dl_filename)

    return FileResponse(target_str, filename=resolved.name)


# ---------------------------------------------------------------------------
# Destination APIs
# ---------------------------------------------------------------------------
@router.get("/destinations/types")
async def list_destination_types(*, current_user: Annotated[User, Depends(require_permission("server.backup.read"))]):  # noqa: F821
    return {
        "types": [
            {**entry, "direct_write": supports_direct(entry["type"]), "range_read": ADAPTERS[entry["type"]].range_read}
            for entry in DESTINATION_TYPES
        ]
    }


@router.post("/destinations/test-connection")
async def adhoc_test_connection(
    *,
    body: Annotated[dict, Body()] = ...,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("server.backup.create"))],  # noqa: F821
):
    target = _target_from_body(body, user_id=current_user.id)
    await _authorize_adhoc_local_access(db, current_user, target)
    result = await StorageService.test_connection(target, db=db)
    return result.to_dict()


@router.post("/destinations/browse")
async def adhoc_browse(
    *,
    body: Annotated[dict, Body()] = ...,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("server.backup.create"))],
):  # noqa: F821
    target = _target_from_body(body, user_id=current_user.id)
    await _authorize_adhoc_local_access(db, current_user, target)
    path = body.get("path")
    search = body.get("search")
    try:
        return await StorageService.browse(target, path, search, db=db)
    except NotImplementedError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        msg = str(exc) or exc.__class__.__name__
        if msg.strip("'\"") == "access_token":
            msg = "i18n:backup.destination.browserAccessTokenMissing"
        raise HTTPException(400, detail=msg) from exc


async def _enrich_oauth_secret_from_target(
    db: AsyncSession,
    current_user: User,
    body: dict[str, Any],
) -> dict[str, Any]:
    """
    EN: Resolve encrypted per-target client_secret and cached OAuth refresh tokens when masked or omitted.
    JA: リクエストの client_secret または refresh_token が省略・マスク・参照指定された場合、保存済みターゲットやメモリ金庫から補完する。
    """
    payload = dict(body or {})
    token_ref = str(payload.pop("oauth_token_ref", "") or "").strip()
    if token_ref:
        cached = peek_oauth_tokens_ref(token_ref, current_user.id)
        if not cached:
            raise HTTPException(400, detail="i18n:backup.destination.browserTokenExpired")
        if not payload.get("refresh_token") and cached.get("refresh_token"):
            payload["refresh_token"] = cached["refresh_token"]
        if not payload.get("client_id") and cached.get("client_id"):
            payload["client_id"] = cached["client_id"]

    inline = str(payload.get("client_secret") or "").strip()
    needs_secret = not (inline and inline != _MASK_PLACEHOLDER)
    raw_refresh = str(payload.get("refresh_token") or "").strip()
    needs_refresh = not (raw_refresh and raw_refresh != _MASK_PLACEHOLDER)

    profile_id = str(payload.get("profile_id") or "").strip()
    target_id = str(payload.get("target_id") or "").strip()
    if not (profile_id and target_id) or not (needs_secret or needs_refresh):
        return payload
    profile = (await db.execute(select(BackupProfile).where(BackupProfile.id == profile_id))).scalar_one_or_none()
    if profile is None:
        return payload
    if getattr(current_user, "role", "user") != "admin":
        from services import permission_service as perms

        allowed = await perms.user_has_server_permission(db, current_user, "server.backup.create", profile.server_id)
        if not allowed:
            raise HTTPException(403, detail="i18n:api.servers.forbidden_scope?key=server.backup.create")
    targets = StorageService.normalize_targets(profile.storage_targets)
    for t in targets:
        if isinstance(t, dict) and str(t.get("id") or "") == target_id:
            creds = t.get("credentials") or {}
            if needs_secret:
                saved_secret = str(creds.get("client_secret") or "").strip()
                if saved_secret:
                    payload["client_secret"] = saved_secret
            if needs_refresh:
                saved_refresh = str(creds.get("refresh_token") or "").strip()
                if saved_refresh:
                    payload["refresh_token"] = saved_refresh
            break
    return payload


def _validate_oauth_redirect_origin(request: Request, redirect_uri: str | None) -> None:
    cleaned = str(redirect_uri or "").strip()
    if not cleaned:
        raise HTTPException(400, detail="i18n:api.oauth.invalid_redirect_uri")
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc or parsed.username or parsed.password:
        raise HTTPException(400, detail="i18n:api.oauth.invalid_redirect_uri")
    origin = f"{parsed.scheme.lower()}://{parsed.netloc}"
    if not is_allowed_origin(origin, request):
        raise HTTPException(400, detail="i18n:api.oauth.invalid_redirect_uri")


@router.post("/destinations/oauth/start")
async def oauth_start(
    *,
    request: Request,
    body: Annotated[dict, Body()] = ...,
    current_user: Annotated[User, Depends(require_permission("server.backup.create"))],
):  # noqa: F821
    _validate_oauth_redirect_origin(request, body.get("redirect_uri"))
    try:
        return build_oauth_start(body, user_id=current_user.id)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.post("/destinations/oauth/callback")
async def oauth_callback(
    *,
    request: Request,
    body: Annotated[dict, Body()] = ...,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("server.backup.create"))],  # noqa: F821
):
    # EN: Validate redirect origin, bind state to current user, and store tokens in encrypted server memory vault.
    # JA: リダイレクト先オリジンと操作ユーザーの state 紐付けを検証し、トークン本体をサーバー側暗号化金庫へ保管して参照キーのみ返す。
    _validate_oauth_redirect_origin(request, body.get("redirect_uri"))
    try:
        enriched = await _enrich_oauth_secret_from_target(db, current_user, body)
        res = await exchange_oauth_callback(enriched, db, user_id=current_user.id)
        storage_type = str(enriched.get("type") or "")
        token_ref = store_oauth_tokens_ref(current_user.id, storage_type, res)
        return {
            "oauth_token_ref": token_ref,
            "connected": True,
            "has_access_token": bool(res.get("access_token")),
            "has_refresh_token": bool(res.get("refresh_token")),
            "token_type": res.get("token_type", "Bearer"),
            "expires_at": res.get("expires_at"),
            "scope": res.get("scope"),
            "client_id": res.get("client_id"),
        }
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.post("/destinations/oauth/refresh")
async def oauth_refresh(
    *,
    body: Annotated[dict, Body()] = ...,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("server.backup.create"))],  # noqa: F821
):
    # EN: Refresh OAuth access token server-side and return an opaque reference token without leaking credentials.
    # JA: OAuth アクセストークンをサーバー側で更新し、平文シークレットを含まない参照トークンのみを返却する。
    try:
        enriched = await _enrich_oauth_secret_from_target(db, current_user, body)
        res = await refresh_oauth(enriched, db)
        storage_type = str(enriched.get("type") or "")
        token_ref = store_oauth_tokens_ref(current_user.id, storage_type, res)
        return {
            "oauth_token_ref": token_ref,
            "connected": True,
            "has_access_token": bool(res.get("access_token")),
            "has_refresh_token": bool(res.get("refresh_token")),
            "expires_at": res.get("expires_at"),
            "scope": res.get("scope"),
        }
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.get("/{server_id}/profiles/{profile_id}/destinations")
async def list_destinations(
    *,
    server_id: str,
    profile_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.read"))],  # noqa: F821
):
    profile = await _get_profile(db, server_id, profile_id)
    targets = StorageService.normalize_targets(profile.storage_targets)
    return {"destinations": [StorageService.public_view(t) for t in targets]}


@router.post("/{server_id}/profiles/{profile_id}/destinations/reorder")
async def reorder_destinations(
    *,
    server_id: str,
    profile_id: str,
    body: Annotated[dict, Body()] = ...,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.create"))],  # noqa: F821
):
    profile = await _get_profile(db, server_id, profile_id)
    order = body.get("order") or body.get("ids") or []
    if not isinstance(order, list):
        raise HTTPException(400, detail="order must be an array of ids")
    new_items = reorder_targets(profile.storage_targets, [str(x) for x in order])
    profile.storage_targets = json.dumps(new_items, ensure_ascii=False)
    await db.commit()
    return {
        "destinations": [
            StorageService.public_view(t) for t in StorageService.normalize_targets(profile.storage_targets)
        ]
    }


@router.post("/{server_id}/profiles/{profile_id}/destinations/{target_id}/test-connection")
async def test_destination(
    *,
    server_id: str,
    profile_id: str,
    target_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.create"))],  # noqa: F821
):
    profile = await _get_profile(db, server_id, profile_id)
    target = _resolve_destination(profile, target_id)
    try:
        await ensure_local_target_usable(db, server_id, target)
    except UnsafePathError:
        raise HTTPException(400, detail="i18n:backup.error_local_path_not_allowed") from None
    result = await StorageService.test_connection(target, db=db)
    await _persist_test_result(db, profile, target_id, result.to_dict())
    return result.to_dict()


@router.post("/{server_id}/profiles/{profile_id}/destinations/{target_id}/browse")
async def browse_destination(
    *,
    server_id: str,
    profile_id: str,
    target_id: str,
    body: Annotated[dict, Body(default_factory=dict)],
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.create"))],  # noqa: F821
):
    """
    EN: Browse folders inside a saved destination target, optionally merging unsaved overrides.
    JA: 保存先ターゲット内のフォルダを一覧取得する（未保存編集値の上書き指定も許容）。
    """
    profile = await _get_profile(db, server_id, profile_id)
    override = body.get("override_target") if isinstance(body, dict) else None

    target: dict[str, Any] | None
    if override is not None:
        target = _build_browse_target_from_override(profile, target_id, override, user_id=current_user.id)
    else:
        target = _resolve_destination_or_none(profile, target_id)
        if target is None:
            raise HTTPException(
                404,
                detail="i18n:backup.destination.browserDestinationNotFound",
            )

    await _authorize_direct_local_access(db, current_user, server_id, target)
    path = body.get("path")
    search = body.get("search")
    try:
        return await StorageService.browse(target, path, search, db=db)
    except ValueError as exc:
        # Drive/Onedrive/Dropbox の token expired は ValueError。
        msg = str(exc)
        lowered = msg.lower()
        if "token expired" in lowered or "401" in lowered:
            raise HTTPException(
                400,
                detail="i18n:backup.destination.browserTokenExpired",
            ) from exc
        if "access_token" in lowered:
            raise HTTPException(
                400,
                detail="i18n:backup.destination.browserAccessTokenMissing",
            ) from exc
        raise HTTPException(400, detail=msg) from exc
    except Exception as exc:  # noqa: BLE001
        msg = str(exc) or exc.__class__.__name__
        if msg.strip("'\"") == "access_token":
            msg = "i18n:backup.destination.browserAccessTokenMissing"
        # ASCII codec 由来のエラーは fallback にも i18n キーを与える
        if "ascii" in msg.lower() and "codec" in msg.lower():
            msg = "i18n:backup.destination.browserAccessTokenMissing"
        raise HTTPException(400, detail=msg) from exc


@router.post("/{server_id}/profiles/{profile_id}/destinations/{target_id}/select-root")
async def select_destination_root(
    *,
    server_id: str,
    profile_id: str,
    target_id: str,
    body: Annotated[dict, Body()] = ...,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.create"))],  # noqa: F821
):
    profile = await _get_profile(db, server_id, profile_id)
    saved_target = _resolve_destination_or_none(profile, target_id)
    if saved_target is not None and saved_target.get("storage_type") == "local":
        new_root = str(body.get("remote_path") or body.get("path") or body.get("root") or "")
        await _authorize_local_path(
            db, current_user, server_id, new_root, previous_path=local_target_path(saved_target)
        )
    items = parse_targets_raw(profile.storage_targets)
    target_updated = False
    for item in items:
        if isinstance(item, dict) and item.get("id") == target_id:
            item["remote_path"] = str(body.get("remote_path") or body.get("path") or body.get("root") or "")
            item["root_path_or_id"] = item["remote_path"]
            display = body.get("display_path") or body.get("root_display_path")
            if display is not None:
                item["root_display_path"] = str(display)
            target_updated = True
    if not target_updated:
        raise HTTPException(
            404,
            detail="i18n:backup.destination.browserDestinationNotFound",
        )
    profile.storage_targets = json.dumps(items, ensure_ascii=False)
    await db.commit()
    return {"destination": StorageService.public_view(find_target(profile.storage_targets, target_id) or {})}


@router.post("/{server_id}/profiles/{profile_id}/destinations/{target_id}/upload")
async def upload_to_destination(
    *,
    server_id: str,
    profile_id: str,
    target_id: str,
    file: Annotated[UploadFile, File()] = ...,
    db: DbSession,
    current_user: Annotated[User, Depends(require_server_permission("server.backup.create"))],  # noqa: F821
):
    from services.path_safety import UnsafePathError, resolve_within

    profile = await _get_profile(db, server_id, profile_id)
    target = _resolve_destination(profile, target_id)
    safe_name = _safe_upload_filename(file.filename)
    local_root = local_target_path(target)
    if local_root:
        await _authorize_local_path(db, current_user, server_id, local_root)
        if not _is_admin(current_user) and (Path(local_root) / safe_name).exists():
            raise HTTPException(409, detail="i18n:backup.error_upload_name_exists")
    with tempfile.TemporaryDirectory(prefix="sectortail-dst-") as tmpdir:
        try:
            local_path = str(resolve_within(tmpdir, safe_name))
        except UnsafePathError:
            raise HTTPException(400, detail="i18n:api.files.invalid_path") from None
        with open(local_path, "wb") as dst:
            shutil.copyfileobj(file.file, dst)
        try:
            checksums = calculate_hashes(local_path)
        except Exception:  # noqa: BLE001
            checksums = {"md5": "", "sha256": ""}
        result = await StorageService.single_upload(local_path, target, checksums, db=db)
    return {"result": result}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------
async def _get_profile(db: AsyncSession, server_id: str, profile_id: str) -> BackupProfile:
    result = await db.execute(
        select(BackupProfile).where(BackupProfile.id == profile_id, BackupProfile.server_id == server_id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(404, detail="Backup profile not found")
    return profile


def _resolve_destination(profile: BackupProfile, target_id: str) -> dict[str, Any]:
    targets = StorageService.normalize_targets(profile.storage_targets)
    for t in targets:
        if t.get("id") == target_id:
            return t
    raise HTTPException(
        404,
        detail="i18n:backup.destination.browserDestinationNotFound",
    )


def _resolve_destination_or_none(profile: BackupProfile, target_id: str) -> dict[str, Any] | None:
    """
    EN: Resolve target by ID from profile storage targets, returning None if not found.
    JA: プロファイルの保存先一覧から指定IDのターゲットを解決し、存在しない場合はNoneを返す。
    """
    targets = StorageService.normalize_targets(profile.storage_targets)
    for t in targets:
        if t.get("id") == target_id:
            return t
    return None


def _build_browse_target_from_override(
    profile: BackupProfile,
    target_id: str,
    override: dict[str, Any],
    *,
    user_id: str | None = None,
) -> dict[str, Any]:
    if not isinstance(override, dict):
        raise HTTPException(400, detail="override_target must be an object")

    db_target = _resolve_destination_or_none(profile, target_id)
    db_creds: dict[str, Any] = dict((db_target or {}).get("credentials") or {})

    storage_type = override.get("storage_type") or override.get("type") or (db_target or {}).get("storage_type")
    if not storage_type or storage_type not in SUPPORTED_TYPE_SET:
        raise HTTPException(400, detail=f"unsupported storage type: {storage_type}")

    raw_creds = override.get("credentials")
    if isinstance(raw_creds, str):
        try:
            raw_creds = json.loads(raw_creds) if raw_creds else {}
        except json.JSONDecodeError:
            raw_creds = {}
    if not isinstance(raw_creds, dict):
        raw_creds = {}

    # credentials_json が別途渡されているケースも吸収
    if not raw_creds:
        creds_json = override.get("credentials_json")
        if isinstance(creds_json, str) and creds_json:
            try:
                parsed = json.loads(creds_json)
                if isinstance(parsed, dict):
                    raw_creds = parsed
            except json.JSONDecodeError:
                pass

    if not _ensure_secrets_stay_on_endpoint(db_target or {}, str(storage_type), raw_creds):
        db_creds = {}
    raw_creds = _resolve_oauth_ref_in_creds(raw_creds, user_id, consume=False)

    # マスク / 空欄を DB の真値で埋め直す
    merged: dict[str, Any] = {}
    for key, value in raw_creds.items():
        if key in _SECRET_KEYS and (value is None or value == "" or value == _MASK_PLACEHOLDER):
            if db_creds.get(key):
                merged[key] = db_creds[key]
        else:
            merged[key] = value
    # override に出てきていないシークレットも DB から取り込む
    for key, value in db_creds.items():
        if key not in merged and key in _SECRET_KEYS and value:
            merged[key] = value

    remote_path = (
        override.get("remote_path")
        or override.get("root_path_or_id")
        or (db_target or {}).get("remote_path")
        or (db_target or {}).get("root_path_or_id")
        or ""
    )

    return {
        "id": target_id or (db_target or {}).get("id") or "",
        "name": override.get("name") or (db_target or {}).get("name") or storage_type,
        "storage_type": storage_type,
        "credentials": merged,
        "credentials_json": json.dumps(merged, ensure_ascii=False),
        "remote_path": remote_path,
        "root_path_or_id": remote_path,
        "is_enabled": True,
    }


def _target_from_body(body: dict[str, Any], *, user_id: str | None = None) -> dict[str, Any]:
    storage_type = body.get("type") or body.get("storage_type")
    if not storage_type or storage_type not in SUPPORTED_TYPE_SET:
        raise HTTPException(400, detail=f"unsupported storage type: {storage_type}")
    credentials = body.get("credentials") or {}
    if isinstance(credentials, str):
        try:
            credentials = json.loads(credentials) if credentials else {}
        except json.JSONDecodeError as exc:
            raise HTTPException(400, detail=f"invalid credentials JSON: {exc}") from exc
    if isinstance(credentials, dict):
        credentials = {k: v for k, v in credentials.items() if not (isinstance(v, str) and v == _MASK_PLACEHOLDER)}
        credentials = _resolve_oauth_ref_in_creds(credentials, user_id, consume=False)
    remote_path = body.get("remote_path") or body.get("root_path_or_id") or ""
    return {
        "storage_type": storage_type,
        "credentials": credentials,
        "credentials_json": json.dumps(credentials, ensure_ascii=False) if credentials else "{}",
        "remote_path": remote_path,
        "root_path_or_id": remote_path,
        "is_enabled": True,
    }


async def _persist_test_result(
    db: AsyncSession, profile: BackupProfile, target_id: str, result: dict[str, Any]
) -> None:
    items = parse_targets_raw(profile.storage_targets)
    for item in items:
        if isinstance(item, dict) and item.get("id") == target_id:
            item["last_test_at"] = datetime.now(timezone.utc).isoformat()
            item["last_test_status"] = "success" if result.get("success") else "failure"
            item["last_test_message"] = result.get("message", "")
            if result.get("auth_state"):
                item["auth_state"] = result["auth_state"]
            break
    profile.storage_targets = json.dumps(items, ensure_ascii=False)
    await db.commit()
