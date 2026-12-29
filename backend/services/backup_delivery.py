# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Sends a finished archive to its destinations one after another, with retries, verification, and a record of every
    copy as soon as it exists.
JA: 完成したアーカイブを保存先へ順番に送る。やり直しと確認を行い、コピーができるたびに記録する。
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from functools import partial
from typing import Any

from core.logging import get_logger
from models import Backup
from sqlalchemy.ext.asyncio import AsyncSession

from services.backup_connections import save_refreshed_tokens
from services.backup_leftovers import LeftoverJournal
from services.backup_progress import _i18n, _SubReporter
from services.backup_records import archive_file_name, stored_copies, update_log
from services.backup_scope import ensure_local_target_usable
from services.backup_space import InsufficientSpaceError
from services.backup_state import BackupCancelled, is_cancelled, raise_if_cancelled
from services.notification_service import NotificationService
from services.path_safety import UnsafePathError
from services.storage import resolve_adapter
from services.storage.base import RemoteRef
from services.storage_service import StorageService

logger = get_logger("tasks.backup.runtime")

RETRY_DELAYS_SECONDS = (5.0, 20.0, 60.0)

# EN: Sends the archive to one destination: (destination, progress callback, journal) -> result entry.
# JA: アーカイブを 1 つの保存先へ送る処理。(保存先, 進捗コールバック, 記録) を受け取り、結果を返す。
Sender = Callable[[dict[str, Any], Callable[[int], None], LeftoverJournal], Awaitable[dict[str, Any]]]


@dataclass
class Delivery:
    """
    EN: What to send and how strictly to check it. With require_verified, a copy that could not be confirmed is read
        back, because no local archive will remain to fall back on.
    JA: 送る内容と、確認の厳しさ。require_verified の場合、確認できなかったコピーは読み戻して照合する。ローカルに
        アーカイブが残らず、ほかに頼れるものがないためである。
    """

    db: AsyncSession
    notif_id: str
    record: Backup
    targets: list[dict[str, Any]]
    checksums: dict[str, str]
    retry_limit: int
    readback: bool
    require_verified: bool
    task_total: int
    first_task_index: int
    base_progress: int = 82
    span: int = 8
    results: list[dict[str, Any]] = field(default_factory=list)


def sorted_targets(targets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    enabled = [target for target in targets if target.get("is_enabled")]
    return sorted(enabled, key=lambda item: (int(item.get("priority", 0)), str(item.get("name", ""))))


async def send_to_targets(delivery: Delivery, send: Sender) -> list[dict[str, Any]]:
    """
    EN: Run send for every destination. One failing destination never stops the others; only a cancelled job does.
    JA: すべての保存先に対して send を実行する。1 つの失敗でほかを止めることはなく、止まるのはジョブの中止だけである。
    """
    targets = sorted_targets(delivery.targets)
    for index, target in enumerate(targets):
        raise_if_cancelled(delivery.notif_id)
        start = delivery.base_progress + int(index / len(targets) * delivery.span)
        end = delivery.base_progress + int((index + 1) / len(targets) * delivery.span)
        result = await _send_with_retries(delivery, target, send, delivery.first_task_index + index, start, end - start)
        delivery.results.append(result)
        if result["success"]:
            await record_copy(delivery, result)
        await _announce_result(delivery, target, result, delivery.first_task_index + index, end)
    if targets:
        log_results(delivery.record, delivery.results)
        await delivery.db.commit()
        await save_refreshed_tokens(delivery.db, delivery.record.server_id, targets)
    return delivery.results


async def _send_with_retries(
    delivery: Delivery, target: dict[str, Any], send: Sender, task_index: int, base: int, span: int
) -> dict[str, Any]:
    name = target.get("name") or target.get("storage_type")
    params = {"name": name, "type": target.get("storage_type")}
    attempts = max(0, delivery.retry_limit) + 1
    total = int(delivery.record.size_bytes or 0)
    result: dict[str, Any] = {}
    for attempt in range(attempts):
        if attempt:
            await wait_before_retry(delivery.db, delivery.notif_id, attempt, params, attempts)
        await NotificationService.update(
            delivery.db,
            delivery.notif_id,
            progress=base,
            message=_i18n("backup.notif.uploading", **params),
            task_index=task_index,
            task_total=delivery.task_total,
        )
        reporter = _SubReporter(
            delivery.db, delivery.notif_id, base=base, span=span, label_key="backup.sub.uploading", label_params=params,
            task_index=task_index, task_total=delivery.task_total,
        )
        reporter.start()
        journal = LeftoverJournal(delivery.db, delivery.record.id, str(target.get("id") or ""))
        try:
            await ensure_local_target_usable(delivery.db, delivery.record.server_id, target)
            if delivery.require_verified:
                await _ensure_remote_space(target, total)
            result = await send(target, partial(_emit, reporter, total), journal)
            if result["success"] and (delivery.readback or (delivery.require_verified and not result["verified"])):
                result = await read_back(delivery, target, result, params)
        except BackupCancelled:
            raise
        except (UnsafePathError, InsufficientSpaceError) as exc:
            result = {**StorageService.failure_result(target, str(exc)), "retryable": False}
        except Exception as exc:  # noqa: BLE001
            logger.error("Sending the backup to %s failed: %s", name, str(exc))
            result = StorageService.failure_result(target, str(exc))
        finally:
            await reporter.settle()
        if result["success"] or not result.get("retryable", True):
            break
    return result


async def _ensure_remote_space(target: dict[str, Any], needed: int) -> None:
    free = await resolve_adapter(str(target.get("storage_type") or ""), target).free_bytes()
    if free is not None and free < needed:
        raise InsufficientSpaceError(needed, free)


def _emit(reporter: _SubReporter, total: int, sent: int) -> None:
    reporter.emit(sent, total)


async def wait_before_retry(
    db: AsyncSession, notif_id: str, attempt: int, params: dict[str, Any], attempts: int
) -> None:
    await NotificationService.update(
        db,
        notif_id,
        message=_i18n("backup.notif.upload_retry", index=attempt + 1, total=attempts, **params),
        clear_sub=True,
    )
    remaining = RETRY_DELAYS_SECONDS[min(attempt, len(RETRY_DELAYS_SECONDS)) - 1]
    while remaining > 0:
        raise_if_cancelled(notif_id)
        step = min(0.5, remaining)
        await asyncio.sleep(step)
        remaining -= step


async def read_back(
    delivery: Delivery, target: dict[str, Any], result: dict[str, Any], params: dict[str, Any]
) -> dict[str, Any]:
    """
    EN: Download the copy again without storing it and compare the hash. A copy that differs is deleted.
    JA: コピーを保存せずに読み戻し、ハッシュを照合する。内容が違うコピーは削除する。
    """
    await NotificationService.update(
        delivery.db, delivery.notif_id, message=_i18n("backup.notif.reading_back", **params), clear_sub=True
    )
    digest = hashlib.sha256()

    def _check(chunk: bytes) -> None:
        if is_cancelled(delivery.notif_id):
            raise BackupCancelled("backup job cancelled by user")
        digest.update(chunk)

    adapter = resolve_adapter(str(target.get("storage_type") or ""), target)
    name = archive_file_name(delivery.record)
    file_id = str(result.get("file_id") or "")
    try:
        await adapter.download(RemoteRef(file_id, name), _check)
        same = digest.hexdigest() == delivery.checksums["sha256"]
        problem = "" if same else "i18n:backup.error_readback_mismatch"
    except BackupCancelled:
        await adapter.delete_file(file_id, name)
        raise
    except Exception as exc:  # noqa: BLE001
        problem = f"readback error: {exc}"
    if not problem:
        return {**result, "verified": True, "detail": "readback"}
    await adapter.delete_file(file_id, name)
    return StorageService.failure_result(target, problem)


async def record_copy(delivery: Delivery, result: dict[str, Any]) -> None:
    copies = stored_copies(delivery.record)
    copies[str(result.get("id") or "")] = {
        "storage_type": result.get("storage_type") or "",
        "file_id": result.get("file_id") or "",
        "location": result.get("location") or "",
        "remote_filename": archive_file_name(delivery.record),
    }
    delivery.record.remote_artifacts_json = json.dumps(copies, ensure_ascii=False)
    await delivery.db.commit()


def log_results(record: Backup, results: list[dict[str, Any]]) -> None:
    update_log(record, storage=[_public_result(entry) for entry in results])


def _public_result(result: dict[str, Any]) -> dict[str, Any]:
    detail = describe_failure(result) if not result.get("success") else result.get("detail")
    return {**{key: value for key, value in result.items() if key != "retryable"}, "detail": detail}


async def _announce_result(
    delivery: Delivery, target: dict[str, Any], result: dict[str, Any], task_index: int, progress: int
) -> None:
    params = {"name": target.get("name") or target.get("storage_type"), "type": target.get("storage_type")}
    if result["success"]:
        message = _i18n("backup.notif.uploaded", location=result.get("location") or "ok", **params)
    else:
        message = _i18n("backup.notif.upload_failed_remote", detail=describe_failure(result), **params)
        logger.warning("backup upload failed for target=%s type=%s detail=%s", *params.values(), describe_failure(result))
    await NotificationService.update(
        delivery.db, delivery.notif_id, progress=progress, message=message, clear_sub=True,
        task_index=task_index, task_total=delivery.task_total,
    )


def describe_failure(result: dict[str, Any]) -> str:
    """
    EN: Return the reason of a failed upload for people, without anything that looks like a credential.
    JA: 送信に失敗した理由を、人が読める形で返す。認証情報らしい文字列は取り除く。
    """
    detail = str(result.get("detail") or "unknown error")
    if result.get("storage_type") in {"google_drive", "onedrive", "dropbox"}:
        lowered = detail.lower()
        if any(sign in lowered for sign in ("access_token", "401", "unauthorized", "invalid_grant")):
            return "i18n:backup.error_login_expired"
    detail = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-]+", r"\1***", detail)
    detail = re.sub(r"((?:access_token|refresh_token|client_secret)\"?\s*[:=]\s*\"?)[^,\"\s}&]+", r"\1***", detail)
    return detail[:300]


def failure_params(results: list[dict[str, Any]]) -> dict[str, str]:
    """
    EN: Return the names of the failed destinations and the first reason, for one notification text.
    JA: 1 つのお知らせに載せる、失敗した保存先の名前と最初の理由を返す。
    """
    failed = [result for result in results if not result.get("success")]
    if not failed:
        return {}
    return {"names": ", ".join(str(entry.get("name")) for entry in failed), "detail": describe_failure(failed[0])}


__all__ = [
    "Delivery",
    "Sender",
    "describe_failure",
    "failure_params",
    "log_results",
    "read_back",
    "record_copy",
    "send_to_targets",
    "sorted_targets",
    "wait_before_retry",
]
