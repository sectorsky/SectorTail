import asyncio

# 既存: サーバーごとのバックアップ排他制御ロック
_backup_locks: dict[str, asyncio.Lock] = {}


def get_lock(server_id: str) -> asyncio.Lock:
    if server_id not in _backup_locks:
        _backup_locks[server_id] = asyncio.Lock()
    return _backup_locks[server_id]


# ---------------------------------------------------------------------------
# 修正 (不具合 ⑧): バックアップジョブキャンセル管理
# ---------------------------------------------------------------------------
# 通知 (notif_id) ごとにキャンセルイベントを保持する。
#   - register_cancel_event(notif_id): イベントを生成して返す。
#       実行ループ側はこのイベントを保持し、ステップごとに `is_set()` を確認する。
#   - request_cancel(notif_id): UI からのキャンセル要求でイベントをセットする。
#   - get_cancel_event(notif_id): 既存のイベントを取得 (なければ None)。
#   - clear_cancel_event(notif_id): 終了後にエントリをクリアする。
#
# 「協調的キャンセル」モデル: ジョブ自体は強制中断しない。
# ステップ境界 (アーカイブ作成前 / 各保存先アップロード前 など) で確認し、
# `BackupCancelled` 例外を投げて安全に停止する。
class BackupCancelled(Exception):
    """ジョブが UI から協調的にキャンセル要求されたことを示す例外。"""


_cancel_events: dict[str, asyncio.Event] = {}


def register_cancel_event(notif_id: str) -> asyncio.Event:
    """ジョブ開始時に呼ぶ。`get_cancel_event` で同じイベントを取得できる。"""
    event = asyncio.Event()
    _cancel_events[notif_id] = event
    return event


def request_cancel(notif_id: str) -> bool:
    """UI から呼ばれる。対応するジョブにキャンセルをシグナルする。"""
    event = _cancel_events.get(notif_id)
    if event is None:
        return False
    event.set()
    return True


def get_cancel_event(notif_id: str) -> asyncio.Event | None:
    return _cancel_events.get(notif_id)


def is_cancelled(notif_id: str) -> bool:
    event = _cancel_events.get(notif_id)
    return bool(event and event.is_set())


def clear_cancel_event(notif_id: str) -> None:
    _cancel_events.pop(notif_id, None)


def raise_if_cancelled(notif_id: str) -> None:
    """キャンセル要求が来ていたら BackupCancelled を投げる。"""
    if is_cancelled(notif_id):
        raise BackupCancelled("backup job cancelled by user")


__all__ = [
    "get_lock",
    "BackupCancelled",
    "register_cancel_event",
    "request_cancel",
    "get_cancel_event",
    "is_cancelled",
    "clear_cancel_event",
    "raise_if_cancelled",
]
