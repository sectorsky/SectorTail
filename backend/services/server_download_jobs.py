# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Server distribution download job registry, resilient HTTP streaming, notification throttling, and cancellation helpers.
JA: サーバー配布物ダウンロードのジョブ管理、耐障害 HTTP ストリーミング、通知スロットル、およびキャンセル制御モジュール。
"""

from __future__ import annotations

import asyncio
import json
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Coroutine, Dict, Literal, Optional
from urllib.parse import urljoin

import database as _db_mod
import httpx
from core.config import settings
from core.logging import get_logger
from models import Notification, NotificationRead
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from services.notification_service import NotificationService
from services.path_safety import UnsafePathError, resolve_within
from services.task_manager import TaskManager
from services.webhook_guard import validate_webhook_url

logger = get_logger(__name__)

# EN: Snapshot real httpx.AsyncClient at import time so monkeypatched test clients preserve mock signatures.
# JA: テストで httpx.AsyncClient がモック差し替えされた場合に備え、実クラス参照をインポート時に保持する。
_REAL_HTTPX_ASYNC_CLIENT = httpx.AsyncClient

# EN: Minimum DB persistence interval and percentage delta for streaming notification progress updates.
# JA: ストリーミング中の通知 DB 更新を抑制するための最小経過秒数および進捗変化率閾値。
_NOTIF_MIN_INTERVAL_SECONDS = 1.0
_NOTIF_MIN_DELTA_PERCENT = 2


class DownloadTimeoutError(TimeoutError):
    """
    EN: Timeout exception distinguishing chunk-read stalls from overall job deadline expiration.
    JA: チャンク読み取り無進捗（ストール）タイムアウトと全体制限時間超過を区別する例外クラス。
    """

    def __init__(self, kind: Literal["stall", "total"], timeout_seconds: int, message: str = "") -> None:
        self.kind = kind
        self.timeout_seconds = max(1, int(timeout_seconds))
        super().__init__(message or f"Download {kind} timeout after {self.timeout_seconds}s")


@dataclass
class ActiveServerDownloadJob:
    """
    EN: In-memory execution handle for an active server download or installer setup job.
    JA: 実行中のサーバーダウンロードおよび初期セットアップジョブを管理するインメモリハンドル。
    """

    server_id: str
    task_id: str
    notification_id: Optional[str] = None
    asyncio_task: Optional[asyncio.Task[Any]] = None
    cancel_event: asyncio.Event = field(default_factory=asyncio.Event)
    temp_paths: set[str] = field(default_factory=set)
    subprocesses: set[asyncio.subprocess.Process] = field(default_factory=set)
    started_at: float = field(default_factory=time.monotonic)


_ACTIVE_JOBS: Dict[str, ActiveServerDownloadJob] = {}


def is_server_download_running(server_id: str) -> bool:
    """
    EN: Return True when an active download or setup coroutine is registered and unfinished for the server.
    JA: 指定サーバー向けに未完了のダウンロード／セットアップジョブが登録され稼働中であれば True を返す。
    """
    job = _ACTIVE_JOBS.get(str(server_id or ""))
    if job is None:
        return False
    if job.asyncio_task is not None and job.asyncio_task.done():
        return False
    return True


def get_active_job(server_id: str) -> Optional[ActiveServerDownloadJob]:
    """
    EN: Retrieve active server download job handle by server identifier if present.
    JA: サーバー ID に対応するアクティブなダウンロードジョブハンドルが存在すれば返す。
    """
    return _ACTIVE_JOBS.get(str(server_id or ""))


def has_active_notification(notification_id: str) -> bool:
    """
    EN: Return True when the given notification identifier belongs to a live in-memory download job.
    JA: 指定された通知 ID が現在のプロセス内で稼働中のダウンロードジョブに紐付いている場合 True を返す。
    """
    nid = str(notification_id or "")
    if not nid:
        return False
    return any(
        job.notification_id == nid and (job.asyncio_task is None or not job.asyncio_task.done())
        for job in _ACTIVE_JOBS.values()
    )


def ensure_active_job(server_id: str, task_id: str = "") -> ActiveServerDownloadJob:
    """
    EN: Return existing active job handle for server_id or register a local handle when invoked directly.
    JA: server_id 向けの既存ジョブハンドルを返し、未登録の直接呼び出し時はローカルハンドルを登録する。
    """
    sid = str(server_id or "")
    existing = _ACTIVE_JOBS.get(sid)
    if existing is not None:
        if task_id and not existing.task_id:
            existing.task_id = task_id
        return existing
    job = ActiveServerDownloadJob(
        server_id=sid,
        task_id=task_id,
        asyncio_task=asyncio.current_task(),
    )
    _ACTIVE_JOBS[sid] = job
    return job


def release_active_job(server_id: str, job: ActiveServerDownloadJob) -> None:
    """
    EN: Remove job handle from active registry only if it still owns the slot for server_id.
    JA: 対象サーバーのスロットが当該ハンドルを保持している場合に限りアクティブ一覧から解放する。
    """
    sid = str(server_id or "")
    if _ACTIVE_JOBS.get(sid) is job:
        _ACTIVE_JOBS.pop(sid, None)


def register_job_notification(server_id: str, notification_id: Optional[str]) -> None:
    """
    EN: Associate a persisted Notification ID with an active server download job handle.
    JA: 永続化された通知 ID を実行中のサーバーダウンロードジョブへ関連付ける。
    """
    if not notification_id:
        return
    job = _ACTIVE_JOBS.get(str(server_id or ""))
    if job is not None:
        job.notification_id = str(notification_id)


def register_temp_path(server_id: str, path: str) -> None:
    """
    EN: Track a temporary .part or archive path for deterministic cleanup upon cancellation or error.
    JA: キャンセル・失敗時に確実削除できるよう一時ファイル（.part / 一時 ZIP）パスを追跡対象へ登録する。
    """
    job = _ACTIVE_JOBS.get(str(server_id or ""))
    if job is not None and path:
        job.temp_paths.add(path)


def unregister_temp_path(server_id: str, path: str) -> None:
    """
    EN: Stop tracking a temporary path after successful promotion or deletion.
    JA: 正式配置または削除完了後に一時ファイルパスの追跡を解除する。
    """
    job = _ACTIVE_JOBS.get(str(server_id or ""))
    if job is not None and path:
        job.temp_paths.discard(path)


def cleanup_job_temp_files(server_id: str) -> None:
    """
    EN: Remove any tracked temporary download files left behind for the specified server.
    JA: 指定サーバーに紐付けられた残存一時ダウンロードファイルを安全に削除する。
    """
    job = _ACTIVE_JOBS.get(str(server_id or ""))
    if job is None:
        return
    for path in list(job.temp_paths):
        try:
            if os.path.exists(path):
                os.unlink(path)
        except OSError as exc:
            logger.debug("Temp download cleanup skipped for %s: %s", path, str(exc))
        finally:
            job.temp_paths.discard(path)


def register_subprocess(server_id: str, proc: asyncio.subprocess.Process) -> None:
    """
    EN: Register a spawned installer subprocess so cancellation or deletion can terminate it promptly.
    JA: キャンセルまたは削除時に即時終了できるようインストーラ子プロセスを登録する。
    """
    job = _ACTIVE_JOBS.get(str(server_id or ""))
    if job is not None:
        job.subprocesses.add(proc)


def unregister_subprocess(server_id: str, proc: asyncio.subprocess.Process) -> None:
    """
    EN: Remove a completed installer subprocess from active job tracking.
    JA: 終了済みインストーラ子プロセスを追跡対象から除外する。
    """
    job = _ACTIVE_JOBS.get(str(server_id or ""))
    if job is not None:
        job.subprocesses.discard(proc)


async def terminate_job_subprocesses(job: ActiveServerDownloadJob) -> None:
    """
    EN: Terminate or forcefully kill any installer subprocesses owned by the given download job.
    JA: 指定ジョブが保持する実行中インストーラ子プロセスを安全停止（タイムアウト時は強制終了）する。
    """
    for proc in list(job.subprocesses):
        if proc.returncode is not None:
            job.subprocesses.discard(proc)
            continue
        try:
            proc.terminate()
            await asyncio.wait_for(proc.wait(), timeout=2.0)
        except asyncio.TimeoutError:
            try:
                proc.kill()
                await asyncio.wait_for(proc.wait(), timeout=2.0)
            except (ProcessLookupError, OSError, asyncio.TimeoutError):
                pass
        except (ProcessLookupError, OSError):
            pass
        finally:
            job.subprocesses.discard(proc)


def spawn_server_download_job(
    coro_factory: Callable[[], Coroutine[Any, Any, Any]],
    *,
    server_id: str,
    task_id: str,
) -> asyncio.Task[Any]:
    """
    EN: Launch a server download task inside the active asyncio loop and track it for cancellation.
    JA: キャンセル可能な追跡ハンドル付きでサーバーダウンロード処理を非同期タスクとして起動する。
    """
    sid = str(server_id or "")
    job = ActiveServerDownloadJob(server_id=sid, task_id=task_id)
    _ACTIVE_JOBS[sid] = job

    async def _runner() -> Any:
        try:
            coro = coro_factory()
            if asyncio.iscoroutine(coro):
                return await coro
            return coro
        except asyncio.CancelledError:
            TaskManager.cancel(task_id, "i18n:tasks.status_cancelled")
            raise
        except Exception as exc:  # noqa: BLE001
            logger.error("Server download runner crashed (%s): %s", sid, str(exc))
            TaskManager.error(task_id, str(exc)[:200])
            return False
        finally:
            await terminate_job_subprocesses(job)
            cleanup_job_temp_files(sid)
            release_active_job(sid, job)

    task = asyncio.create_task(_runner(), name=f"server-download-{sid}")
    job.asyncio_task = task
    return task


async def _settle_server_notifications_cancelled(
    db: Optional[AsyncSession],
    server_id: str,
    notification_id: Optional[str] = None,
) -> int:
    """
    EN: Reconcile any active or cancelling server setup notifications into terminal cancelled state.
    JA: 実行中・キャンセル中状態のまま残存するサーバーセットアップ通知を cancelled 状態へ確定する。
    """
    sid = str(server_id or "")

    async def _apply(session: AsyncSession) -> int:
        stmt = select(Notification).where(
            Notification.type == "server",
            Notification.status.in_(["running", "cancelling"]),
            Notification.server_id == sid,
        )
        if notification_id:
            stmt = stmt.where(Notification.id == str(notification_id))
        rows = list((await session.execute(stmt)).scalars().all())
        if not rows:
            return 0
        now = datetime.now(timezone.utc)
        for row in rows:
            try:
                detail_obj = json.loads(row.detail or "{}")
                if not isinstance(detail_obj, dict):
                    detail_obj = {}
            except (TypeError, ValueError):
                detail_obj = {}
            for k in ("sub_progress", "sub_label_key", "sub_label_params", "sub_eta_seconds"):
                detail_obj.pop(k, None)
            detail_obj["retry_endpoint"] = f"/servers/{sid}/download-jar"
            await session.execute(
                update(Notification)
                .where(Notification.id == row.id)
                .values(
                    status="cancelled",
                    message="i18n:servers.server_setup_cancelled",
                    completed_at=row.completed_at or now,
                    detail=json.dumps(detail_obj, ensure_ascii=False),
                )
            )
        await session.commit()
        try:
            from services.event_bus import event_bus

            for row in rows:
                event_bus.publish_sync(
                    "notifications",
                    "notification.upserted",
                    server_id=sid,
                    payload={"id": row.id, "status": "cancelled", "progress": row.progress},
                )
        except Exception:  # noqa: BLE001
            pass
        return len(rows)

    if db is not None:
        return await _apply(db)
    async with _db_mod.AsyncSessionLocal() as session:
        return await _apply(session)


async def cancel_server_download_job(
    db: Optional[AsyncSession],
    server_id: str,
    *,
    notification_id: Optional[str] = None,
    wait_timeout: float = 5.0,
) -> Dict[str, Any]:
    """
    EN: Cancel a running server download job cleanly or immediately settle orphaned running notifications as cancelled.
    JA: 実行中のサーバーダウンロードジョブを中断・一時ファイル掃除し、孤立通知が残っている場合も即座に cancelled へ修復する。
    """
    sid = str(server_id or "")
    job = _ACTIVE_JOBS.get(sid)
    had_active_job = False

    if job is not None and (job.asyncio_task is None or not job.asyncio_task.done()):
        had_active_job = True
        job.cancel_event.set()
        if job.task_id:
            TaskManager.mark_cancelling(job.task_id, "i18n:tasks.status_cancelling")
        target_nid = notification_id or job.notification_id
        if target_nid:
            await NotificationService.update(
                db,
                target_nid,
                status="cancelling",
                message="i18n:servers.server_setup_cancelling",
                clear_sub=True,
            )
        await terminate_job_subprocesses(job)
        if job.asyncio_task is not None and not job.asyncio_task.done():
            job.asyncio_task.cancel()
            try:
                await asyncio.wait_for(asyncio.shield(job.asyncio_task), timeout=max(0.1, float(wait_timeout)))
            except (asyncio.CancelledError, asyncio.TimeoutError, Exception):  # noqa: BLE001
                pass
        cleanup_job_temp_files(sid)
        release_active_job(sid, job)

    for task in TaskManager.list_all():
        if str(task.server_id or "") == sid and task.status in ("running", "cancelling"):
            TaskManager.cancel(task.id, "i18n:tasks.status_cancelled")

    settled_count = await _settle_server_notifications_cancelled(
        db,
        sid,
        notification_id=notification_id,
    )
    if settled_count == 0 and notification_id:
        settled_count = await _settle_server_notifications_cancelled(db, sid, notification_id=None)

    return {
        "server_id": sid,
        "cancelled_active_job": had_active_job,
        "reconciled_notifications": settled_count,
    }


def cleanup_stale_part_files(server_dir: str) -> int:
    """
    EN: Remove residual top-level .part temporary download files inside a server directory safely before retrying.
    JA: 再ダウンロード開始前に、サーバーディレクトリ直下に残存した .part 一時ファイルを境界検証付きで安全に削除する。
    """
    raw_dir = str(server_dir or "").strip()
    if not raw_dir or not os.path.isdir(raw_dir) or os.path.islink(raw_dir):
        return 0
    removed = 0
    try:
        entries = list(os.scandir(raw_dir))
    except OSError as exc:
        logger.debug("Stale .part scan skipped for %s: %s", raw_dir, str(exc))
        return 0
    for entry in entries:
        if entry.is_symlink() or not entry.name.endswith(".part"):
            continue
        try:
            if not entry.is_file(follow_symlinks=False):
                continue
            target = resolve_within(raw_dir, entry.name)
            os.unlink(target)
            removed += 1
        except (OSError, UnsafePathError) as exc:
            logger.debug("Stale .part cleanup skipped for %s/%s: %s", raw_dir, entry.name, str(exc))
    return removed


async def supersede_failed_server_notifications(
    db: AsyncSession,
    server_id: str,
    actor_user_id: Optional[str] = None,
) -> int:
    """
    EN: Mark prior failed or cancelled server setup notifications as superseded by retry and acknowledged for the actor.
    JA: 同一サーバーの過去の失敗・キャンセル通知に再試行済みフラグを付与し、実行ユーザーの既読状態も同期する。
    """
    sid = str(server_id or "")
    if not sid:
        return 0
    stmt = select(Notification).where(
        Notification.type == "server",
        Notification.server_id == sid,
        Notification.status.in_(["failed", "cancelled"]),
    )
    rows = list((await db.execute(stmt)).scalars().all())
    if not rows:
        return 0

    notif_ids = [row.id for row in rows]
    already_read: set[str] = set()
    if actor_user_id:
        read_res = await db.execute(
            select(NotificationRead.notification_id).where(
                NotificationRead.user_id == actor_user_id,
                NotificationRead.notification_id.in_(notif_ids),
            )
        )
        already_read = {str(rid) for rid in read_res.scalars().all()}

    updated_rows: list[Notification] = []
    for row in rows:
        try:
            detail_obj = json.loads(row.detail or "{}")
            if not isinstance(detail_obj, dict):
                detail_obj = {}
        except (TypeError, ValueError):
            detail_obj = {}
        if detail_obj.get("superseded_by_retry") is not True:
            detail_obj["superseded_by_retry"] = True
            await db.execute(
                update(Notification)
                .where(Notification.id == row.id)
                .values(detail=json.dumps(detail_obj, ensure_ascii=False))
            )
            updated_rows.append(row)
        if actor_user_id and row.id not in already_read:
            db.add(NotificationRead(notification_id=row.id, user_id=actor_user_id))
            already_read.add(row.id)

    await db.commit()
    try:
        from services.event_bus import event_bus

        for row in updated_rows:
            event_bus.publish_sync(
                "notifications",
                "notification.upserted",
                server_id=sid,
                payload={"id": row.id, "status": row.status, "progress": row.progress},
            )
        event_bus.publish_sync(
            "dashboard_alerts",
            "triage.updated",
            server_id=sid,
            payload={"reason": "download_retried", "server_id": sid},
        )
    except Exception:  # noqa: BLE001
        pass
    return len(updated_rows)


class ThrottledSetupNotifier:
    """
    EN: Wraps server setup notification emission to throttle SQLite commits during streaming downloads.
    JA: ストリーミングダウンロード中の SQLite 通知更新頻度を制御するスロットルラッパー。
    """

    def __init__(
        self,
        *,
        emit_fn: Callable[..., Coroutine[Any, Any, Optional[str]]],
        server: Any,
        server_type: str,
        notif_id: Optional[str] = None,
    ) -> None:
        self._emit_fn = emit_fn
        self._server = server
        self._server_type = server_type
        self.notif_id: Optional[str] = notif_id
        self._last_emit_time = 0.0
        self._last_overall = -1
        self._last_sub_progress = -1
        self._last_message_key = ""
        self._last_sub_label_key: Optional[str] = None

    async def notify(
        self,
        overall: int,
        message_key: str,
        *,
        status: str = "running",
        sub_progress: Optional[int] = None,
        sub_label_key: Optional[str] = None,
        clear_sub: bool = False,
        force: bool = False,
        raw_message: Optional[str] = None,
        extra_detail: Optional[dict[str, Any]] = None,
        **msg_params: Any,
    ) -> Optional[str]:
        now = time.monotonic()
        is_terminal = status in ("success", "failed", "cancelled")
        phase_changed = message_key != self._last_message_key or sub_label_key != self._last_sub_label_key
        pct_delta = abs(int(overall) - self._last_overall)
        sub_delta = (
            abs(int(sub_progress) - self._last_sub_progress)
            if sub_progress is not None
            else 0
        )
        interval_ok = (now - self._last_emit_time) >= _NOTIF_MIN_INTERVAL_SECONDS and (
            pct_delta >= _NOTIF_MIN_DELTA_PERCENT or sub_delta >= _NOTIF_MIN_DELTA_PERCENT
        )
        should_emit = (
            force
            or is_terminal
            or self.notif_id is None
            or phase_changed
            or int(overall) >= 100
            or sub_progress == 100
            or interval_ok
        )
        if not should_emit:
            return self.notif_id

        if raw_message is not None:
            msg = raw_message
        else:
            from services.server_download import _i18n_message

            msg = _i18n_message(message_key, **msg_params)

        self.notif_id = await self._emit_fn(
            server=self._server,
            status=status,
            progress=int(overall),
            message=msg,
            notif_id=self.notif_id,
            sub_progress=sub_progress,
            sub_label_key=sub_label_key,
            clear_sub=clear_sub,
            extra_detail=extra_detail,
        )
        if self.notif_id:
            register_job_notification(str(self._server.id), self.notif_id)
        self._last_emit_time = now
        self._last_overall = int(overall)
        if sub_progress is not None:
            self._last_sub_progress = int(sub_progress)
        self._last_message_key = message_key
        self._last_sub_label_key = sub_label_key
        return self.notif_id


def _build_stream_clients(
    client_cls: Any,
    *,
    connect_timeout: float,
    stall_timeout: float,
    headers: Dict[str, str],
    validate_redirect_fn: Callable[[httpx.Response], Coroutine[Any, Any, None]],
) -> list[tuple[str, Callable[[], httpx.AsyncClient]]]:
    """
    EN: Build ordered transport profiles (HTTP/2 -> IPv4+HTTP/2 -> IPv4+HTTP/1.1) or single mock factory.
    JA: HTTP/2 優先→IPv4+HTTP/2→IPv4+HTTP/1.1 の接続プロファイル列、またはテスト用モックファクトリを生成する。
    """
    timeout_obj = httpx.Timeout(connect=connect_timeout, read=stall_timeout, write=stall_timeout, pool=connect_timeout)
    if client_cls is not _REAL_HTTPX_ASYNC_CLIENT:
        return [
            (
                "mock",
                lambda: client_cls(
                    timeout=timeout_obj,
                    follow_redirects=False,
                    headers=dict(headers),
                ),
            )
        ]

    hooks = {"response": [validate_redirect_fn]}
    return [
        (
            "http2",
            lambda: client_cls(
                http2=True,
                timeout=timeout_obj,
                follow_redirects=False,
                headers=dict(headers),
                event_hooks=hooks,
            ),
        ),
        (
            "ipv4-http2",
            lambda: client_cls(
                transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0", http2=True),
                timeout=timeout_obj,
                follow_redirects=False,
                headers=dict(headers),
                event_hooks=hooks,
            ),
        ),
        (
            "ipv4-http1",
            lambda: client_cls(
                transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0", http2=False),
                timeout=timeout_obj,
                follow_redirects=False,
                headers=dict(headers),
                event_hooks=hooks,
            ),
        ),
    ]


async def stream_url_to_file_with_resilience(
    *,
    urls: list[str],
    dest_path: str,
    server_id: str,
    headers: Dict[str, str],
    validate_url_fn: Callable[[str], str],
    validate_redirect_fn: Callable[[httpx.Response], Coroutine[Any, Any, None]],
    client_cls: Any,
    max_bytes: Optional[int] = None,
    oversize_error_msg: str = "Download archive exceeds maximum allowed download size",
    cancel_event: Optional[asyncio.Event] = None,
    on_progress: Optional[Callable[[int, int], Coroutine[Any, Any, None]]] = None,
    deadline_monotonic: Optional[float] = None,
) -> tuple[str, httpx.Headers, int]:
    """
    EN: Stream remote archive or JAR atomically with stall timeouts, cancellation checks, and IPv4/HTTP1.1 retries.
    JA: 無進捗ストール監視、キャンセル確認、および IPv4/HTTP1.1 フォールバック付きで外部バイナリを安全にストリーミング保存する。
    """
    connect_timeout = float(settings.SERVER_DOWNLOAD_CONNECT_TIMEOUT_SECONDS)
    stall_timeout = float(settings.SERVER_DOWNLOAD_STALL_TIMEOUT_SECONDS)
    total_limit = float(settings.SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS)
    deadline = deadline_monotonic if deadline_monotonic is not None else (time.monotonic() + total_limit)

    tmp_path = dest_path + ".part" if not dest_path.endswith(".part") else dest_path
    register_temp_path(server_id, tmp_path)

    profiles = _build_stream_clients(
        client_cls,
        connect_timeout=connect_timeout,
        stall_timeout=stall_timeout,
        headers=headers,
        validate_redirect_fn=validate_redirect_fn,
    )

    last_exc: Optional[BaseException] = None
    try:
        for candidate_url in urls:
            for idx, (profile_name, make_client) in enumerate(profiles):
                if cancel_event is not None and cancel_event.is_set():
                    raise asyncio.CancelledError()
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise DownloadTimeoutError("total", int(total_limit))

                try:
                    current_url = validate_url_fn(candidate_url)
                    downloaded = 0
                    final_url = current_url
                    resp_headers: httpx.Headers = httpx.Headers()

                    async with make_client() as client:
                        for _hop in range(6):
                            if cancel_event is not None and cancel_event.is_set():
                                raise asyncio.CancelledError()
                            remaining = deadline - time.monotonic()
                            if remaining <= 0:
                                raise DownloadTimeoutError("total", int(total_limit))
                            step_timeout = min(max(0.05, stall_timeout), remaining)

                            stream_ctx = client.stream("GET", current_url, follow_redirects=False)
                            async with asyncio.timeout(step_timeout):
                                r = await stream_ctx.__aenter__()
                            ctx_exc: tuple[Any, Any, Any] = (None, None, None)
                            try:
                                if r.is_redirect and r.headers.get("location"):
                                    next_url = urljoin(str(r.url), r.headers["location"])
                                    validate_url_fn(next_url)
                                    if client_cls is _REAL_HTTPX_ASYNC_CLIENT:
                                        ok, reason = await validate_webhook_url(next_url, resolve_dns=True)
                                        if not ok:
                                            from services.server_download import InvalidDownloadRequestError

                                            raise InvalidDownloadRequestError(f"Unsafe redirect target: {reason}")
                                    current_url = next_url
                                    continue

                                r.raise_for_status()
                                total = int(r.headers.get("content-length", 0))
                                if max_bytes is not None and total > max_bytes:
                                    from services.server_download import InvalidDownloadRequestError

                                    raise InvalidDownloadRequestError(oversize_error_msg)

                                resp_headers = r.headers
                                final_url = str(r.url)
                                chunk_iter = r.aiter_bytes(65536).__aiter__()
                                with open(tmp_path, "wb") as out_fh:
                                    while True:
                                        if cancel_event is not None and cancel_event.is_set():
                                            raise asyncio.CancelledError()
                                        remaining = deadline - time.monotonic()
                                        if remaining <= 0:
                                            raise DownloadTimeoutError("total", int(total_limit))
                                        chunk_timeout = min(max(0.05, stall_timeout), remaining)
                                        try:
                                            chunk = await asyncio.wait_for(chunk_iter.__anext__(), timeout=chunk_timeout)
                                        except StopAsyncIteration:
                                            break
                                        except asyncio.TimeoutError as exc:
                                            if (deadline - time.monotonic()) <= 0:
                                                raise DownloadTimeoutError("total", int(total_limit)) from exc
                                            raise DownloadTimeoutError("stall", int(stall_timeout)) from exc
                                        downloaded += len(chunk)
                                        if max_bytes is not None and downloaded > max_bytes:
                                            from services.server_download import InvalidDownloadRequestError

                                            raise InvalidDownloadRequestError(oversize_error_msg)
                                        out_fh.write(chunk)
                                        if on_progress is not None:
                                            await on_progress(downloaded, total)
                                break
                            except BaseException as inner_exc:
                                ctx_exc = (type(inner_exc), inner_exc, inner_exc.__traceback__)
                                raise
                            finally:
                                await stream_ctx.__aexit__(*ctx_exc)
                        else:
                            from services.server_download import InvalidDownloadRequestError

                            raise InvalidDownloadRequestError("Too many redirects for download URL")

                    if downloaded <= 0:
                        raise ValueError(f"Downloaded payload from {candidate_url} is empty")
                    if tmp_path != dest_path:
                        os.replace(tmp_path, dest_path)
                        unregister_temp_path(server_id, tmp_path)
                    return final_url, resp_headers, downloaded

                except asyncio.CancelledError:
                    raise
                except DownloadTimeoutError as exc:
                    last_exc = exc
                    if os.path.exists(tmp_path):
                        try:
                            os.unlink(tmp_path)
                        except OSError:
                            pass
                    if exc.kind == "total" or (deadline - time.monotonic()) <= 0:
                        raise DownloadTimeoutError("total", int(total_limit)) from exc
                    if idx + 1 < len(profiles):
                        logger.warning(
                            "Download stall via %s (%s), retrying with fallback transport (%s)",
                            profile_name,
                            candidate_url,
                            profiles[idx + 1][0],
                        )
                        await asyncio.sleep(0.25 * (idx + 1))
                        continue
                    break
                except asyncio.TimeoutError as exc:
                    if (deadline - time.monotonic()) <= 0:
                        last_exc = DownloadTimeoutError("total", int(total_limit))
                        raise last_exc from exc
                    last_exc = DownloadTimeoutError("stall", int(stall_timeout))
                    if os.path.exists(tmp_path):
                        try:
                            os.unlink(tmp_path)
                        except OSError:
                            pass
                    if idx + 1 < len(profiles):
                        logger.warning(
                            "Connection/read timeout via %s (%s), retrying with %s",
                            profile_name,
                            candidate_url,
                            profiles[idx + 1][0],
                        )
                        await asyncio.sleep(0.25 * (idx + 1))
                        continue
                    break
                except (httpx.TimeoutException, httpx.TransportError, httpx.RemoteProtocolError) as exc:
                    last_exc = DownloadTimeoutError("stall", int(stall_timeout), str(exc)) if isinstance(
                        exc, httpx.TimeoutException
                    ) else exc
                    if os.path.exists(tmp_path):
                        try:
                            os.unlink(tmp_path)
                        except OSError:
                            pass
                    if idx + 1 < len(profiles) and (deadline - time.monotonic()) > 1.0:
                        logger.warning(
                            "Download transport error via %s (%s): %s; retrying with %s",
                            profile_name,
                            candidate_url,
                            str(exc),
                            profiles[idx + 1][0],
                        )
                        await asyncio.sleep(0.25 * (idx + 1))
                        continue
                    break
                except httpx.HTTPStatusError as exc:
                    last_exc = exc
                    if os.path.exists(tmp_path):
                        try:
                            os.unlink(tmp_path)
                        except OSError:
                            pass
                    # EN: Retry 5xx/429 once on alternate transport profile before trying fallback URLs.
                    # JA: 5xx/429 応答時は別プロファイルまたはフォールバック URL へ切り替えて再試行する。
                    if exc.response.status_code in (429, 500, 502, 503, 504) and idx + 1 < len(profiles):
                        await asyncio.sleep(0.25 * (idx + 1))
                        continue
                    break
                except Exception as exc:  # noqa: BLE001
                    last_exc = exc
                    if os.path.exists(tmp_path):
                        try:
                            os.unlink(tmp_path)
                        except OSError:
                            pass
                    raise

        if last_exc is not None:
            raise last_exc
        raise RuntimeError("No download URL succeeded")
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        raise
