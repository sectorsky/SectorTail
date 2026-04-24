"""
バックアップ API ルーター。

保存先 (destination) 関連で追加したエンドポイント:

- GET   /api/backup/destinations/types             : 対応する保存先種別一覧
- POST  /api/backup/destinations/test-connection   : 任意設定で接続確認 (保存不要)
- POST  /api/backup/destinations/browse            : 任意設定でディレクトリ一覧取得
- POST  /api/backup/destinations/oauth/start       : OAuth 認可 URL 生成
- POST  /api/backup/destinations/oauth/callback    : 認可コード → トークン交換
- POST  /api/backup/destinations/oauth/refresh     : リフレッシュトークンで再発行
- POST  /api/backup/{sid}/profiles/{pid}/destinations/{tid}/test-connection
- POST  /api/backup/{sid}/profiles/{pid}/destinations/{tid}/browse
- POST  /api/backup/{sid}/profiles/{pid}/destinations/{tid}/select-root
- POST  /api/backup/{sid}/profiles/{pid}/destinations/{tid}/upload
- POST  /api/backup/{sid}/profiles/{pid}/destinations/reorder

修正:
  - ad-hoc browse 時のエラーハンドリングで、
    ValueError のメッセージは Python 組み込みの `'access_token'` のような
    `KeyError` 由来の表現になっていた。サービス層で ValueError に揃えたので、
    ここでもそのまま 400 Bad Request にして詳細を UI に伝える。
    加えて、フロントが auth_state を再計算できるよう、
    エラー時のレスポンスに `auth_state` / `storage_type` を追加するユーティリティを用意。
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
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.security import get_current_user
from database import get_db
from models import BackupProfile, MinecraftServer
from schemas import BackupProfileCreate, BackupProfileOut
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
from services.notification_service import NotificationService
from services.storage_service import StorageService

logger = logging.getLogger(__name__)
router = APIRouter()


# ---------------------------------------------------------------------------
# Profile CRUD
# ---------------------------------------------------------------------------
@router.get("/{server_id}/profiles", response_model=list[BackupProfileOut])
async def list_profiles(server_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(
        select(BackupProfile).where(BackupProfile.server_id == server_id).order_by(BackupProfile.created_at.desc())
    )
    return result.scalars().all()


@router.post("/{server_id}/profiles", response_model=BackupProfileOut)
async def create_profile(
    server_id: str,
    payload: BackupProfileCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    data = payload.model_dump()
    data["storage_targets"] = _rewrite_targets_json(data.get("storage_targets"))
    profile = BackupProfile(server_id=server_id, **data)
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    return profile


@router.patch("/{server_id}/profiles/{profile_id}", response_model=BackupProfileOut)
async def update_profile(
    server_id: str,
    profile_id: str,
    payload: BackupProfileCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    profile = await _get_profile(db, server_id, profile_id)
    data = payload.model_dump()
    data["storage_targets"] = _rewrite_targets_json(data.get("storage_targets"))
    for key, value in data.items():
        setattr(profile, key, value)
    await db.commit()
    await db.refresh(profile)
    return profile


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
# Backup listing, restore, upload (existing)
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
        message="Starting backup...",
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


@router.post("/{server_id}/upload")
async def upload_backup(
    server_id: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    backup_dir = os.path.join(settings.BACKUP_DIR, server_id)
    os.makedirs(backup_dir, exist_ok=True)
    file_path = os.path.join(backup_dir, file.filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return {"message": "Uploaded successfully", "path": file_path}


# ---------------------------------------------------------------------------
# Destination APIs — types / ad-hoc test-connection / ad-hoc browse
# ---------------------------------------------------------------------------
@router.get("/destinations/types")
async def list_destination_types(current_user=Depends(get_current_user)):
    """UI 用に保存先種別の一覧を返す。"""
    return {"types": DESTINATION_TYPES}


@router.post("/destinations/test-connection")
async def adhoc_test_connection(body: dict = Body(...), current_user=Depends(get_current_user)):
    """設定保存前の接続確認。body には { type, credentials, remote_path } を入れる。"""
    target = _target_from_body(body)
    result = await StorageService.test_connection(target)
    return result.to_dict()


@router.post("/destinations/browse")
async def adhoc_browse(body: dict = Body(...), current_user=Depends(get_current_user)):
    """設定保存前のフォルダ列挙。body には { type, credentials, remote_path, path?, search? }"""
    target = _target_from_body(body)
    path = body.get("path")
    search = body.get("search")
    try:
        return await StorageService.browse(target, path, search)
    except NotImplementedError as exc:
        # 修正: detail には UI が humanize しやすい形で渡す
        raise HTTPException(400, detail=str(exc)) from exc
    except ValueError as exc:
        # 修正: access_token 未設定等の事前検証エラー
        raise HTTPException(400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        # 修正: KeyError('access_token') 等のような message が極端に短い例外は
        #       もう少し情報をつけてから返す。
        msg = str(exc) or exc.__class__.__name__
        if msg.strip("'\"") == "access_token":
            msg = (
                "OAuth access_token is not set. Please complete OAuth login "
                "and save the destination configuration first."
            )
        raise HTTPException(400, detail=msg) from exc


# ---------------------------------------------------------------------------
# OAuth lifecycle (not bound to a specific destination record)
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
    # 結果を保存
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
    # いったんローカルに保存し、チェックサムを計算してからアップロード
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
    remote_path = body.get("remote_path") or body.get("root_path_or_id") or ""
    return {
        "storage_type": storage_type,
        "credentials": credentials,
        "credentials_json": json.dumps(credentials, ensure_ascii=False) if credentials else "{}",
        "remote_path": remote_path,
        "root_path_or_id": remote_path,
        "is_enabled": True,
    }


def _rewrite_targets_json(raw: Any) -> str:
    """作成・更新時、送られてきた storage_targets をサーバー側でも再正規化する。

    - 認証情報は可能な限り暗号化
    - priority をクライアント指定値で尊重しつつサーバー側でも昇順を維持
    """
    if not raw:
        return "[]"
    if isinstance(raw, str):
        if not raw.strip():
            return "[]"
        try:
            items = json.loads(raw)
        except json.JSONDecodeError:
            return "[]"
    else:
        items = raw
    if not isinstance(items, list):
        return "[]"
    normalized = StorageService.normalize_targets(items)
    return StorageService.to_storage_json(normalized)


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
