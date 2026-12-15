# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Background task lifecycle management service tracking execution states, progress, and cancel tokens.
JA: 実行状態、進捗率、およびキャンセル通知を追跡するバックグラウンドタスク管理サービス。
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional


@dataclass
class BgTask:
    id: str
    label: str
    type: str  # "backup" | "download" | "copy" | "restore" | etc.
    progress: int = 0  # 0–100
    status: str = "running"  # "running" | "cancelling" | "done" | "error" | "cancelled"
    detail: str = ""
    server_id: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class TaskManager:
    """
    EN: Task manager registry storing active and completed asynchronous background task states.
    JA: 実行中および完了済み非同期バックグラウンドタスクの状態を管理するタスクマネージャーレジストリ。
    """

    _tasks: Dict[str, BgTask] = {}
    _MAX_FINISHED = 20  # 完了/エラー済みを保持する最大件数

    # detail に格納された "i18n:<key>" をタスク種別ごとに
    # UI 表示用の翻訳キーへ付け替えるためのマッピング。
    # (label はフロントが type ベースで翻訳済みのため、detail のみ処理する)
    _DETAIL_KEY_BY_TYPE: Dict[str, Dict[str, str]] = {
        "download": {
            "i18n:tasks.phase_downloading": "tasks.downloading",
        },
        "install": {
            "i18n:tasks.phase_installing": "tasks.phase_installing",
        },
    }

    @classmethod
    def resolve_detail_key(cls, task_type: str, detail_key: str) -> str:
        """
        EN: Resolve localized i18n detail message key corresponding to task type.
        JA: タスク種別に対応するローカライズされた詳細 i18n メッセージキーを解決する。
        """
        if not detail_key.startswith("i18n:"):
            return detail_key
        bare = detail_key[len("i18n:") :]
        mapped = cls._DETAIL_KEY_BY_TYPE.get(task_type, {}).get(detail_key)
        return mapped or bare

    @classmethod
    def create(
        cls,
        label: str,
        task_type: str,
        server_id: Optional[str] = None,
        detail: str = "",
    ) -> BgTask:
        task = BgTask(
            id=str(uuid.uuid4()),
            label=label,
            type=task_type,
            server_id=server_id,
            detail=detail,
        )
        cls._tasks[task.id] = task
        cls._publish_task_event(task, throttle=False)
        return task

    @classmethod
    def update(cls, task_id: str, progress: int, detail: str = "") -> None:
        task = cls._tasks.get(task_id)
        if task:
            task.progress = max(0, min(100, progress))
            if detail:
                task.detail = detail
            cls._publish_task_event(task, throttle=task.progress < 100)

    @classmethod
    def done(cls, task_id: str, detail: str = "done") -> None:
        task = cls._tasks.get(task_id)
        if task:
            task.progress = 100
            task.status = "done"
            task.detail = detail
            cls._publish_task_event(task, throttle=False)
        cls._gc()

    @classmethod
    def error(cls, task_id: str, detail: str = "error") -> None:
        task = cls._tasks.get(task_id)
        if task:
            task.status = "error"
            task.detail = detail
            cls._publish_task_event(task, throttle=False)
        cls._gc()

    @classmethod
    def mark_cancelling(cls, task_id: str, detail: str = "i18n:tasks.status_cancelling") -> None:
        """
        EN: Transition an active task into cancelling state pending cleanup completion.
        JA: 進行中タスクをクリーンアップ完了待ちのキャンセル中状態へ遷移させる。
        """
        task = cls._tasks.get(task_id)
        if task and task.status in ("running", "cancelling"):
            task.status = "cancelling"
            task.detail = detail
            cls._publish_task_event(task, throttle=False)

    @classmethod
    def cancel(cls, task_id: str, detail: str = "i18n:tasks.status_cancelled") -> None:
        """
        EN: Mark a task as cancelled and publish an immediate WebSocket update before GC pruning.
        JA: タスクをキャンセル済みへ遷移させ、GC 回収前に即時 WebSocket イベントを配信する。
        """
        task = cls._tasks.get(task_id)
        if task:
            task.status = "cancelled"
            task.detail = detail
            cls._publish_task_event(task, throttle=False)
        cls._gc()

    @classmethod
    def has_active_task_for_server(
        cls,
        server_id: str,
        *,
        task_types: Optional[Iterable[str]] = None,
    ) -> bool:
        """
        EN: Return True if any tracked background task for the given server (optionally filtered by type) is running or cancelling.
        JA: 指定サーバーに紐付く実行中またはキャンセル中タスク（必要時は種別絞り込み）が存在する場合 True を返す。
        """
        sid = str(server_id or "")
        allowed_types = {str(tp) for tp in task_types} if task_types is not None else None
        return any(
            str(t.server_id or "") == sid
            and t.status in ("running", "cancelling")
            and (allowed_types is None or t.type in allowed_types)
            for t in cls._tasks.values()
        )

    @classmethod
    def purge_server_tasks(cls, server_id: str) -> int:
        """
        EN: Remove all in-memory background task entries linked to a deleted server instance.
        JA: 削除対象サーバーに紐付くメモリ上のバックグラウンドタスク記録をすべて除去する。
        """
        sid = str(server_id or "")
        if not sid:
            return 0
        target_ids = [tid for tid, t in cls._tasks.items() if str(t.server_id or "") == sid]
        for tid in target_ids:
            cls._tasks.pop(tid, None)
        return len(target_ids)

    @classmethod
    def _publish_task_event(cls, task: BgTask, *, throttle: bool) -> None:
        try:
            from services.event_bus import event_bus

            event_bus.publish_sync(
                "notifications",
                "task.progress",
                server_id=task.server_id,
                payload={
                    "id": task.id,
                    "type": task.type,
                    "status": task.status,
                    "progress": task.progress,
                    "detail": task.detail,
                },
                throttle_key=f"task:{task.id}" if throttle else None,
                throttle_seconds=0.25 if throttle else 0.0,
            )
        except Exception:  # noqa: BLE001
            pass

    @classmethod
    def get(cls, task_id: str) -> Optional[BgTask]:
        return cls._tasks.get(task_id)

    @classmethod
    def list_all(cls) -> List[BgTask]:
        """
        EN: Return list of all tracked tasks with active tasks ordered first and completed tasks last.
        JA: 実行中タスクを先頭に、完了・失敗タスクを末尾に並べて追跡タスク一覧を返す。
        """
        tasks = list(cls._tasks.values())
        tasks.sort(
            key=lambda t: (0 if t.status in ("running", "cancelling") else 1, t.created_at),
        )
        return tasks

    @classmethod
    def _gc(cls) -> None:
        """
        EN: Prune old completed, failed, or cancelled task tracking records when capacity limit is reached.
        JA: 保持上限を超過した場合に古い完了・失敗・キャンセル済みタスクレコードを削除する。
        """
        finished = [t for t in cls._tasks.values() if t.status in ("done", "error", "cancelled")]
        if len(finished) > cls._MAX_FINISHED:
            to_delete = sorted(finished, key=lambda t: t.created_at)[: len(finished) - cls._MAX_FINISHED]
            for t in to_delete:
                del cls._tasks[t.id]
