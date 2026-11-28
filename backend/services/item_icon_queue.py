# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: CPU load adaptive background item icon generation queue and asynchronous worker.
JA: CPU 負荷適応型バックグラウンドアイテムアイコン生成キューおよび非同期ワーカー。
"""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass
from typing import Optional, Set

from core.config import settings
from core.logging import get_logger
from core.platform_utils import cpu_percent_safe

from services.item_rendering.renderer import ItemIconRenderer

logger = get_logger("tasks.item_icons")

_DEFAULT_CACHE_BASE_DIR = os.path.join("data", "cache", "item_assets")
_CACHE_BASE_DIR = _DEFAULT_CACHE_BASE_DIR


def _get_cache_base_dir() -> str:
    """
    EN: Resolve item icon cache directory from settings.DATA_DIR unless overridden in tests.
    JA: テスト用の上書きがない限り settings.DATA_DIR からアイコンキャッシュ先を動的解決する。
    """
    if _CACHE_BASE_DIR != _DEFAULT_CACHE_BASE_DIR:
        return _CACHE_BASE_DIR
    return os.path.join(settings.DATA_DIR, "cache", "item_assets")


@dataclass
class IconRenderTask:
    """
    EN: Descriptor of an item icon pending background synthesis.
    JA: バックグラウンド合成待ちのアイテムアイコン記述子。
    """

    server_dir: str
    server_id: str
    namespace: str
    item_id: str
    render_hash: str
    tint: Optional[str] = None
    priority: int = 10


class ItemIconQueue:
    """
    EN: Priority queue and background worker monitoring CPU usage before executing software rendering.
    JA: CPU 使用率を監視しアイドル時のみソフトウェア描画を実行する優先度キューおよび非同期ワーカー。
    """

    _queue: asyncio.Queue[IconRenderTask] = asyncio.Queue()
    _queued_hashes: Set[str] = set()
    _worker_task: Optional[asyncio.Task] = None
    _stop_event: asyncio.Event = asyncio.Event()

    # CPU threshold percentage (render only when below this)
    MAX_CPU_PERCENT: float = 35.0
    MAX_QUEUE_SIZE: int = 2000
    THROTTLE_SLEEP_SEC: float = 0.25
    HIGH_LOAD_SLEEP_SEC: float = 1.0

    @classmethod
    def get_icons_dir(cls, server_id: str) -> str:
        """
        EN: Return icon storage directory for server, ensuring parent folders exist.
        JA: サーバー用のアイコン保存ディレクトリを返却し、存在しない場合は作成する。
        """
        from services.path_safety import UnsafePathError, resolve_within

        clean_sid = str(server_id or "").strip()
        if (
            not clean_sid
            or clean_sid in (".", "..")
            or "/" in clean_sid
            or "\\" in clean_sid
            or ".." in clean_sid
            or "\x00" in clean_sid
        ):
            raise UnsafePathError(f"Unsafe server_id for icon cache: {server_id!r}")
        icons_dir = str(resolve_within(_get_cache_base_dir(), f"{clean_sid}/icons"))
        os.makedirs(icons_dir, exist_ok=True)
        return icons_dir

    @classmethod
    def get_cached_icon_path(cls, server_id: str, render_hash: str) -> str:
        """
        EN: Return absolute file path for a cached icon PNG by server ID and render hash.
        JA: サーバー ID と描画ハッシュからキャッシュ済みアイコン PNG のファイルパスを返却する。
        """
        from services.path_safety import UnsafePathError, resolve_within

        clean_hash = str(render_hash or "").strip()
        if (
            not clean_hash
            or clean_hash in (".", "..")
            or "/" in clean_hash
            or "\\" in clean_hash
            or ".." in clean_hash
            or "\x00" in clean_hash
        ):
            raise UnsafePathError(f"Unsafe render_hash: {render_hash!r}")
        return str(resolve_within(cls.get_icons_dir(server_id), f"{clean_hash}.png"))

    @classmethod
    def is_cached(cls, server_id: str, render_hash: str) -> bool:
        """
        EN: Check whether synthesized icon PNG already exists in disk cache.
        JA: 合成済みアイコン PNG がディスクキャッシュに既に存在するか確認する。
        """
        path = cls.get_cached_icon_path(server_id, render_hash)
        return os.path.isfile(path) and os.path.getsize(path) > 0

    @classmethod
    def enqueue(
        cls,
        server_dir: str,
        server_id: str,
        namespace: str,
        item_id: str,
        render_hash: str,
        tint: Optional[str] = None,
        priority: int = 10,
    ) -> bool:
        """
        EN: Add item rendering task to queue if not already cached or queued.
        JA: アイコンが未キャッシュかつ未キューの場合に描画タスクをキューへ追加する。
        """
        if cls.is_cached(server_id, render_hash):
            return False

        task_key = f"{server_id}:{render_hash}"
        if task_key in cls._queued_hashes:
            return False
        if cls._queue.qsize() >= cls.MAX_QUEUE_SIZE:
            return False

        cls._queued_hashes.add(task_key)
        task = IconRenderTask(
            server_dir=server_dir,
            server_id=server_id,
            namespace=namespace,
            item_id=item_id,
            render_hash=render_hash,
            tint=tint,
            priority=priority,
        )
        cls._queue.put_nowait(task)
        return True

    @classmethod
    def start_worker(cls) -> None:
        """
        EN: Start background asynchronous worker loop if not already running.
        JA: バックグラウンド非同期ワーカーループが未稼働の場合に起動する。
        """
        if cls._worker_task is None or cls._worker_task.done():
            cls._stop_event.clear()
            cls._worker_task = asyncio.create_task(cls._worker_loop())
            logger.info("Item icon synthesis worker started.")

    @classmethod
    async def stop_worker(cls) -> None:
        """
        EN: Gracefully stop background worker loop.
        JA: バックグラウンドワーカーループを正常に停止する。
        """
        cls._stop_event.set()
        if cls._worker_task and not cls._worker_task.done():
            cls._worker_task.cancel()
            try:
                await cls._worker_task
            except asyncio.CancelledError:
                pass
            cls._worker_task = None
            logger.info("Item icon synthesis worker stopped.")

    @classmethod
    async def _worker_loop(cls) -> None:
        """
        EN: Internal worker polling loop executing rendering tasks only during low CPU utilization.
        JA: 低 CPU 使用率時のみ描画タスクを実行する内部ワーカーループ。
        """
        while not cls._stop_event.is_set():
            try:
                # 1) Wait for task if queue is empty
                try:
                    task = await asyncio.wait_for(cls._queue.get(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue

                task_key = f"{task.server_id}:{task.render_hash}"

                # 2) Check if already rendered by another process or client write-back
                if cls.is_cached(task.server_id, task.render_hash):
                    cls._queued_hashes.discard(task_key)
                    cls._queue.task_done()
                    continue

                # 3) Check system CPU utilization
                cpu_load = cpu_percent_safe(interval=0.0)
                if cpu_load >= cls.MAX_CPU_PERCENT:
                    # CPU is under high load; put task back and backoff
                    cls._queue.put_nowait(task)
                    await asyncio.sleep(cls.HIGH_LOAD_SLEEP_SEC)
                    continue

                # 4) Perform software rendering
                try:
                    png_bytes = await asyncio.to_thread(
                        ItemIconRenderer.render_to_png_bytes,
                        task.server_dir,
                        task.server_id,
                        task.namespace,
                        task.item_id,
                        task.tint,
                    )
                    icon_path = cls.get_cached_icon_path(task.server_id, task.render_hash)
                    tmp_path = f"{icon_path}.tmp.{os.getpid()}"
                    with open(tmp_path, "wb") as f:
                        f.write(png_bytes)
                    os.replace(tmp_path, icon_path)
                except Exception as exc:  # noqa: BLE001
                    logger.debug(
                        "Icon render failed for %s:%s (%s): %s",
                        task.namespace,
                        task.item_id,
                        task.render_hash,
                        exc,
                    )
                finally:
                    cls._queued_hashes.discard(task_key)
                    cls._queue.task_done()

                # 5) Throttle sleep to protect single-core and low-spec environments
                await asyncio.sleep(cls.THROTTLE_SLEEP_SEC)

            except asyncio.CancelledError:
                break
            except Exception as exc:  # noqa: BLE001
                logger.error("Unexpected error in icon worker loop: %s", exc)
                await asyncio.sleep(1.0)
