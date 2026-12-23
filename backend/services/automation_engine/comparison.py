# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Comparison operator evaluator for automation conditional rules and threshold checks.
JA: オートメーションの条件ルールおよびしきい値判定用比較演算子評価モジュール。
"""

from __future__ import annotations

import logging
import re
from typing import Any

logger = logging.getLogger(__name__)


def to_number(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v)
        except Exception:  # noqa: BLE001
            return None
    return None


def compare(actual: Any, op: str, value: Any, value2: Any = None) -> bool:
    try:
        if op == "occurred":
            return actual is not None
        if op == "exists":
            return actual is not None
        if op == "not_exists":
            return actual is None
        if actual is None:
            return False
        if op in ("eq", "ne", "ge", "le", "gt", "lt"):
            a_num = to_number(actual)
            b_num = to_number(value)
            if a_num is not None and b_num is not None:
                a, b = a_num, b_num
            else:
                a, b = str(actual), str(value)
            if op == "eq":
                return a == b
            if op == "ne":
                return a != b
            if op == "ge":
                return a >= b  # type: ignore[operator]
            if op == "le":
                return a <= b  # type: ignore[operator]
            if op == "gt":
                return a > b  # type: ignore[operator]
            if op == "lt":
                return a < b  # type: ignore[operator]
        if op == "between":
            return float(value) <= float(actual) <= float(value2)
        if op == "not_between":
            return not (float(value) <= float(actual) <= float(value2))
        if op == "contains":
            return str(value) in str(actual)
        if op == "not_contains":
            return str(value) not in str(actual)
        if op == "starts_with":
            return str(actual).startswith(str(value))
        if op == "ends_with":
            return str(actual).endswith(str(value))
        if op == "regex":
            return bool(re.search(str(value), str(actual)))
        if op == "one_of":
            values = value if isinstance(value, (list, tuple)) else [value]
            return actual in values
        if op == "none_of":
            values = value if isinstance(value, (list, tuple)) else [value]
            return actual not in values
    except Exception as exc:  # noqa: BLE001
        logger.warning("compare error op=%s actual=%r value=%r: %s", op, actual, value, exc)
    return False
