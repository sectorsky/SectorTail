# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Reads and writes the JSON details of backup records: where copies are, what failed, and what still needs cleanup.
JA: バックアップの記録に含まれる JSON の読み書き。コピーの場所、失敗した保存先、後始末が残っているものを扱う。
"""

from __future__ import annotations

import json
import os
from typing import Any

LOCAL_KEPT = "kept"
LOCAL_NONE = "none"
LOCAL_HELD = "held"

STATUS_RUNNING = "running"
STATUS_DONE = "done"
STATUS_FAILED = "failed"
STATUS_CANCELLED = "cancelled"

PURPOSE_PRE_RESTORE = "pre_restore"


def parse_remote_artifacts(raw: str | None) -> dict[str, dict[str, Any]]:
    """
    EN: Parse stored remote artifact metadata mapping destination IDs to uploaded file descriptors.
    JA: 保存先 ID とアップロード先ファイル情報の対応を保持するリモートアーティファクト JSON を解釈する。
    """
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return {}
    if isinstance(parsed, dict):
        return {str(k): v for k, v in parsed.items() if isinstance(v, dict)}
    if isinstance(parsed, list):
        mapped: dict[str, dict[str, Any]] = {}
        for item in parsed:
            if not isinstance(item, dict):
                continue
            tid = str(item.get("destination_id") or item.get("id") or "")
            if tid:
                mapped[tid] = item
        return mapped
    return {}


def stored_copies(backup: Any) -> dict[str, dict[str, Any]]:
    return parse_remote_artifacts(getattr(backup, "remote_artifacts_json", None))


def lacks_destination_record(backup: Any) -> bool:
    """
    EN: Whether the backup comes from an early version that did not note where copies were sent. Newer records hold an
        object, which is empty when no destination received a copy.
    JA: 送信先を記録しなかった初期の版のバックアップかを返す。新しい記録はオブジェクトを持ち、どこにも届いていない場合は
        空のオブジェクトになる。
    """
    return str(getattr(backup, "remote_artifacts_json", "") or "[]").strip() == "[]"


def read_log(backup: Any) -> dict[str, Any]:
    try:
        log = json.loads(getattr(backup, "verification_log", "") or "{}")
    except (TypeError, ValueError):
        return {}
    return log if isinstance(log, dict) else {}


def update_log(backup: Any, **changes: Any) -> None:
    """
    EN: Change entries of the record's log. None removes an entry.
    JA: 記録のログの項目を書き換える。None を渡した項目は取り除く。
    """
    log = {**read_log(backup), **changes}
    backup.verification_log = json.dumps({k: v for k, v in log.items() if v is not None}, ensure_ascii=False)


def archive_file_name(backup: Any) -> str:
    """
    EN: Return the file name of the archive, which every destination uses as well.
    JA: アーカイブのファイル名を返す。どの保存先でも同じ名前を使う。
    """
    name = os.path.basename(str(getattr(backup, "path", "") or "").replace("\\", "/"))
    if name:
        return name
    fmt = str(getattr(backup, "format", "") or "zip")
    base = str(getattr(backup, "name", "") or "backup")
    name = base if base.endswith(f".{fmt}") else f"{base}.{fmt}"
    return f"{name}.enc" if getattr(backup, "is_encrypted", False) and not name.endswith(".enc") else name


def has_local_file(backup: Any) -> bool:
    path = str(getattr(backup, "path", "") or "")
    return getattr(backup, "local_state", LOCAL_KEPT) != LOCAL_NONE and bool(path) and os.path.isfile(path)


def failed_destinations(backup: Any) -> list[dict[str, str]]:
    return [
        {
            "name": str(entry.get("name") or ""),
            "storage_type": str(entry.get("storage_type") or ""),
            "detail": str(entry.get("detail") or ""),
        }
        for entry in read_log(backup).get("storage") or []
        if isinstance(entry, dict) and not entry.get("success")
    ]


__all__ = [
    "LOCAL_HELD",
    "LOCAL_KEPT",
    "LOCAL_NONE",
    "PURPOSE_PRE_RESTORE",
    "STATUS_CANCELLED",
    "STATUS_DONE",
    "STATUS_FAILED",
    "STATUS_RUNNING",
    "archive_file_name",
    "failed_destinations",
    "has_local_file",
    "lacks_destination_record",
    "parse_remote_artifacts",
    "read_log",
    "stored_copies",
    "update_log",
]
