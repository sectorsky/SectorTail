"""[第5回追加: 改修1 / 監査 F-34, F-35 系] メトリクスエクスポート基盤。

CSV / JSON をメモリ上で組み立てず、ジェネレータで逐行ストリーミングする
(大量データをブラウザへ無制限に返さないための最優先要件)。

設計:
  - csv モジュール (標準ライブラリ) で RFC 4180 準拠のエスケープ
    (カンマ / 改行 / ダブルクォート / Unicode を安全に処理)。
  - CSV インジェクション対策: 先頭が = + - @ の文字列セルを " ' " でエスケープ。
  - 欠測 (None) は空セル / JSON null で表現し、0 へ置換しない。
  - 列名・ファイル名は言語 (ja/en) 指定で i18n 化 (translate 経由)。
    不明言語は en_US へフォールバック。
  - 日時は UTC ISO (既定) または指定タイムゾーンのローカル時刻文字列。
  - 行数上限・タイムアウトは呼び出し側 (ルーター) がトラッカーで強制する。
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
    "cpu_percent", "memory_mb", "player_count", "tps", "mspt", "tick_lag_ms",
    "host_cpu_percent", "host_memory_percent", "disk_used_percent", "disk_free_mb",
    "disk_read_kbps", "disk_write_kbps", "net_sent_kbps", "net_recv_kbps",
    "io_wait_percent", "entity_count", "world_size_mb",
)
EXPORT_STATUS_FIELDS = (
    "server_state", "collection_status", "tps_status", "error_code",
)

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename_part(value: str) -> str:
    """ファイル名に使えない文字を '_' へ置換する (Unicode 名は保持)。"""
    return _SAFE_NAME.sub("_", value or "")[:64] or "export"


def build_export_filename(
    server_id: str,
    lang: Optional[str],
    granularity: str,
    fmt: str,
) -> str:
    """ja/en 対応のエクスポートファイル名を生成する (i18n)。"""
    stem = translate("export.file_stem", lang)  # 例: メトリクス / metrics
    sid = sanitize_filename_part(server_id)
    return f"{stem}_{sid}_{granularity}.{fmt}"


def csv_columns(lang: Optional[str], fields: Sequence[str]) -> List[str]:
    """CSV ヘッダ行 (i18n 列名)。見つからない場合はフィールド名そのまま。"""
    cols = [translate("export.col.sampled_at", lang)]
    for f in fields:
        cols.append(translate(f"export.col.{f}", lang))
    for f in EXPORT_STATUS_FIELDS:
        cols.append(translate(f"export.col.{f}", lang))
    return cols


def _csv_safe(cell: Any) -> Any:
    """CSV インジェクション対策 (=, +, -, @ 始まりの文字列)。"""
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
    """CSV を逐行生成するジェネレータ (BOM 付き UTF-8、Excel 互換)。

    include_header=False でバッチ書き出し (ストリーミングの 2 バッチ目以降) に使う。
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
        get = (lambda k: s.get(k)) if isinstance(s, dict) else (lambda k: getattr(s, k, None))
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
        get = (lambda k: s.get(k)) if isinstance(s, dict) else (lambda k: getattr(s, k, None))
        rec: Dict[str, Any] = {"sampled_at": _format_ts(get("sampled_at"), tz)}
        for f in fields:
            rec[f] = get(f)  # None は null のまま (0 へ置換しない)
        for f in EXPORT_STATUS_FIELDS:
            rec[f] = get(f)
        yield json.dumps(rec, ensure_ascii=False) + "\n"


class ExportTracker:
    """1 エクスポート要求の行数 / 経過時間を追跡し、上限超過で打ち切る。

    ストリーミング途中で打ち切るため、打ち切り時は truncated=True を
    監査ログ detail に残す (ルーター側で参照)。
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
        """count 行を追加できるなら True。上限/タイムアウト時は truncated を立て False。"""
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
