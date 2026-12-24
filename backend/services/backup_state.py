# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: In-memory backup state and cooperative cancellation coordinator for running backup jobs.
JA: 実行中バックアップジョブのインメモリ状態管理および協調的キャンセルコーディネーター。
"""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from typing import Optional

logger = logging.getLogger(__name__)

# 既存: サーバーごとのバックアップ排他制御ロック
_backup_locks: dict[str, asyncio.Lock] = {}


def get_lock(server_id: str) -> asyncio.Lock:
    if server_id not in _backup_locks:
        _backup_locks[server_id] = asyncio.Lock()
    return _backup_locks[server_id]


# EN: Backup hooks may start the server while the job still holds its lock. The token identifies that job, so code
#     it calls can tell its own lock from another job's; background tasks that outlive the job hold a stale token.
# JA: バックアップの付随処理は、ジョブがロックを保持したままサーバーを起動することがある。トークンでジョブを識別し、
#     自身のロックか他のジョブのロックかを区別する。ジョブより長く残るタスクのトークンは無効として扱われる。
_lock_tokens: dict[str, object] = {}
_held_token: ContextVar[Optional[tuple[str, object]]] = ContextVar("backup_lock_token", default=None)


@asynccontextmanager
async def hold_lock(server_id: str) -> AsyncIterator[None]:
    """
    EN: Hold the per-server backup lock and mark the current context as its owner.
    JA: サーバー単位のバックアップロックを保持し、現在のコンテキストを保持者として記録する。
    """
    async with get_lock(server_id):
        token = object()
        _lock_tokens[server_id] = token
        reset_token = _held_token.set((server_id, token))
        try:
            yield
        finally:
            _held_token.reset(reset_token)
            _lock_tokens.pop(server_id, None)


def holds_lock(server_id: str) -> bool:
    """
    EN: Return whether the current context belongs to the job that holds the backup lock.
    JA: 現在のコンテキストが、バックアップロックを保持するジョブに属するかを返す。
    """
    held = _held_token.get()
    return held is not None and held[0] == server_id and _lock_tokens.get(server_id) is held[1]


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


def is_server_backup_running(server_id: str) -> bool:
    """
    EN: Whether any backup of the server is in progress. A stopped server may be started meanwhile, which would mix
        newly written files into the copy, so the UI warns about it.
    JA: サーバーのバックアップが進行中かどうか。停止中のサーバーは保存中でも起動できるが、書き込み中のファイルが
        混ざるおそれがあるため、画面で注意を促すために使う。
    """
    return server_id in _running_jobs.values()


def get_job_server_id(notif_id: str) -> Optional[str]:
    return _running_jobs.get(notif_id)


__all__ = [
    "get_lock",
    "hold_lock",
    "holds_lock",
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
    "is_server_backup_running",
    "get_job_server_id",
]
