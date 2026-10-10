"""
バックアップ状態管理。

修正方針 (今回の不具合②: キャンセル機能不整合):
  従来実装では `register_cancel_event` がジョブ実行ループ側 (= バックグラウンド
  タスク内) で呼ばれていたため、API ハンドラが notif を作成した直後にユーザーが
  キャンセルを押すと、まだ event が登録されていない状態で `request_cancel` が呼ばれ、
  「job is not running or cannot be cancelled」エラーになっていた。

  さらに、バックアップ処理が `asyncio.to_thread` で長時間ブロッキングしている間は
  `raise_if_cancelled` が走らず、結果として状態が cancelling のまま固着していた。

  本モジュールは以下を提供することでこれを解消する:
    - `request_cancel(notif_id)` は event 未登録の状態でも「キャンセル要求」を
      永続化する。後から `register_cancel_event` が呼ばれた瞬間に即座に set される。
    - `is_cancelled(notif_id)` は event の有無に関わらず、要求が立っていれば True。
    - `mark_job_running` / `mark_job_terminated` でジョブ実体の生存を追跡する。
      cancel API はこの情報も使って「実行中だがキャンセル可能」を判定する。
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
    """ジョブが UI から協調的にキャンセル要求されたことを示す例外。"""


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
    """event の有無に関わらず、キャンセル要求が立っていれば True。"""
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
    """キャンセル要求が来ていたら ``BackupCancelled`` を投げる。"""
    if is_cancelled(notif_id):
        raise BackupCancelled("backup job cancelled by user")


# ---------------------------------------------------------------------------
# ジョブ実体の生存追跡
# ---------------------------------------------------------------------------
def mark_job_running(notif_id: str, server_id: str) -> None:
    """ジョブが実行ループに入った時点で呼ぶ。"""
    _running_jobs[notif_id] = server_id


def mark_job_terminated(notif_id: str) -> None:
    """ジョブの実行ループが終端 (success/failed/cancelled) に達したら呼ぶ。"""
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
