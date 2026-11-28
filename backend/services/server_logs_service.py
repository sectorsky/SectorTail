# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Server log archive and crash report discovery, safe decompression, encoding detection, and structured parsing service.
JA: サーバー過去ログアーカイブおよびクラッシュレポートの探索、安全な展開、文字コード自動判別、および構造化解析サービス。
"""

from __future__ import annotations

import gzip
import io
import ipaddress
import re
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Optional

from core.logging import get_instance_log_path, get_logger
from fastapi import HTTPException, status

from services.minecraft import MinecraftManager

logger = get_logger(__name__)

# EN: Virtual log identifier representing the in-memory stdout ring buffer of a managed server process.
# JA: 管理対象サーバープロセスのオンメモリ標準出力バッファを表す仮想ログ識別子。
MEMORY_CONSOLE_LOG_ID = "__memory_console__"
MEMORY_CONSOLE_DISPLAY_NAME = "Process Console Output (stdout)"

# EN: Safety limits to prevent out-of-memory conditions when reading or decompressing large log archives (Gzip Bomb defense).
# JA: 巨大ログやGzip圧縮アーカイブ展開時のメモリ枯渇（Gzip Bomb）を防止するための安全上限。
MAX_UNCOMPRESSED_READ_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_READ_LINES = 15_000
DEFAULT_TAIL_LINES = 5_000
_READ_CHUNK_SIZE = 64 * 1024  # 64 KB

LogCategory = Literal["active", "archive", "crash_report"]
LogLevel = Literal["INFO", "WARN", "ERROR", "DEBUG", "OTHER"]

# EN: Whitelisted relative path patterns for server logs and crash reports.
# JA: サーバーログおよびクラッシュレポートとして許可される相対パス正規表現パターン。
_RE_LOGS_FILE = re.compile(r"^logs/[A-Za-z0-9_.\-+ ()]+\.log(?:\.gz)?$")
_RE_CRASH_REPORT_FILE = re.compile(r"^crash-reports/[A-Za-z0-9_.\-+ ()]+\.(?:txt|log)(?:\.gz)?$")
_RE_PROXY_ROTATED_LOG = re.compile(r"^proxy\.log\.\d+(?:\.gz)?$")
_RE_ROOT_LOG_FILE = re.compile(r"^(?:[A-Za-z0-9_.\-+ ()]+\.log|Dedicated_Server\.txt)$")

# EN: Regular expressions for classifying log line severity and stack trace continuations.
# JA: ログ行の重要度レベル判定およびスタックトレース継続行検出用の正規表現。
_RE_LEVEL_ERROR = re.compile(
    r"(?:\b(?:ERROR|FATAL|SEVERE)\b|\[(?:[^\]/]+/)?(?:ERROR|FATAL|SEVERE)\]|"
    r"^---- Minecraft Crash Report ----|^Exception in thread\b)",
    re.IGNORECASE,
)
_RE_LEVEL_WARN = re.compile(
    r"(?:\bWARN(?:ING)?\b|\[(?:[^\]/]+/)?WARN(?:ING)?\])",
    re.IGNORECASE,
)
_RE_LEVEL_DEBUG = re.compile(
    r"(?:\b(?:DEBUG|TRACE)\b|\[(?:[^\]/]+/)?(?:DEBUG|TRACE)\])",
    re.IGNORECASE,
)
_RE_LEVEL_INFO = re.compile(
    r"(?:\bINFO\b|\[(?:[^\]/]+/)?INFO\])",
    re.IGNORECASE,
)
_RE_STACK_CONTINUATION = re.compile(
    r"^(?:\s+at\s+\S+|\s*\.\.\.\s+\d+\s+more\b|Caused by:\s+|Suppressed:\s+|"
    r"(?:java|javax|sun|jdk|net\.minecraft|org\.bukkit|io\.papermc|cpw\.mods|net\.minecraftforge|net\.neoforged|net\.fabricmc)\.[A-Za-z0-9_.$]+(?:Exception|Error|Throwable)\b)"
)


def _format_mtime_iso(timestamp: float) -> str:
    """
    EN: Convert a POSIX modification timestamp into an ISO 8601 UTC string.
    JA: POSIX最終更新タイムスタンプをISO 8601 UTC文字列へ変換する。
    """
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()


def _resolve_server_root(server: Any) -> Optional[Path]:
    """
    EN: Resolve the absolute canonical directory path for a server instance if it exists on disk.
    JA: サーバーインスタンスのディレクトリがディスク上に存在する場合に正規化済み絶対パスを返す。
    """
    raw_dir = getattr(server, "directory", None)
    if not raw_dir:
        return None
    try:
        base = Path(str(raw_dir)).resolve(strict=True)
        if base.is_dir():
            return base
    except OSError:
        return None
    return None


def _verify_safe_file_within(base_dir: Path, candidate: Path) -> Optional[Path]:
    """
    EN: Verify that a candidate file is not a lock file, resolves strictly inside base_dir, and is a regular file.
    JA: 対象ファイルがロックファイルではなく、シンボリックリンク解決後もサーバーディレクトリ内に収まる通常ファイルであることを検証する。
    """
    if candidate.name.endswith(".lck") or ".." in candidate.name:
        return None
    try:
        resolved = candidate.resolve(strict=True)
        if not resolved.is_relative_to(base_dir):
            return None
        if not resolved.is_file():
            return None
        return resolved
    except OSError:
        return None


def _is_allowed_log_relpath(rel_id: str) -> bool:
    """
    EN: Check whether a normalized relative path matches one of the permitted log or crash report patterns.
    JA: 正規化された相対パスが許可されたログまたはクラッシュレポートのパターンに合致するか判定する。
    """
    if not rel_id or rel_id.endswith(".lck"):
        return False
    return bool(
        _RE_LOGS_FILE.fullmatch(rel_id)
        or _RE_CRASH_REPORT_FILE.fullmatch(rel_id)
        or _RE_PROXY_ROTATED_LOG.fullmatch(rel_id)
        or _RE_ROOT_LOG_FILE.fullmatch(rel_id)
    )


def _classify_log_category(rel_id: str) -> LogCategory:
    """
    EN: Classify a relative log identifier into active, archive, or crash_report category.
    JA: 相対ログ識別子を active、archive、crash_report のいずれかのカテゴリに分類する。
    """
    if rel_id == MEMORY_CONSOLE_LOG_ID:
        return "active"
    if rel_id.startswith("crash-reports/"):
        return "crash_report"
    if rel_id in ("logs/latest.log", "logs/debug.log", "proxy.log.0"):
        return "active"
    if "/" not in rel_id and (rel_id.endswith(".log") or rel_id == "Dedicated_Server.txt"):
        return "active"
    return "archive"


def _build_file_entry(rel_id: str, resolved_path: Path, category: LogCategory) -> Optional[dict[str, Any]]:
    """
    EN: Build metadata dictionary for a discovered log or crash report file.
    JA: 検出されたログまたはクラッシュレポートファイルのメタデータ辞書を構築する。
    """
    try:
        st = resolved_path.stat()
    except OSError:
        return None
    return {
        "id": rel_id,
        "name": resolved_path.name if category != "crash_report" else resolved_path.name,
        "category": category,
        "size_bytes": int(st.st_size),
        "modified_at": _format_mtime_iso(st.st_mtime),
        "is_compressed": rel_id.lower().endswith(".gz"),
        "_mtime": st.st_mtime,
    }


def _read_console_buffer_or_instance_log(server_id: str) -> tuple[list[str], str]:
    """
    EN: Retrieve lines from the active process memory buffer, falling back to the persistent instance stdout log if stopped.
    JA: 稼働中プロセスのオンメモリバッファから出力行を取得し、停止中は永続化されたインスタンス標準出力ログへフォールバックする。
    """
    proc = MinecraftManager.get(server_id) if server_id else None
    if proc and getattr(proc, "log_buffer", None):
        started_at = getattr(proc, "started_at", None)
        modified_iso = (
            started_at.isoformat() if isinstance(started_at, datetime) else datetime.now(timezone.utc).isoformat()
        )
        return list(proc.log_buffer), modified_iso

    if server_id:
        try:
            inst_path = get_instance_log_path(server_id)
            if inst_path.is_file() and inst_path.stat().st_size > 0:
                raw_bytes, _ = _read_bounded_bytes(
                    inst_path,
                    is_compressed=False,
                    max_bytes=MAX_UNCOMPRESSED_READ_BYTES,
                )
                decoded_text, _ = decode_log_bytes(raw_bytes)
                return decoded_text.splitlines(), _format_mtime_iso(inst_path.stat().st_mtime)
        except OSError:
            pass

    return [], datetime.now(timezone.utc).isoformat()


def list_server_logs(server: Any) -> dict[str, Any]:
    """
    EN: Discover all available active logs, historical archives, crash reports, and memory console buffers for a server.
    JA: サーバーの最新稼働ログ、過去ログアーカイブ、クラッシュレポート、およびオンメモリコンソールバッファを探索して一覧を返す。
    """
    base_dir = _resolve_server_root(server)
    active_items: list[dict[str, Any]] = []
    archive_items: list[dict[str, Any]] = []
    crash_items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    has_latest_log = False

    if base_dir is not None:
        # EN: 1. Check primary active logs in logs/ directory (latest.log first, then debug.log).
        # JA: 1. logs/ ディレクトリ内の主要アクティブプログ（latest.log 最優先、次に debug.log）を確認する。
        logs_dir = base_dir / "logs"
        try:
            logs_dir_resolved = logs_dir.resolve(strict=True) if logs_dir.exists() else None
        except OSError:
            logs_dir_resolved = None

        if logs_dir_resolved and logs_dir_resolved.is_dir() and logs_dir_resolved.is_relative_to(base_dir):
            for priority_name in ("latest.log", "debug.log"):
                cand = _verify_safe_file_within(base_dir, logs_dir_resolved / priority_name)
                if cand is not None:
                    rel_id = f"logs/{priority_name}"
                    entry = _build_file_entry(rel_id, cand, "active")
                    if entry is not None:
                        entry["name"] = rel_id
                        active_items.append(entry)
                        seen_ids.add(rel_id)
                        if priority_name == "latest.log":
                            has_latest_log = True

            # EN: Scan remaining logs/*.log.gz and logs/*.log as historical archives.
            # JA: logs/ 配下の残りの *.log.gz および *.log を過去ログアーカイブとして走査する。
            try:
                for child in logs_dir_resolved.iterdir():
                    rel_id = f"logs/{child.name}"
                    if rel_id in seen_ids or not _RE_LOGS_FILE.fullmatch(rel_id):
                        continue
                    safe_child = _verify_safe_file_within(base_dir, child)
                    if safe_child is None:
                        continue
                    entry = _build_file_entry(rel_id, safe_child, "archive")
                    if entry is not None:
                        entry["name"] = child.name
                        archive_items.append(entry)
                        seen_ids.add(rel_id)
            except OSError:
                pass

        # EN: 2. Scan server root directory for proxy.log.0, *.log, Dedicated_Server.txt, and rotated proxy.log.*.
        # JA: 2. サーバールート直下の proxy.log.0、*.log、Dedicated_Server.txt、およびローテーション済み proxy.log.* を走査する。
        root_active_Dynamic: list[dict[str, Any]] = []
        try:
            for child in base_dir.iterdir():
                if child.name.endswith(".lck") or child.is_dir():
                    continue
                rel_id = child.name
                if rel_id in seen_ids or not _is_allowed_log_relpath(rel_id):
                    continue
                safe_child = _verify_safe_file_within(base_dir, child)
                if safe_child is None:
                    continue
                if rel_id == "proxy.log.0":
                    entry = _build_file_entry(rel_id, safe_child, "active")
                    if entry is not None:
                        active_items.append(entry)
                        seen_ids.add(rel_id)
                elif _RE_PROXY_ROTATED_LOG.fullmatch(rel_id):
                    entry = _build_file_entry(rel_id, safe_child, "archive")
                    if entry is not None:
                        archive_items.append(entry)
                        seen_ids.add(rel_id)
                elif _RE_ROOT_LOG_FILE.fullmatch(rel_id):
                    entry = _build_file_entry(rel_id, safe_child, "active")
                    if entry is not None:
                        root_active_Dynamic.append(entry)
                        seen_ids.add(rel_id)
        except OSError:
            pass

        root_active_Dynamic.sort(key=lambda item: (-float(item.get("_mtime", 0.0)), item["id"]))
        active_items.extend(root_active_Dynamic)

        # EN: 3. Scan crash-reports/ directory for *.txt and *.log crash dumps.
        # JA: 3. crash-reports/ ディレクトリ配下の *.txt および *.log クラッシュレポートを走査する。
        crash_dir = base_dir / "crash-reports"
        try:
            crash_dir_resolved = crash_dir.resolve(strict=True) if crash_dir.exists() else None
        except OSError:
            crash_dir_resolved = None

        if crash_dir_resolved and crash_dir_resolved.is_dir() and crash_dir_resolved.is_relative_to(base_dir):
            try:
                for child in crash_dir_resolved.iterdir():
                    rel_id = f"crash-reports/{child.name}"
                    if rel_id in seen_ids or not _RE_CRASH_REPORT_FILE.fullmatch(rel_id):
                        continue
                    safe_child = _verify_safe_file_within(base_dir, child)
                    if safe_child is None:
                        continue
                    entry = _build_file_entry(rel_id, safe_child, "crash_report")
                    if entry is not None:
                        entry["name"] = child.name
                        crash_items.append(entry)
                        seen_ids.add(rel_id)
            except OSError:
                pass

    # EN: 4. Include virtual in-memory stdout console buffer when lines exist in memory or when logs/latest.log is absent.
    # JA: 4. オンメモリコンソールバッファに出力が存在する場合、または logs/latest.log が存在しない場合に仮想ソースを追加する。
    server_id = str(getattr(server, "id", "") or "")
    mem_lines, modified_iso = _read_console_buffer_or_instance_log(server_id)
    if mem_lines or not has_latest_log:
        mem_bytes = sum(len(line.encode("utf-8", errors="replace")) + 1 for line in mem_lines)
        active_items.append(
            {
                "id": MEMORY_CONSOLE_LOG_ID,
                "name": MEMORY_CONSOLE_DISPLAY_NAME,
                "category": "active",
                "size_bytes": mem_bytes,
                "modified_at": modified_iso,
                "is_compressed": False,
                "_mtime": 0.0,
            }
        )

    # EN: Sort archives and crash reports in descending order of modification time (newest first).
    # JA: 過去ログアーカイブとクラッシュレポートを更新日時（mtime）の降順（新しい順）でソートする。
    archive_items.sort(key=lambda item: (-float(item.get("_mtime", 0.0)), item["id"]))
    crash_items.sort(key=lambda item: (-float(item.get("_mtime", 0.0)), item["id"]))

    def _strip_internal(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{k: v for k, v in item.items() if not k.startswith("_")} for item in items]

    clean_active = _strip_internal(active_items)
    clean_archive = _strip_internal(archive_items)
    clean_crash = _strip_internal(crash_items)
    all_files = clean_active + clean_archive + clean_crash

    default_log_id: Optional[str] = None
    if any(item["id"] == "logs/latest.log" for item in clean_active):
        default_log_id = "logs/latest.log"
    elif all_files:
        default_log_id = all_files[0]["id"]

    return {
        "server_id": server_id,
        "default_log_id": default_log_id,
        "has_crash_reports": len(clean_crash) > 0,
        "files": all_files,
        "categories": {
            "active": clean_active,
            "archive": clean_archive,
            "crash_report": clean_crash,
        },
    }


def validate_and_resolve_log_path(server: Any, log_id: str) -> Path:
    """
    EN: Validate log_id against allowed patterns and ensure the resolved file path stays strictly within the server directory.
    JA: log_id が許可されたパターンに合致し、シンボリックリンク解決後の実パスがサーバーディレクトリ内に収まることを検証する。
    """
    if not isinstance(log_id, str) or not log_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="i18n:api.files.path_traversal",
        )
    if (
        "\x00" in log_id
        or "\\" in log_id
        or ":" in log_id
        or ".." in log_id
        or "//" in log_id
        or log_id.startswith("/")
        or log_id.endswith("/")
        or log_id != log_id.strip()
        or not _is_allowed_log_relpath(log_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="i18n:api.files.path_traversal",
        )

    base_dir = _resolve_server_root(server)
    if base_dir is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="i18n:api.servers.not_found",
        )

    candidate = base_dir / log_id
    try:
        resolved = candidate.resolve(strict=False)
    except OSError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="i18n:api.files.path_traversal",
        ) from None

    if not resolved.is_relative_to(base_dir):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="i18n:api.files.path_traversal",
        )

    if not resolved.exists() or not resolved.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="i18n:api.files.not_found",
        )

    return resolved


def decode_log_bytes(raw_bytes: bytes) -> tuple[str, str]:
    """
    EN: Decode raw log bytes using UTF-8 with automatic fallback to CP932 (Shift_JIS) and replacement UTF-8.
    JA: UTF-8でデコードを試み、失敗時はCP932（Shift_JIS）、最終的にUTF-8（置換モード）へ自動フォールバックする。
    """
    try:
        return raw_bytes.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        pass
    try:
        return raw_bytes.decode("cp932"), "cp932"
    except UnicodeDecodeError:
        pass
    return raw_bytes.decode("utf-8", errors="replace"), "utf-8-replace"


def classify_log_lines(
    raw_lines: list[str],
    *,
    start_line_number: int = 1,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """
    EN: Structure raw log lines with 1-based line numbers and inferred severity levels, inheriting ERROR/WARN on stack trace lines.
    JA: 各行に1始まりの行番号と推定ログレベルを付与し、スタックトレース継続行には直前のERROR/WARNレベルを引き継ぐ。
    """
    structured: list[dict[str, Any]] = []
    counts: dict[str, int] = {
        "INFO": 0,
        "WARN": 0,
        "ERROR": 0,
        "DEBUG": 0,
        "OTHER": 0,
    }
    last_inheritable_level: Optional[LogLevel] = None

    for idx, line in enumerate(raw_lines):
        line_num = start_line_number + idx
        level: LogLevel
        if _RE_LEVEL_ERROR.search(line):
            level = "ERROR"
            last_inheritable_level = "ERROR"
        elif _RE_LEVEL_WARN.search(line):
            level = "WARN"
            last_inheritable_level = "WARN"
        elif _RE_LEVEL_DEBUG.search(line):
            level = "DEBUG"
            last_inheritable_level = None
        elif _RE_LEVEL_INFO.search(line):
            level = "INFO"
            last_inheritable_level = None
        elif last_inheritable_level in ("ERROR", "WARN") and _RE_STACK_CONTINUATION.search(line):
            level = last_inheritable_level
        else:
            level = "OTHER"
            if line.strip() == "":
                last_inheritable_level = None

        counts[level] = counts.get(level, 0) + 1
        structured.append(
            {
                "line_number": line_num,
                "raw": line,
                "level": level,
            }
        )

    return structured, counts


def _read_bounded_bytes(
    resolved_path: Path,
    *,
    is_compressed: bool,
    max_bytes: int = MAX_UNCOMPRESSED_READ_BYTES,
) -> tuple[bytes, bool]:
    """
    EN: Read raw or gzip-compressed log bytes within the configured memory cap to prevent Gzip Bomb exhaustion.
    JA: メモリ枯渇（Gzip Bomb）を防ぐため、設定されたバイト上限内で通常ファイルまたはGzip圧縮ログを読み込む。
    """
    if is_compressed:
        chunks: list[bytes] = []
        total_read = 0
        truncated = False
        try:
            with gzip.open(resolved_path, "rb") as gz:
                while True:
                    chunk = gz.read(_READ_CHUNK_SIZE)
                    if not chunk:
                        break
                    if total_read + len(chunk) > max_bytes:
                        allowed = max_bytes - total_read
                        if allowed > 0:
                            chunks.append(chunk[:allowed])
                        truncated = True
                        break
                    chunks.append(chunk)
                    total_read += len(chunk)
        except (gzip.BadGzipFile, EOFError, zlib.error) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid or corrupted gzip archive: {exc}",
            ) from None
        except OSError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to read log archive: {exc}",
            ) from None
        return b"".join(chunks), truncated

    try:
        file_size = resolved_path.stat().st_size
        with resolved_path.open("rb") as fh:
            if file_size > max_bytes:
                fh.seek(file_size - max_bytes)
                raw = fh.read(max_bytes)
                # EN: Discard partial leading line after seeking into the middle of a multi-megabyte file.
                # JA: ファイル途中へシークした際、先頭の不完全な行断片を除外して文字化けを防ぐ。
                first_nl = raw.find(b"\n")
                if first_nl != -1 and first_nl + 1 < len(raw):
                    raw = raw[first_nl + 1 :]
                return raw, True
            return fh.read(), False
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to read log file: {exc}",
        ) from None


def read_server_log(
    server: Any,
    log_id: str,
    *,
    tail_lines: Optional[int] = DEFAULT_TAIL_LINES,
) -> dict[str, Any]:
    """
    EN: Safely read, decompress, decode, and structure the requested server log or memory console output.
    JA: 指定されたサーバーログまたはオンメモリコンソール出力を安全に読み込み・展開・デコードし、構造化して返す。
    """
    effective_tail = DEFAULT_TAIL_LINES if tail_lines is None else max(1, min(int(tail_lines), MAX_READ_LINES))
    server_id = str(getattr(server, "id", "") or "")

    # EN: Handle virtual in-memory process console output source (__memory_console__).
    # JA: 仮想ソースである稼働中プロセス標準出力バッファ (__memory_console__) を処理する。
    if log_id == MEMORY_CONSOLE_LOG_ID:
        all_lines, modified_iso = _read_console_buffer_or_instance_log(server_id)
        total_lines = len(all_lines)
        truncated = total_lines > effective_tail
        if truncated:
            start_line = total_lines - effective_tail + 1
            selected_lines = all_lines[-effective_tail:]
        else:
            start_line = 1
            selected_lines = all_lines

        structured, level_counts = classify_log_lines(selected_lines, start_line_number=start_line)
        text_content = "\n".join(selected_lines)
        size_bytes = len(text_content.encode("utf-8", errors="replace"))
        return {
            "log_id": MEMORY_CONSOLE_LOG_ID,
            "name": MEMORY_CONSOLE_DISPLAY_NAME,
            "category": "active",
            "size_bytes": size_bytes,
            "modified_at": modified_iso,
            "is_compressed": False,
            "encoding": "utf-8",
            "truncated": truncated,
            "total_lines": total_lines,
            "returned_lines": len(structured),
            "level_counts": level_counts,
            "content": text_content,
            "lines": structured,
        }

    resolved_path = validate_and_resolve_log_path(server, log_id)
    is_compressed = log_id.lower().endswith(".gz")
    category = _classify_log_category(log_id)
    try:
        st = resolved_path.stat()
        file_size = int(st.st_size)
        modified_iso = _format_mtime_iso(st.st_mtime)
    except OSError:
        file_size = 0
        modified_iso = datetime.now(timezone.utc).isoformat()

    raw_bytes, byte_truncated = _read_bounded_bytes(
        resolved_path,
        is_compressed=is_compressed,
        max_bytes=MAX_UNCOMPRESSED_READ_BYTES,
    )
    decoded_text, detected_encoding = decode_log_bytes(raw_bytes)
    all_lines = decoded_text.splitlines()
    total_lines = len(all_lines)

    line_truncated = total_lines > effective_tail
    if line_truncated:
        start_line = total_lines - effective_tail + 1
        selected_lines = all_lines[-effective_tail:]
    else:
        start_line = 1
        selected_lines = all_lines

    structured, level_counts = classify_log_lines(selected_lines, start_line_number=start_line)
    text_content = "\n".join(selected_lines)

    return {
        "log_id": log_id,
        "name": log_id if log_id in ("logs/latest.log", "logs/debug.log") else resolved_path.name,
        "category": category,
        "size_bytes": file_size,
        "modified_at": modified_iso,
        "is_compressed": is_compressed,
        "encoding": detected_encoding,
        "truncated": bool(byte_truncated or line_truncated),
        "total_lines": total_lines,
        "returned_lines": len(structured),
        "level_counts": level_counts,
        "content": text_content,
        "lines": structured,
    }


_RE_BRACKETED_IPV6 = re.compile(r"\[([0-9A-Fa-f:.]+)(?:%[A-Za-z0-9_.-]+)?\]")
_RE_UNBRACKETED_IPV6 = re.compile(
    r"(?<![0-9A-Fa-f:])"
    r"(?:[0-9A-Fa-f:]*::(?:[0-9A-Fa-f:.]*[0-9A-Fa-f])?|"
    r"(?:[0-9A-Fa-f]{1,4}:){6,7}(?:[0-9A-Fa-f]{1,4}|(?:\d{1,3}\.){3}\d{1,3}))"
    r"(?:%[A-Za-z0-9_.-]+)?(?![0-9A-Fa-f:])"
)
_RE_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def redact_log_ip_addresses(text: str) -> str:
    """
    EN: Redact valid IPv4 and IPv6 addresses in log text while preserving timestamps and version strings.
    JA: ログ本文中の有効な IPv4 および IPv6 アドレスをマスクし、タイムスタンプやバージョン文字列は保持する。
    """
    if not text:
        return text

    def _replace_bracketed_v6(match: re.Match[str]) -> str:
        candidate = match.group(1)
        try:
            ipaddress.IPv6Address(candidate)
        except ValueError:
            return match.group(0)
        return "[REDACTED_IP]"

    def _replace_unbracketed_v6(match: re.Match[str]) -> str:
        token = match.group(0).split("%", 1)[0]
        try:
            ipaddress.IPv6Address(token)
        except ValueError:
            return match.group(0)
        return "[REDACTED_IP]"

    def _replace_v4(match: re.Match[str]) -> str:
        candidate = match.group(0)
        try:
            ipaddress.IPv4Address(candidate)
        except ValueError:
            return candidate
        return "[REDACTED_IP]"

    masked = _RE_BRACKETED_IPV6.sub(_replace_bracketed_v6, text)
    masked = _RE_UNBRACKETED_IPV6.sub(_replace_unbracketed_v6, masked)
    return _RE_IPV4.sub(_replace_v4, masked)


def prepare_server_log_download(
    server: Any,
    log_id: str,
    *,
    decompress: bool = True,
    mask_ip: bool = False,
) -> tuple[io.BytesIO, str, str]:
    """
    EN: Prepare a safe downloadable byte stream, filename, and media type for a server log or crash report.
    JA: サーバーログまたはクラッシュレポートの安全なダウンロード用バイトストリーム、ファイル名、およびメディアタイプを生成する。
    """
    server_name = str(getattr(server, "name", "") or getattr(server, "id", "server")).strip() or "server"
    safe_prefix = re.sub(r"[^A-Za-z0-9_.-]+", "_", server_name)

    if log_id == MEMORY_CONSOLE_LOG_ID:
        server_id = str(getattr(server, "id", "") or "")
        mem_lines, _ = _read_console_buffer_or_instance_log(server_id)
        text = "\n".join(mem_lines) + ("\n" if mem_lines else "")
        if mask_ip:
            text = redact_log_ip_addresses(text)
        payload = text.encode("utf-8", errors="replace")
        return io.BytesIO(payload), f"{safe_prefix}-console.log", "text/plain; charset=utf-8"

    resolved_path = validate_and_resolve_log_path(server, log_id)
    is_compressed = log_id.lower().endswith(".gz")

    if is_compressed and decompress:
        raw_bytes, _ = _read_bounded_bytes(
            resolved_path,
            is_compressed=True,
            max_bytes=MAX_UNCOMPRESSED_READ_BYTES * 2,
        )
        decoded_text, _ = decode_log_bytes(raw_bytes)
        if mask_ip:
            decoded_text = redact_log_ip_addresses(decoded_text)
        out_bytes = decoded_text.encode("utf-8", errors="replace")
        stem_name = resolved_path.name[:-3] if resolved_path.name.lower().endswith(".gz") else resolved_path.name
        download_name = f"{safe_prefix}-{stem_name}"
        return io.BytesIO(out_bytes), download_name, "text/plain; charset=utf-8"

    if is_compressed and not decompress:
        if mask_ip:
            raw_bytes, _ = _read_bounded_bytes(
                resolved_path,
                is_compressed=True,
                max_bytes=MAX_UNCOMPRESSED_READ_BYTES * 2,
            )
            decoded_text, _ = decode_log_bytes(raw_bytes)
            masked_bytes = redact_log_ip_addresses(decoded_text).encode("utf-8", errors="replace")
            return io.BytesIO(gzip.compress(masked_bytes)), f"{safe_prefix}-{resolved_path.name}", "application/gzip"
        try:
            raw_gz = resolved_path.read_bytes()
        except OSError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to read archive: {exc}",
            ) from None
        return io.BytesIO(raw_gz), f"{safe_prefix}-{resolved_path.name}", "application/gzip"

    raw_bytes, _ = _read_bounded_bytes(
        resolved_path,
        is_compressed=False,
        max_bytes=MAX_UNCOMPRESSED_READ_BYTES * 2,
    )
    decoded_text, _ = decode_log_bytes(raw_bytes)
    if mask_ip:
        decoded_text = redact_log_ip_addresses(decoded_text)
    out_bytes = decoded_text.encode("utf-8", errors="replace")
    return io.BytesIO(out_bytes), f"{safe_prefix}-{resolved_path.name}", "text/plain; charset=utf-8"
