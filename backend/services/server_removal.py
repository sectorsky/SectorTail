# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Deletes the folder of a removed server in the background. A server with a million files takes minutes to delete, which
    is longer than a browser waits for an answer, so the folder is first renamed out of the way and reported later.
JA: 削除したサーバーのフォルダを裏で消す。100 万ファイルのサーバーは消すのに数分かかり、ブラウザが返事を待つ時間を
    超えるため、先にフォルダを改名して一覧から外し、結果は後で知らせる。
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import stat
import sys
import threading
from pathlib import Path
from typing import Any, Optional

import database
from core.config import settings
from core.i18n_helper import _i18n_param
from core.logging import get_logger
from models import Notification
from sqlalchemy import select

from services.notification_service import NotificationService
from services.path_safety import STAGING_ROOT_NAME

logger = get_logger("app.server_removal")

# EN: Folders with this prefix inside the staging area are waiting to be deleted, also after a restart.
# JA: 作業領域の中で、この接頭辞を持つフォルダは削除を待っている。再起動の後も同じように扱う。
TRASH_PREFIX = ".trash-"
_DETAIL_KEY = "removing"
# EN: Every notification that was still running gets this message at startup, before resume_on_boot() is called.
# JA: 実行中だった通知は、resume_on_boot() より前に、起動時の処理でこのメッセージに変わる。
_INTERRUPTED = "i18n:notifications.interrupted_by_restart"

_guard = threading.Lock()
_active: set[str] = set()
_unremovable: set[str] = set()
_tasks: set[asyncio.Task[None]] = set()


def is_handled(path: Path) -> bool:
    """
    EN: Return whether the periodic cleanup should leave the folder alone: it is being deleted, or that has failed.
    JA: 定期整理が触れなくてよいフォルダかどうかを返す。削除中のものと、削除に失敗したものが当てはまる。
    """
    with _guard:
        return str(path) in _active or str(path) in _unremovable


def remove_tree(path: Path) -> None:
    """
    EN: Delete a folder, going on past files that cannot be deleted. Raises OSError when something is left.
    JA: フォルダを削除する。消せないファイルがあっても残りを続け、最後に何か残っていれば OSError を送出する。
    """
    if path.is_symlink():
        raise OSError(f"refusing to delete a link: {path}")
    if not path.exists():
        return
    first: list[str] = []

    def on_error(func: Any, name: str, info: Any) -> None:
        cause = info[1] if isinstance(info, tuple) else info
        if isinstance(cause, FileNotFoundError):
            return
        if os.name == "nt" and func in (os.unlink, os.remove, os.rmdir):
            try:
                os.chmod(name, stat.S_IWRITE)
                func(name)
                return
            except OSError as exc:
                cause = exc
        if not first:
            first.append(str(cause))

    with _guard:
        _active.add(str(path))
    try:
        # EN: shutil.rmtree has onexc since Python 3.12, while Python 3.11 only knows onerror.
        # JA: shutil.rmtree の onexc は Python 3.12 以降にしかなく、3.11 では onerror を使う。
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=on_error)
        else:
            shutil.rmtree(path, onerror=on_error)
        if path.exists():
            raise OSError(first[0] if first else f"files are left in {path}")
    except OSError:
        with _guard:
            _unremovable.add(str(path))
        raise
    finally:
        with _guard:
            _active.discard(str(path))


async def remove_tree_detached(path: Path) -> None:
    """
    EN: Run remove_tree() in a thread of its own that ends together with SectorTail. A thread of the shared pool would
        hold up the shutdown until the whole folder is deleted.
    JA: SectorTail と一緒に終わる専用のスレッドで remove_tree() を実行する。共用のスレッドでは、フォルダをすべて
        消し終えるまで SectorTail を停止できなくなるため。
    """
    loop = asyncio.get_running_loop()
    finished: asyncio.Future[None] = loop.create_future()

    def settle(error: Optional[BaseException]) -> None:
        if finished.done():
            return
        if error is None:
            finished.set_result(None)
        else:
            finished.set_exception(error)

    def work() -> None:
        error: Optional[BaseException] = None
        try:
            remove_tree(path)
        except Exception as exc:  # noqa: BLE001
            error = exc
        try:
            loop.call_soon_threadsafe(settle, error)
        except RuntimeError:
            # EN: SectorTail is already shutting down, so nobody waits for the result.
            # JA: SectorTail が終了中で、結果を待つ処理がすでにない。
            pass

    threading.Thread(target=work, name="folder-removal", daemon=True).start()
    await finished


def _staging_root() -> Path:
    return Path(settings.SERVERS_DIR).resolve() / STAGING_ROOT_NAME


def set_aside(folder: Path, server_id: str) -> Path:
    """
    EN: Move the folder where nobody sees it and return its new place. It stays put when it cannot be renamed, which
        happens on another volume, or on Windows while a file is open.
    JA: フォルダを利用者から見えない場所へ移し、新しい場所を返す。別のボリュームにある場合や、Windows でファイルが
        開かれている場合は改名できないため、元の場所のままにする。
    """
    if folder.is_symlink():
        return folder
    target = _staging_root() / f"{TRASH_PREFIX}{server_id}"
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        os.rename(folder, target)
    except OSError as exc:
        logger.info("Folder of deleted server %s is deleted in place: %s", server_id, str(exc))
        return folder
    return target


def _contains_servers(folder: Path) -> bool:
    servers = Path(settings.SERVERS_DIR).resolve()
    resolved = folder.resolve()
    return resolved == servers or resolved in servers.parents


async def begin(directory: str, server_id: str, server_name: str, user_id: Optional[str]) -> bool:
    """
    EN: Start deleting the folder of a server that is no longer registered. False when there is nothing to delete.
    JA: 登録を外したサーバーのフォルダの削除を始める。削除するものがなければ False を返す。
    """
    folder = Path(directory) if directory else None
    if folder is None or not await asyncio.to_thread(folder.is_dir):
        return False
    refused = await asyncio.to_thread(_contains_servers, folder)
    place = folder if refused else await asyncio.to_thread(set_aside, folder, server_id)
    notification_id = ""
    try:
        async with database.AsyncSessionLocal() as db:
            notification = await NotificationService.create(
                db,
                type="server",
                title=f"i18n:notifications.server_files_title?server={_i18n_param(server_name)}",
                message="i18n:notifications.server_files_removing",
                detail=json.dumps({_DETAIL_KEY: str(place)}, ensure_ascii=False),
                user_id=user_id,
            )
            notification_id = notification.id
    except Exception as exc:  # noqa: BLE001
        logger.warning("Deletion of server files could not be announced: %s", str(exc))
    if refused:
        logger.error("Folder of deleted server %s holds other servers and is kept: %s", server_id, folder)
        await _report(notification_id, place, done=False)
        return True
    _spawn(place, notification_id)
    return True


def _spawn(place: Path, notification_id: str) -> None:
    task = asyncio.create_task(_remove(place, notification_id))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def _remove(place: Path, notification_id: str) -> None:
    try:
        await remove_tree_detached(place)
    except OSError as exc:
        logger.warning("Files of a deleted server are left in %s: %s", place, str(exc))
        await _report(notification_id, place, done=False)
    else:
        await _report(notification_id, place, done=True)


async def _report(notification_id: str, place: Path, *, done: bool) -> None:
    if not notification_id:
        return
    message = (
        "i18n:notifications.server_files_removed"
        if done
        else f"i18n:notifications.server_files_left?path={_i18n_param(place)}"
    )
    try:
        await NotificationService.update(
            None, notification_id, status="success" if done else "failed", progress=100, message=message
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Result of deleting server files could not be announced: %s", str(exc))


async def resume_on_boot() -> None:
    """
    EN: Continue deletions that were cut off when SectorTail stopped. Only folders that were set aside are touched; one
        that was being deleted in place is reported instead, because the path may be in use by something else by now.
    JA: SectorTail の停止で途切れた削除を続ける。対象は、退避済みのフォルダだけとする。元の場所で削除していたものは、
        今は別の用途で使われている可能性があるため、削除せずに知らせる。
    """
    async with database.AsyncSessionLocal() as db:
        rows = await db.execute(
            select(Notification.id, Notification.detail).where(
                Notification.type == "server", Notification.message == _INTERRUPTED
            )
        )
        interrupted = rows.all()
    for notification_id, detail in interrupted:
        try:
            place = Path(json.loads(detail or "{}")[_DETAIL_KEY])
        except (ValueError, KeyError, TypeError):
            continue
        if not await asyncio.to_thread(os.path.lexists, place):
            await _report(notification_id, place, done=True)
        elif place.parent == _staging_root() and place.name.startswith(TRASH_PREFIX):
            await NotificationService.update(
                None, notification_id, status="running", message="i18n:notifications.server_files_removing"
            )
            _spawn(place, notification_id)
        else:
            await _report(notification_id, place, done=False)


async def wait_for_all() -> None:
    """
    EN: Wait for the deletions that are running.
    JA: 実行中の削除が終わるのを待つ。
    """
    while _tasks:
        await asyncio.wait(set(_tasks))
