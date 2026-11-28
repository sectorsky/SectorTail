# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Secure inspection and streaming extraction service for compressed historical log ZIP archives.
JA: 圧縮済み過去ログ ZIP アーカイブの安全検証・エントリ一覧取得およびインライン閲覧・抽出サービス。
"""

from __future__ import annotations

import codecs
import re
import stat
import tempfile
import zipfile
from collections import deque
from pathlib import Path
from typing import Any, Optional

_RE_SAFE_LOG_LEAF = re.compile(r"^[A-Za-z0-9_.-]+\.log(?:\.\d+)?$")
_SPOOL_MAX_MEMORY_BYTES = 8 * 1024 * 1024  # 8 MiB
_STREAM_CHUNK_BYTES = 64 * 1024  # 64 KiB
_MAX_UNCOMPRESSED_ENTRY_BYTES = 64 * 1024 * 1024  # 64 MiB


def is_safe_zip_log_member(info: zipfile.ZipInfo) -> bool:
    """
    EN: Validate whether a ZIP member represents a plain non-traversal log file safe to read.
    JA: ZIP 内のエントリがディレクトリトラバーサルやシンボリックリンクを含まない安全なログファイルか検証する。
    """
    if info.is_dir():
        return False

    unix_mode = (info.external_attr >> 16) & 0xFFFF
    if unix_mode and stat.S_ISLNK(unix_mode):
        return False

    name = info.filename
    if (
        not name
        or name != name.strip()
        or "\x00" in name
        or "\\" in name
        or ":" in name
        or "//" in name
        or name.startswith("/")
        or name.endswith("/")
    ):
        return False

    parts = name.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return False

    return _RE_SAFE_LOG_LEAF.fullmatch(parts[-1]) is not None


def _collect_entries(zf: zipfile.ZipFile) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for info in zf.infolist():
        if not is_safe_zip_log_member(info):
            continue
        entries.append(
            {
                "name": info.filename,
                "size_bytes": int(info.file_size),
                "compressed_bytes": int(info.compress_size),
            }
        )
    entries.sort(key=lambda item: item["name"])
    return entries


def list_archive_log_entries_sync(zip_path: Path) -> list[dict[str, Any]]:
    """
    EN: Return sorted metadata for all validated log entries stored inside a ZIP archive.
    JA: ZIP アーカイブ内の検証済みログエントリ一覧（サイズ情報付き）を昇順で返却する。
    """
    try:
        with zipfile.ZipFile(zip_path, mode="r") as zf:
            return _collect_entries(zf)
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("Invalid or corrupted ZIP archive") from exc


def read_archive_entry_tail_sync(
    zip_path: Path,
    entry_name: Optional[str],
    max_lines: int,
) -> dict[str, Any]:
    """
    EN: Stream the trailing max_lines UTF-8 lines of an archived log entry without disk extraction.
    JA: ディスクへ一時展開せずメモリ上限付きストリーミングで ZIP 内指定ログの末尾 max_lines 行を取得する。
    """
    try:
        with zipfile.ZipFile(zip_path, mode="r") as zf:
            entries = _collect_entries(zf)
            if not entries:
                return {
                    "entry": None,
                    "entries": [],
                    "lines": [],
                    "line_count": 0,
                    "size_bytes": 0,
                }

            entries_by_name = {item["name"]: item for item in entries}
            if entry_name:
                if entry_name not in entries_by_name:
                    raise KeyError("Archive entry not found")
                selected_name = entry_name
            else:
                selected_name = entries[0]["name"]

            selected_meta = entries_by_name[selected_name]
            if selected_meta["size_bytes"] > _MAX_UNCOMPRESSED_ENTRY_BYTES:
                raise ValueError("Archive entry exceeds maximum inspection size limit")

            decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
            tail: deque[str] = deque(maxlen=max_lines)
            pending = ""
            total_read = 0

            with zf.open(selected_name, mode="r") as raw:
                while True:
                    chunk = raw.read(_STREAM_CHUNK_BYTES)
                    if not chunk:
                        break
                    total_read += len(chunk)
                    if total_read > _MAX_UNCOMPRESSED_ENTRY_BYTES:
                        raise ValueError("Archive entry exceeds maximum inspection size limit")
                    pending += decoder.decode(chunk, final=False)
                    parts = pending.splitlines(keepends=True)
                    if parts and not parts[-1].endswith("\n"):
                        pending = parts.pop()
                    else:
                        pending = ""
                    for line in parts:
                        tail.append(line.rstrip("\r\n"))

            pending += decoder.decode(b"", final=True)
            if pending:
                for line in pending.splitlines():
                    tail.append(line.rstrip("\r\n"))

            lines = list(tail)
            return {
                "entry": selected_name,
                "entries": entries,
                "lines": lines,
                "line_count": len(lines),
                "size_bytes": selected_meta["size_bytes"],
            }
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("Invalid or corrupted ZIP archive") from exc


def snapshot_archive_entry_sync(
    zip_path: Path,
    entry_name: str,
    spool_max_memory: int = _SPOOL_MAX_MEMORY_BYTES,
) -> tuple[tempfile.SpooledTemporaryFile[bytes], str]:
    """
    EN: Decompress a verified ZIP log entry into a bounded spooled temporary stream for safe download.
    JA: 検証済み ZIP 内ログエントリを上限制御付きスプール一時ストリームへ安全に展開しダウンロード用ハンドルを返す。
    """
    try:
        with zipfile.ZipFile(zip_path, mode="r") as zf:
            entries_by_name = {item["name"]: item for item in _collect_entries(zf)}
            if entry_name not in entries_by_name:
                raise KeyError("Archive entry not found")
            if entries_by_name[entry_name]["size_bytes"] > _MAX_UNCOMPRESSED_ENTRY_BYTES:
                raise ValueError("Archive entry exceeds maximum inspection size limit")

            spool: tempfile.SpooledTemporaryFile[bytes] = tempfile.SpooledTemporaryFile(
                max_size=spool_max_memory,
                mode="w+b",
            )
            total_read = 0
            try:
                with zf.open(entry_name, mode="r") as raw:
                    while True:
                        chunk = raw.read(_STREAM_CHUNK_BYTES)
                        if not chunk:
                            break
                        total_read += len(chunk)
                        if total_read > _MAX_UNCOMPRESSED_ENTRY_BYTES:
                            raise ValueError("Archive entry exceeds maximum inspection size limit")
                        spool.write(chunk)
                spool.seek(0)
                return spool, entry_name.rsplit("/", 1)[-1]
            except Exception:
                spool.close()
                raise
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("Invalid or corrupted ZIP archive") from exc
