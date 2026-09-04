"""
バックグラウンドタスク進捗管理サービス
バックアップ・ダウンロード・コピー等の進捗率(0-100)をメモリ上で管理する。
TaskOverlay コンポーネントが 2秒ごとに GET /api/tasks/ をポーリングして表示する。
"""
import uuid
from datetime import datetime, timezone
from typing import Dict, Optional, List
from dataclasses import dataclass, field


@dataclass
class BgTask:
    id: str
    label: str
    type: str                        # "backup" | "download" | "copy" | "restore" | etc.
    progress: int = 0                # 0–100
    status: str = "running"          # "running" | "done" | "error"
    detail: str = ""
    server_id: Optional[str] = None
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class TaskManager:
    """全バックグラウンドタスクをメモリ上で一元管理するシングルトン"""

    _tasks: Dict[str, BgTask] = {}
    _MAX_FINISHED = 20  # 完了/エラー済みを保持する最大件数

    # 改修③④: detail に格納された "i18n:<key>" をタスク種別ごとに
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
        """タスク種別に応じた最終的な i18n キーを返す。未定義なら入力をそのまま返す。"""
        if not detail_key.startswith("i18n:"):
            return detail_key
        bare = detail_key[len("i18n:"):]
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
        return task

    @classmethod
    def update(cls, task_id: str, progress: int, detail: str = "") -> None:
        task = cls._tasks.get(task_id)
        if task:
            task.progress = max(0, min(100, progress))
            if detail:
                task.detail = detail

    @classmethod
    def done(cls, task_id: str, detail: str = "done") -> None:
        task = cls._tasks.get(task_id)
        if task:
            task.progress = 100
            task.status   = "done"
            task.detail   = detail
        cls._gc()

    @classmethod
    def error(cls, task_id: str, detail: str = "error") -> None:
        task = cls._tasks.get(task_id)
        if task:
            task.status = "error"
            task.detail = detail
        cls._gc()

    @classmethod
    def get(cls, task_id: str) -> Optional[BgTask]:
        return cls._tasks.get(task_id)

    @classmethod
    def list_all(cls) -> List[BgTask]:
        """実行中を先頭に、古い完了/エラーを末尾に並べて返す"""
        tasks = list(cls._tasks.values())
        tasks.sort(
            key=lambda t: (0 if t.status == "running" else 1, t.created_at),
        )
        return tasks

    @classmethod
    def _gc(cls) -> None:
        """完了/エラー済みが上限を超えたら古いものを削除"""
        finished = [t for t in cls._tasks.values() if t.status in ("done", "error")]
        if len(finished) > cls._MAX_FINISHED:
            to_delete = sorted(finished, key=lambda t: t.created_at)[
                : len(finished) - cls._MAX_FINISHED
            ]
            for t in to_delete:
                del cls._tasks[t.id]
