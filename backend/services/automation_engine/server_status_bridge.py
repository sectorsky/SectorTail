# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Bridge detecting Minecraft server status transitions, recording events, and aggregating server tags.
JA: Minecraftサーバーの状態遷移検出、イベント記録、およびサーバータグ集約を行うオートメーションブリッジ。
"""

from __future__ import annotations

import logging
from typing import Iterable, Optional

from .state_tracker import AutomationStateTracker

logger = logging.getLogger(__name__)


def emit_server_status_change(
    tracker: AutomationStateTracker,
    server_id: str,
    prev: Optional[str],
    cur: str,
) -> None:
    """
    EN: Record server status transition into state tracker as a server_state event.
    JA: サーバープロセスの状態遷移をserver_stateイベントとしてステートトラッカーへ記録する。
    """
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
        if cur in ("stopped", "crashed") and prev == "starting":
            tracker.record_event(server_id, "server_state.start_failed")
    except Exception as exc:  # noqa: BLE001
        logger.debug("emit_server_status_change failed: %s", exc)


def _auto_tags(server_obj) -> set[str]:
    """
    EN: Compute automated system tags derived from server edition and current operational status.
    JA: サーバーエディションおよび現在の稼働状態から自動付与タグを算出する。
    """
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
    """
    EN: Return aggregated set of automated tags and user-defined custom tags for a server.
    JA: サーバーに紐づく自動付与タグおよびユーザー定義カスタムタグの統合集合を返す。
    """
    return _auto_tags(server_obj) | _user_tags(server_obj)


def check_server_tag_filter(exec_ctl, server_obj) -> Optional[str]:
    """
    EN: Check whether candidate server matches include and exclude tag filtering rules.
    JA: 対象サーバーが包含タグおよび除外タグのフィルタリングルールに合致するか判定する。
    """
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
    """
    EN: Aggregate all known server tags across all servers for auto-completion and selector UI.
    JA: 全サーバーに存在する既知タグを収集・集約し、タグセレクターUI向けに返却する。
    """
    seen: set[str] = set()
    for s in servers or []:
        seen |= server_tags(s)
    return seen
