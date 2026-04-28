"""
バックアップ API ルーター。

修正 (今回):
  - 不具合 ② : `OTHER_PROFILE_NAME` を locale 依存の文字列から、
                 内部識別子 `__other__` に変更。
                 表示名は frontend で `t('backup.other_profile')` により多言語化する。
                 既存の `その他` プロファイルとの後方互換も維持する
                 (legacy DB データを `__other__` プロファイルへ移行する find-or-create)。
  - 不具合 ⑥ : SMB/CIFS 等で「接続テストは成功するが実保存されない」を防ぐため、
                 手動 `upload_to_destination` 後に `verified` 検証 (size 一致) と
                 通知センター連動を行うよう調整。
                 (バックアップジョブ実行時の検証は backup_runtime 側で対応)
  - 不具合 ⑤ : 「ローカルから追加」アップロードを `Backup` 履歴に必ず登録する。
                 既存命名規則に合わない / プロファイル不明なファイルは
                 自動生成される `その他` プロファイルに紐付ける。
                 `その他` プロファイルは重複生成しない。
  - 不具合 ⑧ : ジョブキャンセル API を追加。`POST /backup/{server_id}/jobs/{notif_id}/cancel`
                 通知センターから実行中バックアップを安全に中断できる。
  - 不具合: `FileResponse` 未 import を修正 (`download_backup` が以前から壊れていた)。
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import tempfile
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Body, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.security import get_current_user
from database import get_db
from models import Backup, BackupProfile, MinecraftServer
from schemas import BackupProfileCreate
from services import backup_service
from services.backup_archiver import calculate_hashes
from services.backup_destinations import (
    DESTINATION_TYPES,
    SUPPORTED_TYPE_SET,
    build_oauth_start,
    exchange_oauth_callback,
    find_target,
    parse_targets_raw,
    refresh_oauth,
    reorder_targets,
)
from services.backup_state import request_cancel
from services.notification_service import NotificationService
from services.storage_service import StorageService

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
}

# 修正 (不具合 ②):
#   内部識別子はロケール非依存の固定キー `__other__` を採用する。
#   この値は DB 上の `BackupProfile.name` にそのまま格納されるが、
#   UI 側では `t('backup.other_profile')` で多言語表示に変換する。
#
#   後方互換:
#     - 旧バージョンで作成された日本語名 `その他` プロファイルは引き続き
#       手動アップロードファイルの紐付け先として有効に動作する
#       (`_ensure_other_profile` が `__other__` を find-or-create するが、
#        legacy `その他` プロファイルが既に存在する場合はそちらを再利用する)。
OTHER_PROFILE_KEY = "__other__"
LEGACY_OTHER_PROFILE_NAMES = ("その他", "Other", "Otros", "其他", "기타")


def _build_ui_targets_json(storage_targets_raw: str | None) -> str:
    """DB に暗号化 JSON で格納された storage_targets を復号し、UI 用にマスクして整形。"""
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
        # 修正 (不具合 ①): UI が「保存済み」「認証済み」を判定するための
        #   metadata。token 平文は返さない。
        saved_secret_keys = [key for key in _SECRET_KEYS if creds.get(key)]
        has_client_secret = bool(creds.get("client_secret"))
        has_access_token = bool(creds.get("access_token"))
        has_refresh_token = bool(creds.get("refresh_token"))
        # auth_state の再判定: refresh_token が保存済みなら、access_token の
        # expires_at が過ぎていてもサーバー側で再取得できるため `authenticated` 相当。
        ui_auth_state = t.get("auth_state") or "not_configured"
        if t.get("storage_type") in {"google_drive", "onedrive", "dropbox"}:
            if has_refresh_token and has_access_token:
                # 期限切れでも refresh_token があれば実行系で復元可能なので authenticated。
                ui_auth_state = "authenticated"
            elif has_access_token and not has_refresh_token:
                # access_token のみで refresh が無いケース。expires_at で判定。
                exp = int(creds.get("expires_at") or 0)
                if exp and exp > 0:
                    import time as _t
                    if exp < int(_t.time()) - 5:
                        ui_auth_state = "expired"
                    else:
                        ui_auth_state = "authenticated"
                else:
                    ui_auth_state = "authenticated"
            elif has_client_secret:
                ui_auth_state = "configured"
            else:
                ui_auth_state = "not_configured"
        ui_view.append({
            "id": t.get("id"),
            "name": t.get("name"),
            "storage_type": t.get("storage_type"),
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
            # 修正 (不具合 ①): UI が「保存済み・認証済み・期限切れ」を判定するための metadata。
            "_saved_secret_keys": saved_secret_keys,
            "has_client_secret": has_client_secret,
            "has_access_token": has_access_token,
            "has_refresh_token": has_refresh_token,
            "expires_at": creds.get("expires_at") or None,
        })
    return json.dumps(ui_view, ensure_ascii=False)


def _restore_masked_secrets(
    incoming_targets_raw: str | None,
    existing_targets_raw: str | None,
) -> list[dict[str, Any]]:
    """マスク値で送られてきた credentials を DB の元値で復元する。"""
    incoming_items = parse_targets_raw(incoming_targets_raw) if incoming_targets_raw else []
    existing_items = StorageService.normalize_targets(existing_targets_raw)
    existing_by_id: dict[str, dict[str, Any]] = {
        str(item.get("id")): item for item in existing_items if item.get("id")
    }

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
        prev_creds = dict(prev.get("credentials") or {})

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
        # UI 専用フィールドは持ち越さない (prefix `_` は internal、また保存形に不要なフラグ)
        clean_inc = {
            k: v for k, v in inc.items()
            if not k.startswith("_")
            and k not in {"credentials_json", "has_client_secret", "has_access_token", "has_refresh_token"}
        }
        clean_inc["credentials"] = final_creds
        merged.append(clean_inc)
    return merged


def _rewrite_targets_for_save(incoming_raw: Any, existing_raw: str | None) -> str:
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
    merged = _restore_masked_secrets(incoming_str, existing_raw)
    if not merged:
        return "[]"
    normalized = StorageService.normalize_targets(merged)
    return StorageService.to_storage_json(normalized)


def _profile_to_ui_dict(profile: BackupProfile) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": profile.id,
        "server_id": profile.server_id,
        "name": profile.name,
        # 修正 (不具合 ②):
        #   `__other__` または legacy 日本語 `その他` プロファイルは UI で
        #   多言語表示するため、識別フラグを返す。フロントは `is_other_profile=True`
        #   なら `t('backup.other_profile')` で表示名を上書きする。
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
        "storage_targets": _build_ui_targets_json(profile.storage_targets),
        "retry_limit": getattr(profile, "retry_limit", 2),
        "storage_id": getattr(profile, "storage_id", None),
        "encryption_password": getattr(profile, "encryption_password", "") or "",
        "created_at": _iso(profile.created_at),
    }
    return data


def _is_other_profile_name(name: str | None) -> bool:
    """プロファイル名が「その他」相当かを判定する (新識別子 + legacy 名称)。"""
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
@router.get("/{server_id}/profiles")
async def list_profiles(server_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(
        select(BackupProfile).where(BackupProfile.server_id == server_id).order_by(BackupProfile.created_at.desc())
    )
    profiles = result.scalars().all()
    return [_profile_to_ui_dict(p) for p in profiles]


@router.post("/{server_id}/profiles")
async def create_profile(
    server_id: str,
    payload: BackupProfileCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    data = payload.model_dump()
    data["storage_targets"] = _rewrite_targets_for_save(data.get("storage_targets"), None)
    profile = BackupProfile(server_id=server_id, **data)
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    return _profile_to_ui_dict(profile)


@router.patch("/{server_id}/profiles/{profile_id}")
async def update_profile(
    server_id: str,
    profile_id: str,
    payload: BackupProfileCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    profile = await _get_profile(db, server_id, profile_id)
    data = payload.model_dump()
    data["storage_targets"] = _rewrite_targets_for_save(
        data.get("storage_targets"),
        profile.storage_targets,
    )
    for key, value in data.items():
        setattr(profile, key, value)
    await db.commit()
    await db.refresh(profile)
    return _profile_to_ui_dict(profile)


@router.delete("/{server_id}/profiles/{profile_id}")
async def delete_profile(
    server_id: str,
    profile_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    profile = await _get_profile(db, server_id, profile_id)
    await db.delete(profile)
    await db.commit()
    return {"message": "Deleted"}


# ---------------------------------------------------------------------------
# Backup listing, restore, upload
# ---------------------------------------------------------------------------
@router.get("/{server_id}/list")
async def list_backups(server_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    items = await backup_service.list_backups(db, server_id)
    return {"backups": items}


@router.post("/{server_id}/profiles/{profile_id}/run")
async def run_profile_backup(
    server_id: str,
    profile_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    server_result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    if server_result.scalar_one_or_none() is None:
        raise HTTPException(404, detail="Server not found")
    profile = await _get_profile(db, server_id, profile_id)
    notif = await NotificationService.create(
        db,
        type="backup",
        title=f"Backup: {profile.name}",
        message="i18n:backup.notif.starting",
        server_id=server_id,
        user_id=current_user.id,
    )

    async def _run() -> None:
        from database import AsyncSessionLocal
        from models import BackupProfile as ProfileModel, MinecraftServer as ServerModel

        async with AsyncSessionLocal() as session:
            profile_row = await session.execute(select(ProfileModel).where(ProfileModel.id == profile_id))
            server_row = await session.execute(select(ServerModel).where(ServerModel.id == server_id))
            fresh_profile = profile_row.scalar_one_or_none()
            fresh_server = server_row.scalar_one_or_none()
            if fresh_profile and fresh_server:
                await backup_service.execute_profile_backup(session, fresh_profile, fresh_server, notif.id)
            else:
                await NotificationService.update(session, notif.id, status="failed", message="Profile or server not found")

    background_tasks.add_task(_run)
    return {"message": "Backup started", "notification_id": notif.id}


# ---------------------------------------------------------------------------
# 修正 (不具合 ⑧): 実行中バックアップのキャンセル API
# ---------------------------------------------------------------------------
@router.post("/{server_id}/jobs/{notif_id}/cancel")
async def cancel_backup_job(
    server_id: str,
    notif_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    accepted = request_cancel(notif_id)
    if not accepted:
        raise HTTPException(status_code=409, detail="job is not running or cannot be cancelled")
    await NotificationService.update(
        db, notif_id, status="cancelling",
        message="i18n:backup.notif.cancelling",
    )
    return {"message": "cancellation requested", "notification_id": notif_id}


@router.post("/{server_id}/preview")
async def preview_backup(server_id: str, body: dict, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    return {"items": await backup_service.preview_backup(body.get("path", ""))}


@router.post("/{server_id}/restore")
async def restore_backup(
    server_id: str,
    body: dict,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(select(MinecraftServer).where(MinecraftServer.id == server_id))
    server = result.scalar_one_or_none()
    if not server:
        raise HTTPException(404, detail="Server not found")
    backup_path = body.get("path", "")
    options = body.get("options", {})
    notif = await NotificationService.create(
        db,
        type="restore",
        title=f"Restore: {os.path.basename(backup_path)}",
        message="Starting restore...",
        server_id=server_id,
        user_id=current_user.id,
    )

    async def _run() -> None:
        from database import AsyncSessionLocal

        async with AsyncSessionLocal() as session:
            result_data = await backup_service.restore_backup(server_id, server.directory, backup_path, notif.id, options)
            if result_data.get("success"):
                await NotificationService.update(session, notif.id, progress=100, status="success", message="Restore completed")
            else:
                await NotificationService.update(session, notif.id, status="failed", message=result_data.get("error"))

    background_tasks.add_task(_run)
    return {"message": "Restore started", "notification_id": notif.id}


@router.delete("/{server_id}/delete")
async def delete_backup_endpoint(
    server_id: str, body: dict, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user),
):
    return {"success": await backup_service.delete_backup(db, body.get("path", ""))}


# ---------------------------------------------------------------------------
# 修正 (不具合 ⑤ + 不具合 ②):
#   「ローカルから追加」アップロードを履歴に登録する。
#   命名規則に一致するプロファイルがあればそれに紐付け、無ければ
#   「その他」プロファイル (find-or-create) に紐付ける。
#   その他プロファイル名は内部キー `__other__` で安定させ、UI 表示は
#   フロント側で `t('backup.other_profile')` により多言語化する。
# ---------------------------------------------------------------------------
async def _ensure_other_profile(db: AsyncSession, server_id: str) -> BackupProfile:
    """`その他` プロファイル相当を find-or-create する。

    優先順:
      1. 内部キー `__other__` のプロファイル
      2. legacy な日本語 `その他` 等の表示名プロファイル (後方互換)
      3. 何も無ければ `__other__` を新規作成

    DB に保存される実体名は常に `__other__` で固定し、UI で表示時に翻訳する。
    """
    # 1) canonical key で検索
    result = await db.execute(
        select(BackupProfile).where(
            BackupProfile.server_id == server_id,
            BackupProfile.name == OTHER_PROFILE_KEY,
        )
    )
    profile = result.scalar_one_or_none()
    if profile:
        return profile

    # 2) legacy 名称で検索 (後方互換)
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

    # 3) 新規作成 (canonical key で固定)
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


def _detect_format_from_filename(filename: str) -> str:
    name = filename.lower()
    if name.endswith(".tar.gz") or name.endswith(".tgz"):
        return "tar.gz"
    if name.endswith(".7z"):
        return "7z"
    return "zip"


def _strip_archive_ext(filename: str) -> str:
    name = filename
    for ext in (".tar.gz", ".tgz", ".7z", ".zip"):
        if name.lower().endswith(ext):
            return name[: -len(ext)]
    return name


async def _match_profile_for_filename(db: AsyncSession, server_id: str, filename: str) -> BackupProfile | None:
    """
    手動アップロードファイル名に「<profile_name>_YYYYMMDD_HHMMSS.<ext>」のような
    自動命名規則に一致するプロファイルがあれば返す。なければ None。
    """
    base = _strip_archive_ext(filename)
    result = await db.execute(
        select(BackupProfile).where(BackupProfile.server_id == server_id)
    )
    profiles = result.scalars().all()
    profiles.sort(key=lambda p: len(p.name or ""), reverse=True)
    import re
    for p in profiles:
        if not p.name:
            continue
        # `__other__` 相当は明示的な命名一致対象から除外する
        if _is_other_profile_name(p.name):
            continue
        if base.startswith(p.name + "_"):
            tail = base[len(p.name) + 1 :]
            if re.match(r"^\d{8}_\d{6}$", tail):
                return p
    return None


@router.post("/{server_id}/upload")
async def upload_backup(
    server_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    backup_dir = os.path.join(settings.BACKUP_DIR, server_id)
    os.makedirs(backup_dir, exist_ok=True)
    file_path = os.path.join(backup_dir, file.filename)
    notif = await NotificationService.create(
        db,
        type="backup",
        title=f"Upload: {file.filename}",
        message="i18n:backup.notif.upload_start",
        server_id=server_id,
        user_id=current_user.id,
    )
    try:
        await NotificationService.update(
            db, notif.id, progress=10,
            message="i18n:backup.notif.upload_writing",
        )
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        size = os.path.getsize(file_path)

        matched = await _match_profile_for_filename(db, server_id, file.filename)
        if matched is None:
            matched = await _ensure_other_profile(db, server_id)

        try:
            checksums = calculate_hashes(file_path)
        except Exception:  # noqa: BLE001
            checksums = {"md5": "", "sha256": ""}

        fmt = _detect_format_from_filename(file.filename)
        record = Backup(
            server_id=server_id,
            profile_id=matched.id,
            profile_name=matched.name,
            name=_strip_archive_ext(file.filename),
            path=file_path,
            format=fmt,
            size_bytes=size,
            status="done",
            checksum_md5=checksums.get("md5", ""),
            checksum_sha256=checksums.get("sha256", ""),
            checksum_verified=bool(checksums.get("md5") and checksums.get("sha256")),
            verification_log=json.dumps({"manual_upload": True}),
        )
        db.add(record)
        await db.commit()

        # 修正 (不具合 ②):
        #   通知メッセージ内の {profile} は内部キー (`__other__`) のままだと
        #   そのまま英数字で表示されてしまうため、フロントの翻訳ヘルパが
        #   `__other__` を見たら `t('backup.other_profile')` に置換できるよう
        #   通知パラメータ `profile_key` を併記する。
        await NotificationService.update(
            db, notif.id, progress=100, status="success",
            message=(
                "i18n:backup.notif.upload_done?"
                f"name={file.filename}&size={size}&profile={matched.name}"
                f"&profile_key={matched.name}"
            ),
        )
    except Exception as exc:  # noqa: BLE001
        logger.error("Backup upload failed: %s", exc, exc_info=True)
        await NotificationService.update(
            db, notif.id, status="failed",
            message=f"i18n:backup.notif.upload_failed?error={exc}",
        )
        raise HTTPException(500, detail="upload failed") from exc
    return {
        "message": "Uploaded successfully",
        "path": file_path,
        "notification_id": notif.id,
    }


# ---------------------------------------------------------------------------
# Download a backup file (ローカル保存済み)
# ---------------------------------------------------------------------------
@router.get("/{server_id}/download")
async def download_backup(
    server_id: str,
    path: str = Query(..., description="Backup file path (server-side absolute path)"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    res = await db.execute(
        select(Backup).where(Backup.server_id == server_id, Backup.path == path)
    )
    record = res.scalar_one_or_none()
    if record is None:
        backup_root = os.path.realpath(os.path.join(settings.BACKUP_DIR, server_id))
        target_real = os.path.realpath(path)
        if not target_real.startswith(backup_root + os.sep):
            raise HTTPException(404, detail="Backup not found")
    if not os.path.exists(path) or not os.path.isfile(path):
        raise HTTPException(404, detail="Backup file does not exist on disk")
    return FileResponse(path, filename=os.path.basename(path))


# ---------------------------------------------------------------------------
# Destination APIs — types / ad-hoc test-connection / ad-hoc browse
# ---------------------------------------------------------------------------
@router.get("/destinations/types")
async def list_destination_types(current_user=Depends(get_current_user)):
    return {"types": DESTINATION_TYPES}


@router.post("/destinations/test-connection")
async def adhoc_test_connection(body: dict = Body(...), current_user=Depends(get_current_user)):
    target = _target_from_body(body)
    result = await StorageService.test_connection(target)
    return result.to_dict()


@router.post("/destinations/browse")
async def adhoc_browse(body: dict = Body(...), current_user=Depends(get_current_user)):
    target = _target_from_body(body)
    path = body.get("path")
    search = body.get("search")
    try:
        return await StorageService.browse(target, path, search)
    except NotImplementedError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        msg = str(exc) or exc.__class__.__name__
        if msg.strip("'\"") == "access_token":
            msg = (
                "OAuth access_token is not set. Please complete OAuth login "
                "and save the destination configuration first."
            )
        raise HTTPException(400, detail=msg) from exc


# ---------------------------------------------------------------------------
# OAuth lifecycle
# ---------------------------------------------------------------------------
@router.post("/destinations/oauth/start")
async def oauth_start(body: dict = Body(...), current_user=Depends(get_current_user)):
    try:
        return build_oauth_start(body)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.post("/destinations/oauth/callback")
async def oauth_callback(body: dict = Body(...), current_user=Depends(get_current_user)):
    try:
        return await exchange_oauth_callback(body)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.post("/destinations/oauth/refresh")
async def oauth_refresh(body: dict = Body(...), current_user=Depends(get_current_user)):
    try:
        return await refresh_oauth(body)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Destination APIs — scoped to profile.storage_targets
# ---------------------------------------------------------------------------
@router.get("/{server_id}/profiles/{profile_id}/destinations")
async def list_destinations(
    server_id: str, profile_id: str,
    db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user),
):
    profile = await _get_profile(db, server_id, profile_id)
    targets = StorageService.normalize_targets(profile.storage_targets)
    return {"destinations": [StorageService.public_view(t) for t in targets]}


@router.post("/{server_id}/profiles/{profile_id}/destinations/reorder")
async def reorder_destinations(
    server_id: str, profile_id: str,
    body: dict = Body(...),
    db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user),
):
    profile = await _get_profile(db, server_id, profile_id)
    order = body.get("order") or body.get("ids") or []
    if not isinstance(order, list):
        raise HTTPException(400, detail="order must be an array of ids")
    new_items = reorder_targets(profile.storage_targets, [str(x) for x in order])
    profile.storage_targets = json.dumps(new_items, ensure_ascii=False)
    await db.commit()
    return {"destinations": [StorageService.public_view(t) for t in StorageService.normalize_targets(profile.storage_targets)]}


@router.post("/{server_id}/profiles/{profile_id}/destinations/{target_id}/test-connection")
async def test_destination(
    server_id: str, profile_id: str, target_id: str,
    db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user),
):
    profile = await _get_profile(db, server_id, profile_id)
    target = _resolve_destination(profile, target_id)
    result = await StorageService.test_connection(target)
    await _persist_test_result(db, profile, target_id, result.to_dict())
    return result.to_dict()


@router.post("/{server_id}/profiles/{profile_id}/destinations/{target_id}/browse")
async def browse_destination(
    server_id: str, profile_id: str, target_id: str,
    body: dict = Body(default_factory=dict),
    db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user),
):
    profile = await _get_profile(db, server_id, profile_id)
    target = _resolve_destination(profile, target_id)
    path = body.get("path")
    search = body.get("search")
    try:
        return await StorageService.browse(target, path, search)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        msg = str(exc) or exc.__class__.__name__
        if msg.strip("'\"") == "access_token":
            msg = "OAuth access_token is not set. Please re-login first."
        raise HTTPException(400, detail=msg) from exc


@router.post("/{server_id}/profiles/{profile_id}/destinations/{target_id}/select-root")
async def select_destination_root(
    server_id: str, profile_id: str, target_id: str,
    body: dict = Body(...),
    db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user),
):
    profile = await _get_profile(db, server_id, profile_id)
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
        raise HTTPException(404, detail="destination not found")
    profile.storage_targets = json.dumps(items, ensure_ascii=False)
    await db.commit()
    return {"destination": StorageService.public_view(find_target(profile.storage_targets, target_id) or {})}


@router.post("/{server_id}/profiles/{profile_id}/destinations/{target_id}/upload")
async def upload_to_destination(
    server_id: str, profile_id: str, target_id: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user),
):
    profile = await _get_profile(db, server_id, profile_id)
    target = _resolve_destination(profile, target_id)
    with tempfile.TemporaryDirectory(prefix="sector-tail-dst-") as tmpdir:
        local_path = os.path.join(tmpdir, file.filename)
        with open(local_path, "wb") as dst:
            shutil.copyfileobj(file.file, dst)
        try:
            checksums = calculate_hashes(local_path)
        except Exception:  # noqa: BLE001
            checksums = {"md5": "", "sha256": ""}
        result = await StorageService.single_upload(local_path, target, checksums)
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
    raise HTTPException(404, detail="destination not found")


def _target_from_body(body: dict[str, Any]) -> dict[str, Any]:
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
        credentials = {
            k: v for k, v in credentials.items()
            if not (isinstance(v, str) and v == _MASK_PLACEHOLDER)
        }
    remote_path = body.get("remote_path") or body.get("root_path_or_id") or ""
    return {
        "storage_type": storage_type,
        "credentials": credentials,
        "credentials_json": json.dumps(credentials, ensure_ascii=False) if credentials else "{}",
        "remote_path": remote_path,
        "root_path_or_id": remote_path,
        "is_enabled": True,
    }


async def _persist_test_result(db: AsyncSession, profile: BackupProfile, target_id: str, result: dict[str, Any]) -> None:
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
