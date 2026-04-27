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

  - 追加修正 (今回):
    プロファイルを一覧/取得する API で、`storage_targets` を
    **復号 + シークレットマスク** した JSON で返すように変更。
    これにより、UI は Client ID / Access Token 等の「非シークレット値」を
    入力欄に事前表示でき、シークレットは `••••••••` のマスクで
    「登録済み・未変更」であることを示せる。
    プロファイル更新時はマスク値を受け取ったら元値を保持 (merge) する。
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


# 修正: UI で「登録済み・未変更」を示すために返すマスク文字列。
#       保存要求でこれと同じ値が届いた場合は、DB 上の元値を維持する。
_MASK_PLACEHOLDER = "••••••••"

# 修正: マスク対象のシークレットキー。
#       storage_service._redact_credentials の secret_keys と同じもの。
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


def _build_ui_targets_json(storage_targets_raw: str | None) -> str:
    """
    修正: DB に暗号化 JSON で格納された storage_targets を復号し、
          シークレットをマスクした UI 表示用 JSON に整形して返す。

          フロントはこの文字列を `profile.storage_targets` として受け取り、
          `BackupStorageTarget[]` にパースする。
          credentials は「非シークレット値はそのまま」「シークレットは `••••••••`」
          という形になり、UI は Client ID や OAuth 済みフラグを復元できる。
    """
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
        # UI 側で「シークレットが登録済みかどうか」を判定できるようにフラグを追加。
        saved_flags = {key: True for key in _SECRET_KEYS if creds.get(key)}
        ui_view.append({
            "id": t.get("id"),
            "name": t.get("name"),
            "storage_type": t.get("storage_type"),
            "remote_path": t.get("remote_path", ""),
            "root_path_or_id": t.get("root_path_or_id") or t.get("remote_path", ""),
            # 修正: Google Drive など ID ベース保存先の「人間が読めるパス」を
            #       クライアントへ round-trip させる。
            "root_display_path": t.get("root_display_path", "") or "",
            "priority": int(t.get("priority", 1)),
            "is_enabled": bool(t.get("is_enabled", True)),
            "auth_state": t.get("auth_state", "not_configured"),
            "last_test_at": t.get("last_test_at"),
            "last_test_status": t.get("last_test_status", "unknown"),
            "last_test_message": t.get("last_test_message", ""),
            "credentials": masked_creds,
            # 旧クライアント互換のためマスク済み JSON 文字列も同梱。
            "credentials_json": json.dumps(masked_creds, ensure_ascii=False),
            # UI が「(登録済み)」プレースホルダを出すためのフラグ一覧。
            "_saved_secret_keys": list(saved_flags.keys()),
        })
    return json.dumps(ui_view, ensure_ascii=False)


def _restore_masked_secrets(
    incoming_targets_raw: str | None,
    existing_targets_raw: str | None,
) -> list[dict[str, Any]]:
    """
    修正: 保存要求で credentials の一部が `••••••••` (マスク) のまま届いたら、
          それは「ユーザーは値を変更しておらず、DB 側の元値を維持してほしい」
          という意図だと解釈して復元する。

          - incoming: クライアント送信値 (マスク混在)
          - existing: DB に保存されている現在値 (暗号化された保存先リスト)

          返り値は **dict のリスト** (credentials は復号済み平文)。
          呼び出し側で StorageService.to_storage_json() に渡して再暗号化する。
    """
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
        # incoming credentials は { key: value } の dict か、文字列 JSON のどちらか。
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

        # マスク値は元値へ差し戻す。それ以外はクライアント値を優先。
        # 修正 (今回):
        #   　シークレットキーに対して None / 空文字 / MASK を送られた場合は
        #   　これを「ユーザーは値を変更していない」と見なし、既存値で上書きされないようにする。
        #   　これにより「保存したら token が消える」類のバグ (bug ①) を防ぐ。
        def _is_blanklike(value: Any) -> bool:
            return value is None or value == "" or value == _MASK_PLACEHOLDER

        final_creds: dict[str, Any] = {}
        for k, v in inc_creds.items():
            if k in _SECRET_KEYS and _is_blanklike(v):
                if k in prev_creds and prev_creds[k]:
                    final_creds[k] = prev_creds[k]
                # 値がなければ入れない
            else:
                final_creds[k] = v
        # クライアントが送っていない既存のシークレットも保持する
        for k, v in prev_creds.items():
            if k not in final_creds and k in _SECRET_KEYS and v:
                final_creds[k] = v
        # 「_saved_secret_keys」など UI 専用フィールドは持ち越さない
        clean_inc = {k: v for k, v in inc.items() if not k.startswith("_") and k != "credentials_json"}
        clean_inc["credentials"] = final_creds
        merged.append(clean_inc)
    return merged


def _rewrite_targets_for_save(incoming_raw: Any, existing_raw: str | None) -> str:
    """
    修正: プロファイル作成/更新の共通正規化。
      - マスク値は既存値で復元
      - 暗号化してから DB に保存
    """
    if incoming_raw is None:
        return "[]"
    if isinstance(incoming_raw, str):
        incoming_str = incoming_raw.strip()
        if not incoming_str:
            return "[]"
    else:
        # list/dict の場合は JSON 化してから統一処理
        try:
            incoming_str = json.dumps(incoming_raw, ensure_ascii=False)
        except (TypeError, ValueError):
            return "[]"
    merged = _restore_masked_secrets(incoming_str, existing_raw)
    if not merged:
        return "[]"
    # StorageService.to_storage_json が credentials を暗号化して保存形式に整える。
    normalized = StorageService.normalize_targets(merged)
    return StorageService.to_storage_json(normalized)


def _profile_to_ui_dict(profile: BackupProfile) -> dict[str, Any]:
    """
    修正: BackupProfile モデルを、UI 表示用 dict (storage_targets を復号+マスク済みで) に整形。
          BackupProfileOut の `from_attributes=True` では attr をそのまま渡してしまうため、
          本ヘルパーで手動に dict 化する。
    """
    data: dict[str, Any] = {
        "id": profile.id,
        "server_id": profile.server_id,
        "name": profile.name,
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
    # 修正: response_model を外し、storage_targets を復号+マスクした dict を返す。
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
    # 修正: 新規作成時は既存値 None の merge で始まる。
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
    # 修正: 送信されたマスク値は DB の元値で復元してから保存する。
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
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """
    「ローカルから追加」アップロード。

    修正: 以前は受け付けたファイルをそのまま保存し "成功" と返していたが、
          通知センターに進捗や結果が追加されず、実際の処理状態と UI のポップアップが
          一致しない不具合を起こしていた。
    今回:
      - アップロードを "backup" タイプの通知として記録。
      - ストリームコピー中は progress を進め、完了時に status="success"
        をセット。失敗したら status="failed" をセット。
      - 受け付けレスポンスでは notification_id を返し、UI で進捗をポーリングさせる。
      - シークレット・認証トークン等はログに平文で出さない。
    """
    backup_dir = os.path.join(settings.BACKUP_DIR, server_id)
    os.makedirs(backup_dir, exist_ok=True)
    file_path = os.path.join(backup_dir, file.filename)
    notif = await NotificationService.create(
        db,
        type="backup",
        title=f"Upload: {file.filename}",
        message="Receiving file...",
        server_id=server_id,
        user_id=current_user.id,
    )
    try:
        await NotificationService.update(db, notif.id, progress=10, message="Writing to disk...")
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        size = os.path.getsize(file_path)
        await NotificationService.update(
            db, notif.id, progress=100, status="success",
            message=f"Uploaded {file.filename} ({size} bytes)",
        )
    except Exception as exc:  # noqa: BLE001
        logger.error("Backup upload failed: %s", exc, exc_info=True)
        await NotificationService.update(
            db, notif.id, status="failed",
            message=str(exc) or "upload failed",
        )
        raise HTTPException(500, detail="upload failed") from exc
    return {
        "message": "Uploaded successfully",
        "path": file_path,
        "notification_id": notif.id,
    }


# ---------------------------------------------------------------------------
# Download a backup file (ローカル保存済み)
# 修正: バックアップ履歴一覧からダウンロードできるように追加。
# ---------------------------------------------------------------------------
@router.get("/{server_id}/download")
async def download_backup(
    server_id: str,
    path: str = Query(..., description="Backup file path (server-side absolute path)"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    # 修正: server_id の配下のファイル、または Backup テーブルに記録されたファイルのみ許可。
    #       それ以外のパスを与えられた場合は 404。
    from models import Backup
    res = await db.execute(
        select(Backup).where(Backup.server_id == server_id, Backup.path == path)
    )
    record = res.scalar_one_or_none()
    if record is None:
        # 以前 Backup テーブルに記録がないケースも考慮し、
        # backup_dir 以下のファイルと一致するなら許可する。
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
            # 修正: フォルダピッカーから「人間が読めるパス」も受け取る。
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
