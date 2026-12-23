# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Shared builders for automation tests.
JA: オートメーションのテストで共有する生成ヘルパー。
"""

from __future__ import annotations

import json
from typing import Any, Optional

from models import AutomationProfile

MANUAL: dict[str, Any] = {"type": "schedule", "kind": "manual"}


def group(*children: dict[str, Any], op: str = "and", negate: bool = False) -> dict[str, Any]:
    return {"id": "g", "type": "group", "op": op, "negate": negate, "children": list(children)}


def leaf(category: str, kind: str, operator: str = "eq", value: Any = None, **extra: Any) -> dict[str, Any]:
    base = {"id": f"{category}-{kind}", "type": "leaf", "category": category, "kind": kind}
    return {**base, "operator": operator, "value": value, **extra}


def on_events(*specs: dict[str, Any]) -> dict[str, Any]:
    events = [{"id": f"e{i}", **spec} for i, spec in enumerate(specs, start=1)]
    return {"type": "event", "events": events}


def make_profile(
    profile_id: str,
    trigger: Optional[dict[str, Any]] = None,
    *,
    conditions: Optional[dict[str, Any]] = None,
    execution: Optional[dict[str, Any]] = None,
    tasks: Optional[list[dict[str, Any]]] = None,
    **columns: Any,
) -> AutomationProfile:
    """
    EN: Build an AutomationProfile row from plain When / If / Then dictionaries.
    JA: When / If / Then の辞書から AutomationProfile の行を生成する。
    """
    trigger = trigger or MANUAL
    columns.setdefault("name", profile_id)
    columns.setdefault("server_id", None)
    columns.setdefault("is_enabled", True)
    columns.setdefault("notification_center_mode", "always")
    return AutomationProfile(
        id=profile_id,
        trigger_type=trigger["type"],
        trigger_config=json.dumps(trigger),
        conditions=json.dumps(conditions or group()),
        execution=json.dumps(execution or {}),
        tasks=json.dumps(tasks or []),
        **columns,
    )
