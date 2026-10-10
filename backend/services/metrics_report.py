"""[第5回追加: 改修5 / 監査 F-35, F-40 系] 日次・週次レポート生成基盤。

稼働率 / ピークプレイヤー数 / CPU・メモリ・TPS・MSPT の傾向 / アラート /
欠測率 / 容量推移を 1 つの HTML レポートとして生成する。

設計:
  - 追加依存なし (標準ライブラリのみ) で自己完結 HTML を生成する。
    PDF 化は「ブラウザの印刷 → PDF」または後続フェーズで wkhtmltopdf 等を
    噛ませる拡張点とし、HTML を正規出力形式とする (PDF/Excel は計画書どおり
    今回スコープ外)。
  - レポート内の表示文言は i18n (services.i18n_helper.translate) で
    ja / en を切り替え、日時は指定タイムゾーン (zoneinfo + tzdata) で表示。
  - グラフはインライン SVG (ライブラリ不要) で描画する。
  - 欠測・非対応指標は 0 ではなく「—」表示 (捏造しない)。
  - DB 非依存の純粋関数 (build_report_html) + DB 集約関数 (collect_report_data)
    に分離し、単体テスト可能にする。
"""

from __future__ import annotations

import html
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from services.i18n_helper import translate
from services.metrics_analysis import aggregate_field, compute_data_quality, compute_uptime

logger = logging.getLogger(__name__)

REPORT_KINDS = ("daily", "weekly")
_TREND_METRICS = ("cpu_percent", "memory_mb", "player_count", "tps", "mspt")


def report_window(kind: str, now: Optional[datetime] = None) -> tuple:
    """レポート種別から期間 [since, until] を返す (UTC)。"""
    if now is None:
        now = datetime.now(timezone.utc)
    days = 1 if kind == "daily" else 7
    return now - timedelta(days=days), now


def _fmt_dt(dt: Optional[datetime], tz, lang: Optional[str]) -> str:
    if dt is None:
        return "—"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    local = dt.astimezone(tz)
    # 日時フォーマットも i18n (ja: YYYY年MM月DD日 HH:MM / en: YYYY-MM-DD HH:MM)
    return translate("report.datetime_format", lang).format(
        year=local.year,
        month=local.month,
        day=local.day,
        hour=local.hour,
        minute=local.minute,
    )


def _fmt_num(v: Any, digits: int = 2) -> str:
    if v is None:
        return "—"
    try:
        return f"{float(v):.{digits}f}"
    except (TypeError, ValueError):
        return "—"


def _sparkline_svg(points: List[Optional[float]], width: int = 560, height: int = 120) -> str:
    """時系列をインライン SVG の折れ線で描く (欠測は線を切る)。追加依存なし。"""
    vals = [p for p in points if p is not None]
    if len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    n = len(points)
    step = width / max(1, n - 1)
    parts: List[str] = []  # noqa: F841
    pen = False
    d: List[str] = []
    for i, p in enumerate(points):
        if p is None:
            pen = False
            continue
        x = round(i * step, 1)
        y = round(height - ((p - lo) / span) * (height - 8) - 4, 1)
        d.append(("M" if not pen else "L") + f"{x},{y}")
        pen = True
    if not d:
        return ""
    path = " ".join(d)
    return (
        f'<svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'xmlns="http://www.w3.org/2000/svg" role="img">'
        f'<rect width="{width}" height="{height}" fill="#fafafa"/>'
        f'<path d="{path}" fill="none" stroke="#4a90d9" stroke-width="1.5"/></svg>'
    )


def collect_report_data(
    samples: List[Any],
    incidents: List[Any],
    kind: str,
    interval_seconds: int,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """レポート用の集計データをまとめる (DB 非依存、純粋関数)。"""
    since, until = report_window(kind, now)
    aggs = {f: aggregate_field(samples, f) for f in _TREND_METRICS}
    quality = compute_data_quality(samples)
    uptime = compute_uptime(samples, since, until, interval_seconds)

    series: Dict[str, List[Optional[float]]] = {f: [] for f in _TREND_METRICS}
    disk_series: List[Optional[float]] = []
    for s in samples:
        get = (lambda k: s.get(k)) if isinstance(s, dict) else (lambda k: getattr(s, k, None))  # noqa: B023
        for f in _TREND_METRICS:
            series[f].append(get(f))
        disk_series.append(get("disk_free_mb"))

    return {
        "kind": kind,
        "since": since,
        "until": until,
        "aggregates": aggs,
        "data_quality": quality,
        "uptime": uptime,
        "series": series,
        "disk_free_series": disk_series,
        "incidents": [
            {
                "fired_at": getattr(i, "fired_at", None),
                "metric": getattr(i, "metric", ""),
                "severity": getattr(i, "severity", ""),
                "status": getattr(i, "status", ""),
            }
            for i in incidents
        ],
    }


def build_report_html(
    data: Dict[str, Any],
    server_name: str,
    lang: Optional[str] = "ja_JP",
    tz_name: str = "UTC",
) -> str:
    """集計データから自己完結 HTML を生成する (文言 i18n / 日時 TZ 対応)。"""
    try:
        tz = ZoneInfo(tz_name)
    except Exception:  # noqa: BLE001
        tz = timezone.utc
        tz_name = "UTC"
    kind = data["kind"]
    title = translate(f"report.title_{kind}", lang)
    esc = html.escape

    def _row(label_key: str, field: str) -> str:
        a = data["aggregates"].get(field, {})
        return (
            f"<tr><th>{esc(translate(f'report.metric.{field}', lang))}</th>"
            f"<td>{_fmt_num(a.get('avg'))}</td><td>{_fmt_num(a.get('min'))}</td>"
            f"<td>{_fmt_num(a.get('max'))}</td><td>{_fmt_num(a.get('p95'))}</td>"
            f"<td>{a.get('measured_count', 0)}</td><td>{a.get('missing_count', 0)}</td></tr>"
        )

    up = data["uptime"]
    dq = data["data_quality"]
    availability = (
        f"{up['availability_percent']:.2f}%"
        if up.get("availability_percent") is not None
        else f"— ({translate('report.unavailable_' + str(up.get('unavailable_reason') or 'unknown'), lang)})"
    )

    incident_rows = (
        "".join(
            "<tr>"
            f"<td>{esc(_fmt_dt(i.get('fired_at'), tz, lang))}</td>"
            f"<td>{esc(translate('report.metric.' + str(i.get('metric') or ''), lang))}</td>"
            f"<td>{esc(str(i.get('severity') or ''))}</td>"
            f"<td>{esc(str(i.get('status') or ''))}</td>"
            "</tr>"
            for i in data["incidents"][:50]
        )
        or f"<tr><td colspan='4'>{esc(translate('report.no_incidents', lang))}</td></tr>"
    )

    charts = "".join(
        f"<h3>{esc(translate(f'report.metric.{f}', lang))}</h3>{_sparkline_svg(data['series'][f])}"
        for f in _TREND_METRICS
        if data["series"].get(f)
    )
    disk_chart = (
        f"<h3>{esc(translate('report.metric.disk_free_mb', lang))}</h3>{_sparkline_svg(data['disk_free_series'])}"
        if data["disk_free_series"]
        else ""
    )

    missing_rate = dq.get("missing_rate")
    missing_txt = f"{missing_rate * 100:.1f}%" if missing_rate is not None else "—"

    return f"""<!DOCTYPE html>
<html lang="{esc((lang or "ja_JP").split("_")[0])}">
<head><meta charset="utf-8">
<title>{esc(title)} — {esc(server_name)}</title>
<style>
body{{font-family:system-ui,sans-serif;margin:2rem;color:#222}}
table{{border-collapse:collapse;margin:1rem 0}}
th,td{{border:1px solid #ccc;padding:.3rem .6rem;font-size:.85rem;text-align:left}}
th{{background:#f0f4f8}}
h1{{font-size:1.4rem}} h2{{font-size:1.1rem;margin-top:1.6rem;border-bottom:2px solid #4a90d9}}
.meta{{color:#666;font-size:.85rem}}
</style></head>
<body>
<h1>{esc(title)} — {esc(server_name)}</h1>
<p class="meta">{esc(translate("report.period", lang))}: {esc(_fmt_dt(data["since"], tz, lang))} — {esc(_fmt_dt(data["until"], tz, lang))} ({esc(tz_name)})</p>
<h2>{esc(translate("report.section_overview", lang))}</h2>
<table>
<tr><th>{esc(translate("report.availability", lang))}</th><td>{availability}</td></tr>
<tr><th>{esc(translate("report.samples", lang))}</th><td>{dq.get("total", 0)}</td></tr>
<tr><th>{esc(translate("report.missing_rate", lang))}</th><td>{missing_txt}</td></tr>
<tr><th>{esc(translate("report.peak_players", lang))}</th><td>{_fmt_num(data["aggregates"].get("player_count", {}).get("max"), 0)}</td></tr>
</table>
<h2>{esc(translate("report.section_trends", lang))}</h2>
<table>
<tr><th>{esc(translate("report.col_metric", lang))}</th><th>{esc(translate("report.col_avg", lang))}</th><th>{esc(translate("report.col_min", lang))}</th><th>{esc(translate("report.col_max", lang))}</th><th>{esc(translate("report.col_p95", lang))}</th><th>{esc(translate("report.col_measured", lang))}</th><th>{esc(translate("report.col_missing", lang))}</th></tr>
{"".join(_row(f"report.metric.{f}", f) for f in _TREND_METRICS)}
</table>
<h2>{esc(translate("report.section_charts", lang))}</h2>
{charts}
<h2>{esc(translate("report.section_capacity", lang))}</h2>
{disk_chart}
<h2>{esc(translate("report.section_incidents", lang))}</h2>
<table>
<tr><th>{esc(translate("report.col_fired_at", lang))}</th><th>{esc(translate("report.col_metric", lang))}</th><th>{esc(translate("report.col_severity", lang))}</th><th>{esc(translate("report.col_status", lang))}</th></tr>
{incident_rows}
</table>
<p class="meta">{esc(translate("report.footer_generated_by", lang))} SectorTail</p>
</body></html>"""


def build_report_pdf(
    data: Dict[str, Any],
    server_name: str,
    lang: Optional[str] = "ja_JP",
    tz_name: str = "UTC",
) -> bytes:
    """[F-35] 集計データからネイティブ PDF レポートを生成する (Pillow + Pure Python)。

    Windows / Ubuntu / Termux でフォント非依存に動作する。
    """
    from services.metrics_pdf_renderer import render_report_pdf

    return render_report_pdf(data, server_name, lang, tz_name)
