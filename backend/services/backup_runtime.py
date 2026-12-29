# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Backup execution runtime coordinating staging, verification, encryption, and storage delivery.
JA: ステージング、検証、暗号化、およびストレージ配送を統括するバックアップ実行ランタイム。
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.config import settings
from core.logging import get_logger
from sqlalchemy import select

# EN: Unified timezone resolver falling back across zoneinfo, pytz (for Android/Termux without tzdata), and UTC.
# JA: 共通タイムゾーン解決ヘルパー。Termux 等システム tzdata が無い環境でも動作するよう zoneinfo → pytz → UTC で解決する。
from services import lifecycle_guard
from services.automation_engine.timezone_resolver import resolve_tz
from services.backup_archiver import (
    calculate_hashes,
    collect_backup_items,
    create_archive,
    resolve_level,
    total_size,
    verify_archive_contents,
    verify_archive_integrity,
)
from services.backup_crypto import (  # noqa: F401
    decrypt_file_to,
    decrypt_profile_password,
    encrypt_file,
    encrypt_file_with_progress,
    encrypt_profile_password,
    is_encrypted_backup_file,
    is_fernet_encrypted_file,
)
from services.backup_delivery import Delivery, Sender, failure_params, send_to_targets
from services.backup_leftovers import clean_leftovers
from services.backup_progress import _i18n, _SubReporter
from services.backup_records import (
    LOCAL_HELD,
    LOCAL_KEPT,
    LOCAL_NONE,
    STATUS_CANCELLED,
    STATUS_DONE,
    STATUS_FAILED,
    STATUS_RUNNING,
    has_local_file,
    parse_remote_artifacts,  # noqa: F401
    stored_copies,
    update_log,
)
from services.backup_retention import (
    archive_ext,
    cleanup_old_backups,
    delete_remote_copies,
    prune_by_retention,  # noqa: F401
    release_held,
)
from services.backup_scope import ensure_not_foreign_area
from services.backup_space import ensure_space, is_disk_full, partial_archive_path, staging_root
from services.backup_staging import (
    StagingIntegrityError,
    cleanup_staging,
    manifest_items_for_archive,
    stage_items,
)
from services.backup_state import (
    BackupCancelled,
    clear_cancel_event,
    hold_lock,
    is_cancelled,
    mark_job_running,
    mark_job_terminated,
    raise_if_cancelled,
    register_cancel_event,
)
from services.minecraft import MinecraftManager
from services.minecraft_save_control import freeze_world_writes
from services.notification_service import NotificationService
from services.path_safety import (
    UnsafePathError,
    resolve_within,
    validate_local_backup_path,
)
from services.storage_service import StorageService

logger = get_logger("tasks.backup.runtime")


# EN: Default fallback timezone identifier when AppSetting omits explicit configuration.
# JA: AppSetting にタイムゾーン設定が無い場合の既定タイムゾーン識別子。
_DEFAULT_TIMEZONE = "Asia/Tokyo"


async def _get_app_timezone(db) -> str:
    try:
        from models import AppSetting

        result = await db.execute(select(AppSetting).where(AppSetting.key == "timezone"))
        row = result.scalar_one_or_none()
        if row and row.value:
            return str(row.value)
    except Exception as exc:  # noqa: BLE001
        logger.warning("failed to load timezone setting: %s", exc)
    return _DEFAULT_TIMEZONE


def _stamp_in_tz(tz_name: str) -> str:
    # EN: Format snapshot timestamp using resolve_tz for cross-platform zoneinfo/pytz compatibility.
    # JA: OS 間の互換性を確保するため resolve_tz() 経由でスナップショット用日時文字列を生成する。
    try:
        return datetime.now(resolve_tz(tz_name)).strftime("%Y%m%d_%H%M%S")
    except Exception:  # noqa: BLE001
        return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")


def parse_json_list(raw: str | None) -> list[str]:
    try:
        values = json.loads(raw or "[]")
        return [str(item).strip("/") for item in values if str(item).strip()]
    except json.JSONDecodeError:
        return []


def parse_tasks(raw: str | None) -> list[dict[str, str]]:
    try:
        values = json.loads(raw or "[]")
    except json.JSONDecodeError:
        return []
    tasks: list[dict[str, str]] = []
    for item in values:
        if isinstance(item, str):
            tasks.append({"type": item})
        elif isinstance(item, dict):
            tasks.append({"type": str(item.get("type", "")), "command": str(item.get("command", ""))})
    return [task for task in tasks if task.get("type")]


def resolve_backup_dir(profile: Any, server_id: str) -> Path:
    # EN: A folder chosen for local backups has no meaning while the profile keeps none.
    # JA: ローカルに残さない設定では、ローカル保存用に選んだフォルダは使わない。
    raw_custom = str(getattr(profile, "storage_path", "") or "").strip() if keeps_local(profile) else ""
    if raw_custom:
        base = validate_local_backup_path(raw_custom)
    else:
        base = resolve_within(Path(settings.BACKUP_DIR).resolve(), str(server_id))
    if base.is_symlink():
        raise UnsafePathError("i18n:backup.error_local_path_not_allowed")
    base.mkdir(parents=True, exist_ok=True)
    return base


def format_backup_size_bytes(size_bytes: int) -> str:
    """
    EN: Format archive byte counts into human-readable B / KB / MB / GB strings.
    JA: バックアップアーカイブのバイト数を人間が読みやすい B / KB / MB / GB 表記へ整形する。
    """
    size = max(0, int(size_bytes or 0))
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    if size < 1024 * 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} MB"
    return f"{size / (1024 * 1024 * 1024):.2f} GB"


def _archive_filename_and_size(archive_path: str, record: Any = None) -> tuple[str, str]:
    fname = os.path.basename(archive_path) if archive_path else str(getattr(record, "name", "") or "")
    sz = 0
    if archive_path and os.path.isfile(archive_path):
        try:
            sz = os.path.getsize(archive_path)
        except OSError:
            sz = 0
    if sz <= 0 and record is not None:
        sz = int(getattr(record, "size_bytes", 0) or 0)
    return fname, (format_backup_size_bytes(sz) if sz > 0 else "")


@dataclass
class BackupJob:
    """
    EN: One run of a backup profile: what to save, how to pack it, and where it goes.
    JA: バックアップ設定の 1 回の実行。保存する対象、まとめ方、保存先を持つ。
    """

    db: Any
    profile: Any
    server: Any
    notif_id: str
    proc: Any
    targets: list[dict[str, Any]]
    keep_local: bool
    direct: bool
    password: str
    task_total: int = 0
    items: list[tuple[str, str]] = field(default_factory=list)
    name: str = ""
    fmt: str = "zip"
    level: int = 5
    path: Path = Path()
    partial: Path | None = None
    record: Any = None
    frozen_seconds: float = 0.0
    settled: bool = False
    purpose: str = ""
    results: list[dict[str, Any]] = field(default_factory=list)

    async def step(self, key: str, progress: int, index: int, **extra: Any) -> None:
        raise_if_cancelled(self.notif_id)
        await NotificationService.update(
            self.db, self.notif_id, progress=progress, message=_i18n(key), task_index=index,
            task_total=self.task_total, clear_sub=not extra, **extra,
        )

    def cancelled(self) -> bool:
        return is_cancelled(self.notif_id)

    def reporter(self, base: int, span: int, label: str, index: int) -> _SubReporter:
        return _SubReporter(
            self.db, self.notif_id, base=base, span=span, label_key=label, task_index=index, task_total=self.task_total
        )

    def delivery(self, targets: list[dict[str, Any]], checksums: dict[str, str]) -> Delivery:
        return Delivery(
            self.db, self.notif_id, self.record, targets, checksums,
            retry_limit=self.retry_limit,
            readback=bool(getattr(self.profile, "verify_readback", False)),
            require_verified=not self.keep_local,
            task_total=self.task_total,
            first_task_index=6 + bool(self.password),
        )

    @property
    def retry_limit(self) -> int:
        limit = getattr(self.profile, "retry_limit", None)
        return 2 if limit is None else max(0, int(limit))

    def new_record(self, **values: Any) -> Any:
        from models import Backup

        return Backup(
            server_id=self.server.id,
            profile_id=self.profile.id,
            profile_name=self.profile.name,
            name=self.name,
            path=str(self.path),
            format=self.fmt,
            is_encrypted=bool(self.password),
            remote_artifacts_json="{}",
            purpose=self.purpose,
            **values,
        )


def keeps_local(profile: Any) -> bool:
    return bool(getattr(profile, "keep_local", True))


async def execute_profile_backup(db, profile, server, notif_id: str) -> bool:
    """
    EN: Run a backup profile. Returns whether a usable backup exists afterwards, so automations stop when it does not.
    JA: バックアップ設定を実行する。使えるバックアップができたかを返し、できなかった場合はオートメーションを止められる
        ようにする。
    """
    register_cancel_event(notif_id)
    mark_job_running(notif_id, server.id)
    _record_automation_event(server.id, "backup.started")

    targets = StorageService.normalize_targets(profile.storage_targets)
    enabled = [target for target in targets if target.get("is_enabled")]
    password = decrypt_profile_password(getattr(profile, "encryption_password", "") or "")
    keep_local = keeps_local(profile)
    job = BackupJob(
        db, profile, server, notif_id, None, targets, keep_local,
        direct=not keep_local and getattr(profile, "write_mode", "") == "direct",
        password=password,
        task_total=7 + bool(password) + len(enabled),
    )

    # EN: Pre and post tasks may stop and start the server. Beginning in the middle of a restart, above all one of a
    #     whole group, would stop a server that is just coming up. Operations that begin later wait for the lock instead.
    # JA: 事前・事後タスクはサーバーを停止・起動することがある。再起動（特にグループ全体の再起動）の途中で始めると、
    #     起動中のサーバーを止めてしまう。後から始まる操作は、逆にこのロックが空くのを待つ。
    if not await lifecycle_guard.wait_until_free(server.id):
        logger.warning("Backup of server %s starts although another operation is still running", server.id)

    async with hold_lock(server.id):
        job.proc = MinecraftManager.get(server.id)
        try:
            await job.step("backup.notif.pre_tasks", 3, 1)
            await execute_tasks(job.proc, parse_tasks(profile.pre_tasks))
            await job.step("backup.notif.collecting", 8, 2)
            await _prepare(job, enabled)
            await clean_leftovers(db, server.id)
            if job.direct:
                from services.backup_direct import run_direct

                await run_direct(job)
            else:
                await _run_staged(job)
            job.settled = True
            return await _conclude(job)
        except BackupCancelled:
            logger.info("backup cancelled by user: notif_id=%s", notif_id)
            await _abandon(job, STATUS_CANCELLED, {"cancelled": True}, _i18n("backup.notif.cancelled"), "cancelled")
            return False
        except asyncio.CancelledError:
            # EN: The surrounding automation was stopped and reports that itself.
            # JA: 呼び出し元のオートメーションが止められた場合で、お知らせはそちらが行う。
            if not job.settled:
                await asyncio.shield(_abandon(job, STATUS_CANCELLED, {"cancelled": True}, "", "cancelled"))
            raise
        except StagingIntegrityError as exc:
            logger.error("Profile backup failed due to staging integrity error: %s", str(exc))
            sample = "; ".join(exc.missing[:3]) + ("…" if len(exc.missing) > 3 else "")
            message = _i18n("backup.notif.staging_failed", count=len(exc.missing), sample=sample)
            await _abandon(job, STATUS_FAILED, {"error": "staging_integrity", "missing": exc.missing}, message, str(exc))
            return False
        except Exception as exc:  # noqa: BLE001
            logger.error("Profile backup failed: %s", str(exc), exc_info=True)
            if _holds_archive(job):
                return await _keep_despite_error(job, str(exc))
            error = _i18n("backup.error_disk_full") if is_disk_full(exc) else str(exc)
            await _abandon(job, STATUS_FAILED, {"error": error}, _i18n("backup.notif.failed", error=error), error)
            return False
        finally:
            clear_cancel_event(notif_id)
            mark_job_terminated(notif_id)


def _holds_archive(job: BackupJob) -> bool:
    return job.record is not None and (bool(stored_copies(job.record)) or has_local_file(job.record))


async def _keep_despite_error(job: BackupJob, error: str) -> bool:
    """
    EN: The archive is complete and stored, and something unrelated failed afterwards, such as writing to the database.
        Report that, but never delete the backup for it. What cannot be recorded now is settled at the next start.
    JA: アーカイブは完成して保存も済んでおり、その後にデータベースへの書き込みなど別の処理が失敗した場合。失敗は知らせるが、
        そのためにバックアップを消すことはしない。いま記録できない分は、次の起動時に整える。
    """
    try:
        if not job.settled:
            await _settle_local_copy(job)
    except Exception as exc:  # noqa: BLE001
        logger.warning("The record of backup %s is completed at the next start: %s", job.name, str(exc))
    saved = job.record.status == STATUS_DONE
    key = "completed_post_task_failed" if saved else "failed"
    message = _i18n(f"backup.notif.{key}", error=error)
    await NotificationService.update(None, job.notif_id, status="failed", message=message, clear_sub=True)
    _publish_result(job, saved, error)
    return saved


async def resend_held_backup(db, backup, profile, server, notif_id: str) -> bool:
    """
    EN: Send a backup that is held locally to the destinations of its profile, and drop the local copy once one of
        them has it.
    JA: ローカルに一時保管しているバックアップを設定中の保存先へ送り、どこかに届いたらローカルの保管分を消す。
    """
    register_cancel_event(notif_id)
    mark_job_running(notif_id, server.id)
    targets = StorageService.normalize_targets(profile.storage_targets)
    enabled = [target for target in targets if target.get("is_enabled")]
    path = Path(backup.path)
    job = BackupJob(
        db, profile, server, notif_id, None, targets, keep_local=False, direct=False, password="",
        task_total=6 + len(enabled), name=backup.name, fmt=backup.format, path=path, record=backup,
    )
    async with hold_lock(server.id):
        try:
            if not enabled:
                raise ValueError("i18n:backup.error_no_destination")
            if backup.local_state != LOCAL_HELD or not path.is_file():
                raise ValueError("i18n:backup.notif.restore_file_not_found")
            # EN: The held file may have been damaged since, so never spread it without checking.
            # JA: 保管中に壊れた可能性があるため、確かめずに送り広げない。
            checksums = await asyncio.to_thread(calculate_hashes, str(path))
            if checksums["sha256"] != backup.checksum_sha256:
                raise ValueError("i18n:backup.error_checksum_mismatch")
            await clean_leftovers(db, server.id)
            job.results = await send_to_targets(job.delivery(targets, checksums), _file_sender(job, checksums))
            await _settle_local_copy(job)
            return await _conclude(job, with_tasks=False)
        except BackupCancelled:
            await delete_remote_copies(db, backup)
            await db.commit()
            await NotificationService.update(
                db, notif_id, status="cancelled", message=_i18n("backup.notif.cancelled"), clear_sub=True
            )
            return False
        except Exception as exc:  # noqa: BLE001
            logger.error("Sending the held backup %s failed: %s", backup.name, str(exc))
            await NotificationService.update(
                db, notif_id, status="failed", message=_i18n("backup.notif.failed", error=str(exc)), clear_sub=True
            )
            return False
        finally:
            clear_cancel_event(notif_id)
            mark_job_terminated(notif_id)


async def _prepare(job: BackupJob, enabled: list[dict[str, Any]]) -> None:
    profile, server = job.profile, job.server
    if not job.keep_local and not enabled:
        raise ValueError("i18n:backup.error_no_destination")
    job.items = await asyncio.to_thread(
        collect_backup_items, server.directory, parse_json_list(profile.target_include), parse_json_list(profile.target_exclude)
    )
    if not job.items:
        raise ValueError("i18n:backup.error_nothing_to_save")
    stamp = _stamp_in_tz(await _get_app_timezone(job.db))
    job.fmt = profile.format if profile.format in {"zip", "tar.gz", "7z"} else "zip"
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", str(profile.name or "backup")).strip("._") or "backup"
    folder = resolve_backup_dir(profile, server.id)
    await ensure_not_foreign_area(job.db, server.id, folder)
    suffix = f".{archive_ext(job.fmt)}{'.enc' if job.password else ''}"
    number = 1
    while True:
        # EN: Names have one-second resolution, and settings with only non-ASCII names share the same prefix.
        # JA: 名前は 1 秒単位で決まり、英数字を含まない名前の設定どうしは接頭辞も同じになるため、重複を避ける。
        job.name = f"{safe_name}_{stamp}" + (f"_{number}" if number > 1 else "")
        job.path = resolve_within(folder, f"{job.name}{suffix}")
        if not job.path.exists() and not await _is_name_used(job.db, server.id, str(job.path)):
            break
        number += 1
    job.level = resolve_level(profile.compression_mode, profile.compression_preset, profile.compression_level)


async def _is_name_used(db: Any, server_id: str, path: str) -> bool:
    from models import Backup

    found = await db.execute(select(Backup.id).where(Backup.server_id == server_id, Backup.path == path).limit(1))
    return found.first() is not None


async def _run_staged(job: BackupJob) -> None:
    """
    EN: Copy the files, pack them into a local archive, and send that to the destinations.
    JA: ファイルをコピーし、ローカルでアーカイブにまとめてから、保存先へ送る。
    """
    root = staging_root(job.server.id)
    await asyncio.to_thread(ensure_space, root, total_size(job.items))
    work_dir = tempfile.mkdtemp(prefix="snap_", dir=str(root))
    logger.info("staging directory created: %s", work_dir)
    try:
        manifest = await _stage(job, work_dir)
        archive_items = manifest_items_for_archive(work_dir, manifest)
        if not archive_items:
            raise ValueError("i18n:backup.error_nothing_to_save")
        job.partial = partial_archive_path(job.path.parent, archive_ext(job.fmt))
        checksums = await create_with_verification(
            job.db, job.notif_id, work_dir, str(job.partial), job.fmt, job.level, archive_items, job.retry_limit,
            expected_manifest=[(entry.rel, entry.size) for entry in manifest], task_index=4, task_total=job.task_total,
        )
    finally:
        # EN: The copied files are no longer needed once the archive is verified, and encryption needs the space.
        # JA: アーカイブの検証が終わればコピーは不要になる。暗号化にも空き容量が必要なため、ここで消す。
        await asyncio.to_thread(cleanup_staging, work_dir)

    if job.password:
        checksums = await _encrypt(job, job.partial)
    raise_if_cancelled(job.notif_id)
    os.replace(job.partial, job.path)
    job.partial = None
    job.record = job.new_record(
        size_bytes=job.path.stat().st_size,
        status=STATUS_DONE if job.keep_local else STATUS_RUNNING,
        local_state=LOCAL_KEPT if job.keep_local else LOCAL_HELD,
        checksum_md5=checksums["md5"],
        checksum_sha256=checksums["sha256"],
        checksum_verified=True,
    )
    update_log(job.record, local="md5+sha256 verified", manifest={"expected": len(manifest), "found": len(archive_items)})
    job.db.add(job.record)
    await job.db.commit()

    if any(target.get("is_enabled") for target in job.targets):
        await job.step("backup.notif.local_saved" if job.keep_local else "backup.notif.archive_ready", 80, 6)
    job.results = await send_to_targets(job.delivery(job.targets, checksums), _file_sender(job, checksums))
    await _settle_local_copy(job)


def _file_sender(job: BackupJob, checksums: dict[str, str]) -> Sender:
    async def _send(target: dict[str, Any], on_progress: Any, journal: Any) -> dict[str, Any]:
        return await StorageService.single_upload(
            str(job.path), target, checksums, db=job.db, on_progress=on_progress, journal=journal
        )

    return _send


async def _settle_local_copy(job: BackupJob) -> None:
    """
    EN: For profiles without a local archive, delete the file once a destination has it. If none does, keep it as a
        temporary copy that can be sent again.
    JA: ローカルに残さない設定では、どこかの保存先に届いた時点でファイルを削除する。どこにも届かなければ、送り直せるように
        一時的に保管する。
    """
    if job.keep_local:
        return
    if stored_copies(job.record):
        job.path.unlink(missing_ok=True)
        job.record.status, job.record.local_state = STATUS_DONE, LOCAL_NONE
    else:
        job.record.status, job.record.local_state = STATUS_FAILED, LOCAL_HELD
    await job.db.commit()


async def _stage(job: BackupJob, work_dir: str) -> list[Any]:
    await job.step("backup.notif.staging", 12, 3, sub_progress=0, sub_label_key="backup.sub.live_freeze")
    reporter = job.reporter(12, 28, "backup.sub.staging", 3)
    reporter.start()
    try:
        async with freeze_world_writes(job.proc) as freeze_state:
            logger.info("live freeze for server=%s: %s", job.server.id, freeze_state.get("reason"))
            result = await asyncio.to_thread(
                stage_items, job.server.directory, job.items, work_dir,
                progress_cb=reporter.emit, cancel_check=job.cancelled,
            )
    finally:
        await reporter.finish()
    return result.manifest


async def _encrypt(job: BackupJob, path: Path) -> dict[str, str]:
    await job.step("backup.notif.encrypting", 72, 6)
    reporter = job.reporter(72, 4, "backup.sub.encrypting", 6)
    reporter.start()
    try:
        await asyncio.to_thread(
            encrypt_file_with_progress, str(path), job.password, reporter.emit, cancel_check=job.cancelled
        )
    finally:
        await reporter.finish()
    reporter = job.reporter(76, 2, "backup.sub.verifying", 6)
    reporter.start()
    try:
        return await asyncio.to_thread(calculate_hashes, str(path), reporter.emit)
    finally:
        await reporter.finish()


async def _conclude(job: BackupJob, *, with_tasks: bool = True) -> bool:
    """
    EN: Run the closing tasks, tidy up older backups, and report the result. A problem here never harms a backup that
        is already stored.
    JA: 後処理のタスクを実行し、古いバックアップを整理して、結果を知らせる。ここで問題が起きても、保存済みのバックアップには
        影響しない。
    """
    saved = job.record.status == STATUS_DONE
    problem = await _run_post_tasks(job) if with_tasks else ""
    await NotificationService.update(
        job.db, job.notif_id, progress=96, message=_i18n("backup.notif.cleanup_old"), task_index=job.task_total,
        task_total=job.task_total, clear_sub=True,
    )
    try:
        await release_held(job.db, job.profile.id, except_id="" if saved else job.record.id)
        if saved:
            await cleanup_old_backups(job.db, job.server.id, job.profile)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Older backups of server %s could not be tidied up: %s", job.server.id, str(exc))

    failed = failure_params(job.results)
    if not saved:
        message = _i18n("backup.notif.held_locally" if job.record.local_state == LOCAL_HELD else "backup.notif.failed_everywhere", **failed)
    elif failed:
        everywhere = job.keep_local and not any(result.get("success") for result in job.results)
        key = "completed_external_all_failed" if everywhere else "completed_external_partial"
        message = _i18n(f"backup.notif.{key}", **failed)
    elif problem:
        message = _i18n("backup.notif.completed_post_task_failed", error=problem)
    else:
        message = _i18n("backup.notif.completed_ok", md5=job.record.checksum_md5, sha256=job.record.checksum_sha256)
    await NotificationService.update(
        job.db, job.notif_id, progress=100, status="success" if saved and not failed and not problem else "failed",
        message=message, clear_sub=True,
    )
    _publish_result(job, saved, failed.get("detail", ""))
    return saved


async def _run_post_tasks(job: BackupJob) -> str:
    await NotificationService.update(
        job.db, job.notif_id, progress=92, message=_i18n("backup.notif.post_tasks"), task_index=job.task_total - 1,
        task_total=job.task_total, clear_sub=True,
    )
    try:
        await execute_tasks(job.proc, parse_tasks(job.profile.post_tasks))
    except Exception as exc:  # noqa: BLE001
        logger.error("Tasks after the backup of server %s failed: %s", job.server.id, str(exc))
        return str(exc) or type(exc).__name__
    return ""


def _publish_result(job: BackupJob, saved: bool, reason: str) -> None:
    filename, size = _archive_filename_and_size(str(job.path), job.record)
    if not saved:
        _record_automation_event(job.server.id, "backup.failed", {"detail": reason[:300], "backup_filename": filename})
        return
    detail = f"{filename} ({size})" if filename and size else filename or size
    meta = {"backup_filename": filename, "backup_size": size, "detail": detail}
    _record_automation_event(job.server.id, "backup.completed", meta)
    _record_automation_event(job.server.id, "backup.verified_ok", meta)
    try:
        from services.discord_service import get_discord_service

        asyncio.create_task(
            get_discord_service().notify_server_event(
                str(job.server.id),
                event="backup",
                server_name=(job.server.display_name or job.server.name or str(job.server.id)),
                detail=detail,
                backup_filename=filename,
                backup_size=size,
            )
        )
    except Exception:  # noqa: BLE001
        pass


def _record_automation_event(server_id: str, event: str, meta: dict[str, Any] | None = None) -> None:
    try:
        from services.automation_engine.state_tracker import AutomationStateTracker

        AutomationStateTracker.instance().record_event(server_id, event, meta=meta or {})
    except Exception:  # noqa: BLE001
        pass


async def _abandon(job: BackupJob, status: str, log: dict[str, Any], message: str, reason: str) -> None:
    """
    EN: Leave nothing of an unfinished run behind: neither local files nor copies that already reached a destination.
    JA: 終わらなかった実行の痕跡を残さない。ローカルのファイルも、すでに保存先へ届いたコピーも取り除く。
    """
    for path in (job.partial, job.path if job.record is not None else None):
        try:
            if path is not None:
                path.unlink(missing_ok=True)
        except OSError as exc:
            logger.warning("Unfinished backup %s could not be removed: %s", path, str(exc))
    if job.record is not None:
        failed = await delete_remote_copies(job.db, job.record)
        job.record.status = status
        job.record.local_state = LOCAL_NONE
        job.record.checksum_verified = False
        job.record.verification_log = "{}"
        update_log(job.record, delete_pending=failed or None, **log)
        await job.db.commit()
    if message:
        await NotificationService.update(job.db, job.notif_id, status=status, message=message, clear_sub=True)
    filename = job.path.name if job.name else ""
    event = "backup.aborted" if status == STATUS_CANCELLED else "backup.failed"
    _record_automation_event(job.server.id, event, {"detail": reason[:300], "backup_filename": filename})


async def start_after_backup(proc: Any) -> None:
    """
    EN: Start a server that was stopped for the backup, once its ports are free again.
    JA: バックアップのために停止したサーバーを、ポートが空くのを待ってから起動する。
    """
    from services.server_lifecycle_service import wait_for_server_ports_by_id

    server_id = str(getattr(proc, "server_id", "") or "")
    busy_port = await wait_for_server_ports_by_id(server_id)
    if busy_port is not None:
        logger.warning("Server %s was not started after the backup: port %d is in use", server_id, busy_port)
        return
    await execute_tasks(proc, [{"type": "start_server"}])


async def _start_is_guarded(proc) -> bool:
    """
    EN: Return whether the crash guard forbids starting this inactive server from a backup task.
    JA: 停止中のサーバーをバックアップの付随処理で起動することを、クラッシュガードが禁止しているかを返す。
    """
    if getattr(proc, "status", "") == "running":
        return False
    from services.crash_guard_service import blocks_unattended_start

    return await blocks_unattended_start(str(getattr(proc, "server_id", "") or ""))


_WORLD_SAVE_COMMANDS = frozenset({"save-off", "save-on", "save-all", "save-all flush"})


async def _run_command_task(proc, command: str) -> None:
    """
    EN: Run a hook command on the host. Minecraft's own commands do not exist there: announcements go to the server
        console, and save commands are skipped because the snapshot step already pauses and resumes world saving.
    JA: フックのコマンドをホスト上で実行する。Minecraft のコマンドはホストには存在しないため、参加者への案内は
        サーバーのコンソールへ送り、保存のコマンドは、スナップショットの処理が停止と再開を行うため実行しない。
    """
    if command in _WORLD_SAVE_COMMANDS:
        return
    if command.startswith("say "):
        if proc and proc.status == "running":
            await proc.send_command(command)
        return
    await run_shell_command(command)


async def execute_tasks(proc, tasks: list[dict[str, str]]) -> None:
    for task in tasks:
        task_type = task.get("type")
        if task_type == "stop_server" and proc and proc.status == "running":
            await proc.stop()
        elif task_type in ("start_server", "restart_server") and proc and await _start_is_guarded(proc):
            logger.warning(
                "backup task %s skipped for server %s: crash guard is open", task_type, getattr(proc, "server_id", "")
            )
        elif task_type == "start_server" and proc and proc.status == "stopped":
            await proc.start()
        elif task_type == "restart_server" and proc:
            if proc.status == "running":
                await proc.stop()
            from services.server_lifecycle_service import wait_for_server_ports_by_id

            busy_port = await wait_for_server_ports_by_id(str(getattr(proc, "server_id", "") or ""))
            if busy_port is not None:
                logger.warning(
                    "backup post/pre restart skipped for server %s: port %d is still in use",
                    getattr(proc, "server_id", ""),
                    busy_port,
                )
            else:
                await proc.start()
        elif task_type == "command" and task.get("command"):
            await _run_command_task(proc, task["command"].strip())
        refused = getattr(proc, "last_start_error", "") if task_type in ("start_server", "restart_server") else ""
        if isinstance(refused, str) and refused:
            logger.warning(
                "backup task %s could not start server %s: %s", task_type, getattr(proc, "server_id", ""), refused
            )
        await asyncio.sleep(0.2)


_SCRUB_ENV_EXACT = frozenset({"SECRET_KEY", "DATABASE_URL", "CURSEFORGE_API_KEY"})
_SCRUB_ENV_SUBSTRINGS = ("TOKEN", "PASSWORD", "SECRET", "KEY", "COOKIE", "AUTH")


def _scrubbed_hook_env() -> dict[str, str]:
    """
    EN: Build a process environment excluding application secrets and credentials for hook subprocesses.
    JA: フックサブプロセス向けにアプリケーション秘密情報・認証情報を除外した環境変数辞書を構築する。
    """
    clean: dict[str, str] = {}
    for k, v in os.environ.items():
        upper = k.upper()
        if upper in _SCRUB_ENV_EXACT or any(sub in upper for sub in _SCRUB_ENV_SUBSTRINGS):
            continue
        clean[k] = v
    return clean


async def run_shell_command(command: str) -> None:
    """
    EN: Execute a backup hook command with scrubbed environment variables and bounded timeout.
    JA: 機密環境変数を除外し実行タイムアウト制限を適用してバックアップフックコマンドを実行する。
    """
    timeout_sec = max(1, int(getattr(settings, "BACKUP_COMMAND_HOOK_TIMEOUT_SECONDS", 300) or 300))
    process = await asyncio.create_subprocess_shell(
        command,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=_scrubbed_hook_env(),
    )
    try:
        _, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout_sec)
    except asyncio.TimeoutError:
        try:
            process.kill()
        except ProcessLookupError:
            pass
        try:
            await process.wait()
        except Exception:  # noqa: BLE001
            pass
        raise RuntimeError("i18n:backup.error_command_hook_timeout") from None
    if process.returncode != 0:
        raise RuntimeError(stderr.decode("utf-8", errors="ignore") or f"Command failed: {command}")


async def create_with_verification(
    db,
    notif_id: str,
    server_dir: str,
    archive_path: str,
    fmt: str,
    level: int,
    items,
    retry_limit: int,
    expected_manifest: list[tuple[str, int]] | None = None,
    task_index: int = 4,
    task_total: int = 9,
) -> dict[str, str]:
    """
    EN: Create archive with retry verification checking hashes, integrity, and manifest completeness.
    JA: ハッシュ、整合性、およびマニフェスト完全性を検証しながらリトライ付きでアーカイブを作成する。
    """
    attempts = max(1, retry_limit + 1)
    error = "verification-failed"
    for index in range(attempts):
        raise_if_cancelled(notif_id)

        archive_base = 40 + index * 8
        archive_span = 14
        await NotificationService.update(
            db,
            notif_id,
            progress=archive_base,
            message=_i18n("backup.notif.archiving", index=index + 1, total=attempts),
            task_index=task_index,
            task_total=task_total,
        )
        if os.path.exists(archive_path):
            os.remove(archive_path)

        archive_reporter = _SubReporter(
            db,
            notif_id,
            base=archive_base,
            span=archive_span,
            label_key="backup.sub.archiving",
            label_params={"index": index + 1, "total": attempts},
            task_index=task_index,
            task_total=task_total,
        )
        archive_reporter.start()
        try:
            await asyncio.to_thread(
                create_archive,
                server_dir,
                archive_path,
                fmt,
                level,
                items,
                archive_reporter.emit,
            )
        finally:
            await archive_reporter.finish()

        raise_if_cancelled(notif_id)

        verify_base = 60 + index * 4
        verify_span = 10
        await NotificationService.update(
            db,
            notif_id,
            progress=verify_base,
            message=_i18n("backup.notif.verifying"),
            task_index=task_index + 1,
            task_total=task_total,
        )
        try:
            verify_reporter = _SubReporter(
                db,
                notif_id,
                base=verify_base,
                span=verify_span,
                label_key="backup.sub.verifying",
                task_index=task_index + 1,
                task_total=task_total,
            )
            verify_reporter.start()
            try:
                first = await asyncio.to_thread(calculate_hashes, archive_path, verify_reporter.emit)
                second = await asyncio.to_thread(calculate_hashes, archive_path, None)
            finally:
                await verify_reporter.finish()

            if not (await asyncio.to_thread(verify_archive_integrity, archive_path, fmt)):
                error = "archive integrity test failed"
                continue
            if first != second:
                error = "checksum mismatch between two passes"
                continue

            if expected_manifest is not None:
                await NotificationService.update(
                    db,
                    notif_id,
                    sub_label_key="backup.sub.manifest_verifying",
                    sub_progress=0,
                    task_index=task_index + 1,
                    task_total=task_total,
                )
                contents = await asyncio.to_thread(
                    verify_archive_contents,
                    archive_path,
                    fmt,
                    expected_manifest,
                )
                if not contents.get("ok"):
                    missing = contents.get("missing") or []
                    mismatch = contents.get("size_mismatch") or []
                    detail_text = ""
                    if missing:
                        detail_text += f"missing={len(missing)} (e.g. {', '.join(missing[:3])})"
                    if mismatch:
                        if detail_text:
                            detail_text += ", "
                        detail_text += f"size_mismatch={len(mismatch)}"
                    logger.error(
                        "manifest verification failed: missing=%d mismatch=%d (expected=%d found=%d)",
                        len(missing),
                        len(mismatch),
                        contents.get("expected_count", 0),
                        contents.get("found_count", 0),
                    )
                    if os.path.exists(archive_path):
                        try:
                            os.remove(archive_path)
                        except Exception:  # noqa: BLE001
                            pass
                    raise ValueError(f"backup archive is incomplete: {detail_text}")

            return first
        except ValueError:
            raise
        except Exception as exc:  # noqa: BLE001
            error = str(exc)
    raise ValueError(f"Backup verification failed after retries: {error}")
