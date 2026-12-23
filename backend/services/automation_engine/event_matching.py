# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Shared rules for locating recorded events and matching their metadata against filters.
JA: 記録済みイベントの検索先と、付帯情報に対するフィルター照合の共通ルール。
"""

from __future__ import annotations

import re
from typing import Any, Iterable, Optional

from .comparison import compare
from .definitions import EVENT_KINDS_BY_ID
from .models import RECENT_EVENT_CATEGORY, AutomationDefinition, EventFilter, EventTrigger

LOG_LINE = "log.line"
MAX_REGEX_LEN = 256
MAX_LOG_LINE_LEN = 2000
_NESTED_QUANTIFIER_RE = re.compile(r"\([^)]*[+*][^)]*\)[+*?{]")

_FILTER_META_KEYS = {"player": "player", "text": "detail", "value": "value", "automation": "automation_id"}


def is_safe_regex(pattern: str) -> bool:
    """
    EN: Reject oversized, nested-quantifier, or invalid patterns that could stall the engine.
    JA: エンジンを停滞させ得る過長・入れ子量指定子・不正な正規表現を拒否する。
    """
    if not pattern or len(pattern) > MAX_REGEX_LEN or _NESTED_QUANTIFIER_RE.search(pattern):
        return False
    try:
        re.compile(pattern)
    except re.error:
        return False
    return True


def record_kind(kind: str, event_filter: Optional[EventFilter]) -> str:
    """
    EN: Return the tracker key for an event. Log matches get one key per pattern because lines are matched on arrival.
    JA: トラッカー上のイベントキーを返す。ログ一致は到着時に照合するため、パターンごとに独立したキーとなる。
    """
    if kind == LOG_LINE and event_filter is not None:
        return f"{LOG_LINE}|{event_filter.operator}|{event_filter.value}"
    return kind


def record_scope(kind: str, server_id: str) -> str:
    """
    EN: Return the server scope an event is recorded under; global events always use the empty scope.
    JA: イベントの記録先サーバー範囲を返す。全体イベントは常に空の範囲を使う。
    """
    return "" if EVENT_KINDS_BY_ID.get(kind, {}).get("scope") == "global" else server_id


def _split_values(value: Any) -> list[str]:
    raw = value if isinstance(value, (list, tuple)) else str(value or "").split(",")
    return [str(v).strip().lower() for v in raw if str(v).strip()]


def matches_filter(kind: str, event_filter: Optional[EventFilter], meta: dict[str, Any]) -> bool:
    """
    EN: Match event metadata against a filter, comparing text case-insensitively.
    JA: イベントの付帯情報をフィルターと照合する（文字列は大文字小文字を区別しない）。
    """
    if kind == LOG_LINE or event_filter is None or event_filter.value in (None, "", []):
        return True
    actual = meta.get(_FILTER_META_KEYS.get(EVENT_KINDS_BY_ID.get(kind, {}).get("filter") or "", ""))
    if actual in (None, ""):
        return False
    op, expected = event_filter.operator, event_filter.value
    if op in ("one_of", "none_of"):
        return (str(actual).strip().lower() in _split_values(expected)) == (op == "one_of")
    if op == "regex":
        return is_safe_regex(str(expected)) and bool(re.search(str(expected), str(actual)[:MAX_LOG_LINE_LEN], re.IGNORECASE))
    if isinstance(actual, str) and isinstance(expected, str):
        actual, expected = actual.lower(), expected.lower()
    return compare(actual, op, expected)


def line_matches(event_filter: EventFilter, line: str) -> bool:
    """
    EN: Test a console line against a log.line filter, truncating the line to bound regex cost.
    JA: コンソール行を log.line フィルターと照合する。正規表現の負荷を抑えるため行長を制限する。
    """
    text, pattern = line[:MAX_LOG_LINE_LEN], str(event_filter.value or "")
    if not pattern:
        return False
    if event_filter.operator == "regex":
        return is_safe_regex(pattern) and re.search(pattern, text) is not None
    return pattern in text


def collect_log_filters(definitions: Iterable[AutomationDefinition]) -> dict[str, dict[str, EventFilter]]:
    """
    EN: Index the log.line filters used by triggers and conditions as {server_id: {record_kind: filter}}.
    JA: トリガーと条件が使う log.line フィルターを {server_id: {記録キー: フィルター}} 形式で索引化する。
    """
    from .loader import all_condition_leaves

    index: dict[str, dict[str, EventFilter]] = {}
    for definition in definitions:
        specs = definition.trigger.events if isinstance(definition.trigger, EventTrigger) else []
        refs = [(s.kind, s.target_server_id, s.filter) for s in specs]
        refs += [
            (leaf.kind, leaf.target_server_id, leaf.filter)
            for leaf in all_condition_leaves(definition)
            if leaf.category == RECENT_EVENT_CATEGORY
        ]
        for kind, server_id, event_filter in refs:
            if kind == LOG_LINE and server_id and event_filter is not None:
                index.setdefault(server_id, {})[record_kind(kind, event_filter)] = event_filter
    return index
