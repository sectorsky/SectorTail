# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Cron expression validation, parsing, next execution calculation, and GUI field conversion.
JA: Cron式の妥当性検証、構文解析、次回実行予定の算出、およびGUIフィールド相互変換ユーティリティ。
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

logger = logging.getLogger(__name__)

try:
    from croniter import croniter  # type: ignore

    HAS_CRONITER = True
except Exception:  # pragma: no cover  # noqa: BLE001
    HAS_CRONITER = False


_DAY_NAMES = {
    "SUN": 0,
    "MON": 1,
    "TUE": 2,
    "WED": 3,
    "THU": 4,
    "FRI": 5,
    "SAT": 6,
}


def _normalize_cron_expr(expr: str) -> str:
    """
    EN: Normalize cron expression substituting unsupported extended tokens with standard forms.
    JA: 未サポートの拡張記号を標準形式に置換してCron式を正規化する。
    """
    if not expr:
        return "0 3 * * *"
    parts = expr.strip().split()
    if len(parts) == 6:
        # 6 フィールド (秒 分 時 日 月 曜日) はサポート外パッケージがあるので 5 に圧縮しない
        return expr.strip()
    if len(parts) != 5:
        return expr.strip()
    # 月末 "L" → croniter は対応するが、念のため fallback で last day 概念を維持
    return expr.strip()


_POSIX_DOW_NAMES: tuple[str, ...] = ("sun", "mon", "tue", "wed", "thu", "fri", "sat")


def posix_dow_to_apscheduler(expr: str) -> str:
    """
    EN: Convert POSIX cron day-of-week numbers (0/7=Sun..6=Sat) into unambiguous APScheduler weekday names.
    JA: POSIX 形式の曜日指定（0/7=日..6=土）を APScheduler 用の曜日識別子へ曖昧さなく変換する。
    """
    cleaned = (expr or "*").strip()
    if not cleaned or cleaned in ("*", "?"):
        return "*"
    out_tokens: list[str] = []
    for raw_tok in cleaned.split(","):
        tok = raw_tok.strip()
        if not tok:
            continue
        head, sep, step = tok.partition("/")
        head_s = head.strip()
        if head_s in ("*", "?"):
            mapped = "*"
        elif "-" in head_s:
            left_s, right_s = (part.strip() for part in head_s.split("-", 1))
            if left_s.isdigit() and right_s.isdigit():
                ia, ib = int(left_s), int(right_s)
                if (ia == 0 and ib in (6, 7)) or (ia == 1 and ib == 7):
                    mapped = "*"
                elif 1 <= ia <= ib <= 6:
                    mapped = f"{_POSIX_DOW_NAMES[ia]}-{_POSIX_DOW_NAMES[ib]}"
                else:
                    end_i = ib if ib >= ia else ib + 7
                    expanded = [_POSIX_DOW_NAMES[d % 7] for d in range(ia, end_i + 1)]
                    mapped = ",".join(dict.fromkeys(expanded))
            else:
                mapped = head_s.lower()
        elif head_s.isdigit():
            mapped = _POSIX_DOW_NAMES[int(head_s) % 7]
        else:
            mapped = head_s.lower()
        out_tokens.append(f"{mapped}/{step.strip()}" if sep else mapped)
    return ",".join(out_tokens) if out_tokens else "*"


def normalize_apscheduler_day(expr: str) -> str:
    """
    EN: Normalize POSIX day-of-month tokens (converting 'L' to 'last' and '?' to '*') for APScheduler.
    JA: APScheduler 向けに月末指定記号 'L' を 'last'、'?' を '*' へ正規化する。
    """
    cleaned = (expr or "*").strip()
    if not cleaned or cleaned in ("*", "?"):
        return "*"
    tokens: list[str] = []
    for raw_tok in cleaned.split(","):
        tok = raw_tok.strip()
        if not tok:
            continue
        if tok.upper() == "L":
            tokens.append("last")
        elif tok == "?":
            tokens.append("*")
        else:
            tokens.append(tok)
    return ",".join(tokens) if tokens else "*"


def validate_cron(expr: str) -> tuple[bool, Optional[str]]:
    """
    EN: Validate syntax and semantics of a cron expression string.
    JA: Cron式文字列の構文および意味論的妥当性を検証する。
    """
    expr = (expr or "").strip()
    if not expr:
        return False, "empty"
    parts = expr.split()
    if len(parts) not in (5, 6):
        return False, "field_count"
    if HAS_CRONITER:
        try:
            croniter(expr, datetime.now(timezone.utc))
            return True, None
        except Exception as exc:  # noqa: BLE001
            return False, str(exc)
    # フォールバック: APScheduler でパース試行
    try:
        from apscheduler.triggers.cron import CronTrigger

        CronTrigger.from_crontab(" ".join(parts[:5]))
        return True, None
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def _sched_field(schedule: Any, key: str, default: Any = "") -> Any:
    if isinstance(schedule, dict):
        return schedule.get(key, default)
    return getattr(schedule, key, default)


def parse_schedule_bound(raw: Optional[str], tz_name: str = "") -> Optional[datetime]:
    """
    EN: Parse an ISO 8601 schedule bound (start_at / end_at) into timezone-aware UTC datetime, interpreting naive values in the schedule timezone.
    JA: スケジュール境界日時（start_at / end_at）のISO 8601文字列をタイムゾーン解決付きでUTC aware datetimeへ変換する。
    """
    if not raw or not str(raw).strip():
        return None
    try:
        from .timezone_resolver import localize_tz, resolve_tz

        text = str(raw).strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            tz = resolve_tz(tz_name or "UTC")
            dt = localize_tz(dt, tz)
        return dt.astimezone(timezone.utc)
    except Exception:  # noqa: BLE001
        return None


def _parse_hhmm(raw: Optional[str]) -> Optional[int]:
    if not raw or not str(raw).strip():
        return None
    parts = str(raw).strip().split(":")
    if len(parts) < 2:
        return None
    try:
        hour = int(parts[0])
        minute = int(parts[1])
    except ValueError:
        return None
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return hour * 60 + minute


def is_within_schedule_window(schedule: Any, now: Optional[datetime] = None) -> tuple[bool, str]:
    """
    EN: Check whether the current timestamp falls within start_at, end_at, and daily time_window_start/end (supporting overnight wraparound).
    JA: 現在時刻が start_at / end_at および日跨ぎを含む時間帯ウィンドウ（time_window_start〜time_window_end）の範囲内かを判定する。
    """
    from .timezone_resolver import resolve_tz

    if now is None:
        now_utc = datetime.now(timezone.utc)
    elif now.tzinfo is None:
        now_utc = now.replace(tzinfo=timezone.utc)
    else:
        now_utc = now.astimezone(timezone.utc)

    tz_name = str(_sched_field(schedule, "timezone", "") or "")
    start_dt = parse_schedule_bound(_sched_field(schedule, "start_at", ""), tz_name)
    if start_dt is not None and now_utc < start_dt:
        return False, "before_start_at"

    end_dt = parse_schedule_bound(_sched_field(schedule, "end_at", ""), tz_name)
    if end_dt is not None and now_utc > end_dt:
        return False, "after_end_at"

    win_start_raw = str(_sched_field(schedule, "time_window_start", "") or "").strip()
    win_end_raw = str(_sched_field(schedule, "time_window_end", "") or "").strip()
    if win_start_raw or win_end_raw:
        start_min = _parse_hhmm(win_start_raw)
        end_min = _parse_hhmm(win_end_raw)
        tz = resolve_tz(tz_name or "UTC")
        local_now = now_utc.astimezone(tz)
        cur_min = local_now.hour * 60 + local_now.minute

        if start_min is not None and end_min is not None:
            if start_min <= end_min:
                inside = start_min <= cur_min <= end_min
            else:
                # EN: Overnight window (e.g. 22:00-06:00) spans across midnight.
                # JA: 日跨ぎ時間帯（例: 22:00〜06:00）は0時を挟んだ前後区間を許可する。
                inside = cur_min >= start_min or cur_min <= end_min
            if not inside:
                return False, "outside_time_window"
        elif start_min is not None and cur_min < start_min:
            return False, "outside_time_window"
        elif end_min is not None and cur_min > end_min:
            return False, "outside_time_window"

    return True, ""


def next_runs_for_schedule(schedule: dict, count: int = 5, base: Optional[datetime] = None) -> list[str]:
    """
    EN: Calculate list of upcoming execution timestamps in ISO 8601 format for a schedule specification, honoring timezone and date/time windows.
    JA: スケジュール仕様に対して、タイムゾーンと実行期間・時間帯ウィンドウを考慮した次回以降の実行予定時刻一覧をISO 8601形式で算出する。
    """
    from .timezone_resolver import localize_tz, resolve_tz

    if base is None:
        base = datetime.now(timezone.utc)
    elif base.tzinfo is None:
        base = base.replace(tzinfo=timezone.utc)
    else:
        base = base.astimezone(timezone.utc)

    kind = schedule.get("kind", "cron")
    tz_name = str(schedule.get("timezone") or "")
    tz = resolve_tz(tz_name or "UTC")
    start_dt = parse_schedule_bound(schedule.get("start_at"), tz_name)
    end_dt = parse_schedule_bound(schedule.get("end_at"), tz_name)
    has_time_window = bool(
        str(schedule.get("time_window_start") or "").strip()
        or str(schedule.get("time_window_end") or "").strip()
    )

    if end_dt is not None and base >= end_dt:
        return []

    results: list[str] = []
    try:
        if kind == "once":
            run_at = schedule.get("run_at") or ""
            if run_at:
                dt = parse_schedule_bound(run_at, tz_name)
                if dt and dt > base:
                    ok, _ = is_within_schedule_window(schedule, dt)
                    if ok:
                        results.append(dt.astimezone(timezone.utc).isoformat())
            return results

        if kind == "interval":
            sec = max(1, int(schedule.get("interval_seconds") or 60))
            if start_dt and start_dt > base:
                cur = start_dt
            else:
                cur = base + timedelta(seconds=sec)
            max_scans = max(count * 50, 1000) if has_time_window else count
            for _ in range(max_scans):
                if end_dt is not None and cur > end_dt:
                    break
                if (start_dt is None or cur >= start_dt) and is_within_schedule_window(schedule, cur)[0]:
                    results.append(cur.astimezone(timezone.utc).isoformat())
                    if len(results) >= count:
                        break
                cur = cur + timedelta(seconds=sec)
            return results

        if kind == "manual":
            return []

        # EN: Evaluate cron in the resolved schedule timezone so daily/weekly hours align with user expectations.
        # JA: ユーザー指定タイムゾーン基準でcron評価を行い、時刻・曜日のズレを防ぐ。
        expr = _normalize_cron_expr(schedule.get("cron") or "0 3 * * *")
        search_anchor = (start_dt - timedelta(seconds=1)) if (start_dt and start_dt > base) else base
        max_scans = max(count * 100, 1500) if has_time_window else count

        if HAS_CRONITER:
            local_anchor = search_anchor.astimezone(tz)
            it = croniter(expr, local_anchor)
            for _ in range(max_scans):
                nxt = it.get_next(datetime)
                if nxt.tzinfo is None:
                    nxt = localize_tz(nxt, tz)
                nxt_utc = nxt.astimezone(timezone.utc)
                if end_dt is not None and nxt_utc > end_dt:
                    break
                if nxt_utc <= base:
                    continue
                if start_dt is not None and nxt_utc < start_dt:
                    continue
                if has_time_window and not is_within_schedule_window(schedule, nxt_utc)[0]:
                    continue
                results.append(nxt_utc.isoformat())
                if len(results) >= count:
                    break
        else:
            from apscheduler.triggers.cron import CronTrigger

            trig = CronTrigger.from_crontab(" ".join(expr.split()[:5]), timezone=tz)
            cur = search_anchor.astimezone(tz)
            for _ in range(max_scans):
                nxt = trig.get_next_fire_time(None, cur)
                if not nxt:
                    break
                nxt_utc = nxt.astimezone(timezone.utc)
                if end_dt is not None and nxt_utc > end_dt:
                    break
                cur = nxt + timedelta(seconds=1)
                if nxt_utc <= base:
                    continue
                if start_dt is not None and nxt_utc < start_dt:
                    continue
                if has_time_window and not is_within_schedule_window(schedule, nxt_utc)[0]:
                    continue
                results.append(nxt_utc.isoformat())
                if len(results) >= count:
                    break
    except Exception as exc:  # noqa: BLE001
        logger.warning("next_runs_for_schedule failed: %s", exc)
    return results


def _parse_iso(value: str) -> Optional[datetime]:
    if not value:
        return None
    try:
        s = value.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:  # noqa: BLE001
        return None


# ---- フィールド単位の解析 / 構築 (GUI ビルダー用) -----------------------------


def parse_cron_to_fields(cron_expr: str, seconds: str = "0", year: str = "*") -> dict[str, Any]:
    """
    EN: Parse standard cron expression into a dictionary of field components for GUI builder.
    JA: 標準Cron式をGUIビルダー用のフィールド構成要素辞書へ分解する。
    """
    parts = (cron_expr or "0 3 * * *").strip().split()
    if len(parts) < 5:
        parts = ["0", "3", "*", "*", "*"]
    minute, hour, day, month, weekday = parts[:5]
    return {
        "second": _parse_field(seconds, 0, 59),
        "minute": _parse_field(minute, 0, 59),
        "hour": _parse_field(hour, 0, 23),
        "day": _parse_field(day, 1, 31, allow_special=True),
        "month": _parse_field(month, 1, 12),
        "weekday": _parse_field(weekday, 0, 6, day_names=True),
        "year": _parse_field(year, 1970, 2099),
    }


def _parse_field(expr: str, lo: int, hi: int, day_names: bool = False, allow_special: bool = False) -> dict[str, Any]:
    expr = (expr or "*").strip()
    if expr == "*" or expr == "?":
        return {"mode": "any"}
    if allow_special and expr.upper() in ("L", "LW"):
        return {"mode": "raw", "expr": expr}
    if "/" in expr:
        head, step = expr.split("/", 1)
        try:
            step_i = int(step)
            start_i = 0 if head in ("*", "") else int(head)
            return {"mode": "step", "start": start_i, "step": step_i}
        except Exception:  # noqa: BLE001
            return {"mode": "raw", "expr": expr}
    if "-" in expr and "," not in expr:
        try:
            a, b = expr.split("-", 1)
            return {"mode": "range", "start": _parse_token(a, day_names), "end": _parse_token(b, day_names)}
        except Exception:  # noqa: BLE001
            return {"mode": "raw", "expr": expr}
    if "," in expr:
        try:
            values = [_parse_token(v, day_names) for v in expr.split(",")]
            return {"mode": "list", "values": values}
        except Exception:  # noqa: BLE001
            return {"mode": "raw", "expr": expr}
    try:
        return {"mode": "single", "value": _parse_token(expr, day_names)}
    except Exception:  # noqa: BLE001
        return {"mode": "raw", "expr": expr}


def _parse_token(token: str, day_names: bool) -> int:
    token = token.strip().upper()
    if day_names and token in _DAY_NAMES:
        return _DAY_NAMES[token]
    return int(token)


def build_cron_from_fields(fields: dict[str, Any]) -> tuple[str, str, str]:
    """
    EN: Reconstruct standard 5-field cron expression from GUI builder component fields.
    JA: GUIビルダーのフィールド構成要素から標準5フィールドCron式を再構築する。
    """
    second = _build_field(fields.get("second"), default="0")
    minute = _build_field(fields.get("minute"), default="0")
    hour = _build_field(fields.get("hour"), default="3")
    day = _build_field(fields.get("day"), default="*")
    month = _build_field(fields.get("month"), default="*")
    weekday = _build_field(fields.get("weekday"), default="*")
    year = _build_field(fields.get("year"), default="*")
    cron5 = f"{minute} {hour} {day} {month} {weekday}"
    return cron5, second, year


def _build_field(spec: Any, default: str = "*") -> str:
    if not spec or not isinstance(spec, dict):
        return default
    mode = spec.get("mode", "any")
    if mode == "any":
        return "*"
    if mode == "single":
        return str(int(spec.get("value", 0)))
    if mode == "list":
        return ",".join(str(int(v)) for v in spec.get("values") or [])
    if mode == "range":
        return f"{int(spec.get('start', 0))}-{int(spec.get('end', 0))}"
    if mode == "step":
        head = spec.get("start", "*")
        if head == 0 or head == "0":
            head = "*"
        return f"{head}/{int(spec.get('step', 1))}"
    if mode == "raw":
        return str(spec.get("expr") or default)
    return default
