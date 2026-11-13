"""
EN: Local server registration router handling directory scans and unmanaged orphan server imports.
JA: ディレクトリスキャンおよび未管理孤立サーバーのローカル登録を処理するインポートルーター。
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

# EN: Reuse single permission dependency instance to support test dependency overrides.
# JA: テスト時の dependency_overrides 差し替えを可能にするため、権限依存インスタンスを再利用する。
_REQUIRE_CREATE = require_permission("server.create")

# EN: Active server statuses treated as in-use/transitioning (any state other than stopped is rejected).
# JA: 稼働中または状態遷移中とみなすサーバーステータス（stopped 以外は重複登録を拒否）。
_RUNNING_STATUSES = ("running", "starting", "stopping", "restarting")


def _resolve_path(raw_path: str) -> Path:
    """
    EN: Resolve directory path, enforcing boundary within configured servers root directory.
    JA: 入力パスを検証解決し、設定されたサーバー基底ディレクトリの境界内であることを検証する。
    """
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
    """
    EN: Check whether directory path is already registered by an existing server instance.
    JA: 指定されたディレクトリパスが既存のサーバーインスタンスに登録済みかを判定する。
    """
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
    *,
    body: dict,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """
    EN: Register existing local directory or orphan server through import session pipeline.
    JA: 既存ディレクトリまたは孤立サーバーをインポートセッション基盤経由で登録する。
    """
    import_type = str(body.get("import_type") or "").lower()
    if import_type not in ("directory", "orphan"):
        raise svc._err(
            400,
            "IMPORT_VALIDATION",
            "api.import.invalid_request",
            {"reason": "invalid_import_type", "import_type": import_type},
        )

    dir_path = _resolve_path(str(body.get("path") or body.get("directory") or ""))

    # EN: Enforce orphan server directories to reside directly within root servers directory.
    # JA: 孤立サーバーのディレクトリはサーバー基底ディレクトリ直下に存在することを検証する。
    if import_type == "orphan":
        base = Path(settings.SERVERS_DIR).resolve()
        if dir_path == base or base not in dir_path.parents:
            raise svc._err(403, "IMPORT_FORBIDDEN", "api.import.invalid_request", {"reason": "orphan_out_of_root"})

    if not dir_path.is_dir():
        raise svc._err(
            400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "dir_not_found", "path": str(dir_path)}
        )
    try:
        # EN: Pre-validate directory read permissions to fail early on restricted access.
        # JA: 権限不足時に早期エラーを返すため、ディレクトリ読み取り権限を事前確認する。
        with os.scandir(dir_path):
            pass
    except PermissionError:
        raise svc._err(
            403, "IMPORT_FORBIDDEN", "api.import.invalid_request", {"reason": "dir_permission_denied"}
        ) from None

    # EN: Reject already registered directories, especially when target server is currently running.
    # JA: 登録済みディレクトリの重複登録を拒絶し、対象が稼働中の場合は競合エラーを送出する。
    existing = await _registered_server_at(db, dir_path)
    if existing is not None:
        if (existing.status or "stopped") in _RUNNING_STATUSES or (existing.status or "") != "stopped":
            raise svc._err(409, "IMPORT_DIR_RUNNING", "api.import.dir_running", {"path": str(dir_path)})
        raise svc._err(409, "IMPORT_NAME_IN_USE", "api.import.name_in_use", {"name": existing.name})

    # EN: Validate requested Minecraft server platform type.
    # JA: 指定された Minecraft サーバー種別の有効性を検証する。
    server_type = str(body.get("server_type") or "").strip().lower()
    if server_type and server_type not in ALLOWED_SERVER_TYPES:
        raise svc._err(
            400,
            "IMPORT_VALIDATION",
            "api.import.invalid_request",
            {"reason": "invalid_server_type", "server_type": server_type},
        )

    # EN: Resolve unique target server name without automatic renaming.
    # JA: 自動改名は行わず、指定名またはディレクトリ名から一意なサーバー名を決定する。
    name = str(body.get("target_server_name") or body.get("name") or "").strip() or dir_path.name
    if not name:
        raise svc._err(400, "IMPORT_VALIDATION", "api.import.invalid_request", {"reason": "name_empty"})
    if await svc._is_name_in_use(db, name):
        raise svc._err(409, "IMPORT_NAME_IN_USE", "api.import.name_in_use", {"name": name})

    # EN: Reserve required primary and secondary ports for server type.
    # JA: サーバー種別に応じたメインポートおよび追加ポートを予約する。
    preferred = body.get("assigned_port") or body.get("port")
    try:
        preferred_port = int(preferred) if preferred is not None else None
    except (TypeError, ValueError):
        raise svc._err(409, "IMPORT_PORT_UNAVAILABLE", "api.import.port_unavailable", {"port": preferred}) from None
    port, port_secondary = await svc.reserve_port(db, server_type or "vanilla", preferred_port)

    # EN: Initialize import session record (skipping upload phase since files already exist locally).
    # JA: ローカルにファイルが実在するためアップロードをスキップしたインポートセッション行を作成する。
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

    # EN: Dispatch post-upload extraction and registration pipeline (idempotently guarded).
    # JA: ファイル展開・サーバー登録パイプラインを起動する（重複起動は設定フラグで防止）。
    task_id = await svc.maybe_dispatch_phase4(session.id)
    await db.refresh(session)
    return {"id": session.id, "status": session.status, "task_id": task_id}


@router.get("/local/directories", response_model=ImportLocalDirectoriesOut)
async def list_local_directories(
    *,
    db: DbSession,
    current_user: Annotated[User, Depends(_REQUIRE_CREATE)],
):
    """
    EN: List unregistered directories directly located under root servers directory.
    JA: サーバー基底ディレクトリ直下の未登録ディレクトリ一覧を返す。
    """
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

    # EN: Collect resolved directory paths of all registered servers.
    # JA: 既存登録済みサーバーの解決済みディレクトリパス一覧を取得する。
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
            # EN: Exclude symbolic links resolving outside servers root directory.
            # JA: サーバー基底ディレクトリ外へ解決されるシンボリックリンクを除外する。
            if entry_path == base or base not in entry_path.parents:
                continue
            # EN: Exclude directories already managed by existing servers.
            # JA: 既存サーバーに登録済みのディレクトリを除外する。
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

    # EN: Sort candidate directory items alphabetically (case-insensitive).
    # JA: 候補ディレクトリ一覧を大文字小文字を区別せずアルファベット順にソートする。
    items.sort(key=lambda x: x["name"].lower())
    return {"items": items}
