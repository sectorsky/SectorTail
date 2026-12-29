# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Backup history: one entry per backup with every place it is stored, and lookups of a single place.
JA: バックアップの履歴。1 件ごとに、保存されているすべての場所を示す。特定の 1 か所を調べる処理も提供する。
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.backup_connections import find_connection, save_refreshed_tokens
from services.backup_existence import ExistenceResult, check_source_existence, check_sources_existence
from services.backup_fetch import ArchiveSource
from services.backup_records import (
    LOCAL_HELD,
    LOCAL_KEPT,
    LOCAL_NONE,
    STATUS_RUNNING,
    archive_file_name,
    failed_destinations,
    lacks_destination_record,
    read_log,
    stored_copies,
)
from services.backup_scope import is_manual_upload
from services.storage_service import StorageService

logger = logging.getLogger(__name__)

_ID_BASED = {"google_drive", "onedrive"}


def _ensure_utc_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.isoformat()


def join_remote(root: str, name: str) -> str:
    root = (root or "").rstrip("/\\")
    name = (name or "").lstrip("/\\")
    if not root:
        return name
    if not name:
        return root
    return f"{root}/{name}"


def _strip_internal_fields(source: dict[str, Any]) -> dict[str, Any]:
    """
    EN: Remove sensitive credential and internal connection fields prior to returning API responses.
    JA: API レスポンス返却前に、認証情報や内部接続用フィールドを安全に除去する。
    """
    return {k: v for k, v in source.items() if not k.startswith("_")}


def _apply_existence(source: dict[str, Any], result: ExistenceResult) -> dict[str, Any]:
    source["available"] = result.available
    source["unavailable_reason"] = result.reason
    if result.size_bytes is not None and not source.get("size_bytes"):
        source["size_bytes"] = int(result.size_bytes)
    return source


def _local_source(item: Any) -> dict[str, Any] | None:
    """
    EN: Describe the local archive, or return None when the backup never had one or it was removed after sending.
    JA: ローカルのアーカイブを表す。もともとないか、送信後に消した場合は None を返す。
    """
    path = getattr(item, "path", "") or ""
    if not path or item.local_state == LOCAL_NONE:
        return None
    exists = os.path.isfile(path)
    return {
        "kind": "local",
        "label": "Local",
        "storage_type": "local",
        "destination_id": None,
        "destination_name": "Local",
        "remote_path": path,
        "size_bytes": getattr(item, "size_bytes", 0) or 0,
        "available": exists,
        "unavailable_reason": None if exists else "missing",
    }


def _remote_location(target: dict[str, Any], copy: dict[str, Any], name: str) -> str:
    """
    EN: Return where the adapter finds the file: the place recorded when it was sent, else the configured folder.
    JA: アダプタがファイルを見つけられる場所を返す。送信時の記録を優先し、ない場合は設定中のフォルダから求める。
    """
    recorded = str(copy.get("file_id") or "")
    if recorded:
        return recorded
    root = str(target.get("remote_path") or target.get("root_path_or_id") or "")
    return join_remote(root or ("root" if target.get("storage_type") == "google_drive" else ""), name)


def _destination_source(target: dict[str, Any], copy: dict[str, Any], name: str, size: int) -> dict[str, Any]:
    storage_type = str(target.get("storage_type") or "")
    name = str(copy.get("remote_filename") or "") or name
    root = str(target.get("remote_path") or target.get("root_path_or_id") or "")
    shown_root = str(target.get("root_display_path") or "") if storage_type in _ID_BASED else root
    entry: dict[str, Any] = {
        "kind": "destination",
        "label": target.get("name") or storage_type,
        "storage_type": storage_type,
        "destination_id": str(target.get("id") or ""),
        "destination_name": target.get("name") or storage_type,
        "remote_root": root,
        "remote_filename": name,
        "remote_path": _remote_location(target, copy, name),
        "display_path": join_remote(shown_root, name),
        "size_bytes": size,
        "available": None,
        "unavailable_reason": None,
        "_destination": target,
    }
    if copy.get("file_id"):
        entry["remote_file_id"] = str(copy["file_id"])
    return entry


def _disconnected_source(target_id: str, copy: dict[str, Any], name: str) -> dict[str, Any]:
    """
    EN: Describe a copy whose connection was deleted on purpose, so the user understands why it cannot be reached.
    JA: 接続情報を意図的に消したコピーを表す。取り出せない理由を利用者に伝えるために残す。
    """
    storage_type = str(copy.get("storage_type") or "")
    return {
        "kind": "destination",
        "label": storage_type,
        "storage_type": storage_type,
        "destination_id": target_id,
        "destination_name": storage_type,
        "remote_filename": str(copy.get("remote_filename") or "") or name,
        "remote_path": "",
        "display_path": str(copy.get("remote_filename") or "") or name,
        "available": False,
        "unavailable_reason": "disconnected",
    }


def _build_entry(item: Any, connections: dict[str, dict[str, Any]], own_targets: list[dict[str, Any]]) -> dict[str, Any]:
    from services.backup_runtime import is_fernet_encrypted_file

    name = archive_file_name(item)
    size = int(item.size_bytes or 0)
    copies = stored_copies(item)
    sources = [source for source in [_local_source(item)] if source]
    if lacks_destination_record(item):
        # EN: Early versions did not note where copies went, so offer every place of the profile for checking.
        # JA: 初期の版は送信先を記録していないため、設定中のすべての保存先を候補として示し、有無を確認できるようにする。
        if not is_manual_upload(item):
            sources += [_destination_source(t, {}, name, 0) for t in own_targets if t.get("is_enabled", True)]
    else:
        for target_id, copy in copies.items():
            if target_id in connections:
                sources.append(_destination_source(connections[target_id], copy, name, size))
            elif item.local_state != LOCAL_KEPT:
                sources.append(_disconnected_source(target_id, copy, name))
    log = read_log(item)
    return {
        "id": item.id,
        "name": item.name,
        "path": item.path,
        "size_bytes": size,
        "created_at": _ensure_utc_iso(item.created_at),
        "status": item.status,
        "profile_id": item.profile_id,
        "profile_name": item.profile_name,
        "format": item.format,
        "checksum_md5": item.checksum_md5,
        "checksum_sha256": item.checksum_sha256,
        "checksum_verified": item.checksum_verified,
        "is_encrypted": bool(item.is_encrypted or is_fernet_encrypted_file(item.path or "")),
        "local_state": item.local_state,
        "is_held": item.local_state == LOCAL_HELD and item.status != STATUS_RUNNING,
        "purpose": item.purpose or ("pre_restore" if log.get("pre_restore_safety") else ""),
        "failed_destinations": failed_destinations(item),
        "delete_pending": [str(entry) for entry in log.get("delete_pending") or []],
        "sources": sources,
    }


async def _load_connections(db: AsyncSession, server_id: str) -> tuple[dict[str, dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """
    EN: Return every known connection of the server by ID, and the destinations of each profile.
    JA: サーバーの既知の接続情報（ID ごと）と、設定ごとの保存先を返す。
    """
    from models import BackupProfile, RetainedBackupConnection

    connections: dict[str, dict[str, Any]] = {}
    kept = await db.execute(select(RetainedBackupConnection).where(RetainedBackupConnection.server_id == server_id))
    for row in kept.scalars():
        connections.update({str(target["id"]): target for target in StorageService.normalize_targets(row.target_json)})
    by_profile: dict[str, list[dict[str, Any]]] = {}
    profiles = await db.execute(select(BackupProfile).where(BackupProfile.server_id == server_id))
    for profile in profiles.scalars():
        by_profile[profile.id] = StorageService.normalize_targets(profile.storage_targets)
        connections.update({str(target["id"]): target for target in by_profile[profile.id]})
    return connections, by_profile


async def list_backups(
    db,
    server_id: str,
    *,
    check_existence: bool = False,
) -> list[dict[str, Any]]:
    """
    EN: Retrieve list of backup history entries in descending order without row aggregation.
    JA: レコード集約を行わず、作成日時降順でバックアップ履歴エントリ一覧を取得する。
    """
    from models import Backup

    result = await db.execute(select(Backup).where(Backup.server_id == server_id).order_by(Backup.created_at.desc()))
    connections, by_profile = await _load_connections(db, server_id)
    entries = [_build_entry(item, connections, by_profile.get(item.profile_id or "", [])) for item in result.scalars()]

    if check_existence:
        remote = [s for entry in entries for s in entry["sources"] if s.get("_destination")]
        used = {str(source["destination_id"]): source["_destination"] for source in remote}
        for target in used.values():
            await StorageService.ensure_oauth_credentials(target, db=db, refresh_if_expired=True)
        for source, found in zip(remote, await check_sources_existence(remote), strict=True):
            _apply_existence(source, found)
        await save_refreshed_tokens(db, server_id, used.values())

    for entry in entries:
        entry["sources"] = [_strip_internal_fields(s) for s in entry["sources"]]
        entry["storage_types"] = sorted({s.get("storage_type") for s in entry["sources"] if s.get("storage_type")})
    return entries


async def resolve_archive(
    db: AsyncSession, server_id: str, backup: Any, target_id: str, *, file_name: str = "", location: str = ""
) -> ArchiveSource | None:
    """
    EN: Return the copy of a backup at a destination, or None when the connection is unknown. The recorded place wins;
        file_name and location describe archives that no record covers.
    JA: 保存先にあるバックアップのコピーを返す。接続情報が見つからない場合は None を返す。記録された場所を優先し、
        file_name と location は記録のないアーカイブを指定するために使う。
    """
    target = await find_connection(db, server_id, target_id, getattr(backup, "profile_id", None))
    if target is None:
        return None
    # EN: Only a folder may be addressed by path; elsewhere the request cannot choose which file is read.
    # JA: パスで指定できるのはフォルダの保存先だけとし、それ以外では、どのファイルを読むかをリクエストに委ねない。
    location = location if target.get("storage_type") == "local" else ""
    copy = stored_copies(backup).get(target_id) or {}
    recorded = bool(copy) and not (location and location != copy.get("file_id"))
    name = str(copy.get("remote_filename") or "") if recorded else os.path.basename(file_name.replace("\\", "/"))
    name = name or (archive_file_name(backup) if backup is not None else "") or os.path.basename(location)
    file_id = str(copy.get("file_id") or "") if recorded else location
    return ArchiveSource(
        name=name,
        target=target,
        file_id=file_id,
        sha256=str(getattr(backup, "checksum_sha256", "") or "") if recorded else "",
        size=int(getattr(backup, "size_bytes", 0) or 0) if recorded else 0,
        backup_id=str(getattr(backup, "id", "") or ""),
    )


async def check_copy(db: AsyncSession, server_id: str, source: ArchiveSource) -> dict[str, Any]:
    """
    EN: Check whether the archive still exists at its destination.
    JA: アーカイブが保存先に今もあるかを確認する。
    """
    assert source.target is not None
    await StorageService.ensure_oauth_credentials(source.target, db=db, refresh_if_expired=True)
    root = str(source.target.get("remote_path") or source.target.get("root_path_or_id") or "")
    found = await check_source_existence(
        {
            "kind": "destination",
            "storage_type": source.target.get("storage_type"),
            "remote_root": root,
            "remote_filename": source.name,
            "remote_path": _remote_location(source.target, {"file_id": source.file_id}, source.name),
            "remote_file_id": source.file_id,
            "_destination": source.target,
        }
    )
    await save_refreshed_tokens(db, server_id, [source.target])
    return {"available": found.available, "unavailable_reason": found.reason, "size_bytes": found.size_bytes}


__all__ = ["check_copy", "join_remote", "list_backups", "resolve_archive"]
