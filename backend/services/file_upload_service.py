# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Uploads of the file manager: files are received into a working folder and placed together once all have arrived.
JA: ファイルマネージャーのアップロード。ファイルを作業フォルダで受信し、すべて届いてからまとめて配置する。

EN: Receiving, resuming, and expiring are shared with the server import. What differs is that the destination already
    exists, so the user decides about files of the same name, and nothing at the destination changes before the end.
JA: 受信・再開・期限切れの処理は、サーバーの取り込みと共通。違うのは送り先がすでにあることで、同じ名前のファイルの
    扱いは利用者が決め、最後まで送り先は何も変わらない。
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any, Optional

from core.config import settings
from core.i18n_helper import _i18n_param
from fastapi import HTTPException
from models import ImportSession, MinecraftServer, User
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services import audit_service, file_service, lifecycle_guard
from services import import_batch_service as batch_svc
from services import import_session_service as svc
from services import import_upload_service as upload_svc
from services import permission_service as perms
from services.backup_state import hold_lock
from services.file_placement import (
    POLICIES,
    DestinationView,
    NeedsAnswer,
    PlacementFailed,
    PlacementStore,
    Review,
    require_destination,
)
from services.import_state_store import Summary
from services.minecraft import MinecraftManager
from services.minecraft_control import perform_server_stop
from services.notification_service import NotificationService
from services.path_safety import STAGING_ROOT_NAME, UPLOAD_ROOT_NAME, UnsafePathError
from services.world_reset.layout import read_properties

logger = logging.getLogger(__name__)

GLOBAL_SCOPE = "global"
MODES = ("stop", "now")
_AUDITED_NAMES = 20
_WAIT_FOR_SERVER_SECONDS = 120.0
_OPEN_STATUSES = ("created", "uploading", "interrupted", "commit_pending", "processing")

_placements: dict[str, asyncio.Task[None]] = {}


def _config(session: ImportSession) -> dict[str, Any]:
    return json.loads(session.config_json or "{}")


def _save_config(session: ImportSession, config: dict[str, Any]) -> None:
    session.config_json = json.dumps(config, ensure_ascii=False)


def _not_found(session_id: str):
    return svc._err(404, "IMPORT_NOT_FOUND", "files.upload_gone", {"id": session_id})


def store_for(session: ImportSession) -> PlacementStore:
    return PlacementStore(svc.staging_for(session))


def _root(config: dict[str, Any]) -> Path:
    return Path(config["base"]) / config["path"]


def _view(config: dict[str, Any], owner: User) -> DestinationView:
    return DestinationView(
        _root(config), allow_launch_files=getattr(owner, "role", "user") == "admin", top_level=not config["path"]
    )


async def scope_dir(db: AsyncSession, server_id: str) -> Optional[Path]:
    if server_id == GLOBAL_SCOPE:
        return Path(settings.SERVERS_DIR)
    server = await db.get(MinecraftServer, server_id)
    return Path(server.directory) if server is not None else None


async def may_write(db: AsyncSession, user: Optional[User], server_id: str) -> bool:
    if user is None or not user.is_active:
        return False
    if user.role == "admin":
        return True
    return server_id != GLOBAL_SCOPE and await perms.user_has_server_permission(
        db, user, "server.file.write", server_id
    )


async def require_stop_permission(db: AsyncSession, user: User, server_id: str) -> None:
    if not await perms.user_has_server_permission(db, user, "server.lifecycle.stop", server_id):
        raise HTTPException(403, detail="i18n:api.servers.forbidden_scope?key=server.lifecycle.stop")


def _choose_staging(session_id: str, folder: Path, base: Path) -> Path:
    """
    EN: Use the common working folder when it is on the same volume as the destination, and otherwise a hidden folder
        inside the server, because files can only be placed by renaming within one volume.
    JA: 共通の作業フォルダが送り先と同じボリュームにあればそれを使い、そうでなければサーバーの中の隠しフォルダを使う。
        名前の変更だけで配置できるのは、同じボリュームの中に限られるため。
    """
    common = Path(settings.SERVERS_DIR).resolve()
    existing = folder
    while not existing.exists():
        existing = existing.parent
    if os.stat(existing).st_dev == os.stat(common).st_dev:
        return common / STAGING_ROOT_NAME / session_id
    return base / UPLOAD_ROOT_NAME / session_id


async def create_upload(
    db: AsyncSession, *, user: User, server_id: str, base: Path, path: str, total_files: int, total_bytes: int
) -> ImportSession:
    base = base.resolve()
    try:
        folder = Path(file_service.safe_path(str(base), path))
        await asyncio.to_thread(require_destination, base, folder)
    except UnsafePathError:
        raise svc._err(400, "IMPORT_VALIDATION", "api.files.invalid_path", {}) from None
    relative = "" if folder == base else folder.relative_to(base).as_posix()
    if total_files > svc._MAX_MANIFEST_FILES:
        raise svc._err(400, "IMPORT_TOO_LARGE", "files.upload_too_many", {"limit": svc._MAX_MANIFEST_FILES})
    session = ImportSession(
        id=svc.new_uuid7(),
        user_id=user.id,
        import_type=svc.FILE_UPLOAD,
        status="created",
        server_id=None if server_id == GLOBAL_SCOPE else server_id,
        total_files=total_files,
        total_bytes=total_bytes,
        last_heartbeat=svc._utcnow(),
    )
    staging = await asyncio.to_thread(_choose_staging, session.id, folder, base)
    _save_config(session, {"scope": server_id, "base": str(base), "path": relative, "staging": str(staging)})
    required = total_bytes + svc._STORAGE_SAFETY_MARGIN_BYTES
    free_bytes = await asyncio.to_thread(svc.free_bytes_for, session)
    if free_bytes < required:
        raise batch_svc._storage_exhausted(free_bytes, required)
    await asyncio.to_thread(PlacementStore(staging).create)
    db.add(session)
    await db.commit()
    return session


async def get_upload(db: AsyncSession, session_id: str, server_id: str, user: User) -> ImportSession:
    session = await db.get(ImportSession, session_id)
    if (
        session is None
        or session.import_type != svc.FILE_UPLOAD
        or session.deleted_at is not None
        or session.user_id != user.id
        or _config(session).get("scope") != server_id
    ):
        raise _not_found(session_id)
    return session


async def list_open(db: AsyncSession, user: User, server_id: Optional[str] = None) -> list[ImportSession]:
    result = await db.execute(
        select(ImportSession)
        .where(
            ImportSession.import_type == svc.FILE_UPLOAD,
            ImportSession.user_id == user.id,
            ImportSession.deleted_at.is_(None),
            ImportSession.status.in_(_OPEN_STATUSES),
        )
        .order_by(ImportSession.created_at.desc())
    )
    return [item for item in result.scalars() if server_id is None or _config(item).get("scope") == server_id]


async def to_out(db: AsyncSession, session: ImportSession, user: User) -> dict[str, Any]:
    config = _config(session)
    kept = svc.kept_data(session)
    status, attention = session.status, config.get("attention")
    if status == "interrupted" and 0 < session.total_files <= session.received_files:
        # EN: Nobody answered for a while. Nothing has to be sent again, so it is still only waiting to be placed.
        # JA: しばらく答えがなかっただけで、送り直すものはない。引き続き、配置を待っている状態として扱う。
        status = "commit_pending"
        attention = attention or {"code": "UPLOAD_FAILED", "i18n_key": "files.upload_place_failed", "params": {}}
    return {
        "id": session.id,
        "status": status,
        "server_id": config["scope"],
        "path": config["path"],
        "total_files": session.total_files,
        "total_bytes": session.total_bytes,
        "received_files": session.received_files,
        "received_bytes": session.received_bytes,
        "attention": attention,
        "can_stop": session.server_id is not None
        and await perms.user_has_server_permission(db, user, "server.lifecycle.stop", session.server_id),
        "result": config.get("result"),
        "kept": kept and {"bytes": kept["bytes"], "until": kept["until"].isoformat()},
        "storage": {"free_bytes": await asyncio.to_thread(svc.free_bytes_for, session)},
        "created_at": session.created_at.isoformat() if session.created_at else None,
    }


def _review_out(review: Review) -> dict[str, Any]:
    return {
        "conflicts": review.conflicts,
        "conflict_names": review.conflict_names,
        "blocked": review.blocked,
        "blocked_names": [list(item) for item in review.blocked_names],
    }


async def register(db: AsyncSession, session: ImportSession, user: User, **page: Any) -> dict[str, Any]:
    """
    EN: Add one page of the list. The last page also answers whether the user has to decide something first.
    JA: 一覧を 1 ページ登録する。最後のページでは、先に利用者が決めることがあるかどうかも返す。
    """
    answer = await batch_svc.register_files(db, session, **page)
    if not page["final"]:
        return answer
    async with upload_svc.session_lock(session.id):
        await db.refresh(session)
        config = _config(session)
        store, view = store_for(session), await asyncio.to_thread(_view, config, user)
        review = await asyncio.to_thread(store.review, view)
        if not review.clear and not config.get("policy"):
            return {**answer, "review": _review_out(review), "left_out": []}
        left_out = [] if review.clear else await _settle(db, session, store, view, config["policy"])
        summary = await _save_and_mark(db, session, store)
    return {**answer, **batch_svc._progress_out(summary), "review": None, "left_out": left_out}


async def _save_and_mark(db: AsyncSession, session: ImportSession, store: PlacementStore) -> Summary:
    """
    EN: Save the progress, and mark the upload as ready when nothing is left to receive, which includes a list whose
        files were all left out and one that only creates folders.
    JA: 進み具合を保存し、受信するものが残っていなければ配置できる状態にする。すべてのファイルを除いた一覧や、
        フォルダを作るだけの一覧も含む。
    """
    summary = await asyncio.to_thread(store.summary)
    await batch_svc._save_progress(db, session, summary)
    if summary.listed and summary.received_files >= summary.total_files and session.status != "commit_pending":
        if session.status != "uploading":
            await svc.transition(db, session, "uploading")
        await svc.transition(db, session, "commit_pending")
        await db.commit()
    return summary


async def _settle(
    db: AsyncSession, session: ImportSession, store: PlacementStore, view: DestinationView, policy: str
) -> list[int]:
    left_out = await asyncio.to_thread(store.settle, view, policy)
    config = _config(session)
    config["policy"] = policy
    config.pop("attention", None)
    _save_config(session, config)
    await db.commit()
    return left_out


async def answer_conflicts(db: AsyncSession, session: ImportSession, user: User, policy: str) -> dict[str, Any]:
    if policy not in POLICIES:
        raise batch_svc._invalid("invalid_policy")
    async with upload_svc.session_lock(session.id):
        await db.refresh(session)
        if session.status not in ("created", "uploading", "interrupted", "commit_pending"):
            raise svc._err(409, "IMPORT_INVALID_STATE", "api.import.invalid_state", {"status": session.status})
        store, view = store_for(session), await asyncio.to_thread(_view, _config(session), user)
        try:
            left_out = await _settle(db, session, store, view, policy)
            summary = await _save_and_mark(db, session, store)
        except FileNotFoundError:
            raise _not_found(session.id) from None
    return {**batch_svc._progress_out(summary), "left_out": left_out}


# ──────────────────────────────────────────────
# EN: Placing
# JA: 配置
# ──────────────────────────────────────────────


def _world_folders(server_dir: Path) -> set[str]:
    """
    EN: Return the top-level folders that hold worlds of a server.
    JA: サーバーのワールドが入っている、最上位のフォルダを返す。
    """
    level = read_properties(server_dir).get("level-name") or "world"
    names = {level.replace("\\", "/").split("/", 1)[0], f"{level}_nether", f"{level}_the_end", "worlds"}
    try:
        with os.scandir(server_dir) as entries:
            names |= {entry.name for entry in entries if entry.is_dir() and (Path(entry.path) / "level.dat").is_file()}
    except OSError:
        logger.debug("Upload: could not list %s", server_dir, exc_info=True)
    return names


def _is_running(server_id: Optional[str]) -> bool:
    process = MinecraftManager.get(server_id) if server_id else None
    return process is not None and process.status in ("running", "starting", "stopping")


async def request_placement(db: AsyncSession, session: ImportSession, mode: Optional[str]) -> None:
    async with upload_svc.session_lock(session.id):
        await db.refresh(session)
        # EN: A long wait for an answer marks the upload as interrupted, although everything has been received.
        # JA: 答えを待つ時間が長いと、すべて受信済みでも「中断」になっている。
        if session.status == "interrupted":
            try:
                await _save_and_mark(db, session, store_for(session))
            except FileNotFoundError:
                raise _not_found(session.id) from None
        if session.status not in ("commit_pending", "processing"):
            raise svc._err(409, "IMPORT_INVALID_STATE", "api.import.invalid_state", {"status": session.status})
    start_placement(session.id, mode)


def start_placement(session_id: str, mode: Optional[str] = None) -> asyncio.Task[None]:
    """
    EN: Place the files in the background, because moving hundreds of thousands takes longer than a request may wait.
    JA: 数十万件の移動はリクエストの待ち時間を超えることがあるため、裏で配置する。
    """
    running = _placements.get(session_id)
    if running is not None and not running.done():
        return running
    task = asyncio.create_task(_run_placement(session_id, mode))
    _placements[session_id] = task
    task.add_done_callback(lambda _: _placements.pop(session_id, None))
    return task


async def _run_placement(session_id: str, mode: Optional[str]) -> None:
    from database import AsyncSessionLocal

    async with upload_svc.session_lock(session_id), AsyncSessionLocal() as db:
        session = await db.get(ImportSession, session_id)
        if session is None or session.status not in ("commit_pending", "processing"):
            return
        try:
            await _place(db, session, mode)
        except Exception:  # noqa: BLE001
            logger.error("Upload: placing failed unexpectedly (session=%s)", session_id, exc_info=True)
            await db.rollback()
            await db.refresh(session)
            await _wait_for_answer(db, session, "UPLOAD_FAILED", "files.upload_place_failed", {})


async def _wait_for_answer(
    db: AsyncSession, session: ImportSession, code: str, i18n_key: str, params: dict[str, Any]
) -> None:
    """
    EN: Stop with everything received still in the working folder, and record what the user has to decide.
    JA: 受信したものを作業フォルダに残したまま止まり、利用者が決めることを記録する。
    """
    config = _config(session)
    config["attention"] = {"code": code, "i18n_key": i18n_key, "params": params}
    if code == "UPLOAD_CONFLICT":
        config.pop("policy", None)
    _save_config(session, config)
    if session.status == "processing":
        await svc.transition(db, session, "commit_pending")
    session.last_heartbeat = svc._utcnow()
    await db.commit()


async def _place(db: AsyncSession, session: ImportSession, mode: Optional[str]) -> None:
    config = _config(session)
    owner = await db.get(User, session.user_id)
    scope, store, root = config["scope"], store_for(session), _root(config)
    if not await may_write(db, owner, scope):
        await _wait_for_answer(db, session, "UPLOAD_FORBIDDEN", "files.upload_forbidden", {})
        return
    assert owner is not None
    server_id = session.server_id

    async with AsyncExitStack() as held:
        if session.status == "processing":
            # EN: A restart interrupted the moves. Finish them without asking again, or nothing would fit together.
            # JA: 移動の途中で再起動した。中途半端な状態を残さないよう、尋ね直さずに最後まで進める。
            replaced = await asyncio.to_thread(store.planned_replacements)
        else:
            try:
                await asyncio.to_thread(store.restore, root)
                view = await asyncio.to_thread(_view, config, owner)
                replaced = await asyncio.to_thread(store.prepare, view, config.get("policy"))
            except NeedsAnswer as exc:
                await _wait_for_answer(
                    db, session, "UPLOAD_CONFLICT", "files.upload_conflict_now", _review_out(exc.review)
                )
                return
            in_worlds = await asyncio.to_thread(_count_world_files, config, replaced)
            if in_worlds and _is_running(server_id) and mode is None:
                await _wait_for_answer(
                    db, session, "UPLOAD_SERVER_RUNNING", "files.upload_server_running", {"count": in_worlds}
                )
                return
            if mode == "stop" and server_id and _is_running(server_id):
                try:
                    await held.enter_async_context(
                        lifecycle_guard.reserve(
                            server_id, lifecycle_guard.STOPPING, wait_seconds=_WAIT_FOR_SERVER_SECONDS
                        )
                    )
                    stopped = (await perform_server_stop(db, server_id)).ok
                except lifecycle_guard.LifecycleBusyError:
                    stopped = False
                if not stopped or _is_running(server_id):
                    await _wait_for_answer(db, session, "UPLOAD_STOP_FAILED", "files.upload_stop_failed", {})
                    return
            if in_worlds and server_id:
                from services.world_reset.service import world_lock

                await held.enter_async_context(hold_lock(server_id))
                await held.enter_async_context(world_lock(server_id))
            await svc.transition(db, session, "processing")
            config.pop("attention", None)
            _save_config(session, config)
            await db.commit()

        try:
            await asyncio.to_thread(store.place, root)
        except PlacementFailed as exc:
            logger.warning("Upload: could not place %s: %s", exc.path, str(exc.cause))
            await _wait_for_answer(db, session, "UPLOAD_IN_USE", "files.upload_in_use", {"path": exc.path})
            return
    await _finish(db, session, owner, len(replaced))


def _count_world_files(config: dict[str, Any], replaced: list[str]) -> int:
    if not replaced or config["scope"] == GLOBAL_SCOPE:
        return 0
    prefix = f"{config['path']}/" if config["path"] else ""
    worlds = _world_folders(Path(config["base"]))
    return sum(f"{prefix}{path}".split("/", 1)[0] in worlds for path in replaced)


async def _finish(db: AsyncSession, session: ImportSession, owner: User, replaced: int) -> None:
    store, config = store_for(session), _config(session)
    summary = await asyncio.to_thread(store.summary)
    names = await asyncio.to_thread(store.names, _AUDITED_NAMES)
    prefix = f"{config['path']}/" if config["path"] else ""
    config["result"] = {
        "files": summary.received_files,
        "bytes": summary.received_bytes,
        "replaced": replaced,
        "left_out": summary.skipped_files,
    }
    config.pop("attention", None)
    _save_config(session, config)
    await svc.transition(db, session, "completed")
    target = f"{prefix}{names[0]}" if summary.received_files == 1 else (config["path"] or "/")
    audit_service.record(
        db,
        "file.upload",
        actor=owner,
        target=target,
        detail={**config["result"], "policy": config.get("policy"), "names": names},
        server_id=session.server_id,
    )
    await db.commit()
    message = (
        f"i18n:files.notif_uploaded?path={_i18n_param(target)}"
        if summary.received_files == 1
        else f"i18n:files.notif_uploaded_many?count={summary.received_files}&path={_i18n_param(target)}"
    )
    try:
        await NotificationService.create(
            db,
            type="file",
            title="i18n:files.notif_upload_title",
            message=message,
            status="success",
            server_id=session.server_id,
            user_id=owner.id,
            progress=100,
        )
    except Exception:  # noqa: BLE001
        logger.warning("Upload: could not notify about session %s", session.id, exc_info=True)
    svc._start_removal(svc.staging_for(session))


async def put_back_originals(session: ImportSession) -> None:
    """
    EN: Must succeed before the working folder of an unfinished upload is deleted.
    JA: 終わっていないアップロードの作業フォルダを削除する前に、必ず成功していなければならない。
    """
    store = store_for(session)
    if store.exists():
        await asyncio.to_thread(store.restore, _root(_config(session)))


async def cancel(db: AsyncSession, session: ImportSession, actor: User) -> None:
    async with upload_svc.session_lock(session.id):
        await db.refresh(session)
        if session.status == "completed":
            session.deleted_at = svc._utcnow()
            await db.commit()
            return
        try:
            await put_back_originals(session)
        except PlacementFailed as exc:
            raise svc._err(409, "UPLOAD_IN_USE", "files.upload_in_use", {"path": exc.path}) from exc
        await svc.cancel_session(db, session, actor)


async def cancel_for_server(db: AsyncSession, server_id: str, actor: User) -> None:
    """
    EN: End every upload into a server that is about to be deleted.
    JA: 削除しようとしているサーバーへのアップロードを、すべて終わらせる。
    """
    result = await db.execute(
        select(ImportSession).where(
            ImportSession.import_type == svc.FILE_UPLOAD,
            ImportSession.server_id == server_id,
            ImportSession.status.in_(_OPEN_STATUSES),
        )
    )
    for session in result.scalars().all():
        try:
            await cancel(db, session, actor)
        except Exception:  # noqa: BLE001
            logger.error("Upload: could not cancel session %s of a deleted server", session.id, exc_info=True)
