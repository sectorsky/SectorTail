# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Restores backups. The archive is fetched and checked while the server still runs; only then is the server stopped
    and its files replaced. Without room for a temporary copy, files are extracted straight from the destination.
JA: バックアップから復元する。サーバーを動かしたままアーカイブを取得して確認し、その後で初めてサーバーを止め、ファイルを
    置き換える。一時的なコピーを置く余裕がない場合は、保存先から直接展開する。
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Optional

from core.config import settings
from core.i18n_helper import _i18n_param

from services import backup_fetch, sevenzip
from services.backup_archiver import calculate_hashes
from services.backup_crypto import decrypt_profile_password
from services.backup_fetch import ArchiveSource
from services.backup_progress import _SubReporter
from services.backup_records import PURPOSE_PRE_RESTORE
from services.backup_scope import is_trusted_archive
from services.backup_space import InsufficientSpaceError, ensure_space, free_bytes, make_work_dir, staging_root
from services.backup_state import (
    BackupCancelled,
    clear_cancel_event,
    hold_lock,
    raise_if_cancelled,
    register_cancel_event,
)
from services.minecraft import MinecraftManager
from services.notification_service import NotificationService
from services.path_safety import (
    RATIO_THRESHOLD_BYTES,
    UnsafePathError,
    ensure_no_symlink_ancestors,
    iter_protected_launch_files,
    resolve_within,
    safe_extract_tar,
    safe_extract_zip,
    validate_local_backup_path,
)
from services.storage.http_io import RangeUnsupportedError

logger = logging.getLogger(__name__)

MODE_NORMAL = "normal"
MODE_DIRECT = "direct"
MODE_IMPOSSIBLE = "impossible"


def _result_response(
    success: bool,
    error_key: Optional[str] = None,
    *,
    extra: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """
    EN: Format standard restoration operation result response payload.
    JA: 標準的な復元処理結果レスポンスペイロードをフォーマットする。
    """
    payload: dict[str, Any] = {"success": success}
    if error_key:
        payload["error"] = error_key
    if extra:
        payload.update(extra)
    return payload


def _local_source(backup_path: str) -> ArchiveSource:
    if not backup_path or Path(backup_path).is_symlink():
        raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
    path = str(validate_local_backup_path(backup_path))
    return ArchiveSource(name=os.path.basename(path), path=path)


async def _find_password(explicit: Optional[str], profile: Any, backup_path: str) -> str:
    """
    EN: Return the archive password: the one entered, else the one saved with the profile that made the backup.
    JA: アーカイブのパスワードを返す。入力された値がなければ、バックアップを作った設定に保存された値を使う。
    """
    entered = (explicit or "").strip()
    if entered:
        return entered
    if profile is not None:
        return decrypt_profile_password(getattr(profile, "encryption_password", "") or "")
    if not backup_path:
        return ""
    from database import AsyncSessionLocal
    from models import Backup, BackupProfile
    from sqlalchemy import select

    try:
        async with AsyncSessionLocal() as db:
            stored = await db.scalar(
                select(BackupProfile.encryption_password)
                .join(Backup, Backup.profile_id == BackupProfile.id)
                .where(Backup.path == backup_path)
                .limit(1)
            )
            return decrypt_profile_password(stored or "")
    except Exception as exc:  # noqa: BLE001
        logger.debug("profile password lookup skipped for %s: %s", backup_path, str(exc))
        return ""


# ---------------------------------------------------------------------------
# EN: Preview
# JA: 中身の表示
# ---------------------------------------------------------------------------
async def preview_backup(
    backup_path: str,
    *,
    server_id: str = "",
    source: Optional[ArchiveSource] = None,
    decryption_password: Optional[str] = None,
    profile: Any = None,
) -> dict[str, Any]:
    """
    EN: List the contents of an archive. When it cannot be read in place and was not fetched yet, the answer only says
        so, because fetching may take far longer than a request.
    JA: アーカイブの中身を一覧にする。その場で読めず、まだ取得もしていない場合は、その旨だけを返す。取得には 1 回の
        リクエストよりはるかに長い時間がかかり得るためである。
    """
    source = source or _local_source(backup_path)
    password = await _find_password(decryption_password, profile, backup_path)
    path = source.path or backup_fetch.fetched_path(server_id, source)
    if source.is_remote and not path:
        try:
            items = await asyncio.to_thread(_list_remote, source, password, asyncio.get_running_loop())
        except RangeUnsupportedError:
            return {**_summary([]), "is_encrypted": source.name.lower().endswith(".enc"), "needs_fetch": True}
        return {**_summary(items), "is_encrypted": source.name.lower().endswith(".enc")}
    if not os.path.isfile(path):
        raise FileNotFoundError("i18n:backup.preview_source_missing")
    items, encrypted = await asyncio.to_thread(_list_local, path, source.format, password)
    return {**_summary(items), "is_encrypted": encrypted}


def _summary(items: list[dict[str, Any]]) -> dict[str, Any]:
    folders = sum(1 for item in items if item["is_dir"])
    return {"items": items, "total_files": len(items) - folders, "total_dirs": folders, "truncated": False}


def _list_remote(source: ArchiveSource, password: str, loop: asyncio.AbstractEventLoop) -> list[dict[str, Any]]:
    # EN: A compressed TAR has no index, so listing it would transfer everything anyway.
    # JA: 圧縮された TAR には一覧がなく、中身を調べるだけでも全体の転送が必要になる。
    if source.format != "zip":
        raise RangeUnsupportedError("only ZIP archives have an index")
    with backup_fetch.open_remote(source, password, loop) as archive:
        return backup_fetch.list_entries(archive, source.format)


def _list_local(path: str, fmt: str, password: str) -> tuple[list[dict[str, Any]], bool]:
    from services.backup_crypto import is_encrypted_backup_file

    encrypted = is_encrypted_backup_file(path)
    if fmt != "7z":
        try:
            with backup_fetch.open_local(path, password) as archive:
                return backup_fetch.list_entries(archive, fmt), encrypted
        except RangeUnsupportedError:
            pass
    folder = tempfile.mkdtemp(prefix=".sectortail-dec-", dir=os.path.dirname(path)) if encrypted else ""
    try:
        plain = backup_fetch.decrypt_whole(path, password, folder)
        if fmt == "7z":
            return backup_fetch.list_entries(plain, fmt), encrypted
        with open(plain, "rb") as archive:
            return backup_fetch.list_entries(archive, fmt), encrypted
    finally:
        if folder:
            shutil.rmtree(folder, ignore_errors=True)


async def check_server_running(server_id: str) -> dict[str, Any]:
    """
    EN: Check whether Minecraft server is currently running prior to executing restoration.
    JA: 復元処理の実行前に Minecraft サーバーが現在稼働中であるかを検査する。
    """
    proc = MinecraftManager.get(server_id)
    if proc is None:
        return {"running": False, "status": None}
    return {"running": proc.status == "running", "status": proc.status}


def _emit_restore_automation_event(server_id: str, kind: str) -> None:
    """
    EN: Best-effort helper emitting backup restore lifecycle events into the automation state tracker.
    JA: バックアップ復元のライフサイクルイベントをオートメーションステートトラッカーへ記録する補助関数。
    """
    try:
        from services.automation_engine.state_tracker import AutomationStateTracker

        AutomationStateTracker.instance().record_event(server_id, f"backup.{kind}")
    except Exception:  # noqa: BLE001
        pass


async def _create_safety_backup(
    server_id: str,
    server_dir: str,
    notif_id: Optional[str],
) -> Optional[dict[str, Any]]:
    """
    EN: Create a local pre-restore safety zip snapshot without acquiring get_lock (caller already holds lock).
    JA: リストア前のローカル安全バックアップを get_lock を再取得せず直接作成する（デッドロック回避専用）。
    """
    from datetime import datetime, timezone

    from models import Backup

    from services.backup_archiver import calculate_hashes, collect_backup_items, create_archive, total_size
    from services.backup_staging import (
        cleanup_staging,
        manifest_items_for_archive,
        stage_items,
    )

    if not server_dir or not os.path.isdir(server_dir):
        return None
    items = await asyncio.to_thread(collect_backup_items, server_dir, [], [])
    if not items:
        return None

    if notif_id:
        await NotificationService.update(
            None,
            notif_id,
            progress=12,
            message="i18n:backup.notif.restore_creating_safety_backup",
        )

    backup_root = Path(settings.BACKUP_DIR) / server_id
    staging_folder = staging_root(server_id)
    await asyncio.to_thread(ensure_space, staging_folder, total_size(items))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    archive_name = f"pre_restore_{stamp}"
    archive_path = str(backup_root / f"{archive_name}.zip")
    staging_dir = tempfile.mkdtemp(prefix=f"safety_{stamp}_", dir=str(staging_folder))
    try:
        stage_result = await asyncio.to_thread(stage_items, server_dir, items, staging_dir)
        archive_items = manifest_items_for_archive(staging_dir, stage_result.manifest)
        if not archive_items:
            return None
        await asyncio.to_thread(create_archive, staging_dir, archive_path, "zip", 5, archive_items)
        checksums = await asyncio.to_thread(calculate_hashes, archive_path)
        size_bytes = os.path.getsize(archive_path)

        from database import AsyncSessionLocal

        async with AsyncSessionLocal() as db:
            record = Backup(
                server_id=server_id,
                profile_id=None,
                profile_name="pre_restore",
                name=archive_name,
                path=archive_path,
                format="zip",
                size_bytes=size_bytes,
                status="done",
                checksum_md5=checksums.get("md5", ""),
                checksum_sha256=checksums.get("sha256", ""),
                checksum_verified=True,
                is_encrypted=False,
                purpose=PURPOSE_PRE_RESTORE,
                remote_artifacts_json="{}",
                verification_log=json.dumps({"pre_restore_safety": True}),
            )
            db.add(record)
            await db.commit()
        return {"id": record.id, "name": archive_name, "path": archive_path, "size_bytes": size_bytes}
    finally:
        cleanup_staging(staging_dir)


async def _is_untrusted_for_launch_files(server_id: str, archive_path: str, sha256: str = "") -> bool:
    """
    EN: Decide whether launch files in this archive must be ignored because SectorTail did not create it.
    JA: SectorTail の作成物ではないため、アーカイブ内の起動ファイルを無視すべきかを判定する。
    """
    from database import AsyncSessionLocal

    try:
        digest = sha256 or (await asyncio.to_thread(calculate_hashes, archive_path)).get("sha256", "")
        async with AsyncSessionLocal() as db:
            return not await is_trusted_archive(db, server_id, digest)
    except Exception as exc:  # noqa: BLE001
        # EN: Fail closed: without a confirmed match the launch files stay as they are.
        # JA: 一致を確認できない場合は安全側に倒し、起動ファイルを現状のまま維持する。
        logger.warning("Archive origin check failed for server=%s: %s", server_id, str(exc))
        return True


def _remove_except_launch_files(path: str) -> None:
    """
    EN: Delete a restore target while leaving protected launch files and their parent directories in place.
    JA: 保護対象の起動ファイルとその親ディレクトリを残したまま、復元対象を削除する。
    """
    kept = set(iter_protected_launch_files(path))
    if not kept:
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
        elif os.path.exists(path):
            os.remove(path)
        return
    for current, dirs, files in os.walk(path, topdown=False, followlinks=False):
        for name in files:
            entry = Path(current) / name
            if entry not in kept:
                entry.unlink()
        for name in dirs:
            entry = Path(current) / name
            if entry.is_symlink():
                entry.unlink()
            elif not any(entry.iterdir()):
                entry.rmdir()


def _carry_over_launch_files(previous_dir: str, server_dir: str) -> None:
    """
    EN: Copy the current launch files into a fully replaced server directory.
    JA: 完全置換したサーバーディレクトリへ、現在の起動ファイルを引き継ぐ。
    """
    for source in iter_protected_launch_files(previous_dir):
        destination = resolve_within(server_dir, source.relative_to(previous_dir).as_posix())
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination, follow_symlinks=False)


# ---------------------------------------------------------------------------
# EN: Planning
# JA: 方式の決定
# ---------------------------------------------------------------------------
async def plan_restore(server_id: str, source: ArchiveSource) -> dict[str, Any]:
    """
    EN: Decide how a restore will work, so the user can agree before anything happens. A remote archive is normally
        fetched first; if it does not fit, it is extracted straight from the destination.
    JA: 何かを始める前に利用者が確認できるよう、復元の方式を決める。通常はリモートのアーカイブを先に取得し、収まらない
        場合は保存先から直接展開する。
    """
    folder = Path(settings.BACKUP_DIR)
    free = await asyncio.to_thread(free_bytes, folder)
    plan = {"mode": MODE_NORMAL, "reason": "", "needed_bytes": 0, "free_bytes": free}
    if not source.is_remote or backup_fetch.fetched_path(server_id, source):
        return plan
    plan["needed_bytes"] = source.size
    try:
        ensure_space(folder, source.size)
        return plan
    except InsufficientSpaceError:
        pass
    if source.format == "7z":
        reason = "backup.direct_restore_no_7z"
    elif not source.reads_in_place:
        reason = "backup.direct_restore_no_ranges"
    elif not source.sha256:
        reason = "backup.error_no_checksum"
    else:
        return {**plan, "mode": MODE_DIRECT}
    return {**plan, "mode": MODE_IMPOSSIBLE, "reason": reason}


# ---------------------------------------------------------------------------
# EN: Restore
# JA: 復元
# ---------------------------------------------------------------------------
class RestoreRefused(Exception):
    """
    EN: Ends a restore with a message for the user. The server's files are untouched unless files_changed is set.
    JA: 利用者へのメッセージとともに復元を終える。files_changed を指定しない限り、サーバーのファイルは変わっていない。
    """

    def __init__(self, message: str, **extra: Any):
        super().__init__(message)
        self.message = message
        self.extra = extra


async def restore_backup(
    server_id: str,
    server_dir: str,
    backup_path: str,
    notif_id: str,
    options: dict,
) -> dict[str, Any]:
    """
    EN: Restore a backup and return {"success": bool, ...}. Everything that can fail without touching the server,
        such as fetching and checking the archive, happens before the server is stopped.
    JA: バックアップを復元し、{"success": bool, ...} を返す。アーカイブの取得や照合など、サーバーに触れずに失敗し得る
        処理は、すべてサーバーを止める前に行う。
    """
    _emit_restore_automation_event(server_id, "restore_started")
    register_cancel_event(notif_id)
    async with hold_lock(server_id):
        job = _Restore(server_id, server_dir, backup_path, notif_id, options)
        try:
            job.check_stop_allowed()
            await job.prepare()
            await job.stop_server()
            await job.make_safety_copy()
            await job.apply()
            await _sync_port(server_id, server_dir)
            _emit_restore_automation_event(server_id, "restore_completed")
            return _result_response(True, extra=job.outcome() or None)
        except BackupCancelled:
            await job.resume_server()
            await job.notify(status="cancelled", message="i18n:backup.notif.cancelled")
            return _result_response(False, "i18n:backup.notif.cancelled", extra={"cancelled": True})
        except RestoreRefused as exc:
            if not exc.extra.get("needs_confirmation"):
                _emit_restore_automation_event(server_id, "restore_failed")
            await job.resume_server()
            await job.notify(status="failed", message=exc.message)
            return _result_response(False, exc.message, extra=exc.extra or None)
        except Exception as exc:  # noqa: BLE001
            logger.error("Restore failed: %s", str(exc))
            _emit_restore_automation_event(server_id, "restore_failed")
            await job.resume_server()
            message = f"i18n:backup.notif.restore_failed?error={_i18n_param(str(exc))}"
            await job.notify(status="failed", message=message)
            return _result_response(False, message)
        finally:
            job.cleanup()
            clear_cancel_event(notif_id)


class _Restore:
    def __init__(self, server_id: str, server_dir: str, backup_path: str, notif_id: str, options: dict):
        self.server_id = server_id
        self.server_dir = server_dir
        self.backup_path = backup_path
        self.notif_id = notif_id
        self.options = options
        self.source: ArchiveSource | None = options.get("source")
        self.direct = bool(options.get("direct"))
        self.targets: list[str] = options.get("target_paths") or []
        self.overwrite = bool(options.get("overwrite", True))
        self.protect = bool(options.get("protect_launch_files"))
        self.skipped: list[str] | None = None
        self.password = ""
        self.path = ""
        self.work_dir = ""
        self.stopped = False
        self.changed = False
        self.safety: dict[str, Any] | None = None

    async def notify(self, **values: Any) -> None:
        """
        EN: Update the notification. A restore must not fail because its progress could not be stored.
        JA: お知らせを更新する。進捗を保存できないことを理由に、復元を失敗させてはならない。
        """
        try:
            await NotificationService.update(None, self.notif_id, **values)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to update restore progress notification: %s", str(exc))

    def outcome(self) -> dict[str, Any]:
        extra: dict[str, Any] = {}
        if self.safety:
            extra["safety_backup_name"] = self.safety["name"]
            extra["safety_backup_id"] = self.safety["id"]
        if self.skipped:
            extra["skipped_launch_files"] = len(self.skipped)
        return extra

    def cleanup(self) -> None:
        if self.work_dir:
            shutil.rmtree(self.work_dir, ignore_errors=True)
        if self.source is not None and self.source.is_remote and self.changed:
            backup_fetch.forget(self.server_id, self.source.backup_id or self.source.name)

    # -- before the server is touched ---------------------------------------
    def check_stop_allowed(self) -> None:
        proc = MinecraftManager.get(self.server_id)
        running = bool(proc and proc.status == "running")
        if running and not self.options.get("force") and not (
            self.options.get("auto_stop") and self.options.get("confirm_stop")
        ):
            raise RestoreRefused(
                "i18n:backup.notif.restore_needs_stop_confirmation", needs_confirmation=True, reason="server_running"
            )

    async def prepare(self) -> None:
        try:
            if self.source is None:
                self.source = _local_source(self.backup_path)
            self.password = await _find_password(
                self.options.get("decryption_password") or self.options.get("password"),
                self.options.get("_profile"),
                self.backup_path,
            )
            if self.source.is_remote:
                await self._prepare_remote(self.source)
            else:
                self.path = self.source.path
        except (BackupCancelled, RestoreRefused):
            raise
        except Exception as exc:  # noqa: BLE001
            logger.error("restore source fetch failed: %s", str(exc))
            text = str(exc)
            if text == "i18n:backup.error_checksum_mismatch":
                _emit_restore_automation_event(self.server_id, "restore_verify_failed")
            raise RestoreRefused(f"i18n:backup.notif.restore_fetch_failed?error={_i18n_param(text)}") from exc
        if not self.direct and not os.path.isfile(self.path):
            raise RestoreRefused("i18n:backup.notif.restore_file_not_found")
        # EN: Judge the archive before decryption because the recorded checksum covers the stored file.
        # JA: 記録済みチェックサムは保存ファイル自体のものなので、復号する前に判定する。
        known = self.source.sha256 if self.source.is_remote else ""
        if self.protect and await _is_untrusted_for_launch_files(self.server_id, self.path, known):
            self.skipped = []
        await self._check_archive()

    async def _prepare_remote(self, source: ArchiveSource) -> None:
        plan = await plan_restore(self.server_id, source)
        if plan["mode"] == MODE_IMPOSSIBLE:
            raise InsufficientSpaceError(plan["needed_bytes"], plan["free_bytes"])
        if plan["mode"] == MODE_DIRECT and not self.direct:
            raise RestoreRefused("i18n:backup.notif.restore_needs_direct", needs_direct=True)
        self.direct = plan["mode"] == MODE_DIRECT
        assert source.target is not None
        kind = _i18n_param(source.target.get("name") or source.target.get("storage_type"))
        key = "restore_checking" if self.direct else "restore_fetching"
        await self.notify(
            progress=5, message=f"i18n:backup.notif.{key}?type={kind}&name={_i18n_param(source.name)}", clear_sub=True
        )
        reporter = _SubReporter(None, self.notif_id, base=5, span=45, label_key=f"backup.sub.{key}")
        reporter.start()
        try:
            if self.direct:
                await backup_fetch.verify_remote(source, reporter.emit)
            else:
                self.path = await backup_fetch.fetch(self.server_id, source, reporter.emit)
        finally:
            await reporter.settle()

    async def _check_archive(self) -> None:
        """
        EN: Open the archive once, so that a wrong password or a damaged file is found while the server still runs.
        JA: アーカイブを 1 度開き、パスワードの誤りや破損を、サーバーが動いているうちに見つける。
        """
        assert self.source is not None
        self.work_dir = make_work_dir(self.server_id, "restore")
        fmt = self.source.format
        try:
            if not self.direct and fmt in {"7z", ""}:
                self.path = await asyncio.to_thread(
                    backup_fetch.decrypt_whole, self.path, self.password, self.work_dir
                )
            if self.direct and fmt == "tar.gz":
                return
            needed = await asyncio.to_thread(self._extra_bytes, asyncio.get_running_loop())
        except RangeUnsupportedError:
            self.path = await asyncio.to_thread(backup_fetch.decrypt_whole, self.path, self.password, self.work_dir)
            needed = await asyncio.to_thread(self._extra_bytes, asyncio.get_running_loop())
        except ValueError as exc:
            _emit_restore_automation_event(self.server_id, "restore_verify_failed")
            raise RestoreRefused(str(exc)) from exc
        try:
            await asyncio.to_thread(ensure_space, self.server_dir, needed)
        except InsufficientSpaceError as exc:
            raise RestoreRefused(str(exc)) from exc

    def _extra_bytes(self, loop: asyncio.AbstractEventLoop) -> int:
        """
        EN: Estimate how much more room the restored files need than the ones they replace.
        JA: 復元するファイルが、置き換えられるファイルよりどれだけ多くの容量を必要とするかを見積もる。
        """
        assert self.source is not None
        archive_size = 0
        if self.source.format == "7z":
            entries = backup_fetch.list_entries(self.path, "7z")
        else:
            with self._open(loop) as archive:
                entries = backup_fetch.list_entries(archive, self.source.format)
                archive_size = archive.seek(0, os.SEEK_END)
        prefixes = tuple(f"{target.strip('/')}/" for target in self.targets)
        wanted = [
            entry
            for entry in entries
            if not entry["is_dir"] and (not prefixes or f"{entry['name'].strip('/')}/".startswith(prefixes))
        ]
        _refuse_over_limits(len(entries), sum(entry["size"] for entry in wanted), archive_size)
        grows = 0
        for entry in wanted:
            name = entry["name"].strip("/")
            current = os.path.join(self.server_dir, name)
            keeps_old = not self.targets and not self.overwrite and not self.direct
            grows += entry["size"] - (os.path.getsize(current) if not keeps_old and os.path.isfile(current) else 0)
        return max(0, grows)

    def _open(self, loop: asyncio.AbstractEventLoop) -> Any:
        assert self.source is not None
        if self.direct:
            return backup_fetch.open_remote(self.source, self.password, loop)
        return backup_fetch.open_local(self.path, self.password)

    # -- changing the server ------------------------------------------------
    async def stop_server(self) -> None:
        raise_if_cancelled(self.notif_id)
        proc = MinecraftManager.get(self.server_id)
        if not proc or proc.status != "running":
            return
        if self.options.get("force"):
            await self.notify(progress=52, message="i18n:backup.notif.restore_force_continue", clear_sub=True)
            return
        self.check_stop_allowed()
        await self.notify(progress=52, message="i18n:backup.notif.restore_stopping_server", clear_sub=True)
        try:
            await proc.stop()
        except Exception as exc:  # noqa: BLE001
            logger.warning("server stop failed before restore: %s", str(exc))
            raise RestoreRefused(f"i18n:backup.notif.restore_stop_failed?error={_i18n_param(str(exc))}") from exc
        again = MinecraftManager.get(self.server_id)
        if again and again.status == "running":
            raise RestoreRefused("i18n:backup.notif.restore_stop_failed_unknown")
        self.stopped = True

    async def resume_server(self) -> None:
        """
        EN: Start the server again if this restore stopped it but never changed its files.
        JA: この復元のために停止したものの、ファイルを変更せずに終わった場合は、サーバーを起動し直す。
        """
        if self.stopped and not self.changed:
            from services.backup_runtime import start_after_backup

            self.stopped = False
            await start_after_backup(MinecraftManager.get(self.server_id))

    async def make_safety_copy(self) -> None:
        if not self.options.get("create_safety_backup"):
            return
        try:
            if self.direct:
                self.safety = await self._make_remote_safety_copy()
            else:
                self.safety = await _create_safety_backup(self.server_id, self.server_dir, self.notif_id)
        except BackupCancelled:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.error("Pre-restore safety backup failed for server=%s: %s", self.server_id, str(exc))
            raise RestoreRefused(
                f"i18n:backup.notif.restore_safety_backup_failed?error={_i18n_param(str(exc))}"
            ) from exc

    async def _make_remote_safety_copy(self) -> Optional[dict[str, Any]]:
        """
        EN: Write the current files straight to the destination the backup comes from, since there is no local room.
        JA: ローカルに余裕がないため、現在のファイルを、復元元と同じ保存先へ直接書き込む。
        """
        from database import AsyncSessionLocal
        from models import MinecraftServer

        from services.backup_archiver import collect_backup_items
        from services.backup_direct import run_direct
        from services.backup_records import STATUS_DONE
        from services.backup_runtime import BackupJob

        assert self.source is not None and self.source.target is not None
        items = await asyncio.to_thread(collect_backup_items, self.server_dir, [], [])
        if not items:
            return None
        profile = self.options.get("_profile")
        settings_like = SimpleNamespace(
            id=getattr(profile, "id", None), name=PURPOSE_PRE_RESTORE, direct_server_mode="stop", freeze_limit_minutes=15,
            retry_limit=1, verify_readback=False,
        )
        name = f"pre_restore_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
        async with AsyncSessionLocal() as db:
            server = await db.get(MinecraftServer, self.server_id)
            suffix = ".zip.enc" if self.password else ".zip"
            job = BackupJob(
                db, settings_like, server, self.notif_id, None, [{**self.source.target, "is_enabled": True}],
                keep_local=False, direct=True, password=self.password, task_total=5, items=items, name=name, fmt="zip",
                level=5, path=Path(settings.BACKUP_DIR).resolve() / self.server_id / f"{name}{suffix}",
                purpose=PURPOSE_PRE_RESTORE,
            )
            await run_direct(job)
            if job.record.status != STATUS_DONE:
                from services.backup_delivery import describe_failure

                raise ValueError(describe_failure(job.results[0]) if job.results else "i18n:backup.error_interrupted")
            return {"id": job.record.id, "name": name, "path": str(job.path), "size_bytes": job.record.size_bytes}

    async def apply(self) -> None:
        # EN: From here on the files change, so cancelling is no longer possible.
        # JA: ここから先はファイルが変わるため、キャンセルは受け付けない。
        raise_if_cancelled(self.notif_id)
        clear_cancel_event(self.notif_id)
        await self.notify(progress=70, message="i18n:backup.notif.restore_extracting", clear_sub=True)
        replace_all = not self.targets and not self.overwrite
        aside = _free_name(f"{self.server_dir}_restore_temp") if replace_all and not self.direct else ""
        self._validate_targets()
        self.changed = True
        await _mark_incomplete(self.server_id, self._marker(aside))
        loop = asyncio.get_running_loop()
        try:
            await asyncio.to_thread(self._apply_files, aside, replace_all, loop)
        except Exception as exc:
            if aside and os.path.isdir(aside):
                await asyncio.to_thread(_roll_back, self.server_dir, aside)
                await _mark_incomplete(self.server_id, None)
                raise
            raise RestoreRefused(
                f"i18n:backup.notif.restore_interrupted?error={_i18n_param(str(exc))}", files_changed=True
            ) from exc
        await _mark_incomplete(self.server_id, None)

    def _marker(self, aside: str) -> dict[str, Any]:
        assert self.source is not None
        return {
            "backup_id": self.source.backup_id,
            "name": self.source.name,
            "aside": aside,
            "started_at": datetime.now(timezone.utc).isoformat(),
        }

    def _validate_targets(self) -> None:
        """
        EN: Refuse targets outside the server folder, the folder itself, and links before anything is deleted.
        JA: サーバーフォルダの外、フォルダ自体、リンクを指す対象を、何かを削除する前に拒否する。
        """
        root = Path(self.server_dir).resolve()
        for rel in self.targets:
            target = resolve_within(self.server_dir, rel)
            if target == root or target.is_symlink():
                raise UnsafePathError("Invalid partial restore deletion target")
            ensure_no_symlink_ancestors(root, target)

    def _apply_files(self, aside: str, replace_all: bool, loop: asyncio.AbstractEventLoop) -> None:
        if aside:
            if os.path.exists(self.server_dir):
                shutil.move(self.server_dir, aside)
            os.makedirs(self.server_dir, exist_ok=True)
        elif replace_all:
            for entry in os.scandir(self.server_dir):
                self._remove(entry.path)
        elif self.targets and not self.overwrite:
            for rel in self.targets:
                self._remove(str(resolve_within(self.server_dir, rel)))
        self._extract(loop)
        if aside:
            if self.skipped is not None and os.path.isdir(aside):
                _carry_over_launch_files(aside, self.server_dir)
            shutil.rmtree(aside, ignore_errors=True)

    def _remove(self, path: str) -> None:
        if self.protect:
            _remove_except_launch_files(path)
        elif os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path, ignore_errors=True)
        elif os.path.lexists(path):
            os.remove(path)

    def _extract(self, loop: asyncio.AbstractEventLoop) -> None:
        assert self.source is not None
        targets = self.targets or None
        if self.source.format == "7z":
            sevenzip.extract(self.path, self.server_dir, targets, skipped_launch_files=self.skipped)
            return
        limits = {
            "max_bytes": int(settings.IMPORT_MAX_EXTRACT_BYTES),
            "max_entries": int(settings.IMPORT_MAX_ENTRIES),
            "max_ratio": int(settings.IMPORT_MAX_COMPRESSION_RATIO),
        }
        extract = safe_extract_zip if self.source.format == "zip" else safe_extract_tar
        with self._open(loop) as archive:
            extract(archive, self.server_dir, include_prefixes=targets, skipped_launch_files=self.skipped, **limits)


def _refuse_over_limits(entries: int, total_bytes: int, archive_size: int) -> None:
    """
    EN: Apply the extraction limits before anything changes. Extraction enforces them as well, but stopping there would
        leave old and new files mixed.
    JA: 何も変更しないうちに、展開の上限を適用する。上限は展開中にも確かめるが、そこで止まると新旧のファイルが混ざる。
    """
    ratio = int(settings.IMPORT_MAX_COMPRESSION_RATIO)
    if entries > int(settings.IMPORT_MAX_ENTRIES):
        raise RestoreRefused(f"i18n:backup.error_limit_entries?limit={int(settings.IMPORT_MAX_ENTRIES)}")
    if total_bytes > int(settings.IMPORT_MAX_EXTRACT_BYTES):
        raise RestoreRefused(f"i18n:backup.error_limit_size?limit={int(settings.IMPORT_MAX_EXTRACT_BYTES) // 1024**3}")
    if 0 < archive_size * ratio < total_bytes and total_bytes > RATIO_THRESHOLD_BYTES:
        raise RestoreRefused(f"i18n:backup.error_limit_ratio?limit={ratio}")


def _free_name(path: str) -> str:
    """
    EN: Return path, or a numbered variant when it is taken. A leftover folder may be the only copy of older files.
    JA: path を返す。使用済みの場合は番号を付ける。残っているフォルダは、以前のファイルの唯一の控えかもしれないため、
        消さずに避ける。
    """
    number, name = 1, path
    while os.path.lexists(name):
        number += 1
        name = f"{path}_{number}"
    return name


def _roll_back(server_dir: str, aside: str) -> None:
    shutil.rmtree(server_dir, ignore_errors=True)
    shutil.move(aside, server_dir)


async def _mark_incomplete(server_id: str, marker: dict[str, Any] | None) -> None:
    from database import AsyncSessionLocal
    from models import MinecraftServer
    from sqlalchemy import update

    async with AsyncSessionLocal() as db:
        await db.execute(
            update(MinecraftServer)
            .where(MinecraftServer.id == server_id)
            .values(incomplete_restore_json=json.dumps(marker, ensure_ascii=False) if marker else "")
            .execution_options(synchronize_session=False)
        )
        await db.commit()


async def recover_interrupted_restores() -> None:
    """
    EN: After a crash, put back the files a full replacement had moved aside. Other interrupted restores keep their
        mark, which blocks the server until the restore is repeated or the user decides otherwise.
    JA: 異常終了の後、完全置換のために退避したファイルを元に戻す。それ以外の中断した復元は印を残し、もう一度復元するか、
        利用者が解除するまで、サーバーの起動を止める。
    """
    from database import AsyncSessionLocal
    from models import MinecraftServer
    from sqlalchemy import select

    async with AsyncSessionLocal() as db:
        query = select(MinecraftServer).where(MinecraftServer.incomplete_restore_json != "")
        servers = (await db.execute(query)).scalars().all()
    for server in servers:
        aside = str(read_incomplete_restore(server).get("aside") or "")
        if aside and aside.startswith(f"{server.directory}_restore_temp") and os.path.isdir(aside):
            await asyncio.to_thread(_roll_back, server.directory, aside)
            await _mark_incomplete(server.id, None)
            logger.warning("Files of server %s were put back after an interrupted restore", server.id)


def read_incomplete_restore(server: Any) -> dict[str, Any]:
    raw = getattr(server, "incomplete_restore_json", "") or ""
    try:
        marker = json.loads(raw) if raw else {}
    except ValueError:
        return {"name": ""}
    return marker if isinstance(marker, dict) else {"name": ""}


async def _sync_port(server_id: str, server_dir: str) -> None:
    """
    EN: Take over the port from the restored server.properties, which decides what the server really uses.
    JA: 復元した server.properties のポートを登録値へ反映する。サーバーが実際に使うのはこのファイルの値である。
    """
    from database import AsyncSessionLocal
    from models import MinecraftServer
    from sqlalchemy import select as _select

    from services.server_properties import read_server_properties_port

    try:
        async with AsyncSessionLocal() as db:
            srv_res = await db.execute(_select(MinecraftServer).where(MinecraftServer.id == server_id))
            server = srv_res.scalar_one_or_none()
            if server is not None:
                restored_port = read_server_properties_port(
                    server_dir,
                    getattr(server, "server_type", "") or "java",
                )
                if restored_port and int(restored_port) != int(server.port):
                    old_port = server.port
                    server.port = int(restored_port)
                    await db.commit()
                    logger.info("Restored server port synchronized: %s -> %s", old_port, restored_port)
                    # EN: Notify operator if restored server.properties port differs from database value upon resync.
                    # JA: 復元後に server.properties 側のポートと DB 登録値に不一致があった場合、自動同期を通知する。
                    try:
                        server_label = (getattr(server, "display_name", None) or server.name or "").strip()
                        await NotificationService.create(
                            db,
                            type="backup",
                            title="i18n:backup.notif_port_resynced_title",
                            message=(
                                f"i18n:backup.notif_port_resynced_body"
                                f"?old_port={old_port}&new_port={restored_port}"
                            ),
                            detail=json.dumps(
                                {
                                    "server_id": str(server.id),
                                    "server_name": server_label,
                                    "old_port": int(old_port),
                                    "new_port": int(restored_port),
                                },
                                ensure_ascii=False,
                            ),
                            server_id=str(server.id),
                            status="success",
                            progress=100,
                        )
                    except Exception as notif_exc:  # noqa: BLE001
                        logger.warning("port resync notification failed: %s", notif_exc)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Restored server.properties port sync skipped: %s", str(exc))


__all__ = [
    "check_server_running",
    "plan_restore",
    "preview_backup",
    "read_incomplete_restore",
    "recover_interrupted_restores",
    "restore_backup",
]
