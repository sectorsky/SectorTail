# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: In-memory backup state and cooperative cancellation coordinator for running backup jobs.
JA: 実行中バックアップジョブのインメモリ状態管理および協調的キャンセルコーディネーター。
"""

import asyncio
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# 既存: サーバーごとのバックアップ排他制御ロック
_backup_locks: dict[str, asyncio.Lock] = {}


def get_lock(server_id: str) -> asyncio.Lock:
    if server_id not in _backup_locks:
        _backup_locks[server_id] = asyncio.Lock()
    return _backup_locks[server_id]


# ---------------------------------------------------------------------------
# キャンセル管理 (協調的キャンセル)
# ---------------------------------------------------------------------------
# 通知 (notif_id) ごとに以下を保持する:
#   - `_cancel_events[notif_id]`   : ジョブ実行ループ内で待機する asyncio.Event
#   - `_cancel_requests[notif_id]` : event 未登録時でもキャンセル要求を保持する bool
#   - `_running_jobs[notif_id]`    : ジョブが現在 running としてマーク中かどうか
#
# 設計のポイント:
#   1) `request_cancel` は event の有無に関わらず常に True を返す
#      (UI 側で 「実行中ジョブをキャンセル要求した」 と扱える)。
#      ただし「ジョブが既に終了済み」「未開始」 の場合のみ False を返す
#      (上位 API がそれを見て 409 を返す)。
#   2) `register_cancel_event` 側は `_cancel_requests` を見て、既に要求が立っていれば
#      生成直後の event を set する (= preempt cancel)。
#   3) `clear_cancel_event` は両方をクリアする。
class BackupCancelled(Exception):
    """
    EN: Exception indicating backup job was cooperatively cancelled via user cancellation request.
    JA: ユーザーによるキャンセル要求によりバックアップジョブが協調的に中断されたことを示す例外。
    """


_cancel_events: dict[str, asyncio.Event] = {}
_cancel_requests: dict[str, bool] = {}
_running_jobs: dict[str, str] = {}  # notif_id -> server_id


def register_cancel_event(notif_id: str) -> asyncio.Event:
    """
    ジョブ開始時 (= API ハンドラ or 実行ループの先頭) に呼ぶ。

    既に同 notif_id でキャンセルが要求済みなら、生成 event を即時 set する。
    これにより ``register_cancel_event → raise_if_cancelled`` を最初のチェックに
    入れておけば、preempt cancel (登録より先に来たキャンセル要求) でも
    最初のチェックポイントで安全に止まれる。
    """
    event = _cancel_events.get(notif_id)
    if event is None:
        event = asyncio.Event()
        _cancel_events[notif_id] = event
    if _cancel_requests.get(notif_id):
        event.set()
    return event


def request_cancel(notif_id: str) -> bool:
    """
    UI から呼ばれる。対応するジョブにキャンセルをシグナルする。

    Returns:
        True: 受け付けた (event をセットした、またはジョブ登録前の preempt cancel)。
        False: 受け付けるべきではない (notif_id が完全に未知)。

    Note:
        「既に終了済み」かどうかは本モジュールでは判定しない。
        呼び出し側 (router) が Notification.status を見て判定する。
    """
    _cancel_requests[notif_id] = True
    event = _cancel_events.get(notif_id)
    if event is not None:
        try:
            event.set()
        except Exception as exc:  # noqa: BLE001
            logger.warning("request_cancel: failed to set event for %s: %s", notif_id, exc)
    return True


def get_cancel_event(notif_id: str) -> asyncio.Event | None:
    return _cancel_events.get(notif_id)


def is_cancelled(notif_id: str) -> bool:
    """
    EN: Check whether cooperative cancellation has been requested for specified backup job.
    JA: 指定されたバックアップジョブに対して協調的キャンセル要求が立っているか判定する。
    """
    if _cancel_requests.get(notif_id):
        return True
    event = _cancel_events.get(notif_id)
    return bool(event and event.is_set())


def clear_cancel_event(notif_id: str) -> None:
    """ジョブ終了時に状態をクリアする。"""
    _cancel_events.pop(notif_id, None)
    _cancel_requests.pop(notif_id, None)
    _running_jobs.pop(notif_id, None)


def raise_if_cancelled(notif_id: str) -> None:
    """
    EN: Raise BackupCancelled exception if cancellation has been flagged for job.
    JA: ジョブにキャンセル要求が設定されている場合に BackupCancelled 例外を送出する。
    """
    if is_cancelled(notif_id):
        raise BackupCancelled("backup job cancelled by user")


# ---------------------------------------------------------------------------
# ジョブ実体の生存追跡
# ---------------------------------------------------------------------------
def mark_job_running(notif_id: str, server_id: str) -> None:
    """ジョブが実行ループに入った時点で呼ぶ。"""
    _running_jobs[notif_id] = server_id


def mark_job_terminated(notif_id: str) -> None:
    """
    EN: Clean up job runtime tracking state upon reaching terminal state (success, fail, cancel).
    JA: ジョブが終端状態（成功、失敗、キャンセル）に到達した際にランタイム追跡状態を解放する。
    """
    _running_jobs.pop(notif_id, None)


def is_job_running(notif_id: str) -> bool:
    return notif_id in _running_jobs


def get_job_server_id(notif_id: str) -> Optional[str]:
    return _running_jobs.get(notif_id)


__all__ = [
    "get_lock",
    "BackupCancelled",
    "register_cancel_event",
    "request_cancel",
    "get_cancel_event",
    "is_cancelled",
    "clear_cancel_event",
    "raise_if_cancelled",
    "mark_job_running",
    "mark_job_terminated",
    "is_job_running",
    "get_job_server_id",
]
