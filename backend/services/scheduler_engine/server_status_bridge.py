"""
SchedulerService から呼び出される、サーバープロセスの状態遷移検出と
イベント記録のヘルパー。

scheduler_service.py を 300 行程度に保つために分離した。

[今回修正]
  ・server_tags() が ServerTag テーブルのユーザー定義タグも合わせて返すように拡張。
    これにより、サーバー設定画面で手動追加したタグを、スケジューラの
    include_tags / exclude_tags 評価でも一致対象として扱えるようになる。
  ・既存の自動タグ (server_type / status を実在タグとして扱う層) は維持し、
    そのうえに「ユーザー定義タグ」を上乗せする (重複は集合で吸収)。
  ・DB アクセス失敗時は静かに自動タグだけを返すフォールバック動作にする
    (スケジューラ評価が壊れないこと優先)。
"""

from __future__ import annotations

import logging
from typing import Iterable, Optional

from .state_tracker import SchedulerStateTracker

logger = logging.getLogger(__name__)


def emit_server_status_change(
    tracker: SchedulerStateTracker,
    server_id: str,
    prev: Optional[str],
    cur: str,
) -> None:
    """サーバー状態遷移を server_state.* イベントとして tracker に記録する。"""
    try:
        if cur == "starting" and prev != "starting":
            tracker.record_event(server_id, "server_state.start_begin")
        if cur == "running" and prev in ("starting", None, "stopped"):
            tracker.record_event(server_id, "server_state.start_complete")
        if cur == "stopping" and prev != "stopping":
            tracker.record_event(server_id, "server_state.stop_begin")
        if cur == "stopped" and prev not in ("stopped", None):
            tracker.record_event(server_id, "server_state.stop_complete")
        if cur == "crashed":
            tracker.record_event(server_id, "server_state.crashed")
    except Exception as exc:  # noqa: BLE001
        logger.debug("emit_server_status_change failed: %s", exc)


def _auto_tags(server_obj) -> set[str]:
    """サーバー作成時から自動で付くタグ (server_type / status を実在タグとして扱う)。"""
    tags: set[str] = set()
    if server_obj is None:
        return tags
    for attr in ("server_type", "status"):
        v = getattr(server_obj, attr, "")
        if v:
            tags.add(str(v))
    return tags


def _user_tags(server_obj) -> set[str]:
    """ServerTag テーブルに保存されたユーザー定義タグを取得する。

    server_obj.tags はリレーション (lazy='select') から取得される。SQLAlchemy
    の lazy load を非同期コンテキストで呼ぶと例外になるケースもあるため、
    その場合は静かに空集合を返してフォールバックする。
    """
    if server_obj is None:
        return set()
    try:
        raw = getattr(server_obj, "tags", None) or []
        return {str(getattr(t, "name", "")) for t in raw if getattr(t, "name", "")}
    except Exception as exc:  # noqa: BLE001
        logger.debug("user_tags load failed: %s", exc)
        return set()


def server_tags(server_obj) -> set[str]:
    """サーバーに紐づくタグ集合を返す。

    [今回修正]
      自動タグ (server_type / status) + ユーザー定義タグ (ServerTag) を合算する。
      スケジューラの include_tags / exclude_tags はこの集合と照合される。
    """
    return _auto_tags(server_obj) | _user_tags(server_obj)


def check_server_tag_filter(exec_ctl, server_obj) -> Optional[str]:
    """include_tags / exclude_tags をサーバーの実在タグと照合し、
    合致しなければスキップ理由を返す。両方空なら制約なしで None。"""
    include = list(getattr(exec_ctl, "include_tags", None) or [])
    exclude = list(getattr(exec_ctl, "exclude_tags", None) or [])
    if not include and not exclude:
        return None
    srv_tags = server_tags(server_obj)
    if include and not (set(include) & srv_tags):
        return "skip_no_include_tag"
    if exclude and (set(exclude) & srv_tags):
        return "skip_excluded_tag"
    return None


def collect_all_known_tags(servers: Iterable) -> set[str]:
    """全サーバーの実在タグ (自動 + ユーザー定義) を集約する。"""
    seen: set[str] = set()
    for s in servers or []:
        seen |= server_tags(s)
    return seen
