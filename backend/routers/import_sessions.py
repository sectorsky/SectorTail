"""[今回追加: インポート刷新 Part 02] 共通 Import Session 管理 API。

要件 REQ-002 / REQ-013 / REQ-014 / REQ-026 / REQ-029 / REQ-008(事前確認)。
全体編 §F-3 / 契約 §H-4 の確定仕様どおりに実装する。

エンドポイント:
  POST   /api/v1/import/sessions        (201) セッション作成
  PATCH  /api/v1/import/sessions/{id}   (200) 設定更新
  GET    /api/v1/import/sessions/{id}   (200) 詳細取得
  GET    /api/v1/import/sessions        (200) 一覧 (offset/limit/status)
  DELETE /api/v1/import/sessions/{id}   (200) キャンセル (冪等)
  PUT    /api/v1/import/sessions/{id}/chunks (200) チャンク/ファイル受信
         [今回追加: インポート刷新 Part 03]
  POST   /api/v1/import/sessions/{id}/commit (200) コミット (冪等)
         [今回追加: インポート刷新 Part 05]

- 全エンドポイントで認証 + 権限 ``server.create`` を要求する (require_permission)。
  新規権限は追加しない (§H-4)。非所有セッションは 404 (存在秘匿)〔REQ-029〕。
- エラーは §F-3 の形式 {"code","i18n_key","params"} (サービス層が送出)。
- GET/PATCH 成功時に last_heartbeat を現在時刻へ更新する〔補完 C-09〕。
- GET 応答の progress は Part 05 で追加された
  import_session_service.compute_session_progress (§F-7 の重み付け・
  直近 30 秒移動平均の速度・ETA) で算出する。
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
from schemas import ImportSessionCommit, ImportSessionCreate, ImportSessionOut, ImportSessionPatch
from services import import_session_service as svc
from services import import_upload_service as upload_svc  # [今回追加: Part 03]
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

router = APIRouter()

# 権限依存関数を共有インスタンス化する。
# require_permission("server.create") を各デコレータで都度呼ぶと別インスタンスになり、
# FastAPI の dependency_overrides (同一オブジェクトをキーとする) で差し替えできなく
# なるため、単一インスタンスを使い回す (テストで同一キーでオーバーライド可能)。
_REQUIRE_CREATE = require_permission("server.create")


def _load_config(session: ImportSession) -> dict[str, Any]:
    """config_json を安全に辞書化する (破損時は空 dict。握りつぶしではなく安全側)。"""
    try:
        value = json.loads(session.config_json or "{}")
    except (ValueError, TypeError):
        value = {}
    return value if isinstance(value, dict) else {}


def _error_out(session: ImportSession) -> Optional[dict[str, Any]]:
    """エラー情報の応答形式 (§F-3)。error_code 未設定時は None。"""
    if not session.error_code:
        return None
    return {
        "code": session.error_code,
        "i18n_key": session.error_detail or "api.import.internal_error",
        "params": {},
    }


def _resume_out(session: ImportSession) -> dict[str, Any]:
    """レジューム状態 (§F-3-3)。archive は次チャンク、folder は受信済み一覧。"""
    if session.import_type == "archive":
        return {"next_chunk_index": session.next_chunk_index}
    config = _load_config(session)
    received = config.get("received_files")
    return {"received_files": received if isinstance(received, list) else []}


async def _current_task_id(db: AsyncSession, session: ImportSession) -> Optional[str]:
    """セッションに紐づく最新タスクの task_id (実行中を優先)。

    relationship の遅延ロードは非同期セッションで MissingGreenlet となるため、
    明示的な SELECT で取得する。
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
    """ImportSession → ImportSessionOut (§F-3-3 の応答スキーマ)。"""
    config = _load_config(session)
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
        # [今回変更: インポート刷新 Part 05] 進捗を compute_session_progress で算出
        progress=await svc.compute_session_progress(session),
        error=_error_out(session),
        task_id=await _current_task_id(db, session),
        server_id=session.server_id,
        resume=_resume_out(session),
        warnings_count=warnings_count,
        created_at=session.created_at,
        updated_at=session.updated_at,
        last_heartbeat=session.last_heartbeat,
    )


@router.post("/sessions", status_code=201)
async def create_import_session(
    *, payload: ImportSessionCreate,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """セッション作成 (archive / folder)。201 で id・名前候補・ポート候補・
    ストレージ情報を返し、DB に status='created' の行と監査 import.create を記録する。"""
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
    *, session_id: str,
    payload: ImportSessionPatch,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """セッション設定更新 (許可状態のみ)。PATCH 成功で last_heartbeat 更新〔C-09〕。"""
    session = await svc.get_session_for_user(db, session_id, current_user)
    session = await svc.patch_session(db, session, payload.model_dump(exclude_none=True))
    return await _to_out(db, session)


@router.get("/sessions/{session_id}", response_model=ImportSessionOut)
async def get_import_session(
    *, session_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """セッション詳細取得。GET 成功で last_heartbeat 更新〔C-09〕。"""
    session = await svc.get_session_for_user(db, session_id, current_user)
    session.last_heartbeat = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(session)
    return await _to_out(db, session)


@router.get("/sessions")
async def list_import_sessions(
    *, offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    status: Annotated[Optional[str], Query()] = None,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """セッション一覧 (既定 limit=20・最大 100〔補完 C-24〕、status フィルタ)。

    一般ユーザーは本人のみ、管理者は全件 (REQ-029)。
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
    *, session_id: str,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """セッションのキャンセル (冪等)。ポート予約とステージングを解放し
    監査 import.cancel を記録する。終端状態への再 DELETE も成功 (200)。"""
    session = await svc.get_session_for_user(db, session_id, current_user)
    session = await svc.cancel_session(db, session, current_user)
    return await _to_out(db, session)


# ──────────────────────────────────────────────
# [今回追加: インポート刷新 Part 03] PUT /sessions/{id}/chunks
# ──────────────────────────────────────────────


def _required_header(request: Request, name: str) -> str:
    """必須ヘッダを取得する。欠落時は 400 IMPORT_VALIDATION (§F-3 形式)。"""
    value = request.headers.get(name)
    if value is None or value == "":
        raise svc._err(
            400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "header_required", "header": name}
        )
    return value


def _int_header(request: Request, name: str) -> int:
    """必須ヘッダを int として取得する。不正時は 400 IMPORT_VALIDATION。"""
    raw = _required_header(request, name)
    try:
        return int(raw)
    except (TypeError, ValueError):
        raise svc._err(
            400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "header_invalid", "header": name}
        ) from None


def _float_header(request: Request, name: str) -> float:
    """必須ヘッダを float として取得する。不正時は 400 IMPORT_VALIDATION。"""
    raw = _required_header(request, name)
    try:
        return float(raw)
    except (TypeError, ValueError):
        raise svc._err(
            400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "header_invalid", "header": name}
        ) from None


@router.put("/sessions/{session_id}/chunks")
async def upload_import_chunk(
    *, session_id: str,
    request: Request,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """チャンク/ファイル受信 (Part 03。REQ-003 / REQ-004 / REQ-005 / REQ-008 定期再確認)。

    - archive: ヘッダ ``X-Chunk-Index`` / ``X-Chunk-SHA256`` / ``X-Chunk-Size`` を
      解釈し、直列・冪等のチャンク受信を行う (§F-3-5)。
      応答: ``{"next_chunk_index","received_bytes","upload_complete"}``。
    - folder: ヘッダ ``X-File-Path`` / ``X-File-Size`` / ``X-File-Last-Modified`` を
      解釈し、マニフェスト突合つきで 1 ファイルを受信する。
      応答: ``{"received_files","total_files","upload_complete"}``。
    - 受信可能な状態は created / uploading / interrupted のみ。created /
      interrupted からの初回受信時は uploading へ遷移する (§F-2 遷移表)。
    - upload_complete 時は ``mark_upload_complete`` で遷移する
      (Part 05 確定契約: commit_requested 済みなら Phase 4 へ自動移行、
      未押下なら commit_pending で待機。REQ-006)。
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


# ──────────────────────────────────────────────
# [今回追加: インポート刷新 Part 05] POST /sessions/{id}/commit (REQ-006 / REQ-026)
# ──────────────────────────────────────────────


@router.post("/sessions/{session_id}/commit")
async def commit_import_session(
    *, session_id: str,
    payload: ImportSessionCommit,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """セッションのコミット (「インポートする」押下)。冪等 (REQ-006)。

    全体編 §F-3-6 / §F-2 の確定契約どおり:
      - 本体 ``{"eula_accepted": bool}``〔補完 C-18〕を ``config_json.eula_accepted``
        へ保存し、``commit_requested=true`` を永続化する。
      - 既に ``commit_requested=true`` なら冪等に成功応答する (再押下・通信再送)。
      - 監査 ``import.commit`` は初回のコミット要求時のみ記録する (冪等再送で
        監査が増殖しないようにする)。
      - アップロード完了済みなら ``maybe_dispatch_phase4`` を呼び Phase 4 を起動し、
        応答に ``task_id`` を含める。``config_json.phase4_dispatched`` による
        一回性保証のため、2 回目以降の commit では二重起動しない。
      - アップロード未完ならそのまま待機し、完了時 (mark_upload_complete) に
        自動移行する。
      - 終端状態 (completed/failed/cancelled/expired) からのコミットは
        409 IMPORT_INVALID_STATE〔補完 C-19 の類推。§F-3 の安定コード〕。
    """
    session = await svc.get_session_for_user(db, session_id, current_user)

    # 終端状態からのコミットは拒否 (進行中への再コミットは冪等成功とする)
    if not session.commit_requested and session.status in ("completed", "failed", "cancelled", "expired"):
        raise svc._err(
            409,
            "IMPORT_INVALID_STATE",
            "api.import.invalid_state",
            {"status": session.status, "reason": "commit_not_allowed"},
        )

    first_commit = not session.commit_requested

    # config_json.eula_accepted を保存し commit_requested=true を永続化する
    config = _load_config(session)
    config["eula_accepted"] = bool(payload.eula_accepted)
    session.config_json = json.dumps(config, ensure_ascii=False)
    session.commit_requested = True
    session.last_heartbeat = datetime.now(timezone.utc)
    if first_commit:
        await svc.audit_import(
            db, current_user, "import.commit", session, f"eula_accepted={bool(payload.eula_accepted)}"
        )
    await db.commit()
    await db.refresh(session)

    # アップロード完了済み (または commit_pending で待機中) なら Phase 4 を起動する。
    # maybe_dispatch_phase4 は冪等 (phase4_dispatched) かつ、未完の場合は None を
    # 返すだけで状態を変えないため、無条件に呼んでよい (§H-3 契約)。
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
