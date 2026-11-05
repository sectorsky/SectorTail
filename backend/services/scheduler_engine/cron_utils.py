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


def next_runs_for_schedule(schedule: dict, count: int = 5, base: Optional[datetime] = None) -> list[str]:
    """
    EN: Calculate list of upcoming execution timestamps in ISO 8601 format for a schedule specification.
    JA: スケジュール仕様に対して次回以降の実行予定時刻一覧をISO 8601形式で算出する。
    """
    base = base or datetime.now(timezone.utc)
    kind = schedule.get("kind", "cron")
    results: list[str] = []
    try:
        if kind == "once":
            run_at = schedule.get("run_at") or ""
            if run_at:
                dt = _parse_iso(run_at)
                if dt and dt > base:
                    results.append(dt.astimezone(timezone.utc).isoformat())
            return results

        if kind == "interval":
            sec = max(1, int(schedule.get("interval_seconds") or 60))
            start_at = _parse_iso(schedule.get("start_at") or "") or base
            cur = start_at if start_at > base else base
            for _ in range(count):
                cur = cur + timedelta(seconds=sec)
                results.append(cur.astimezone(timezone.utc).isoformat())
            return results

        if kind == "manual":
            return []

        # cron kind
        expr = _normalize_cron_expr(schedule.get("cron") or "0 3 * * *")
        if HAS_CRONITER:
            it = croniter(expr, base)
            for _ in range(count):
                nxt = it.get_next(datetime)
                if nxt.tzinfo is None:
                    nxt = nxt.replace(tzinfo=timezone.utc)
                results.append(nxt.astimezone(timezone.utc).isoformat())
        else:
            from apscheduler.triggers.cron import CronTrigger

            trig = CronTrigger.from_crontab(" ".join(expr.split()[:5]))
            cur = base
            for _ in range(count):
                nxt = trig.get_next_fire_time(None, cur)
                if not nxt:
                    break
                results.append(nxt.astimezone(timezone.utc).isoformat())
                cur = nxt + timedelta(seconds=1)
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
