# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Server import session management service coordinating state transitions, staging, and port reservations.
JA: 状態遷移、ステージング、およびポート予約を統括するサーバーインポートセッション管理サービス。
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import shutil
import socket
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from core.config import settings
from core.ids import new_uuid7
from core.platform_utils import is_termux, termux_disk_usage
from fastapi import HTTPException
from models import AuditLog, ImportSession, ImportTask, MinecraftServer, User
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from services import server_removal
from services.import_state_store import (
    PAYLOAD_DIR_NAME,
    ImportStateStore,
    ListedFile,
    UnsafeListedPath,
    normalize_listed_path,
)
from services.path_safety import STAGING_ROOT_NAME, UPLOAD_ROOT_NAME, UnsafePathError, is_staging_name, resolve_within

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# 内部状態・種別・状態遷移表 (specification / architecture contract: 本モジュールが唯一の正)
# ──────────────────────────────────────────────

SESSION_STATUSES: frozenset[str] = frozenset(
    {
        "created",
        "uploading",
        "commit_pending",
        "extracting",
        "processing",
        "registering",
        "completed",
        "failed",
        "cancelling",
        "cancelled",
        "interrupted",
        "expired",
    }
)

IMPORT_TYPES: frozenset[str] = frozenset({"archive", "folder", "directory", "orphan"})

# EN: Session type of the file manager. Such sessions share the transfer and the cleanup, but not the import screens.
# JA: ファイルマネージャーのセッションの種別。転送と後片づけは共通だが、取り込みの画面には現れない。
FILE_UPLOAD = "files"

# specification の状態機械を忠実に写した遷移表。
#  - 正常系: created → uploading → commit_pending → extracting → processing
#           → registering → completed
#  - directory / orphan は created から直接 processing 相当へ (upload 系を
#    スキップ)〔判断 H-01〕
#  - EN: The steps after the upload return to commit_pending when the user has to choose something or try again.
#    JA: 利用者が何かを選ぶか、もう一度試す必要がある場合、アップロード後の各段階は commit_pending に戻る。
#  - 異常系: いずれからも failed / cancelling→cancelled / interrupted / expired
ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "created": frozenset({"uploading", "processing", "cancelling", "failed", "interrupted", "expired"}),
    "uploading": frozenset({"commit_pending", "extracting", "cancelling", "failed", "interrupted", "expired"}),
    "commit_pending": frozenset({"extracting", "processing", "cancelling", "failed", "interrupted", "expired"}),
    "extracting": frozenset({"processing", "commit_pending", "cancelling", "failed", "interrupted", "expired"}),
    "processing": frozenset({"registering", "completed", "commit_pending", "cancelling", "failed", "interrupted", "expired"}),
    "registering": frozenset({"completed", "commit_pending", "cancelling", "failed", "interrupted", "expired"}),
    "cancelling": frozenset({"cancelled", "failed"}),
    "completed": frozenset({"expired"}),
    "failed": frozenset({"expired"}),
    "cancelled": frozenset({"expired"}),
    "interrupted": frozenset({"uploading", "cancelling", "expired", "failed"}),
    "expired": frozenset(),
}

# PATCH で設定の更新を許可する状態 (全体編 specification)
_PATCHABLE_STATUSES: frozenset[str] = frozenset({"created", "uploading", "commit_pending", "interrupted"})

# ポート予約を保持する状態 (キャンセル・失敗・期限切れ等の終端では解放する)
_PORT_RESERVED_STATUSES: frozenset[str] = frozenset(
    {
        "created",
        "uploading",
        "commit_pending",
        "extracting",
        "processing",
        "registering",
        "interrupted",
    }
)

# フォルダマニフェストの件数上限
_MAX_MANIFEST_FILES: int = 2_000_000

# EN: Marks files of cancelled imports that are waiting to be deleted.
# JA: 取り消した取り込みの、削除待ちのファイルに付ける目印。
_TRASH_PREFIX = server_removal.TRASH_PREFIX

# EN: Maximum number of warnings kept per session.
# JA: 1 セッションに保存する警告の上限件数。
MAX_WARNINGS: int = 1000

# ストレージ安全余裕 (64MiB)。申告容量 * 許容率 に加えて要求する。
_STORAGE_SAFETY_MARGIN_BYTES: int = 64 * 1024 * 1024

# ──────────────────────────────────────────────
# エラー・ヘルパー
# ──────────────────────────────────────────────


def _err(status_code: int, code: str, i18n_key: str, params: Optional[dict[str, Any]] = None) -> HTTPException:
    """
    EN: Construct standard HTTPException payload containing stable code, i18n key, and parameters.
    JA: 安定エラーコード、i18n キー、およびパラメータを含む標準 HTTPException ペイロードを組み立てる。
    """
    return HTTPException(
        status_code=status_code,
        detail={"code": code, "i18n_key": i18n_key, "params": params or {}},
    )


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def staging_dir_for(session_id: str) -> Path:
    """
    EN: Resolve absolute filesystem path for session staging directory.
    JA: セッションの一時ステージングディレクトリの絶対ファイルパスを解決する。
    """
    servers = Path(settings.SERVERS_DIR).resolve()
    current = servers / STAGING_ROOT_NAME / session_id
    # EN: Sessions started by v0.0.12 or earlier keep their files next to SERVERS_DIR.
    # JA: v0.0.12 以前に始めたセッションのファイルは、SERVERS_DIR の隣にある。
    earlier = servers.parent / STAGING_ROOT_NAME / session_id
    return earlier if earlier.exists() and not current.exists() else current


def staging_for(session: ImportSession) -> Path:
    """
    EN: Working folder of a session. File uploads record theirs, because it has to be on the volume of their destination.
    JA: セッションの作業フォルダ。ファイルの送信では、送り先と同じボリュームに置く必要があるため、場所を記録している。
    """
    if session.import_type == FILE_UPLOAD:
        recorded = json.loads(session.config_json or "{}").get("staging")
        if recorded:
            return Path(recorded)
    return staging_dir_for(session.id)


def free_bytes_for(session: ImportSession) -> int:
    """
    EN: Free space on the volume that holds the working folder.
    JA: 作業フォルダがあるボリュームの空き容量。
    """
    if session.import_type == FILE_UPLOAD:
        staging = staging_for(session)
        if staging.parent.name == UPLOAD_ROOT_NAME:
            return int(shutil.disk_usage(staging.parent.parent).free)
    return _free_disk_bytes()


def validate_server_name(name: str) -> str:
    """
    EN: Return the name of the folder to create, rejecting names that would place it outside SERVERS_DIR.
    JA: 作成するフォルダの名前を返す。SERVERS_DIR の外に配置される名前は拒否する。
    """
    base = Path(settings.SERVERS_DIR).resolve()
    try:
        valid = "/" not in name and "\\" not in name and resolve_within(base, name).parent == base
    except UnsafePathError:
        valid = False
    if not valid or is_staging_name(name):
        raise _err(400, "IMPORT_VALIDATION", "api.servers.invalid_server_name", {"name": name})
    return name


def check_port_bindable(port: int) -> bool:
    """
    EN: Verify whether TCP port is bindable at OS socket level.
    JA: OS ソケットレベルで対象 TCP ポートに bind 可能か検証する。
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("0.0.0.0", int(port)))
        return True
    except OSError:
        return False


def _free_disk_bytes() -> int:
    """
    EN: Return available free disk space in bytes for staging volume.
    JA: ステージング配置先ボリュームの実空き容量をバイト数で返す。
    """
    if is_termux():
        usage = termux_disk_usage()
        return int(usage.get("free_gb", 0.0) * (1024**3))
    try:
        return int(shutil.disk_usage(settings.SERVERS_DIR).free)
    except OSError:
        # 取得不能時は安全側 (0 = 不足扱い) に倒す。
        logger.warning("ディスク空き容量の取得に失敗しました", exc_info=True)
        return 0


async def _is_name_in_use(db: AsyncSession, name: str, *, exclude_session_id: Optional[str] = None) -> bool:
    """
    EN: Check whether server name conflicts with active servers or reserved sessions.
    JA: 既存サーバー名または他セッションの予約名との重複を確認する。
    """
    result = await db.execute(select(MinecraftServer.id).where(MinecraftServer.name == name).limit(1))
    if result.first() is not None:
        return True
    query = select(ImportSession.id).where(
        ImportSession.target_server_name == name,
        ImportSession.deleted_at.is_(None),
        ImportSession.status.notin_(["cancelled", "failed", "expired", "completed"]),
    )
    if exclude_session_id:
        query = query.where(ImportSession.id != exclude_session_id)
    result = await db.execute(query.limit(1))
    return result.first() is not None


async def _is_folder_name_taken(db: AsyncSession, name: str, *, exclude_session_id: Optional[str] = None) -> bool:
    """
    EN: Also check folders on disk, because a conflict found after a long upload would come far too late.
    JA: ディスク上のフォルダとの重複も調べる。長いアップロードの後に分かるのでは遅すぎるため。
    """
    if (Path(settings.SERVERS_DIR) / name).exists():
        return True
    return await _is_name_in_use(db, name, exclude_session_id=exclude_session_id)


async def _owner_actor(db: AsyncSession, session: ImportSession) -> User:
    """
    EN: Resolve session owner user entity for audit log recording.
    JA: 監査ログ記録用にセッション所有ユーザーエンティティを解決する。
    """
    actor = await db.get(User, session.user_id)
    if actor is None:
        actor = User(id=session.user_id)
    return actor


# ──────────────────────────────────────────────
# 監査
# ──────────────────────────────────────────────


async def audit_import(db: AsyncSession, actor: User, action: str, session: ImportSession, detail: str) -> None:
    """
    EN: Record structured audit log event for import session lifecycle operations.
    JA: インポートセッションの操作イベントを構造化監査ログへ記録する。
    """
    target = session.target_server_name or ""
    if session.import_type == FILE_UPLOAD:
        action = action.replace("import.", "file.upload_", 1)
        target = json.loads(session.config_json or "{}").get("path") or "/"
    db.add(
        AuditLog(
            user_id=actor.id,
            action=action,
            target=target,
            detail=f"session_id={session.id} {detail}".strip(),
            ip_address="",
            server_id=session.server_id,
        )
    )


# ──────────────────────────────────────────────
# ポート予約
# ──────────────────────────────────────────────


async def reserve_port(db: AsyncSession, server_type: str, preferred: Optional[int]) -> tuple[int, Optional[int]]:
    """
    EN: Reserve available server ports for import session returning primary and secondary ports.
    JA: インポートセッション用に空きポートを予約し、プライマリおよびサブポート番号を返す。
    """
    result = await db.execute(select(MinecraftServer.port))
    server_ports: set[int] = {row[0] for row in result.all() if row[0] is not None}
    result = await db.execute(
        select(ImportSession.assigned_port).where(
            ImportSession.assigned_port.is_not(None),
            ImportSession.deleted_at.is_(None),
            ImportSession.status.in_(_PORT_RESERVED_STATUSES),
        )
    )
    session_reserved: set[int] = {row[0] for row in result.all()}

    stype_lower = (server_type or "").lower()
    is_bedrock = stype_lower == "bedrock"
    if preferred is not None:
        # EN: Allow sharing the same port across stopped servers to support server preparation and exclusive switching.
        # JA: サーバーの事前構築や排他切り替え運用を支えるため、停止中サーバー間での同一ポート設定を許容する。
        if not (1 <= preferred <= 65535):
            raise _err(409, "IMPORT_PORT_UNAVAILABLE", "api.import.port_unavailable", {"port": preferred})
        if preferred in session_reserved or not check_port_bindable(preferred):
            raise _err(409, "IMPORT_PORT_UNAVAILABLE", "api.import.port_unavailable", {"port": preferred})
        return preferred, (preferred + 1 if is_bedrock else preferred)

    used = server_ports | session_reserved
    if stype_lower in ("bedrock", "geyser_standalone", "bedrock_connect", "waterdogpe"):
        start = 19132
    elif stype_lower in ("velocity", "bungeecord"):
        start = 25577
    elif stype_lower == "viaproxy":
        start = 25568
    else:
        start = 25565
    for offset in range(max(1, settings.IMPORT_PORT_SCAN_LIMIT)):
        candidate = start + offset
        if candidate > 65535:
            break
        if candidate in used or not check_port_bindable(candidate):
            continue
        return candidate, (candidate + 1 if is_bedrock else candidate)
    raise _err(409, "IMPORT_PORT_UNAVAILABLE", "api.import.port_unavailable", {"port": start})


async def release_port_reservation(db: AsyncSession, session: ImportSession) -> None:
    """
    EN: Release reserved port numbers allocated to import session.
    JA: インポートセッションに割り当てられたポート予約を解放する。
    """
    if session.assigned_port is None and session.port_secondary is None:
        return
    session.assigned_port = None
    session.port_secondary = None
    await db.flush()


# ──────────────────────────────────────────────
# 警告追記 (config_json.warnings, 上限 1000)
# ──────────────────────────────────────────────


async def append_warnings(db: AsyncSession, session: ImportSession, items: list[dict[str, str]]) -> None:
    """
    EN: Append non-fatal import warnings to the session configuration, up to the limit.
    JA: 致命的でない取り込みの警告を、上限件数までセッション設定に追記する。
    """
    try:
        config = json.loads(session.config_json or "{}")
    except (ValueError, TypeError):
        config = {}
    warnings = config.get("warnings")
    if not isinstance(warnings, list):
        warnings = []
    config["warnings"] = warnings + items[: max(0, MAX_WARNINGS - len(warnings))]
    session.config_json = json.dumps(config, ensure_ascii=False)
    await db.flush()


async def append_warning(db: AsyncSession, session: ImportSession, code: str, path: str, detail: str) -> None:
    """
    EN: Append non-fatal import warning message to session configuration metadata.
    JA: セッション設定メタデータの warnings 配列へ非致命的警告メッセージを追記する。
    """
    await append_warnings(db, session, [{"code": code, "path": path, "detail": detail}])


# ──────────────────────────────────────────────
# 状態遷移 (specification)
# ──────────────────────────────────────────────


async def transition(db: AsyncSession, session: ImportSession, new_status: str) -> ImportSession:
    """
    EN: Transition import session lifecycle state according to permitted transition state machine.
    JA: 許可された状態遷移表に従ってインポートセッションのライフサイクル状態を遷移する。
    """
    if new_status not in SESSION_STATUSES:
        raise ValueError(f"unknown status: {new_status}")
    allowed = ALLOWED_TRANSITIONS.get(session.status, frozenset())
    if new_status not in allowed:
        raise ValueError(f"invalid transition: {session.status} -> {new_status}")
    session.status = new_status
    now = _utcnow()
    if new_status == "completed":
        session.completed_at = now
    elif new_status == "cancelled":
        session.cancelled_at = now
    elif new_status == "failed":
        session.failed_at = now
    await db.flush()
    return session


# ──────────────────────────────────────────────
# セッション CRUD
# ──────────────────────────────────────────────


def _manifest_contents(manifest: dict[str, Any]) -> tuple[list[ListedFile], list[str]]:
    """
    EN: Convert a file list sent as one document. Unsafe files are rejected, and unsafe folders are left out.
    JA: 1 つの文書で送られたファイル一覧を変換する。安全でないファイルは拒否し、安全でないフォルダは省く。
    """
    files = [
        ListedFile(str(item["path"]), int(item.get("size") or 0), float(item.get("last_modified") or 0))
        for item in manifest.get("files") or []
        if isinstance(item, dict) and item.get("path")
    ]
    dirs: list[str] = []
    for item in manifest.get("empty_dirs") or []:
        try:
            dirs.append(normalize_listed_path(str(item)))
        except UnsafeListedPath:
            continue
    try:
        for listed in files:
            normalize_listed_path(listed.path)
    except UnsafeListedPath as exc:
        raise _err(
            400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "folder_path_escape", "path": str(exc)}
        ) from None
    return files, dirs


def _prepare_folder_store(staging: Path, files: list[ListedFile], dirs: list[str]) -> None:
    store = ImportStateStore(staging)
    store.create()
    if files:
        store.register("manifest", files, dirs, final=True)


async def create_session(db: AsyncSession, *, user: User, import_type: str, payload: dict[str, Any]) -> ImportSession:
    """
    EN: Create new server import session validating disk space, names, and allocating staging area.
    JA: 空き容量およびサーバー名を検証し、ステージング領域を確保して新規インポートセッションを作成する。
    """
    if import_type not in ("archive", "folder"):
        raise _err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"import_type": import_type})

    # ── 申告容量・件数・形式の検証 ──
    file_name = str(payload.get("file_name") or "")
    folder_name = str(payload.get("folder_name") or "").strip()
    manifest = payload.get("manifest") or {}
    total_bytes = int(payload.get("total_bytes") or 0)
    total_files = 0
    empty_dirs: list[str] = []
    listed_files: list[ListedFile] = []
    if import_type == "archive":
        if not file_name:
            raise _err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "file_name_required"})
        if total_bytes <= 0:
            raise _err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "total_bytes_required"})
    elif not manifest:  # folder whose file list is registered separately
        total_files = int(payload.get("total_files") or 0)
        if not folder_name or total_files <= 0 or total_bytes < 0:
            raise _err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "folder_totals_required"})
        if total_files > _MAX_MANIFEST_FILES:
            raise _err(400, "IMPORT_TOO_LARGE", "api.import.too_large", {"total_files": total_files})
    else:  # folder with its complete file list
        files = manifest.get("files") or []
        if not isinstance(files, list):
            raise _err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "manifest_files_invalid"})
        listed_files, empty_dirs = _manifest_contents(manifest)
        total_files = int(manifest.get("total_files") or len(files))
        total_bytes = int(manifest.get("total_bytes") or 0)
        if total_files > _MAX_MANIFEST_FILES:
            raise _err(400, "IMPORT_TOO_LARGE", "api.import.too_large", {"total_files": total_files})

    # ── ストレージ事前確認  ──
    tolerance = max(100, int(settings.IMPORT_DECLARE_TOLERANCE_PERCENT))
    required_bytes = int(total_bytes * (tolerance / 100.0)) + _STORAGE_SAFETY_MARGIN_BYTES
    free_bytes = _free_disk_bytes()
    if free_bytes < required_bytes:
        raise _err(
            507,
            "IMPORT_STORAGE_EXHAUSTED",
            "api.import.storage_exhausted",
            {"free_bytes": free_bytes, "required_bytes": required_bytes},
        )

    # ── 名前候補の決定  ──
    requested_name = str(payload.get("target_server_name") or "").strip()
    if requested_name:
        candidate = requested_name
    elif folder_name:
        candidate = folder_name
    elif import_type == "folder":
        first_dir = next(
            (str(f.get("path", "")).split("/")[0] for f in (manifest.get("files") or []) if f.get("path")),
            "",
        )
        candidate = first_dir or (empty_dirs[0] if empty_dirs else "") or f"import-{new_uuid7()[:8]}"
    else:  # archive
        stem = Path(file_name).stem
        for suffix in (".tar.gz", ".tar.bz2", ".tar.xz"):
            if file_name.lower().endswith(suffix):
                stem = file_name[: -len(suffix)]
                break
        candidate = stem or f"import-{new_uuid7()[:8]}"
    candidate = candidate.strip() or f"import-{new_uuid7()[:8]}"

    candidate = validate_server_name(candidate)

    # EN: Number the suggested name when it is taken. The user can still change it before the import is completed.
    # JA: 候補の名前が使用中なら番号を付ける。取り込みが完了するまで、利用者はこの名前を変更できる。
    if not requested_name and (import_type == "archive" or folder_name):
        if await _is_folder_name_taken(db, candidate):
            base_name = candidate
            idx = 2
            while True:
                next_cand = f"{base_name}-{idx}"
                if not await _is_folder_name_taken(db, next_cand):
                    candidate = next_cand
                    break
                idx += 1
    elif await _is_folder_name_taken(db, candidate):
        raise _err(409, "IMPORT_NAME_IN_USE", "api.import.name_in_use", {"name": candidate})

    # ── ポート予約  ──
    server_type = str(payload.get("server_type") or "vanilla")
    preferred = payload.get("assigned_port")
    port: Optional[int] = None
    port_secondary: Optional[int] = None
    session = ImportSession(
        id=new_uuid7(),
        user_id=user.id,
        import_type=import_type,
        status="created",
        target_server_name=candidate,
        display_name=str(payload.get("display_name") or candidate),
        total_bytes=total_bytes,
        total_files=total_files,
        received_bytes=0,
        received_files=0,
        next_chunk_index=0,
        commit_requested=False,
        config_json=json.dumps(
            {
                "server_type": server_type,
                "source_name": file_name or candidate,
                "lists_received_files": bool(manifest),
                "warnings": [],
                "phase4_dispatched": False,
            },
            ensure_ascii=False,
        ),
        last_heartbeat=_utcnow(),
    )
    try:
        port, port_secondary = await reserve_port(db, server_type, preferred)
        session.assigned_port = port
        session.port_secondary = port_secondary
        db.add(session)
        await db.flush()
        await audit_import(db, user, "import.create", session, f"import_type={import_type} port={port}")
        if import_type == "folder":
            await asyncio.to_thread(_prepare_folder_store, staging_dir_for(session.id), listed_files, empty_dirs)
        await db.commit()
    except HTTPException:
        await db.rollback()
        raise
    except Exception:  # noqa: BLE001
        # 例外時はポート予約解放とロールバックを必ず行い、原因を隠さない。
        await db.rollback()
        await asyncio.to_thread(shutil.rmtree, staging_dir_for(session.id), True)
        logger.error("import セッション作成に失敗しました", exc_info=True)
        raise _err(500, "IMPORT_INTERNAL", "api.import.internal_error", {}) from None
    await db.refresh(session)
    return session


async def get_session_for_user(db: AsyncSession, session_id: str, user: User) -> ImportSession:
    """
    EN: Retrieve import session verifying ownership or administrative access.
    JA: 所有権または管理者権限を検証してインポートセッションを取得する。
    """
    result = await db.execute(
        select(ImportSession).where(
            ImportSession.id == session_id,
            ImportSession.deleted_at.is_(None),
            ImportSession.import_type != FILE_UPLOAD,
        )
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise _err(404, "IMPORT_NOT_FOUND", "api.import.not_found", {"id": session_id})
    if session.user_id != user.id and getattr(user, "role", "user") != "admin":
        raise _err(404, "IMPORT_NOT_FOUND", "api.import.not_found", {"id": session_id})
    return session


async def list_sessions(
    db: AsyncSession, user: User, *, offset: int, limit: int, status: Optional[str]
) -> tuple[list[ImportSession], int]:
    """
    EN: List paginated import sessions filtered by user ownership and administrative privilege.
    JA: ユーザー所有権および管理者権限に応じてフィルタリングされたインポートセッション一覧を返す。
    """
    listed = (ImportSession.deleted_at.is_(None), ImportSession.import_type != FILE_UPLOAD)
    query = select(ImportSession).where(*listed)
    count_query = select(func.count(ImportSession.id)).where(*listed)
    if getattr(user, "role", "user") != "admin":
        query = query.where(ImportSession.user_id == user.id)
        count_query = count_query.where(ImportSession.user_id == user.id)
    if status:
        query = query.where(ImportSession.status == status)
        count_query = count_query.where(ImportSession.status == status)
    total = (await db.execute(count_query)).scalar_one()
    result = await db.execute(
        query.order_by(ImportSession.created_at.desc()).offset(max(0, offset)).limit(max(1, limit))
    )
    return list(result.scalars().all()), int(total)


async def patch_session(db: AsyncSession, session: ImportSession, patch: dict[str, Any]) -> ImportSession:
    """
    EN: Update editable configuration parameters on active import session.
    JA: 有効なインポートセッションの編集可能設定パラメータを更新する。
    """
    if session.status not in _PATCHABLE_STATUSES:
        raise _err(409, "IMPORT_INVALID_STATE", "api.import.invalid_state", {"status": session.status})

    try:
        # ── 名前 (アトミックに競合確認 → 更新。自動改名はしない) ──
        if "target_server_name" in patch and patch["target_server_name"] is not None:
            new_name = str(patch["target_server_name"]).strip()
            if not new_name:
                raise _err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "name_empty"})
            validate_server_name(new_name)
            if new_name != session.target_server_name:
                if await _is_folder_name_taken(db, new_name, exclude_session_id=session.id):
                    raise _err(409, "IMPORT_NAME_IN_USE", "api.import.name_in_use", {"name": new_name})
                old_name = session.target_server_name
                session.target_server_name = new_name
                await audit_import(
                    db, await _owner_actor(db, session), "import.rename", session, f"from={old_name} to={new_name}"
                )
        if "display_name" in patch and patch["display_name"] is not None:
            session.display_name = str(patch["display_name"])

        # ── ポート変更 ──
        if "assigned_port" in patch and patch["assigned_port"] is not None:
            new_port = int(patch["assigned_port"])
            if not (1 <= new_port <= 65535):
                raise _err(409, "IMPORT_PORT_UNAVAILABLE", "api.import.port_unavailable", {"port": new_port})
            # EN: Allow sharing the same port across stopped servers while preventing collisions between concurrent import sessions.
            # JA: 停止中サーバー間での同一ポート設定を許容しつつ、同時進行中のインポートセッション間のポート競合を防止する。
            result = await db.execute(
                select(ImportSession.assigned_port).where(
                    ImportSession.assigned_port.is_not(None),
                    ImportSession.id != session.id,
                    ImportSession.deleted_at.is_(None),
                    ImportSession.status.in_(_PORT_RESERVED_STATUSES),
                )
            )
            session_reserved = {row[0] for row in result.all()}
            if new_port in session_reserved or not check_port_bindable(new_port):
                raise _err(409, "IMPORT_PORT_UNAVAILABLE", "api.import.port_unavailable", {"port": new_port})
            old_port = session.assigned_port
            session.assigned_port = new_port
            await audit_import(
                db, await _owner_actor(db, session), "import.port_change", session, f"from={old_port} to={new_port}"
            )
        if "port_secondary" in patch and patch["port_secondary"] is not None:
            session.port_secondary = int(patch["port_secondary"])

        # ── 設定 (config_json) の更新 ──
        try:
            config = json.loads(session.config_json or "{}")
        except (ValueError, TypeError):
            config = {}
        if patch.get("jar_file"):
            candidates = (config.get("attention") or {}).get("params", {}).get("candidates") or []
            if patch["jar_file"] not in candidates:
                raise _err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "invalid_jar_file"})
            config["jar_file"] = patch["jar_file"]
        for key in ("max_memory", "min_memory", "server_type", "mc_version", "java_version"):
            if key in patch and patch[key] is not None:
                val = patch[key]
                if key == "java_version":
                    cleaned_jv = str(val).strip()
                    if cleaned_jv and not re.match(r"^[A-Za-z0-9._-]{1,32}$", cleaned_jv):
                        raise _err(
                            400,
                            "IMPORT_VALIDATION",
                            "api.servers.invalid_java_version",
                            {"java_version": cleaned_jv},
                        )
                    val = cleaned_jv
                config[key] = val
        session.config_json = json.dumps(config, ensure_ascii=False)
        session.last_heartbeat = _utcnow()
        await db.commit()
    except HTTPException:
        await db.rollback()
        raise
    except Exception:  # noqa: BLE001
        await db.rollback()
        logger.error("import セッション更新に失敗しました (id=%s)", session.id, exc_info=True)
        raise _err(500, "IMPORT_INTERNAL", "api.import.internal_error", {}) from None
    await db.refresh(session)
    return session


async def cancel_session(db: AsyncSession, session: ImportSession, actor: User) -> ImportSession:
    """
    EN: Cancel import session idempotently, freeing reserved ports and cleaning up staging files.
    JA: 予約ポートを解放しステージングファイルを削除してインポートセッションを冪等にキャンセルする。
    """
    now = _utcnow()
    if session.status in ("cancelled", "failed", "expired"):
        # 冪等成功 (既に解放済み)
        return session
    if session.status == "completed":
        # 完了済みは論理削除のみ (監査保持。登録済みサーバーは削除しない)
        session.deleted_at = now
        await audit_import(db, actor, "import.cancel", session, "completed_deleted=1")
        await db.commit()
        return session

    try:
        if session.status != "cancelling":
            await transition(db, session, "cancelling")
        discarded = await asyncio.to_thread(_set_aside_staging, staging_for(session))
        # ポート予約解放
        await release_port_reservation(db, session)
        await transition(db, session, "cancelled")
        await audit_import(db, actor, "import.cancel", session, "")
        await db.commit()
    except Exception:  # noqa: BLE001
        await db.rollback()
        logger.error("import セッションキャンセルに失敗しました (id=%s)", session.id, exc_info=True)
        raise _err(500, "IMPORT_INTERNAL", "api.import.internal_error", {}) from None
    if discarded is not None:
        _start_removal(discarded)
    await db.refresh(session)
    return session


_removals: set[asyncio.Task[None]] = set()


def _set_aside_staging(staging: Path) -> Optional[Path]:
    """
    EN: Rename the received files so that nothing more can be added to them, and return their new location.
    JA: 受信したファイルの場所を改名して以後の書き込みを防ぎ、改名後の場所を返す。
    """
    if not staging.exists():
        return None
    discarded = staging.with_name(f"{_TRASH_PREFIX}{staging.name}")
    try:
        staging.rename(discarded)
    except OSError:
        # EN: Windows refuses to rename a folder with open files. The periodic cleanup removes it later.
        # JA: Windows では、開いているファイルを含むフォルダを改名できない。後で定期整理が削除する。
        logger.info("Import: the received files are still in use and will be removed later: %s", staging)
        return None
    return discarded


def _start_removal(path: Path) -> None:
    """
    EN: Delete in the background, because removing a very large folder can take longer than a request may wait.
    JA: 非常に大きなフォルダの削除はリクエストの待ち時間を超えることがあるため、裏で削除する。
    """

    async def _remove() -> None:
        try:
            await server_removal.remove_tree_detached(path)
        except OSError:
            logger.warning("ステージングの削除に失敗しました: %s", path, exc_info=True)

    task = asyncio.create_task(_remove())
    _removals.add(task)
    task.add_done_callback(_removals.discard)


# ──────────────────────────────────────────────
# EN: Background commit finalization worker dispatch.
# JA: インポート確定バックグラウンドワーカー起動ディスパッチ。
# ──────────────────────────────────────────────


async def maybe_dispatch_phase4(session_id: str) -> Optional[str]:
    """
    EN: Dispatch finalization commit worker if upload is completed and commit has been requested.
    JA: アップロードが完了し確定要求が出ている場合にインポート確定バックグラウンドワーカーを起動する。
    """
    # 循環 import とテストでのセッションファクトリ差し替えのため遅延 import。
    from database import AsyncSessionLocal

    from services import import_execution_worker
    from services import import_upload_service as upload_svc

    async with AsyncSessionLocal() as db:
        session = await db.get(ImportSession, session_id)
        if session is None:
            logger.warning("maybe_dispatch_phase4: セッションが見つかりません (id=%s)", session_id)
            return None
        try:
            config = json.loads(session.config_json or "{}")
        except (ValueError, TypeError):
            config = {}
        if config.get("phase4_dispatched"):
            return None  # 冪等: 既に起動済み
        if not session.commit_requested:
            return None

        is_local = session.import_type in ("directory", "orphan")
        if not is_local:
            # アップロード完了の確認 (archive: 受信バイト≧申告容量 / folder: マニフェスト突合)
            if session.import_type == "archive":
                complete = upload_svc._archive_upload_complete(session)
            else:
                complete = await upload_svc.folder_upload_complete(session)
            if not complete:
                return None
            # EN: A restart or a long pause marks a finished upload as interrupted, although nothing is missing.
            # JA: 再起動や長い中断により、すべて受信済みのアップロードも「中断」になっている場合がある。
            if session.status == "interrupted":
                await transition(db, session, "uploading")
            if session.status not in ("uploading", "commit_pending"):
                return None
        elif session.status != "created":
            return None

        # 一回性の印を先に永続化してから起動する (多重起動防止)
        config["phase4_dispatched"] = True
        session.config_json = json.dumps(config, ensure_ascii=False)
        task = ImportTask(
            task_id=new_uuid7(),
            session_id=session.id,
            phase="phase4",
            status="running",
            progress_percent=0,
        )
        db.add(task)
        if session.status == "uploading":
            await transition(db, session, "commit_pending")
        await db.commit()

        asyncio.create_task(import_execution_worker.run_import_execution(task.task_id, session.id))
        logger.info("Import background worker を起動しました (session=%s, task=%s)", session.id, task.task_id)
        return task.task_id


# ──────────────────────────────────────────────
# EN: Aggregated progress computation, startup recovery, and garbage collection.
# JA: 全体進捗算出・起動時復旧・セッション GC 処理。
# ──────────────────────────────────────────────

# アップロード系ステータスの状態 (GC の interrupted 判定対象)
_UPLOAD_PHASE_STATUSES: frozenset[str] = frozenset({"created", "uploading", "commit_pending"})
# commit finalization (永続化タスク) 実行中の状態 (起動時復旧の自動再開対象)
_PHASE4_STATUSES: frozenset[str] = frozenset({"extracting", "processing", "registering"})

# 全体進捗の重み (全体編 specification): (下限, 上限) = (lo, hi)
#   upload 系: upload 0-60 / extract 60-80 / process 80-92 / register 92-100
#   local (directory/orphan): scan 0-10 / process 10-60 / register 60-100
_PROGRESS_WEIGHTS_UPLOAD: dict[str, tuple[int, int]] = {
    "created": (0, 0),
    "uploading": (0, 60),
    "commit_pending": (0, 60),
    "extracting": (60, 80),
    "processing": (80, 92),
    "registering": (92, 100),
}
_PROGRESS_WEIGHTS_LOCAL: dict[str, tuple[int, int]] = {
    "created": (0, 10),  # scan 0-10 (created は scan 前の 0 地点)
    "processing": (10, 60),
    "registering": (60, 100),
}

# 速度・ETA の移動平均ウィンドウ: 直近 30 秒の受信バイト
_PROGRESS_WINDOW_SECONDS: float = 30.0
# 速度推定に必要な最小サンプル数 (データ 3 点未満は None)
_PROGRESS_MIN_SAMPLES: int = 3
# プロセス内の進捗サンプル保持 (セッションID → [(時刻, received_bytes), ...])。
# メモリリーク防止のため保持セッション数に上限を設け、終端化したセッションは
# GC / 完了遷移時に除去する。
_progress_samples: dict[str, list] = {}
_PROGRESS_SAMPLE_MAX_SESSIONS: int = 256


def _as_utc(value):
    """
    EN: Normalize datetime object to timezone-aware UTC datetime.
    JA: 日時オブジェクトをタイムゾーン情報を持つ UTC 日時へ正規化する。
    """
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


async def _latest_task_progress(session_id: str) -> int:
    """
    EN: Return latest task progress percentage for import session.
    JA: インポートセッションの最新タスク進捗率数値を返す。
    """
    from database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(ImportTask.progress_percent)
            .where(ImportTask.session_id == session_id)
            .order_by(ImportTask.created_at.desc())
            .limit(1)
        )
        row = result.first()
    if row is None or row[0] is None:
        return 0
    return max(0, min(100, int(row[0])))


def _estimate_speed_and_eta(session: ImportSession) -> tuple[Optional[float], Optional[int]]:
    """
    EN: Estimate upload transfer speed and remaining ETA from moving average of received bytes.
    JA: 受信バイト数の移動平均からアップロード転送速度および残り所要時間を推定する。
    """
    if session.status not in _UPLOAD_PHASE_STATUSES:
        return None, None
    now = _utcnow()
    samples = _progress_samples.get(session.id)
    if samples is None:
        samples = []
        _progress_samples[session.id] = samples
        if len(_progress_samples) > _PROGRESS_SAMPLE_MAX_SESSIONS:
            # 最も古く追加されたセッションから除去 (dict は挿入順)
            _progress_samples.pop(next(iter(_progress_samples)))
    samples.append((now, int(session.received_bytes)))
    from datetime import timedelta as _td

    cutoff = now - _td(seconds=_PROGRESS_WINDOW_SECONDS)
    while samples and samples[0][0] < cutoff:
        samples.pop(0)
    if len(samples) < _PROGRESS_MIN_SAMPLES:
        return None, None
    elapsed = (samples[-1][0] - samples[0][0]).total_seconds()
    if elapsed <= 0:
        return None, None
    bps = max(0.0, (samples[-1][1] - samples[0][1]) / elapsed)
    remaining = max(0, int(session.total_bytes) - int(session.received_bytes))
    if remaining <= 0:
        return bps, 0
    if bps <= 0:
        return bps, None
    return bps, int(remaining / bps)


async def compute_session_progress(session: ImportSession) -> dict[str, Any]:
    """
    EN: Calculate aggregated overall import session progress percentage and transfer metrics.
    JA: インポートセッション全体の集約進捗率および転送メトリクスを算出する。
    """
    if session.status == "completed":
        return {
            "overall_percent": 100,
            "phase": "completed",
            "phase_percent": 100,
            "bytes_per_sec": None,
            "eta_seconds": None,
        }

    is_local = session.import_type in ("directory", "orphan")
    weights = _PROGRESS_WEIGHTS_LOCAL if is_local else _PROGRESS_WEIGHTS_UPLOAD
    bounds = weights.get(session.status)
    if bounds is None:
        # 終端・異常系は 0 (重み表に無い状態)
        return {
            "overall_percent": 0,
            "phase": session.status,
            "phase_percent": 0,
            "bytes_per_sec": None,
            "eta_seconds": None,
        }
    lo, hi = bounds

    phase_percent = 0
    if session.status in _UPLOAD_PHASE_STATUSES and not is_local:
        if session.import_type == "archive":
            if int(session.total_bytes) > 0:
                phase_percent = int(int(session.received_bytes) * 100 / int(session.total_bytes))
        elif int(session.total_bytes) > 0:
            phase_percent = int(int(session.received_bytes) * 100 / int(session.total_bytes))
        elif int(session.total_files) > 0:
            phase_percent = int(int(session.received_files) * 100 / int(session.total_files))
    elif session.status in _PHASE4_STATUSES:
        phase_percent = await _latest_task_progress(session.id)
    phase_percent = max(0, min(100, phase_percent))

    overall = lo + int((hi - lo) * phase_percent / 100)
    bps, eta = _estimate_speed_and_eta(session)
    return {
        "overall_percent": max(0, min(100, overall)),
        "phase": session.status,
        "phase_percent": phase_percent,
        "bytes_per_sec": bps,
        "eta_seconds": eta,
    }


def _remove_staging_tree(path: Path) -> None:
    """
    EN: Safely remove staging directory tree handling read-only file attributes.
    JA: 読み取り専用属性を適切に処理しながらステージングディレクトリツリーを物理削除する。
    """
    import os as _os
    import platform as _platform
    import stat as _stat

    if not path.exists():
        return

    def _force_remove_readonly(func, p, _exc) -> None:
        try:
            _os.chmod(p, _stat.S_IWRITE)
            func(p)
        except OSError:
            logger.warning("ステージング内のファイル削除に失敗しました: %s", p, exc_info=True)

    if _platform.system().lower() == "windows":
        # EN: shutil.rmtree introduced onexc in Python 3.12 while Python 3.11 requires onerror.
        # JA: shutil.rmtree の onexc 引数は Python 3.12 以降専用のため、3.11 では onerror を使用する。
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=_force_remove_readonly)
        else:
            shutil.rmtree(path, onerror=_force_remove_readonly)
    else:
        shutil.rmtree(path)


def _remove_discarded_staging() -> None:
    """
    EN: Remove files of cancelled imports whose deletion did not finish before a restart.
    JA: 取り消した取り込みのうち、再起動までに削除が終わらなかったファイルを取り除く。
    """
    servers = Path(settings.SERVERS_DIR).resolve()
    for root in (servers / STAGING_ROOT_NAME, servers.parent / STAGING_ROOT_NAME):
        for path in root.glob(f"{_TRASH_PREFIX}*"):
            if server_removal.is_handled(path):
                continue
            try:
                server_removal.remove_tree(path)
            except OSError:
                logger.warning("ステージングの削除に失敗しました: %s", path, exc_info=True)


def _adopt_received_files(staging: Path, manifest: dict[str, Any], received: list[str]) -> None:
    """
    EN: Move files received by v0.0.12 or earlier into the payload folder and record them in a state store.
    JA: v0.0.12 以前が受信したファイルを payload フォルダへ移し、受信状態のストアに記録する。
    """
    store = ImportStateStore(staging)
    if store.exists():
        return
    children = list(staging.iterdir()) if staging.exists() else []
    incoming = staging / f"{PAYLOAD_DIR_NAME}.incoming"
    incoming.mkdir(parents=True, exist_ok=True)
    for child in children:
        if child != incoming:
            child.rename(incoming / child.name)
    incoming.rename(store.payload)
    store.create()
    files, dirs = _manifest_contents(manifest)
    store.register("manifest", files, dirs, final=True)
    store.adopt(received)


async def move_file_lists_out_of_database() -> None:
    """
    EN: Convert sessions that still hold their whole file list in the main database, as v0.0.12 or earlier wrote it.
        Finished sessions only drop the list.
    JA: v0.0.12 以前の形式で、ファイル一覧全体を主データベースに持つセッションを変換する。
        終了済みのセッションでは、一覧を取り除くだけにする。
    """
    from database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(ImportSession.id).where(
                ImportSession.import_type == "folder", ImportSession.config_json.contains('"manifest": {')
            )
        )
        session_ids = list(result.scalars().all())
    for session_id in session_ids:
        try:
            async with AsyncSessionLocal() as db:
                session = await db.get(ImportSession, session_id)
                if session is None:
                    continue
                config = json.loads(session.config_json or "{}")
                manifest = config.pop("manifest", None) or {}
                received = config.pop("received_files", None) or []
                for key in ("empty_dirs", "empty_dirs_created", "storage_checked_received"):
                    config.pop(key, None)
                config["lists_received_files"] = True
                unfinished = session.status in _UPLOAD_PHASE_STATUSES or session.status == "interrupted"
                if unfinished and session.deleted_at is None:
                    await asyncio.to_thread(_adopt_received_files, staging_dir_for(session_id), manifest, received)
                session.config_json = json.dumps(config, ensure_ascii=False)
                await db.commit()
        except Exception:  # noqa: BLE001
            # EN: One damaged session must not keep the application from starting.
            # JA: 1 件の壊れたセッションのために、アプリの起動を止めない。
            logger.error("Import: could not convert the file list of session %s", session_id, exc_info=True)


async def recover_sessions_on_startup() -> None:
    """
    EN: Recover active import sessions upon backend restart, resuming interrupted commit tasks.
    JA: バックエンド再起動時に有効セッションを復旧し、中断された確定タスクを再開する。
    """
    from database import AsyncSessionLocal

    from services import file_upload_service, import_execution_worker

    await move_file_lists_out_of_database()

    resume: list[tuple[str, str]] = []  # (task_id, session_id)
    placing: list[str] = []
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(ImportSession).where(ImportSession.deleted_at.is_(None)))
        sessions = list(result.scalars().all())
        interrupted = 0
        for session in sessions:
            try:
                if session.import_type == FILE_UPLOAD and session.status in ("commit_pending", "processing"):
                    # EN: Everything has been received. Those with a question keep waiting for the user.
                    # JA: すべて受信済み。質問が出ているものは、そのまま利用者の答えを待つ。
                    if session.status == "processing" or not json.loads(session.config_json or "{}").get("attention"):
                        placing.append(session.id)
                elif session.status in _PHASE4_STATUSES:
                    task_result = await db.execute(
                        select(ImportTask.task_id)
                        .where(
                            ImportTask.session_id == session.id,
                            ImportTask.status == "running",
                        )
                        .order_by(ImportTask.created_at.desc())
                        .limit(1)
                    )
                    row = task_result.first()
                    if row is not None:
                        resume.append((row[0], session.id))
                    else:
                        # commit finalization 状態だが永続化タスクが running でない = 状態不明確
                        await transition(db, session, "interrupted")
                        interrupted += 1
                elif session.status in _UPLOAD_PHASE_STATUSES:
                    await transition(db, session, "interrupted")
                    interrupted += 1
                elif session.status == "cancelling":
                    # 停止中に中断されたキャンセルを完了させる (冪等)
                    staging = staging_for(session)
                    if staging.exists():
                        await asyncio.to_thread(_remove_staging_tree, staging)
                    await release_port_reservation(db, session)
                    await transition(db, session, "cancelled")
            except Exception:  # noqa: BLE001
                # 1 セッションの復旧失敗で他の復旧を止めない (記録して継続)。
                logger.error("セッション復旧に失敗しました (id=%s)", session.id, exc_info=True)
        await db.commit()

    for task_id, session_id in resume:
        try:
            asyncio.create_task(import_execution_worker.run_import_execution(task_id, session_id))
            logger.info("Import background worker を自動再開しました (session=%s, task=%s)", session_id, task_id)
        except Exception:  # noqa: BLE001
            logger.error("Import background worker の自動再開に失敗しました (session=%s)", session_id, exc_info=True)
    for session_id in placing:
        file_upload_service.start_placement(session_id)
    _progress_samples.clear()
    if resume or interrupted:
        logger.info("起動時復旧が完了しました (再開=%d, interrupted=%d)", len(resume), interrupted)


def kept_data(session: ImportSession) -> Optional[dict[str, Any]]:
    """
    EN: Tell how much of an unfinished upload is on the disk, and when the periodic cleanup below will remove it.
    JA: 終わっていないアップロードがディスクに残している量と、下の定期整理で削除される時期を返す。
    """
    waiting = session.status in _UPLOAD_PHASE_STATUSES or session.status == "interrupted"
    used_at = _as_utc(session.last_heartbeat) or _as_utc(session.updated_at)
    if not waiting or session.received_bytes <= 0 or used_at is None:
        return None
    config = json.loads(session.config_json or "{}")
    days = timedelta(days=max(1, int(settings.IMPORT_COMPLETED_RETENTION_DAYS)))
    return {"bytes": max(int(config.get("stored_bytes") or 0), int(session.received_bytes)), "until": used_at + days}


async def gc_import_sessions() -> None:
    """
    EN: Garbage collect expired and completed import sessions, reclaiming staging disk space.
    JA: 期限切れおよび完了済みインポートセッションを GC 回収し、ステージング容量を解放する。
    """
    from datetime import timedelta as _td

    from database import AsyncSessionLocal

    from services import file_upload_service

    now = _utcnow()
    interrupt_after = _td(minutes=max(1, int(settings.IMPORT_INTERRUPT_MINUTES)))
    expire_after = _td(days=max(1, int(settings.IMPORT_COMPLETED_RETENTION_DAYS)))

    n_interrupted = 0
    n_expired = 0
    n_deleted = 0
    n_cleaned = 0
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(ImportSession).options(defer(ImportSession.config_json)).where(ImportSession.deleted_at.is_(None))
        )
        sessions = list(result.scalars().all())
        for session in sessions:
            try:
                if session.status in _UPLOAD_PHASE_STATUSES:
                    heartbeat = _as_utc(session.last_heartbeat) or _as_utc(session.updated_at)
                    if heartbeat is not None and now - heartbeat > interrupt_after:
                        await transition(db, session, "interrupted")
                        _progress_samples.pop(session.id, None)
                        n_interrupted += 1
                elif session.status == "interrupted":
                    base = _as_utc(session.updated_at) or _as_utc(session.last_heartbeat)
                    if base is not None and now - base > expire_after:
                        await db.refresh(session, ["config_json"])
                        if session.import_type == FILE_UPLOAD:
                            await file_upload_service.put_back_originals(session)
                        await transition(db, session, "expired")
                        await release_port_reservation(db, session)
                        staging = staging_for(session)
                        if staging.exists():
                            await asyncio.to_thread(_remove_staging_tree, staging)
                        _progress_samples.pop(session.id, None)
                        n_expired += 1
                elif session.status == "completed":
                    completed_at = _as_utc(session.completed_at)
                    if completed_at is not None and now - completed_at > expire_after:
                        # 完了データは保持期間後に論理削除 (監査保持)
                        session.deleted_at = now
                        _progress_samples.pop(session.id, None)
                        n_deleted += 1
                elif session.status in ("failed", "cancelled"):
                    await db.refresh(session, ["config_json"])
                    staging = staging_for(session)
                    if staging.exists():
                        await asyncio.to_thread(_remove_staging_tree, staging)
                        n_cleaned += 1
            except Exception:  # noqa: BLE001
                # 1 セッションの GC 失敗で他の GC を止めない (記録して継続)。
                logger.error("セッション GC に失敗しました (id=%s)", session.id, exc_info=True)
        await db.commit()
    await asyncio.to_thread(_remove_discarded_staging)
    if n_interrupted or n_expired or n_deleted or n_cleaned:
        logger.info(
            "インポート GC を実行しました (interrupted=%d, expired=%d, 論理削除=%d, 残骸整理=%d)",
            n_interrupted,
            n_expired,
            n_deleted,
            n_cleaned,
        )


async def gc_loop() -> None:
    """GC のバックグラウンドループ (REQ-023)。main.py の lifespan から起動する。

    ``IMPORT_GC_INTERVAL_SECONDS`` (既定 60 秒) 周期で ``gc_import_sessions()``
    を呼ぶ。例外はループ内で捕捉して継続し (既存 retention_cleanup_loop 等と
    同じパターン)、asyncio.CancelledError は再送出して graceful shutdown に
    従う (§11)。
    """
    interval = max(1, int(settings.IMPORT_GC_INTERVAL_SECONDS))
    while True:
        try:
            await gc_import_sessions()
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            # GC ループ全体の失敗でバックエンドを止めない (記録して継続)。
            logger.error("インポート GC ループで例外が発生しました", exc_info=True)
        await asyncio.sleep(interval)
