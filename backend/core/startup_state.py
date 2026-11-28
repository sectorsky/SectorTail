# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Thread-safe process-local startup lifecycle state tracker for backend initialization phases.
JA: バックエンド起動初期化フェーズの進行状態とサブシステム疎通状況を保持する状態管理モジュール。
"""

from __future__ import annotations

from datetime import datetime, timezone
from threading import Lock
from typing import Any, Optional

_state_lock = Lock()
_phase: str = "ready"
_ready: bool = True
_started_at: str = datetime.now(timezone.utc).isoformat()
_updated_at: str = _started_at
_subsystem_checks: dict[str, str] = {
    "database": "ok",
    "services": "ok",
}


def set_startup_phase(
    phase: str,
    *,
    database: Optional[str] = None,
    services: Optional[str] = None,
) -> None:
    """
    EN: Transition the current startup phase and update subsystem status flags.
    JA: バックエンド起動フェーズと各サブシステムの状態フラグを更新します。
    """
    global _phase, _ready, _updated_at
    now = datetime.now(timezone.utc).isoformat()
    with _state_lock:
        _phase = phase
        _ready = phase == "ready"
        _updated_at = now
        if database is not None:
            _subsystem_checks["database"] = database
        if services is not None:
            _subsystem_checks["services"] = services


def mark_ready() -> None:
    """
    EN: Mark backend initialization as completely ready to accept normal traffic.
    JA: バックエンドの全初期化処理が完了し、通常リクエストを受け入れ可能な状態に設定します。
    """
    set_startup_phase("ready", database="ok", services="ok")


def mark_shutting_down() -> None:
    """
    EN: Mark backend as shutting down so health probes stop routing traffic cleanly.
    JA: シャットダウン開始をヘルスチェックへ通知し、終了待機中であることを示します。
    """
    set_startup_phase("shutting_down", services="shutting_down")


def reset_startup_state() -> None:
    """
    EN: Reset startup state back to ready defaults (used by isolated unit tests).
    JA: 起動状態を初期化完了既定値へ戻します（単体テスト間の状態分離用）。
    """
    global _phase, _ready, _started_at, _updated_at
    now = datetime.now(timezone.utc).isoformat()
    with _state_lock:
        _phase = "ready"
        _ready = True
        _started_at = now
        _updated_at = now
        _subsystem_checks["database"] = "ok"
        _subsystem_checks["services"] = "ok"


def get_startup_snapshot() -> dict[str, Any]:
    """
    EN: Return an immutable snapshot dictionary describing startup progress and subsystem checks.
    JA: 現在の起動フェーズとサブシステム状態のコピー辞書を返却します。
    """
    with _state_lock:
        return {
            "phase": _phase,
            "ready": _ready,
            "started_at": _started_at,
            "updated_at": _updated_at,
            "checks": dict(_subsystem_checks),
        }
