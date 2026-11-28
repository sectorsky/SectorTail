# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Thread-safe in-memory ring buffer retaining recent host CPU, memory, and disk telemetry snapshots.
JA: ホストの CPU・メモリ・ディスク使用率の直近推移を保持するスレッドセーフなインメモリリングバッファ。
"""

from __future__ import annotations

import asyncio
import platform
import threading
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any

import psutil
from core.platform_utils import (
    cpu_percent_safe,
    detect_cpu_quota_enforcement_mode,
    is_termux,
    psutil_disk_root,
    termux_disk_usage,
    termux_memory_info,
)

# EN: Maximum number of host samples kept in memory (90 samples ~ 15 minutes at 10s interval).
# JA: メモリ上に保持する最大ホストサンプル数（10 秒間隔で約 15 分分に相当する 90 点）。
MAX_HOST_HISTORY_SAMPLES = 90

_BUFFER_LOCK = threading.Lock()
_HOST_HISTORY: deque[dict[str, Any]] = deque(maxlen=MAX_HOST_HISTORY_SAMPLES)


def _read_uptime_seconds() -> float | None:
    """
    EN: Return host uptime in seconds, or None when restricted by OS sandbox policies.
    JA: ホストの稼働継続秒数を返す。OS 権限制限などで取得できない場合は None を返す。
    """
    try:
        boot_ts = psutil.boot_time()
        return max(0.0, round(time.time() - float(boot_ts), 1))
    except Exception:  # noqa: BLE001
        return None


def sample_host_snapshot_sync() -> dict[str, Any]:
    """
    EN: Collect current host resource usage and platform metadata synchronously.
    JA: 現在のホストリソース使用率とプラットフォーム情報を同期的に計測して返す。
    """
    sampled_at = datetime.now(timezone.utc).isoformat()
    cpu_quota_mode = detect_cpu_quota_enforcement_mode()
    uptime_seconds = _read_uptime_seconds()
    cpu_pct = round(float(cpu_percent_safe(interval=0.1)), 1)

    if is_termux():
        mem_t = termux_memory_info()
        disk_t = termux_disk_usage()
        return {
            "ts": sampled_at,
            "os": "termux",
            "is_termux": True,
            "cpu_quota_mode": cpu_quota_mode,
            "uptime_seconds": uptime_seconds,
            "cpu_percent": cpu_pct,
            "memory_total_mb": round(float(mem_t["total_mb"]), 1),
            "memory_used_mb": round(float(mem_t["used_mb"]), 1),
            "memory_percent": round(float(mem_t["percent"]), 1),
            "disk_total_gb": round(float(disk_t["total_gb"]), 2),
            "disk_used_gb": round(float(disk_t["used_gb"]), 2),
            "disk_percent": round(float(disk_t["percent"]), 1),
        }

    disk = psutil.disk_usage(psutil_disk_root())
    mem = psutil.virtual_memory()
    return {
        "ts": sampled_at,
        "os": platform.system().lower(),
        "is_termux": False,
        "cpu_quota_mode": cpu_quota_mode,
        "uptime_seconds": uptime_seconds,
        "cpu_percent": cpu_pct,
        "memory_total_mb": round(float(mem.total) / 1024.0 / 1024.0, 1),
        "memory_used_mb": round(float(mem.used) / 1024.0 / 1024.0, 1),
        "memory_percent": round(float(mem.percent), 1),
        "disk_total_gb": round(float(disk.total) / 1024.0 / 1024.0 / 1024.0, 2),
        "disk_used_gb": round(float(disk.used) / 1024.0 / 1024.0 / 1024.0, 2),
        "disk_percent": round(float(disk.percent), 1),
    }


def append_host_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """
    EN: Append a host telemetry snapshot into the bounded ring buffer in a thread-safe manner.
    JA: ホストテレメトリのスナップショットをスレッドセーフにリングバッファへ追記する。
    """
    copy = dict(snapshot)
    with _BUFFER_LOCK:
        _HOST_HISTORY.append(copy)
    return copy


async def record_host_sample() -> dict[str, Any]:
    """
    EN: Sample current host resource usage on a worker thread and record it in the ring buffer.
    JA: ワーカースレッドでホストリソースを計測し、リングバッファへ 1 サンプル追加する。
    """
    snapshot = await asyncio.to_thread(sample_host_snapshot_sync)
    return append_host_snapshot(snapshot)


def get_host_history(limit: int = 60) -> list[dict[str, Any]]:
    """
    EN: Return up to the latest N host telemetry snapshots in chronological order.
    JA: リングバッファに蓄積された最新 N 件までのホスト推移を時系列昇順で返す。
    """
    safe_limit = max(1, min(int(limit), MAX_HOST_HISTORY_SAMPLES))
    with _BUFFER_LOCK:
        items = list(_HOST_HISTORY)
    if len(items) > safe_limit:
        items = items[-safe_limit:]
    return [dict(item) for item in items]


async def get_latest_host_snapshot() -> dict[str, Any]:
    """
    EN: Return the newest host snapshot from buffer, or capture one immediately if empty.
    JA: バッファ末尾の最新ホストスナップショットを返し、空の場合は即時計測して記録・返却する。
    """
    with _BUFFER_LOCK:
        if _HOST_HISTORY:
            return dict(_HOST_HISTORY[-1])
    return await record_host_sample()


def clear_host_history() -> None:
    """
    EN: Reset all buffered host telemetry snapshots (intended for test isolation).
    JA: メモリ内ホスト推移バッファをすべてクリアする（主にテスト分離用）。
    """
    with _BUFFER_LOCK:
        _HOST_HISTORY.clear()
