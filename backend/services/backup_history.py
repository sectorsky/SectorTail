# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Backup history service managing un-aggregated records, storage source discovery, and health checks.
JA: 非集約バックアップ履歴レコード、外部ストレージ先検出、および存在確認を管理する履歴サービス。
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select

from services.backup_existence import (
    ExistenceResult,
    check_source_existence,
    check_sources_existence,
)
from services.storage_service import StorageService

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 共通ヘルパ
# ---------------------------------------------------------------------------
def _ensure_utc_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.isoformat()


def _join_remote(root: str, name: str) -> str:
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


# ---------------------------------------------------------------------------
# Source ビルダ
# ---------------------------------------------------------------------------
def _local_source(item: Any) -> dict[str, Any] | None:
    """
    EN: Construct source descriptor dictionary for locally stored backup archive entity.
    JA: ローカルに保存されたバックアップ実体用のストレージソース記述子辞書を生成する。
    """
    path = getattr(item, "path", "") or ""
    if not path:
        return None
    exists = os.path.exists(path) and os.path.isfile(path)
    return {
        "kind": "local",
        "label": "Local",
        "storage_type": "local",
        "destination_id": None,
        "destination_name": "Local",
        "remote_path": path,
        "size_bytes": getattr(item, "size_bytes", 0) or 0,
        "available": True if exists else False,
        "unavailable_reason": None if exists else "missing",
    }


def _profile_destination_sources(
    profile_targets_raw: str | None,
    file_name: str,
    fmt: str,
    remote_artifacts_raw: str | None = None,
    *,
    is_encrypted: bool = False,
    local_path: str = "",
) -> list[dict[str, Any]]:
    """
    EN: Resolve remote external storage destinations configured on backup profile.
    JA: バックアッププロファイルに設定された外部保存先ストレージ候補一覧を解決する。
    """
    from services.backup_runtime import parse_remote_artifacts

    targets = StorageService.normalize_targets(profile_targets_raw)
    artifacts = parse_remote_artifacts(remote_artifacts_raw)
    sources: list[dict[str, Any]] = []
    archive_filename = file_name
    if fmt and not archive_filename.endswith(f".{fmt}"):
        archive_filename = f"{file_name}.{fmt}"
    if (is_encrypted or local_path.lower().endswith(".enc")) and archive_filename and not archive_filename.lower().endswith(".enc"):
        archive_filename = f"{archive_filename}.enc"
    for t in targets:
        if not isinstance(t, dict):
            continue
        if not t.get("is_enabled", True):
            continue
        storage_type = t.get("storage_type")
        if not storage_type:
            continue
        tid = str(t.get("id") or "")
        art = artifacts.get(tid) or {}
        effective_filename = str(art.get("remote_filename") or "") or archive_filename
        recorded_file_id = str(art.get("file_id") or "")
        remote_root = t.get("remote_path", "") or t.get("root_path_or_id", "")
        if storage_type in {"google_drive", "onedrive"}:
            remote_path = recorded_file_id or _join_remote(
                remote_root or ("root" if storage_type == "google_drive" else ""),
                effective_filename,
            )
        else:
            remote_path = _join_remote(remote_root, effective_filename)
        src_entry: dict[str, Any] = {
            "kind": "destination",
            "label": t.get("name") or storage_type,
            "storage_type": storage_type,
            "destination_id": tid,
            "destination_name": t.get("name") or storage_type,
            "remote_root": remote_root,
            "remote_filename": effective_filename,
            "remote_path": remote_path,
            "available": None,
            "unavailable_reason": None,
            "_destination": {
                "storage_type": storage_type,
                "credentials": dict(t.get("credentials") or {}),
                "remote_path": remote_root,
            },
        }
        if recorded_file_id:
            src_entry["remote_file_id"] = recorded_file_id
        sources.append(src_entry)
    return sources


# ---------------------------------------------------------------------------
# 履歴一覧
# ---------------------------------------------------------------------------
def _build_entry(item: Any, profile_targets_raw: str | None) -> dict[str, Any]:
    """
    EN: Assemble single UI backup card entry from Backup ORM entity with attached storage sources.
    JA: ストレージソース群を紐付け、Backup ORM エンティティから単一の UI バックアップカードを生成する。
    """
    from services.backup_runtime import is_fernet_encrypted_file

    local_path = getattr(item, "path", "") or ""
    encrypted = bool(getattr(item, "is_encrypted", False) or is_fernet_encrypted_file(local_path))
    sources: list[dict[str, Any]] = []
    local_src = _local_source(item)
    if local_src:
        sources.append(local_src)
    sources.extend(
        _profile_destination_sources(
            profile_targets_raw,
            item.name or "",
            item.format or "",
            getattr(item, "remote_artifacts_json", None),
            is_encrypted=encrypted,
            local_path=local_path,
        )
    )
    return {
        "id": item.id,
        "name": item.name,
        "path": item.path,
        "size_bytes": item.size_bytes,
        "created_at": _ensure_utc_iso(item.created_at),
        "status": item.status,
        "profile_id": item.profile_id,
        "profile_name": item.profile_name,
        "format": item.format,
        "checksum_md5": item.checksum_md5,
        "checksum_sha256": item.checksum_sha256,
        "checksum_verified": item.checksum_verified,
        "is_encrypted": encrypted,
        "sources": sources,
    }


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
    from models import Backup, BackupProfile

    result = await db.execute(select(Backup).where(Backup.server_id == server_id).order_by(Backup.created_at.desc()))
    backups = result.scalars().all()

    profile_result = await db.execute(select(BackupProfile).where(BackupProfile.server_id == server_id))
    profiles = {p.id: p for p in profile_result.scalars().all()}

    entries: list[dict[str, Any]] = []
    for item in backups:
        profile = profiles.get(item.profile_id) if item.profile_id else None
        targets_raw = getattr(profile, "storage_targets", "[]") if profile else "[]"
        entries.append(_build_entry(item, targets_raw))

    if check_existence:
        all_sources_to_check: list[tuple[int, int, dict[str, Any]]] = []
        for ei, entry in enumerate(entries):
            for si, src in enumerate(entry["sources"]):
                if src.get("kind") == "local":
                    continue
                all_sources_to_check.append((ei, si, src))

        if all_sources_to_check:
            payloads = [s for _, _, s in all_sources_to_check]
            for src_payload in payloads:
                dest = src_payload.get("_destination")
                if isinstance(dest, dict):
                    await StorageService.ensure_oauth_credentials(dest, db=db, refresh_if_expired=True)
            try:
                results = await check_sources_existence(payloads)
            except Exception as exc:  # noqa: BLE001
                logger.warning("bulk existence check failed: %s", exc)
                results = [ExistenceResult(None, "network_error") for _ in payloads]
            for (ei, si, _), res in zip(all_sources_to_check, results):  # noqa: B905
                _apply_existence(entries[ei]["sources"][si], res)

    for entry in entries:
        entry["sources"] = [_strip_internal_fields(s) for s in entry["sources"]]
        entry["storage_types"] = sorted({s.get("storage_type") for s in entry["sources"] if s.get("storage_type")})
    return entries


# ---------------------------------------------------------------------------
# 1 source の再チェック (リストアモーダル用)
# ---------------------------------------------------------------------------
def resolve_destination_source(
    profile_targets_raw: str | None,
    backup_local_path: str | None,
    backup_name: str,
    backup_format: str,
    source: dict[str, Any],
) -> tuple[dict[str, Any], str, str] | None:
    """
    EN: Resolve a destination source into (target, remote_path, archive_filename), or None if the target is unknown.
    JA: 保存先ソースを (保存先, リモートパス, アーカイブ名) に解決する。保存先が存在しない場合は None を返す。
    """
    targets = StorageService.normalize_targets(profile_targets_raw)
    target_id = (source or {}).get("destination_id") or (source or {}).get("target_id")
    target = next((t for t in targets if str(t.get("id")) == str(target_id)), None)
    if target is None:
        return None
    archive_filename = str((source or {}).get("remote_filename") or "") or (backup_name or "")
    if archive_filename == (backup_name or ""):
        if backup_format and archive_filename and not archive_filename.endswith(f".{backup_format}"):
            archive_filename = f"{archive_filename}.{backup_format}"
        if backup_local_path and backup_local_path.lower().endswith(".enc") and not archive_filename.lower().endswith(".enc"):
            archive_filename = f"{archive_filename}.enc"
    remote_root = target.get("remote_path", "") or target.get("root_path_or_id", "")
    remote_path = (
        str(source.get("remote_path"))
        if target.get("storage_type") in {"google_drive", "onedrive"} and source.get("remote_path")
        else _join_remote(remote_root, archive_filename)
    )
    return target, remote_path, archive_filename


async def refresh_source_existence(
    profile_targets_raw: str | None,
    backup_local_path: str | None,
    backup_name: str,
    backup_format: str,
    source: dict[str, Any],
) -> dict[str, Any]:
    """
    EN: Re-verify physical existence for single storage source of target backup entry.
    JA: 対象バックアップエントリの特定ストレージソースに対して実在チェックを再実行する。
    """
    kind = (source or {}).get("kind") or "local"
    if kind == "local":
        path = (source or {}).get("remote_path") or backup_local_path or ""
        res = await check_source_existence({"kind": "local", "remote_path": path})
        return {
            "available": res.available,
            "unavailable_reason": res.reason,
            "size_bytes": res.size_bytes,
        }

    resolved = resolve_destination_source(profile_targets_raw, backup_local_path, backup_name, backup_format, source)
    if resolved is None:
        return {"available": False, "unavailable_reason": "missing", "size_bytes": None}
    target, remote_path, archive_filename = resolved
    storage_type = target.get("storage_type")
    remote_root = target.get("remote_path", "") or target.get("root_path_or_id", "")

    payload: dict[str, Any] = {
        "kind": "destination",
        "storage_type": storage_type,
        "remote_root": remote_root,
        "remote_filename": archive_filename,
        "remote_path": remote_path,
        "remote_file_id": (source or {}).get("remote_file_id") or "",
        "_destination": {
            "storage_type": storage_type,
            "credentials": dict(target.get("credentials") or {}),
            "remote_path": remote_root,
        },
    }
    await StorageService.ensure_oauth_credentials(payload["_destination"], refresh_if_expired=True)
    res = await check_source_existence(payload)
    return {
        "available": res.available,
        "unavailable_reason": res.reason,
        "size_bytes": res.size_bytes,
    }


__all__ = [
    "list_backups",
    "refresh_source_existence",
    "resolve_destination_source",
]
