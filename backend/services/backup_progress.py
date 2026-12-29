# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Progress notifications of backup and restore jobs, sent from worker threads without flooding the database.
JA: バックアップと復元のジョブの進捗通知。ワーカースレッドから送り、データベースへの書き込みが過剰にならないようにする。
"""

from __future__ import annotations

import asyncio
import time as _time
from typing import Any, Optional

from core.logging import get_logger
from sqlalchemy.ext.asyncio import AsyncSession

from services.backup_state import BackupCancelled, is_cancelled
from services.notification_service import NotificationService

logger = get_logger("tasks.backup.runtime")


def _i18n(key: str, **params: Any) -> str:
    if not params:
        return f"i18n:{key}"
    try:
        from urllib.parse import urlencode

        return f"i18n:{key}?{urlencode({k: ('' if v is None else str(v)) for k, v in params.items()})}"
    except Exception:  # noqa: BLE001
        return f"i18n:{key}"


async def _update_notification_isolated(db: Any, notif_id: str, **kwargs: Any) -> None:
    """
    EN: Emit background notification progress using an isolated AsyncSession so concurrent tasks never corrupt the caller's session.
    JA: バックグラウンドの進捗通知を独立した AsyncSession で実行し、呼び出し元の共有セッション競合を防ぐ。
    """
    if isinstance(db, AsyncSession):
        bind = getattr(db, "bind", None)
        if bind is not None:
            async with AsyncSession(bind=bind, expire_on_commit=False) as isolated_db:
                await NotificationService.update(isolated_db, notif_id, **kwargs)
            return
        await NotificationService.update(None, notif_id, **kwargs)
        return
    await NotificationService.update(db, notif_id, **kwargs)


# ---------------------------------------------------------------------------
# EN: Throttled overall task progress emitter preserving immediate 0% and 100% updates.
# JA: 開始時 (0%) と完了時 (100%) を即時通知しつつ過剰更新を間引く全体タスク進捗レポーター。
#     min_interval (0.15s) と最小デルタガードにより UI 追従性と巨大ファイル処理時の負荷抑制を両立する。
# ---------------------------------------------------------------------------
class _SubReporter:
    """
    EN: Sub-progress reporter helper relaying fine-grained stage progress to notification center.
    JA: 通知センターへ詳細なステージ進捗を中継するサブ進捗レポーターヘルパー。
    """

    # EN: Minimum emission interval in seconds to prevent excessive DB write amplification.
    # JA: 過剰な DB 更新を抑制するための最小通知間隔（秒）。
    DEFAULT_MIN_INTERVAL: float = 0.15
    # EN: Minimum whole-percentage progress delta required before emitting intermediate updates.
    # JA: 途中進捗を発行するための最小パーセント変化量。
    MIN_PCT_DELTA: int = 1

    def __init__(
        self,
        db,
        notif_id: str,
        base: int,
        span: int,
        label_key: str,
        label_params: Optional[dict[str, Any]] = None,
        task_index: Optional[int] = None,
        task_total: Optional[int] = None,
        min_interval: Optional[float] = None,
    ):
        self._db = db
        self._notif_id = notif_id
        self._base = max(0, min(100, int(base)))
        self._span = max(0, min(100 - self._base, int(span)))
        self._label_key = label_key
        self._label_params = dict(label_params or {})
        self._task_index = task_index
        self._task_total = task_total
        self._min_interval = float(self.DEFAULT_MIN_INTERVAL if min_interval is None else min_interval)
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._lock: Optional[asyncio.Lock] = None
        self._pending: set[asyncio.Task[Any]] = set()
        self._last_emit = 0.0
        self._started_at = 0.0
        self._last_done = 0
        self._last_total = 1
        self._last_sub_pct = -1

    def _schedule_emit(self, sub_pct: int, ratio: float, eta: Optional[int]) -> None:
        """
        EN: Schedule a tracked notification update task onto the active event loop.
        JA: 完了待機対象として追跡される進捗通知タスクをイベントループ上に登録する。
        """
        if self._loop is None or self._loop.is_closed():
            return
        task = self._loop.create_task(self._send_async(sub_pct, ratio, eta=eta))
        self._pending.add(task)
        task.add_done_callback(self._pending.discard)

    def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._lock = asyncio.Lock()
        self._pending.clear()
        self._started_at = _time.monotonic()
        self._last_done = 0
        self._last_total = 1
        self._last_sub_pct = -1
        self._schedule_emit(0, 0.0, None)

    def emit(self, done: int, total: int) -> None:
        """
        EN: Thread-safe throttled progress callback checking cancellation state from worker threads.
        JA: ワーカースレッドから呼び出されるキャンセルチェック付きスロットリング進捗通知。
        """
        if is_cancelled(self._notif_id):
            raise BackupCancelled("backup job cancelled by user")

        if self._loop is None:
            return

        ratio = 0.0 if total <= 0 else max(0.0, min(1.0, done / total))
        sub_pct = int(ratio * 100)

        is_terminal = total > 0 and done >= total
        is_first = self._last_sub_pct < 0

        now = _time.monotonic()
        if not (is_terminal or is_first):
            if (now - self._last_emit) < self._min_interval:
                return
            if sub_pct - self._last_sub_pct < self.MIN_PCT_DELTA:
                return

        self._last_emit = now
        self._last_sub_pct = sub_pct

        elapsed = max(0.001, now - self._started_at)
        eta: Optional[int]
        if ratio <= 0.001:
            eta = None
        else:
            remain = elapsed * (1 - ratio) / ratio
            eta = max(0, int(remain))

        self._last_done = done
        self._last_total = max(1, total)

        try:
            self._loop.call_soon_threadsafe(self._schedule_emit, sub_pct, ratio, eta)
        except RuntimeError:
            pass

    async def settle(self) -> None:
        """
        EN: Wait for updates already on their way, so none of them arrives after a later message.
        JA: 送信中の更新を待ち、後のメッセージより遅れて届くことを防ぐ。
        """
        # EN: Give callbacks scheduled from the worker thread a turn to become tasks first.
        # JA: ワーカースレッドから予約された呼び出しが、先にタスクになるのを待つ。
        await asyncio.sleep(0)
        if self._pending:
            await asyncio.gather(*list(self._pending), return_exceptions=True)

    async def finish(self) -> None:
        await self.settle()
        await self._send_async(100, 1.0, eta=0)

    async def _send_async(self, sub_pct: int, ratio: float, eta: Optional[int]) -> None:
        overall = self._base + int(self._span * max(0.0, min(1.0, ratio)))
        try:
            if self._lock is not None:
                async with self._lock:
                    await _update_notification_isolated(
                        self._db,
                        self._notif_id,
                        progress=overall,
                        sub_progress=sub_pct,
                        sub_label_key=self._label_key,
                        sub_label_params=self._label_params,
                        sub_eta_seconds=eta if eta is not None else 0 if sub_pct >= 100 else 0,
                        task_index=self._task_index,
                        task_total=self._task_total,
                    )
            else:
                await _update_notification_isolated(
                    self._db,
                    self._notif_id,
                    progress=overall,
                    sub_progress=sub_pct,
                    sub_label_key=self._label_key,
                    sub_label_params=self._label_params,
                    sub_eta_seconds=eta if eta is not None else 0 if sub_pct >= 100 else 0,
                    task_index=self._task_index,
                    task_total=self._task_total,
                )
        except Exception as exc:  # noqa: BLE001
            logger.debug("sub-progress emit failed: %s", exc)
