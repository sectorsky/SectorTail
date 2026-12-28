# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Common import session management router handling session creation, chunk uploads, status queries, and commits.
JA: セッション作成、チャンク受信、ステータス取得、および確定処理を統括する共通インポートセッション管理ルーター。
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Annotated, Any, Optional

from core.config import settings
from core.dependencies import DbSession
from core.security import require_permission
from fastapi import APIRouter, Depends, Query, Request
from models import ImportSession, ImportTask, User
from schemas import (
    ImportFilesRegister,
    ImportFilesSkip,
    ImportSessionCommit,
    ImportSessionCreate,
    ImportSessionOut,
    ImportSessionPatch,
)
from services import import_batch_service as batch_svc
from services import import_session_service as svc
from services import import_upload_service as upload_svc
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

router = APIRouter()

# EN: Reuse single permission dependency instance to support test dependency overrides.
# JA: テスト時の dependency_overrides 差し替えを可能にするため、権限依存インスタンスを再利用する。
_REQUIRE_CREATE = require_permission("server.create")


def _load_config(session: ImportSession) -> dict[str, Any]:
    """
    EN: Safely deserialize session config JSON into dictionary, falling back to empty dict on corruption.
    JA: セッションの config_json を安全に辞書へ復元し、破損時は安全側に倒して空辞書を返す。
    """
    try:
        value = json.loads(session.config_json or "{}")
    except (ValueError, TypeError):
        value = {}
    return value if isinstance(value, dict) else {}


def _error_out(session: ImportSession) -> Optional[dict[str, Any]]:
    """
    EN: Format error payload structure or return None if session is healthy.
    JA: エラー情報構造を整形し、セッションにエラーが設定されていない場合は None を返す。
    """
    if not session.error_code:
        return None
    return {
        "code": session.error_code,
        "i18n_key": session.error_detail or "api.import.internal_error",
        "params": {},
    }


# EN: Bookkeeping of the transfer that no client needs.
# JA: 転送の内部管理用で、クライアントには不要な項目。
_INTERNAL_CONFIG_KEYS = frozenset(
    {"chunk_meta", "storage_checked_received", "lists_received_files", "placing", "stored_bytes"}
)


def _upload_complete(session: ImportSession) -> bool:
    if session.import_type == "archive":
        return upload_svc._archive_upload_complete(session)
    return session.import_type == "folder" and 0 < session.total_files <= session.received_files


async def _current_task_id(db: AsyncSession, session: ImportSession) -> Optional[str]:
    """
    EN: Retrieve latest active task ID associated with import session using explicit query.
    JA: 明示的な SELECT クエリを用いてインポートセッションに紐づく最新のアクティブタスク ID を取得する。
    """
    result = await db.execute(
        select(ImportTask.task_id)
        .where(ImportTask.session_id == session.id)
        .order_by((ImportTask.status == "running").desc(), ImportTask.created_at.desc())
        .limit(1)
    )
    row = result.first()
    return row[0] if row else None


async def _to_out(db: AsyncSession, session: ImportSession) -> ImportSessionOut:
    """
    EN: Transform ImportSession database entity into API response schema with computed progress.
    JA: 算出された進捗情報を含めて ImportSession DB エンティティを API 応答スキーマへ変換する。
    """
    config = {key: value for key, value in _load_config(session).items() if key not in _INTERNAL_CONFIG_KEYS}
    warnings = config.get("warnings")
    warnings_count = len(warnings) if isinstance(warnings, list) else 0
    return ImportSessionOut(
        id=session.id,
        import_type=session.import_type,
        status=session.status,
        target_server_name=session.target_server_name,
        display_name=session.display_name,
        assigned_port=session.assigned_port,
        port_secondary=session.port_secondary,
        config=config,
        total_bytes=session.total_bytes,
        received_bytes=session.received_bytes,
        total_files=session.total_files,
        received_files=session.received_files,
        next_chunk_index=session.next_chunk_index,
        commit_requested=session.commit_requested,
        # EN: Calculate real-time upload and execution progress using moving-average telemetry.
        # JA: 移動平均速度テレメトリに基づいてリアルタイムのアップロードおよび実行進捗を算出する。
        progress=await svc.compute_session_progress(session),
        error=_error_out(session),
        task_id=await _current_task_id(db, session),
        server_id=session.server_id,
        resume=await upload_svc.get_resume_state(session),
        upload_complete=_upload_complete(session),
        kept=svc.kept_data(session),
        warnings_count=warnings_count,
        created_at=session.created_at,
        updated_at=session.updated_at,
        last_heartbeat=session.last_heartbeat,
    )


@router.post("/sessions", status_code=201)
async def create_import_session(
    *,
    payload: ImportSessionCreate,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """
    EN: Create new archive or folder import session, returning suggested name, port, and storage checks.
    JA: アーカイブまたはフォルダの新規インポートセッションを作成し、候補名・ポート・ストレージ判定を返す。
    """
    session = await svc.create_session(
        db,
        user=current_user,
        import_type=payload.import_type,
        payload=payload.model_dump(exclude_none=True),
    )
    tolerance = max(100, int(settings.IMPORT_DECLARE_TOLERANCE_PERCENT))
    required_bytes = int(session.total_bytes * (tolerance / 100.0)) + svc._STORAGE_SAFETY_MARGIN_BYTES
    free_bytes = await asyncio.to_thread(svc._free_disk_bytes)
    return {
        "id": session.id,
        "import_type": session.import_type,
        "status": session.status,
        "suggested_name": session.target_server_name,
        "suggested_port": session.assigned_port,
        "port_secondary": session.port_secondary,
        "storage": {
            "free_bytes": free_bytes,
            "required_bytes": required_bytes,
            "sufficient": free_bytes >= required_bytes,
        },
        "limits": {
            "chunk_size_bytes": settings.IMPORT_CHUNK_SIZE_BYTES,
            "folder_parallel": settings.IMPORT_FOLDER_PARALLEL,
            "max_extract_bytes": settings.IMPORT_MAX_EXTRACT_BYTES,
            "declare_tolerance_percent": settings.IMPORT_DECLARE_TOLERANCE_PERCENT,
        },
        "created_at": session.created_at.isoformat() if session.created_at else None,
    }


@router.patch("/sessions/{session_id}", response_model=ImportSessionOut)
async def patch_import_session(
    *,
    session_id: str,
    payload: ImportSessionPatch,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """
    EN: Update import session configuration and refresh session heartbeat timestamp.
    JA: インポートセッションの設定を更新し、セッションのハートビート更新日時を更新する。
    """
    session = await svc.get_session_for_user(db, session_id, current_user)
    async with upload_svc.session_lock(session.id):
        await db.refresh(session)
        session = await svc.patch_session(db, session, payload.model_dump(exclude_none=True))
    return await _to_out(db, session)


@router.get("/sessions/{session_id}", response_model=ImportSessionOut)
async def get_import_session(
    *,
    session_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """
    EN: Retrieve detailed import session status and update session heartbeat timestamp.
    JA: 詳細なインポートセッション状態を取得し、セッションのハートビート更新日時を更新する。
    """
    session = await svc.get_session_for_user(db, session_id, current_user)
    session.last_heartbeat = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(session)
    return await _to_out(db, session)


@router.get("/sessions")
async def list_import_sessions(
    *,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    status: Annotated[Optional[str], Query()] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """
    EN: List paginated import sessions filtered by optional status, scoped by user permission.
    JA: ユーザー権限スコープおよび任意のステータスフィルタに基づき、ページ分割されたインポートセッション一覧を返す。
    """
    if status is not None and status not in svc.SESSION_STATUSES:
        status = None
    sessions, total = await svc.list_sessions(
        db,
        current_user,
        offset=offset,
        limit=limit,
        status=status,
    )
    items = []
    for session in sessions:
        items.append((await _to_out(db, session)).model_dump())
    return {"items": items, "total": total, "offset": offset, "limit": limit}


@router.delete("/sessions/{session_id}", response_model=ImportSessionOut)
async def delete_import_session(
    *,
    session_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """
    EN: Idempotently cancel an import session, releasing reserved ports and staging storage.
    JA: インポートセッションを冪等にキャンセルし、予約ポートおよびステージング領域を解放する。
    """
    session = await svc.get_session_for_user(db, session_id, current_user)
    async with upload_svc.session_lock(session.id):
        await db.refresh(session)
        session = await svc.cancel_session(db, session, current_user)
    return await _to_out(db, session)


# -----------------------------------------------------------
# EN: Chunk and file upload helpers and endpoints
# JA: チャンクおよびファイルアップロード用ヘルパーとエンドポイント
# -----------------------------------------------------------


def _required_header(request: Request, name: str) -> str:
    """
    EN: Extract required header value or raise HTTP 400 validation error if missing or empty.
    JA: 必須ヘッダー値を取得し、欠落または空値の場合は HTTP 400 検証エラーを送出する。
    """
    value = request.headers.get(name)
    if value is None or value == "":
        raise svc._err(
            400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "header_required", "header": name}
        )
    return value


def _int_header(request: Request, name: str) -> int:
    """
    EN: Extract required integer header value or raise HTTP 400 validation error on parse failure.
    JA: 必須整数ヘッダー値を取得し、パース失敗時は HTTP 400 検証エラーを送出する。
    """
    raw = _required_header(request, name)
    try:
        return int(raw)
    except (TypeError, ValueError):
        raise svc._err(
            400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "header_invalid", "header": name}
        ) from None


def _float_header(request: Request, name: str) -> float:
    """
    EN: Extract required float header value or raise HTTP 400 validation error on parse failure.
    JA: 必須浮動小数点数ヘッダー値を取得し、パース失敗時は HTTP 400 検証エラーを送出する。
    """
    raw = _required_header(request, name)
    try:
        return float(raw)
    except (TypeError, ValueError):
        raise svc._err(
            400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "header_invalid", "header": name}
        ) from None


@router.put("/sessions/{session_id}/chunks")
async def upload_import_chunk(
    *,
    session_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """
    EN: Receive binary chunk stream for archive import or individual file payload for folder import.
    JA: アーカイブインポート用バイナリチャンクストリームまたはフォルダ用個別ファイルを受信する。
    """
    session = await svc.get_session_for_user(db, session_id, current_user)
    if session.import_type not in ("archive", "folder"):
        raise svc._err(
            409,
            "IMPORT_INVALID_STATE",
            "api.import.invalid_state",
            {"status": session.status, "reason": "import_type_not_uploadable"},
        )
    if session.status not in ("created", "uploading", "interrupted"):
        raise svc._err(409, "IMPORT_INVALID_STATE", "api.import.invalid_state", {"status": session.status})
    if session.status in ("created", "interrupted"):
        await svc.transition(db, session, "uploading")
        await db.commit()
        await db.refresh(session)

    if session.import_type == "archive":
        result = await upload_svc.handle_archive_chunk(
            db,
            session,
            chunk_index=_int_header(request, "X-Chunk-Index"),
            chunk_sha256=request.headers.get("X-Chunk-SHA256", ""),
            chunk_size=_int_header(request, "X-Chunk-Size"),
            body_stream=request.stream(),
        )
    else:
        result = await upload_svc.handle_folder_file(
            db,
            session,
            rel_path=_required_header(request, "X-File-Path"),
            declared_size=_int_header(request, "X-File-Size"),
            declared_mtime=_float_header(request, "X-File-Last-Modified"),
            body_stream=request.stream(),
        )
    if result.get("upload_complete"):
        await upload_svc.mark_upload_complete(db, session)
    return result


@router.post("/sessions/{session_id}/files")
async def register_import_files(
    *,
    session_id: str,
    payload: ImportFilesRegister,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """
    EN: Register one page of the file list, or the one archive. Repeating the list also resumes an earlier upload.
    JA: ファイル一覧の 1 ページ、または 1 つの圧縮ファイルを登録する。もう一度登録すると、以前のアップロードの再開にもなる。
    """
    session = await svc.get_session_for_user(db, session_id, current_user)
    return await batch_svc.register_files(
        db, session, scan=payload.scan, files=payload.files, dirs=payload.empty_dirs, final=payload.final
    )


@router.put("/sessions/{session_id}/batch")
async def upload_import_batch(
    *,
    session_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """
    EN: Receive many small files, or parts of large files, in one request.
    JA: 多数の小さなファイル、または大きなファイルの一部を、1 回のリクエストで受信する。
    """
    session = await svc.get_session_for_user(db, session_id, current_user)
    return await batch_svc.receive_batch(db, session, request.stream())


@router.put("/sessions/{session_id}/compare")
async def compare_import_samples(
    *,
    session_id: str,
    request: Request,
    discard: Annotated[bool, Query()] = False,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """
    EN: Check, before continuing, that partly received files are still the same as the sender's.
    JA: 続きを受信する前に、途中まで受信したファイルが送信側のものと同じかを確かめる。
    """
    session = await svc.get_session_for_user(db, session_id, current_user)
    return await batch_svc.find_differing(db, session, request.stream(), discard=discard)


@router.post("/sessions/{session_id}/skip")
async def skip_import_files(
    *,
    session_id: str,
    payload: ImportFilesSkip,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """
    EN: Leave out files that could not be sent, as chosen by the user.
    JA: 送れなかったファイルを、利用者の選択に従って除外する。
    """
    session = await svc.get_session_for_user(db, session_id, current_user)
    return await batch_svc.skip_files(db, session, current_user, payload.file_ids)


# -----------------------------------------------------------
# EN: Commit endpoint finalizing import pipeline
# JA: インポートパイプラインを確定するコミットエンドポイント
# -----------------------------------------------------------


@router.post("/sessions/{session_id}/commit")
async def commit_import_session(
    *,
    session_id: str,
    payload: ImportSessionCommit,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """
    EN: Idempotently commit import session, accepting EULA and dispatching server registration pipeline.
    JA: EULA 承諾を保存してサーバー登録・展開パイプラインを起動し、インポートセッションを冪等に確定する。
    """
    session = await svc.get_session_for_user(db, session_id, current_user)
    async with upload_svc.session_lock(session.id):
        await db.refresh(session)
        return await _commit(db, session, current_user, eula_accepted=bool(payload.eula_accepted))


async def _commit(db: AsyncSession, session: ImportSession, actor: User, *, eula_accepted: bool) -> dict[str, Any]:
    """
    EN: Record the consent and start the finalization when every file has been received.
    JA: 同意を記録し、すべてのファイルを受信済みなら確定処理を開始する。
    """
    # EN: Reject commit requests from terminal states unless already marked as commit requested.
    # JA: すでにコミット要求済みの場合を除き、終端状態からのコミット要求は拒絶する。
    if not session.commit_requested and session.status in ("completed", "failed", "cancelled", "expired"):
        raise svc._err(
            409,
            "IMPORT_INVALID_STATE",
            "api.import.invalid_state",
            {"status": session.status, "reason": "commit_not_allowed"},
        )

    first_commit = not session.commit_requested

    # EN: Record EULA acceptance preference into configuration and persist commit flag.
    # JA: EULA 承諾設定を構成辞書に記録し、コミット要求フラグを永続化する。
    config = _load_config(session)
    config["eula_accepted"] = eula_accepted
    config.pop("attention", None)
    session.config_json = json.dumps(config, ensure_ascii=False)
    session.commit_requested = True
    session.last_heartbeat = datetime.now(timezone.utc)
    if first_commit:
        await svc.audit_import(db, actor, "import.commit", session, f"eula_accepted={eula_accepted}")
    await db.commit()
    await db.refresh(session)

    # EN: Dispatch post-upload processing pipeline if upload is already completed.
    # JA: アップロード完了済みまたは確定待機中の場合、サーバー展開・登録パイプラインを起動する。
    task_id = await svc.maybe_dispatch_phase4(session.id)
    if task_id is None:
        task_id = await _current_task_id(db, session)

    await db.refresh(session)
    return {
        "id": session.id,
        "status": session.status,
        "commit_requested": session.commit_requested,
        "task_id": task_id,
    }
