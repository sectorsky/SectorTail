"""[今回追加: インポート刷新 Part 04] ローカル登録 API (directory / orphan)。

要件 REQ-018 / REQ-019 / REQ-026 / REQ-029、全体編 §F-3-8 の確定契約どおり。

POST /api/v1/import/local (201)
  本体: {"import_type":"directory"|"orphan", "path":"...", "target_server_name"?,
         "server_type"?, "mc_version"?, "assigned_port"?, "max_memory"?,
         "min_memory"?, "eula_accepted"?}
  - directory: 既存ディレクトリをスキャン・検証して登録。稼働中は 409 IMPORT_DIR_RUNNING。
  - orphan: SERVERS_DIR 直下のみ許可 (現行 orphan_out_of_root 判定を踏襲)。
  - import_sessions 行を import_type=directory|orphan で作成 → import_tasks 生成
    → run_import_phase4 起動 (upload フェーズはスキップ。§F-2〔判断 H-01〕)。
  - 同名は自動上書きせず 409 IMPORT_NAME_IN_USE (ユーザー判断)。

スコープ外 (P2 厳守): コミット API・GC・通知配線は Part 05。旧 API の廃止は Part 06。
エラーは §F-3 の安定コード形式 (code / i18n_key / params)。
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Annotated, Optional

from core.config import settings
from core.dependencies import DbSession
from core.ids import new_uuid7
from core.security import require_permission
from fastapi import APIRouter, Depends, HTTPException
from models import ImportSession, MinecraftServer, User
from schemas import ImportLocalDirectoriesOut
from services import import_session_service as svc
from services.import_engine.minecraft_detect import ALLOWED_SERVER_TYPES
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

router = APIRouter()

# import_sessions と同じ理由で、依存関数は単一インスタンスを使い回す
# (テストの dependency_overrides で差し替え可能にするため)。
_REQUIRE_CREATE = require_permission("server.create")

# 稼働中とみなすサーバーステータス (stopped 以外は稼働/遷移中として拒否)
_RUNNING_STATUSES = ("running", "starting", "stopping", "restarting")


def _resolve_path(raw_path: str) -> Path:
    """入力パスを解決する。相対パスは SERVERS_DIR 基準で解決し逸脱を拒否する。解決不能・未入力は 400 IMPORT_VALIDATION。"""
    raw = (raw_path or "").strip()
    if not raw:
        raise svc._err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "path_required"})
    try:
        p = Path(raw)
        if not p.is_absolute():
            base = Path(settings.SERVERS_DIR).resolve()
            resolved = (base / p).resolve()
            if resolved == base or base not in resolved.parents:
                raise svc._err(403, "IMPORT_FORBIDDEN", "api.import.invalid_request", {"reason": "orphan_out_of_root"})
            return resolved
        return p.resolve()
    except HTTPException:
        raise
    except OSError:
        raise svc._err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "path_invalid"}) from None


async def _registered_server_at(db: AsyncSession, dir_path: Path) -> Optional[MinecraftServer]:
    """同一ディレクトリが既に登録済みかを返す (稼働中判定にも使用)。"""
    result = await db.execute(select(MinecraftServer))
    for server in result.scalars().all():
        if not server.directory:
            continue
        try:
            if Path(server.directory).resolve() == dir_path:
                return server
        except OSError:
            continue
    return None


@router.post("/local", status_code=201)
async def import_local(
    *, body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """既存ディレクトリ / Orphan を共通 Session 基盤経由で登録する (REQ-018)。"""
    import_type = str(body.get("import_type") or "").lower()
    if import_type not in ("directory", "orphan"):
        raise svc._err(
            400,
            "IMPORT_VALIDATION",
            "api.import.invalid_request",
            {"reason": "invalid_import_type", "import_type": import_type},
        )

    dir_path = _resolve_path(str(body.get("path") or body.get("directory") or ""))

    # orphan は SERVERS_DIR 直下のみ許可 (現行 orphan_out_of_root 判定を踏襲)
    if import_type == "orphan":
        base = Path(settings.SERVERS_DIR).resolve()
        if dir_path == base or base not in dir_path.parents:
            raise svc._err(403, "IMPORT_FORBIDDEN", "api.import.invalid_request", {"reason": "orphan_out_of_root"})

    if not dir_path.is_dir():
        raise svc._err(
            400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "dir_not_found", "path": str(dir_path)}
        )
    try:
        # 読み取り権限の事前確認 (現行 TSK-BUG-B の考え方を踏襲)
        with os.scandir(dir_path):
            pass
    except PermissionError:
        raise svc._err(
            403, "IMPORT_FORBIDDEN", "api.import.invalid_request", {"reason": "dir_permission_denied"}
        ) from None

    # 登録済みディレクトリの拒否と稼働中拒否 (409 IMPORT_DIR_RUNNING)
    existing = await _registered_server_at(db, dir_path)
    if existing is not None:
        if (existing.status or "stopped") in _RUNNING_STATUSES or (existing.status or "") != "stopped":
            raise svc._err(409, "IMPORT_DIR_RUNNING", "api.import.dir_running", {"path": str(dir_path)})
        raise svc._err(409, "IMPORT_NAME_IN_USE", "api.import.name_in_use", {"name": existing.name})

    # サーバー種別の検証
    server_type = str(body.get("server_type") or "").strip().lower()
    if server_type and server_type not in ALLOWED_SERVER_TYPES:
        raise svc._err(
            400,
            "IMPORT_VALIDATION",
            "api.import.invalid_request",
            {"reason": "invalid_server_type", "server_type": server_type},
        )

    # 名前の決定 (ユーザー指定 > ディレクトリ名。自動改名しない。REQ-013)
    name = str(body.get("target_server_name") or body.get("name") or "").strip() or dir_path.name
    if not name:
        raise svc._err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "name_empty"})
    if await svc._is_name_in_use(db, name):
        raise svc._err(409, "IMPORT_NAME_IN_USE", "api.import.name_in_use", {"name": name})

    # ポート予約 (REQ-014。既存の予約機構を再利用)
    preferred = body.get("assigned_port") or body.get("port")
    try:
        preferred_port = int(preferred) if preferred is not None else None
    except (TypeError, ValueError):
        raise svc._err(409, "IMPORT_PORT_UNAVAILABLE", "api.import.port_unavailable", {"port": preferred}) from None
    port, port_secondary = await svc.reserve_port(db, server_type or "vanilla", preferred_port)

    # import_sessions 行の作成 (upload 系フェーズをスキップするため commit_requested=True)
    config = {
        "server_type": server_type,
        "mc_version": str(body.get("mc_version") or ""),
        "max_memory": str(body.get("max_memory") or ""),
        "min_memory": str(body.get("min_memory") or ""),
        "eula_accepted": bool(body.get("eula_accepted")),
        "source_name": dir_path.name,
        "source_path": str(dir_path),
        "warnings": [],
        "phase4_dispatched": False,
    }
    session = ImportSession(
        id=new_uuid7(),
        user_id=current_user.id,
        import_type=import_type,
        status="created",
        target_server_name=name,
        display_name=str(body.get("display_name") or name),
        assigned_port=port,
        port_secondary=port_secondary,
        total_bytes=0,
        received_bytes=0,
        total_files=0,
        received_files=0,
        next_chunk_index=0,
        commit_requested=True,
        config_json=json.dumps(config, ensure_ascii=False),
        last_heartbeat=svc._utcnow(),
    )
    try:
        db.add(session)
        await db.flush()
        await svc.audit_import(db, current_user, "import.create", session, f"import_type={import_type} path={dir_path}")
        await db.commit()
    except Exception:  # noqa: BLE001
        await db.rollback()
        logger.error("local インポートセッションの作成に失敗しました", exc_info=True)
        raise svc._err(500, "IMPORT_INTERNAL", "api.import.internal_error", {}) from None

    # Phase 4 を起動する (一回性は config_json.phase4_dispatched で保証〔補完 C-20〕)
    task_id = await svc.maybe_dispatch_phase4(session.id)
    await db.refresh(session)
    return {"id": session.id, "status": session.status, "task_id": task_id}


@router.get("/local/directories", response_model=ImportLocalDirectoriesOut)
async def list_local_directories(
    *, db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """SERVERS_DIR 直下の未登録ディレクトリ一覧を返す (REQ-003 / REQ-004)。"""
    base = Path(settings.SERVERS_DIR).resolve()
    if not base.exists():
        try:
            base.mkdir(parents=True, exist_ok=True)
        except OSError:
            logger.warning("SERVERS_DIR の作成に失敗しました: %s", base, exc_info=True)
            raise svc._err(500, "IMPORT_DIRECTORY_LIST_FAILED", "api.import.directory_list_failed", {}) from None
    try:
        entries = list(os.scandir(base))
    except (OSError, PermissionError):
        logger.warning("SERVERS_DIR の走査に失敗しました: %s", base, exc_info=True)
        raise svc._err(500, "IMPORT_DIRECTORY_LIST_FAILED", "api.import.directory_list_failed", {}) from None

    # 既存登録済みサーバーの directory を resolved path で取得
    result = await db.execute(select(MinecraftServer.directory))
    registered_paths: set[Path] = set()
    for row in result.all():
        if row[0]:
            try:
                registered_paths.add(Path(row[0]).resolve())
            except OSError:
                continue

    items: list[dict[str, str]] = []
    for entry in entries:
        try:
            if not entry.is_dir(follow_symlinks=True):
                continue
            entry_path = Path(entry.path).resolve()
            # SERVERS_DIR 外へ解決されるシンボリックリンクは除外 (REQ-003 / 〔C-15〕)
            if entry_path == base or base not in entry_path.parents:
                continue
            # 既存登録済みディレクトリは除外 (REQ-003)
            if entry_path in registered_paths:
                continue
            items.append(
                {
                    "name": entry.name,
                    "path": entry.name,
                }
            )
        except OSError:
            continue

    # 大小文字を区別しない名前順でソート (REQ-003 / 〔C-12〕)
    items.sort(key=lambda x: x["name"].lower())
    return {"items": items}
