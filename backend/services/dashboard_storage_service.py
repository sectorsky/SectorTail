# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Cached filesystem storage usage breakdown service for the dashboard storage widget.
JA: ダッシュボードのストレージ内訳ウィジェット向けにディレクトリ容量を TTL キャッシュ付きで集計するサービス。
"""

from __future__ import annotations

import asyncio
import os
import threading
import time
from typing import Any, Sequence

from core.config import settings

from services.path_safety import STAGING_ROOT_NAME

# EN: Cache storage tree scans for 60 seconds to avoid repeated directory walks during polling.
# JA: 定期ポーリング時のディレクトリ走査負荷を抑えるための 60 秒キャッシュ有効期間。
STORAGE_CACHE_TTL_SECONDS = 60.0

_CACHE_LOCK = threading.Lock()
_STORAGE_CACHE: dict[tuple[Any, ...], tuple[float, dict[str, Any]]] = {}


def _scan_dir_bytes_sync(root_path: str, *, excluded: str = "") -> int:
    """
    EN: Iteratively sum regular file byte sizes inside a directory without following symlinks.
    JA: シンボリックリンクを辿らず非再帰走査でディレクトリ配下の実ファイルサイズ合計を算出する。
    """
    if not root_path or not os.path.isdir(root_path):
        return 0

    total = 0
    stack: list[str] = [root_path]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as it:
                for entry in it:
                    try:
                        if excluded and current == root_path and entry.name == excluded:
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            total += entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        continue
        except OSError:
            continue
    return total


def _compute_storage_breakdown_sync(
    server_specs: tuple[tuple[str, str, str, str], ...],
    *,
    is_admin: bool,
    servers_dir: str,
    backups_dir: str,
    logs_dir: str,
) -> dict[str, Any]:
    """
    EN: Collect host-level or server-scoped storage byte counts synchronously on a worker thread.
    JA: 管理者向け全体内訳または一般ユーザー向け権限内サーバー容量をワーカースレッド上で集計する。
    """
    per_server: list[dict[str, Any]] = []
    scoped_servers_total = 0
    for sid, name, display_name, directory in server_specs:
        size_bytes = _scan_dir_bytes_sync(directory)
        scoped_servers_total += size_bytes
        per_server.append(
            {
                "server_id": sid,
                "name": name,
                "display_name": display_name or name,
                "size_bytes": size_bytes,
            }
        )

    per_server.sort(key=lambda item: item["size_bytes"], reverse=True)
    top_servers = per_server[:6]

    if is_admin:
        servers_bytes = _scan_dir_bytes_sync(servers_dir, excluded=STAGING_ROOT_NAME)
        backups_bytes = _scan_dir_bytes_sync(backups_dir)
        logs_bytes = _scan_dir_bytes_sync(logs_dir)
        return {
            "scope": "global",
            "servers_bytes": servers_bytes,
            "backups_bytes": backups_bytes,
            "logs_bytes": logs_bytes,
            "total_bytes": servers_bytes + backups_bytes + logs_bytes,
            "top_servers": top_servers,
        }

    return {
        "scope": "scoped",
        "servers_bytes": scoped_servers_total,
        "backups_bytes": None,
        "logs_bytes": None,
        "total_bytes": scoped_servers_total,
        "top_servers": top_servers,
    }


async def get_storage_breakdown(
    scoped_servers: Sequence[Any],
    *,
    is_admin: bool,
) -> dict[str, Any]:
    """
    EN: Return permission-filtered storage consumption breakdown with 60-second in-memory caching.
    JA: 権限境界に応じたストレージ使用内訳を 60 秒インメモリキャッシュ付きで返す。
    """
    servers_dir = str(getattr(settings, "SERVERS_DIR", "./servers") or "./servers")
    backups_dir = str(getattr(settings, "BACKUP_DIR", "./backups") or "./backups")
    logs_dir = str(getattr(settings, "LOG_DIR", "logs") or "logs")

    server_specs = tuple(
        (
            str(srv.id),
            str(srv.name or ""),
            str(getattr(srv, "display_name", "") or srv.name or ""),
            str(getattr(srv, "directory", "") or ""),
        )
        for srv in scoped_servers
    )
    cache_key = (is_admin, servers_dir, backups_dir, logs_dir, server_specs)
    now_mono = time.monotonic()

    with _CACHE_LOCK:
        cached = _STORAGE_CACHE.get(cache_key)
        if cached is not None and (now_mono - cached[0]) < STORAGE_CACHE_TTL_SECONDS:
            return {**cached[1], "top_servers": list(cached[1]["top_servers"])}

    result = await asyncio.to_thread(
        _compute_storage_breakdown_sync,
        server_specs,
        is_admin=is_admin,
        servers_dir=servers_dir,
        backups_dir=backups_dir,
        logs_dir=logs_dir,
    )

    with _CACHE_LOCK:
        if len(_STORAGE_CACHE) > 32:
            _STORAGE_CACHE.clear()
        _STORAGE_CACHE[cache_key] = (time.monotonic(), result)

    return {**result, "top_servers": list(result["top_servers"])}


def clear_storage_cache() -> None:
    """
    EN: Clear cached directory storage scans (intended for automated tests).
    JA: キャッシュ済みストレージ容量スキャン結果を消去する（自動テスト分離用）。
    """
    with _CACHE_LOCK:
        _STORAGE_CACHE.clear()
