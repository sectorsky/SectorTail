"""
SchedulerService から呼び出される、サーバープロセスの状態遷移検出と
イベント記録のヘルパー。

scheduler_service.py を 300 行程度に保つために分離した。
"""
from __future__ import annotations

import logging
from typing import Optional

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


def server_tags(server_obj) -> set[str]:
    """MinecraftServer に tags カラムが無い前提のため、server_type / status を
    実在タグとして扱う。include_tags / exclude_tags 評価で利用する。"""
    tags: set[str] = set()
    if server_obj is None:
        return tags
    for attr in ("server_type", "status"):
        v = getattr(server_obj, attr, "")
        if v:
            tags.add(str(v))
    return tags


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
