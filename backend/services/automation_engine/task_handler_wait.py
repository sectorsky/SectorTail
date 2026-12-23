# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Automation task handler for relative delays, scheduled datetime pauses, and weekly time anchors.
JA: 相対遅延待機、指定日時待機、および週間定刻アンカー待機を実行するオートメーションタスクハンドラ。
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any

from .task_handlers import TaskExecContext, TaskExecResult, register
from .tz_utils import (
    now_in,
    parse_local_datetime,
    resolve_task_timezone,
    resolve_zoneinfo,
)

logger = logging.getLogger(__name__)

# 待機可能な最大秒数 (異常値で 30 日以上待つのを防ぐ)
_MAX_WAIT_SECONDS = 60 * 60 * 24 * 30


def _coerce_int(value: Any, default: int = 0) -> int:
    try:
        v = int(value)
        return v if v >= 0 else 0
    except Exception:  # noqa: BLE001
        return default


def _compute_relative_seconds(params: dict[str, Any]) -> int:
    """
    EN: Compute relative wait duration in seconds from days, hours, minutes, and seconds.
    JA: 日、時間、分、秒の指定から合計相対待機秒数を算出する。
    """
    days = _coerce_int(params.get("relative_days"))
    hours = _coerce_int(params.get("relative_hours"))
    minutes = _coerce_int(params.get("relative_minutes"))
    seconds = _coerce_int(params.get("relative_seconds"))
    legacy = _coerce_int(params.get("seconds"))
    total = days * 86400 + hours * 3600 + minutes * 60 + seconds
    if total == 0 and legacy > 0:
        total = legacy
    return min(total, _MAX_WAIT_SECONDS)


def _compute_datetime_seconds(params: dict[str, Any], tz_name: str) -> tuple[int, str]:
    """
    EN: Compute remaining seconds until specified target datetime in configured timezone.
    JA: 設定されたタイムゾーンにおいて指定された目標日時までの残り秒数を算出する。
    """
    raw = str(params.get("run_at") or "").strip()
    if not raw:
        return 0, "run_at_empty"
    target = parse_local_datetime(raw, tz_name)
    if target is None:
        return 0, "run_at_invalid"
    base = now_in(tz_name)
    diff = (target - base).total_seconds()
    if diff <= 0:
        return 0, "run_at_past"
    return min(int(diff), _MAX_WAIT_SECONDS), "ok"


def _normalize_weekdays(raw: Any) -> list[int]:
    """
    EN: Normalize weekday representations into a set of standard day integers (0=Sunday to 6=Saturday).
    JA: 曜日文字表現を標準的な曜日整数値集合（0=日曜日〜6=土曜日）へ正規化する。
    """
    if not isinstance(raw, list):
        return []
    out: set[int] = set()
    for item in raw:
        try:
            v = int(item)
        except Exception:  # noqa: BLE001
            continue
        if 1 <= v <= 7:  # iso weekday の可能性
            # 0=日 表現に揃える: ISO 月=1 → 1, … 日=7 → 0
            v = 0 if v == 7 else v
        if 0 <= v <= 6:
            out.add(v)
    return sorted(out)


def _parse_time_of_day(raw: Any) -> tuple[int, int, int]:
    """
    EN: Parse HH:MM or HH:MM:SS time string into hour, minute, and second integers.
    JA: HH:MM または HH:MM:SS 形式の時刻文字列を時・分・秒の整数タプルへ分解する。
    """
    text = str(raw or "").strip()
    if not text:
        return 9, 0, 0
    parts = text.split(":")
    try:
        h = max(0, min(23, int(parts[0])))
        m = max(0, min(59, int(parts[1]) if len(parts) > 1 else 0))
        s = max(0, min(59, int(parts[2]) if len(parts) > 2 else 0))
        return h, m, s
    except Exception:  # noqa: BLE001
        return 9, 0, 0


def _compute_weekly_seconds(params: dict[str, Any], tz_name: str) -> tuple[int, str]:
    """
    EN: Compute seconds remaining until the next occurrence of specified weekday and time.
    JA: 指定された曜日および時刻の次回到来タイミングまでの残り秒数を算出する。
    """
    weekdays = _normalize_weekdays(params.get("weekdays"))
    if not weekdays:
        return 0, "weekdays_empty"
    h, m, s = _parse_time_of_day(params.get("time_of_day"))
    base = now_in(tz_name)
    base_w = base.isoweekday() % 7  # 月=1..日=7 → 0=日 表現  # noqa: F841
    candidate: datetime | None = None
    for offset in range(0, 8):
        day = base + timedelta(days=offset)
        dw = day.isoweekday() % 7
        if dw not in weekdays:
            continue
        target = day.replace(hour=h, minute=m, second=s, microsecond=0)
        if target > base:
            candidate = target
            break
    if candidate is None:
        # 7 日以内に見つからない (理論上起きない) → 異常で 0
        return 0, "weekday_not_found"
    diff = (candidate - base).total_seconds()
    return min(int(diff), _MAX_WAIT_SECONDS), "ok"


async def _do_wait(seconds: int, ctx: TaskExecContext) -> None:
    """
    EN: Execute asynchronous wait sleep, skipping delay completely during safe dry-run test mode.
    JA: 非同期待機スリープを実行し、ドライランテスト実行モード時は実待機を完全にスキップする。
    """
    if seconds <= 0:
        return
    if ctx.run_mode == "test_safe":
        # EN: Preserve computed wait duration in result details without blocking execution.
        # JA: 算出された待機秒数のみ結果詳細へ記録し、テスト実行時は実スリープを行わない。
        return
    # 長時間待機は分割して await でキャンセル可能性を担保
    remaining = seconds
    step = 60
    while remaining > 0:
        chunk = min(step, remaining)
        await asyncio.sleep(chunk)
        remaining -= chunk


@register("wait")
async def _h_wait(ctx: TaskExecContext) -> TaskExecResult:
    params = ctx.params
    mode = str(params.get("mode") or "relative").strip().lower()

    # タイムゾーン解決 (タスク優先 → 全体設定)
    task_tz = str(params.get("timezone") or "").strip()
    tz_name = await resolve_task_timezone(ctx.db, task_tz)
    # 検証目的で ZoneInfo を一度解決 (失敗時のロギング)
    resolve_zoneinfo(tz_name)

    seconds = 0
    reason = "ok"
    if mode == "relative":
        seconds = _compute_relative_seconds(params)
    elif mode == "datetime":
        seconds, reason = _compute_datetime_seconds(params, tz_name)
    elif mode == "weekly":
        seconds, reason = _compute_weekly_seconds(params, tz_name)
    else:
        # 未知 mode は relative 扱い (後方互換)
        seconds = _compute_relative_seconds(params)
        mode = "relative"

    detail: dict[str, Any] = {
        "mode": mode,
        "computed_seconds": seconds,
        "timezone": tz_name,
        "run_mode": ctx.run_mode,
    }
    if reason != "ok":
        detail["reason"] = reason

    if seconds <= 0:
        # 0 秒は「即時継続」として成功扱い (履歴で識別できるよう detail に明示)
        return TaskExecResult(
            ok=True,
            message=f"wait_skipped:{mode}:{reason}",
            detail=detail,
            skipped=(reason != "ok"),
        )

    try:
        await _do_wait(seconds, ctx)
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.warning("wait task interrupted: %s", exc)
        detail["interrupted"] = str(exc)
        return TaskExecResult(ok=False, message=f"wait_failed:{exc}", detail=detail)

    return TaskExecResult(
        ok=True,
        message=f"waited:{mode}:{seconds}s",
        detail=detail,
    )
