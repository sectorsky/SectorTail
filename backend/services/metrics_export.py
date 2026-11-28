# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Telemetry export service generating localized CSV, JSON, and XLSX data streams.
JA: 地域化対応の CSV、JSON、および XLSX データストリームを生成するテレメトリエクスポートサービス。
"""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, List, Optional, Sequence

from services.i18n_helper import translate

# 指標列 (エクスポート対象。ステータス列は末尾にまとめる)
EXPORT_METRIC_FIELDS = (
    "cpu_percent",
    "memory_mb",
    "player_count",
    "tps",
    "mspt",
    "tick_lag_ms",
    "host_cpu_percent",
    "host_memory_percent",
    "disk_used_percent",
    "disk_free_mb",
    "disk_read_kbps",
    "disk_write_kbps",
    "net_sent_kbps",
    "net_recv_kbps",
    "io_wait_percent",
    "entity_count",
    "world_size_mb",
)
EXPORT_STATUS_FIELDS = (
    "server_state",
    "collection_status",
    "tps_status",
    "error_code",
)

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename_part(value: str) -> str:
    """
    EN: Replace invalid filesystem filename characters with underscore preserving Unicode characters.
    JA: Unicode 文字を保持しながら、ファイル名に使用できない文字をアンダースコアへ置換する。
    """
    return _SAFE_NAME.sub("_", value or "")[:64] or "export"


def build_export_filename(
    server_id: str,
    lang: Optional[str],
    granularity: str,
    fmt: str,
) -> str:
    """
    EN: Assemble localized export filename with server ID, metric name, and timestamp.
    JA: サーバーID、指標名、およびタイムスタンプを含む地域化対応エクスポートファイル名を生成する。
    """
    stem = translate("export.file_stem", lang)  # 例: メトリクス / metrics
    sid = sanitize_filename_part(server_id)
    return f"{stem}_{sid}_{granularity}.{fmt}"


def csv_columns(lang: Optional[str], fields: Sequence[str]) -> List[str]:
    """
    EN: Return localized CSV column header labels corresponding to requested metric fields.
    JA: 要求されたメトリクスフィールドに対応する地域化された CSV 列ヘッダー名を返す。
    """
    cols = [translate("export.col.sampled_at", lang)]
    for f in fields:
        cols.append(translate(f"export.col.{f}", lang))
    for f in EXPORT_STATUS_FIELDS:
        cols.append(translate(f"export.col.{f}", lang))
    return cols


def _csv_safe(cell: Any) -> Any:
    """
    EN: Sanitize cell string values against CSV formula injection attacks starting with =, +, -, @.
    JA: =, +, -, @ 等で始まる文字列による CSV 数式インジェクション攻撃を無害化サニタイズする。
    """
    if isinstance(cell, str) and cell[:1] in ("=", "+", "-", "@"):
        return "'" + cell
    return cell


def _format_ts(dt: Optional[datetime], tz) -> str:
    if dt is None:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    if tz is not None:
        return dt.astimezone(tz).isoformat()
    return dt.astimezone(timezone.utc).isoformat()


def iter_csv_rows(
    samples: Sequence[Any],
    fields: Sequence[str],
    lang: Optional[str] = None,
    tz=None,
    include_header: bool = True,
) -> Iterator[str]:
    """
    EN: Generate streaming CSV rows encoded in UTF-8 with BOM for Excel compatibility.
    JA: Excel 互換性のため BOM 付き UTF-8 でエンコードされたストリーミング CSV 行を逐次生成する。
    """
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    if include_header:
        buf.write("﻿")  # BOM (Excel での文字化け防止)
        writer.writerow(csv_columns(lang, fields))
        yield buf.getvalue()
        buf.seek(0)
        buf.truncate(0)
    for s in samples:
        get = (lambda k: s.get(k)) if isinstance(s, dict) else (lambda k: getattr(s, k, None))  # noqa: B023
        row: List[Any] = [_format_ts(get("sampled_at"), tz)]
        for f in fields:
            v = get(f)
            row.append("" if v is None else v)
        for f in EXPORT_STATUS_FIELDS:
            row.append(_csv_safe(get(f) or ""))
        writer.writerow(row)
        yield buf.getvalue()
        buf.seek(0)
        buf.truncate(0)


def iter_json_rows(
    samples: Sequence[Any],
    fields: Sequence[str],
    tz=None,
) -> Iterator[str]:
    """JSON Lines (1 行 1 レコード) を逐行生成するジェネレータ。"""
    for s in samples:
        get = (lambda k: s.get(k)) if isinstance(s, dict) else (lambda k: getattr(s, k, None))  # noqa: B023
        rec: Dict[str, Any] = {"sampled_at": _format_ts(get("sampled_at"), tz)}
        for f in fields:
            rec[f] = get(f)  # None は null のまま (0 へ置換しない)
        for f in EXPORT_STATUS_FIELDS:
            rec[f] = get(f)
        yield json.dumps(rec, ensure_ascii=False) + "\n"


def resample_raw_mean_1m(
    samples: Sequence[Any],
    fields: Sequence[str],
) -> List[Dict[str, Any]]:
    """
    EN: Resample raw telemetry samples into 1-minute mean buckets preserving status columns.
    JA: 生のテレメトリサンプルを 1 分単位の平均バケットへリサンプリングし、ステータス列も保持する。
    """
    buckets: Dict[datetime, List[Any]] = {}
    for s in samples:
        dt = s.get("sampled_at") if isinstance(s, dict) else getattr(s, "sampled_at", None)
        if not isinstance(dt, datetime):
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        minute_dt = dt.astimezone(timezone.utc).replace(second=0, microsecond=0)
        buckets.setdefault(minute_dt, []).append(s)

    rows: List[Dict[str, Any]] = []
    for minute_dt in sorted(buckets):
        members = buckets[minute_dt]
        rec: Dict[str, Any] = {"sampled_at": minute_dt}
        for f in fields:
            vals: List[float] = []
            for m in members:
                v = m.get(f) if isinstance(m, dict) else getattr(m, f, None)
                if v is None:
                    continue
                try:
                    fv = float(v)
                except (TypeError, ValueError):
                    continue
                if fv == fv:
                    vals.append(fv)
            rec[f] = round(sum(vals) / len(vals), 2) if vals else None
        for sf in EXPORT_STATUS_FIELDS:
            latest_val = None
            for m in members:
                sv = m.get(sf) if isinstance(m, dict) else getattr(m, sf, None)
                if sv is not None and sv != "":
                    latest_val = sv
            rec[sf] = latest_val
        rows.append(rec)
    return rows


class ExportTracker:
    """
    EN: Memory and time budget tracker terminating export requests exceeding rows or timeout limits.
    JA: 行数上限またはタイムアウト時間を超過したエクスポート要求を中断する追跡トラッカー。
    """

    def __init__(self, max_rows: int, timeout_seconds: float):
        self.max_rows = max(1, int(max_rows))
        self.timeout_seconds = max(1.0, float(timeout_seconds))
        self.rows = 0
        self.truncated = False
        self._started: Optional[float] = None

    def start(self) -> "ExportTracker":
        import time

        self._started = time.monotonic()
        return self

    def check(self, count: int) -> bool:
        """
        EN: Check whether additional row count can be accommodated within export limits.
        JA: 追加のデータ行数がエクスポート制限上限内に収まるか判定する。
        """
        import time

        if self._started is None:
            self.start()
        if self.rows + count > self.max_rows:
            self.truncated = True
            return False
        if (time.monotonic() - (self._started or 0)) > self.timeout_seconds:
            self.truncated = True
            return False
        self.rows += count
        return True


def _col_letter(col_idx: int) -> str:
    """
    EN: Convert zero-indexed column integer into Excel column letter representation (e.g. A, B, AA).
    JA: 0始まりの列番号数値を Excel 列記号表記（A, B, AA 等）へ変換する。
    """
    res = ""
    col_idx += 1
    while col_idx > 0:
        col_idx, rem = divmod(col_idx - 1, 26)
        res = chr(65 + rem) + res
    return res


def _escape_xml(v: Any) -> str:
    """
    EN: Escape special XML characters (&, <, >, ") safely for spreadsheet XML payload rendering.
    JA: 表計算 XML ペイロード描画用に XML 特殊文字 (&, <, >, ") を安全にエスケープする。
    """
    if v is None:
        return ""
    s = str(v)
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _build_sheet_xml(rows: List[List[Any]]) -> str:
    """行リストから OpenXML 準拠の worksheet XML 文字列を生成する。"""
    parts = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
        "<sheetData>",
    ]
    for r_idx, row in enumerate(rows, start=1):
        parts.append(f'<row r="{r_idx}">')
        for c_idx, val in enumerate(row):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            if val is None or val == "":
                continue
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                parts.append(f'<c r="{ref}"><v>{val}</v></c>')
            else:
                esc = _escape_xml(val)
                parts.append(f'<c r="{ref}" t="inlineStr"><is><t>{esc}</t></is></c>')
        parts.append("</row>")
    parts.append("</sheetData></worksheet>")
    return "".join(parts)


def generate_metrics_excel(
    server_id: str,
    server_name: str,
    since: datetime,
    until: datetime,
    timezone_str: str,
    samples: Sequence[Any],
    summary_data: Dict[str, Any],
    incidents: Sequence[Any],
    events: Sequence[Any],
    fields: Sequence[str],
    lang: Optional[str] = "ja_JP",
    tz=None,
) -> bytes:
    """
    EN: Generate multi-sheet Excel (.xlsx) workbook containing telemetry summary and raw series in pure Python.
    JA: テレメトリサマリーおよび時系列生データを含む複数シート構造の Excel ワークブックを生成する。
    """
    import zipfile

    # シート 1: サマリー
    sheet1_rows: List[List[Any]] = [
        [translate("export.summary_server_info", lang)],
        [translate("export.server_id", lang), server_id],
        [translate("export.server_name", lang), server_name],
        [translate("export.period_range", lang), f"{_format_ts(since, tz)} — {_format_ts(until, tz)}"],
        [translate("export.timezone", lang), str(timezone_str or "UTC")],
        [],
        [translate("export.summary_kpi", lang)],
    ]
    up = summary_data.get("uptime", {})
    dq = summary_data.get("data_quality", {})
    aggs = summary_data.get("aggregates", {})

    avail_val = up.get("availability_percent")
    avail_str = f"{avail_val:.2f}%" if avail_val is not None else "—"
    missing_rate_val = dq.get("missing_rate")
    missing_rate_str = f"{missing_rate_val * 100:.1f}%" if missing_rate_val is not None else "—"

    sheet1_rows.extend(
        [
            [translate("report.availability", lang), avail_str],
            [translate("report.samples", lang), dq.get("total", 0)],
            [translate("report.missing_rate", lang), missing_rate_str],
            [
                translate("report.peak_players", lang),
                aggs.get("player_count", {}).get("max", 0) if aggs.get("player_count") else 0,
            ],
            [],
            [translate("export.summary_metrics", lang)],
            [
                translate("report.col_metric", lang),
                translate("report.col_avg", lang),
                translate("report.col_min", lang),
                translate("report.col_max", lang),
                translate("report.col_p95", lang),
                translate("report.col_measured", lang),
                translate("report.col_missing", lang),
            ],
        ]
    )
    for f in fields:
        a = aggs.get(f, {})
        sheet1_rows.append(
            [
                translate(f"export.col.{f}", lang),
                a.get("avg"),
                a.get("min"),
                a.get("max"),
                a.get("p95"),
                a.get("measured_count", 0),
                a.get("missing_count", 0),
            ]
        )

    # シート 2: 時系列生データ
    sheet2_rows: List[List[Any]] = [csv_columns(lang, fields)]
    for s in samples:
        get = (lambda k: s.get(k)) if isinstance(s, dict) else (lambda k: getattr(s, k, None))  # noqa: B023
        row = [_format_ts(get("sampled_at"), tz)]
        for f in fields:
            row.append(get(f))
        for f in EXPORT_STATUS_FIELDS:
            row.append(get(f))
        sheet2_rows.append(row)

    # シート 3: インシデント履歴
    sheet3_rows: List[List[Any]] = [
        [
            translate("export.col.fired_at", lang),
            translate("export.col.resolved_at", lang),
            translate("export.col.metric", lang),
            translate("export.col.severity", lang),
            translate("export.col.status", lang),
            translate("export.col.fired_value", lang),
            translate("export.col.details", lang),
        ]
    ]
    for inc in incidents:
        get_i = (lambda k: inc.get(k)) if isinstance(inc, dict) else (lambda k: getattr(inc, k, None))  # noqa: B023
        sheet3_rows.append(
            [
                _format_ts(get_i("fired_at"), tz),
                _format_ts(get_i("resolved_at"), tz),
                translate("report.metric." + str(get_i("metric") or ""), lang),
                str(get_i("severity") or ""),
                str(get_i("status") or ""),
                get_i("fired_value"),
                str(get_i("details") or get_i("evaluation_detail") or ""),
            ]
        )

    # シート 4: イベント相関
    sheet4_rows: List[List[Any]] = [
        [
            translate("export.col.occurred_at", lang),
            translate("export.col.event_type", lang),
            translate("export.col.label", lang),
            translate("export.col.source", lang),
            translate("export.col.created_by", lang),
            translate("export.col.details", lang),
        ]
    ]
    for ev in events:
        get_e = (lambda k: ev.get(k)) if isinstance(ev, dict) else (lambda k: getattr(ev, k, None))  # noqa: B023
        dt = get_e("occurred_at")
        if isinstance(dt, str):
            dt_str = dt
        else:
            dt_str = _format_ts(dt, tz)
        sheet4_rows.append(
            [
                dt_str,
                str(get_e("event_type") or ""),
                str(get_e("label") or ""),
                str(get_e("source") or "auto"),
                str(get_e("created_by") or "system"),
                str(get_e("detail") or ""),
            ]
        )

    s1_name = _escape_xml(translate("export.sheet_summary", lang)[:31])
    s2_name = _escape_xml(translate("export.sheet_raw", lang)[:31])
    s3_name = _escape_xml(translate("export.sheet_incidents", lang)[:31])
    s4_name = _escape_xml(translate("export.sheet_events", lang)[:31])

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        '  <Default Extension="xml" ContentType="application/xml"/>\n'
        '  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>\n'
        '  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>\n'
        '  <Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>\n'
        '  <Override PartName="/xl/worksheets/sheet3.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>\n'
        '  <Override PartName="/xl/worksheets/sheet4.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>\n'
        '  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>\n'
        "</Types>"
    )
    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>\n'
        "</Relationships>"
    )
    wb_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>\n'
        '  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>\n'
        '  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet3.xml"/>\n'
        '  <Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet4.xml"/>\n'
        '  <Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>\n'
        "</Relationships>"
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">\n'
        "  <sheets>\n"
        f'    <sheet name="{s1_name}" sheetId="1" r:id="rId1"/>\n'
        f'    <sheet name="{s2_name}" sheetId="2" r:id="rId2"/>\n'
        f'    <sheet name="{s3_name}" sheetId="3" r:id="rId3"/>\n'
        f'    <sheet name="{s4_name}" sheetId="4" r:id="rId4"/>\n'
        "  </sheets>\n"
        "</workbook>"
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">\n'
        '  <fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>\n'
        '  <fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>\n'
        '  <borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>\n'
        '  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>\n'
        '  <cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs>\n'
        "</styleSheet>"
    )

    bio = io.BytesIO()
    with zipfile.ZipFile(bio, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", root_rels_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/styles.xml", styles_xml)
        zf.writestr("xl/worksheets/sheet1.xml", _build_sheet_xml(sheet1_rows))
        zf.writestr("xl/worksheets/sheet2.xml", _build_sheet_xml(sheet2_rows))
        zf.writestr("xl/worksheets/sheet3.xml", _build_sheet_xml(sheet3_rows))
        zf.writestr("xl/worksheets/sheet4.xml", _build_sheet_xml(sheet4_rows))

    return bio.getvalue()
