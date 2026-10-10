"""
バックアップ履歴・リストア候補生成サービス。

==============================================================================
今回 (バックアップ履歴の上書き・重複表示問題) の主要修正点
==============================================================================

旧 ``backup_service.list_backups`` は、 ``checksum_sha256`` (空ならば
``profile_id + name + format``) をキーに「同じバックアップが複数の保存先に
存在する場合に履歴行を集約する」ロジックを持っていた。

しかし、現在の実装では:

  * 1 回のバックアップ実行 = 1 行 ``Backup`` レコード
  * ``profile.storage_targets`` で構成された外部保存先は、
    ``Backup`` レコードと **同じ row** に対する候補として
    ``_profile_destination_sources()`` で都度生成される

という設計のため、「複数の保存先がある場合に履歴 row が複数発生する」
ケースは存在しない。にもかかわらず ``_aggregate_key`` で集約していたため、
checksum が偶然一致した (あるいは将来空欄のまま記録された) 場合に、
新規 row が既存カードへ **マージ** され、最新カードが上書きされたように
見える + リストア候補に複数バックアップ実体が混在する不具合が出ていた。

修正: 集約をやめ、各 ``Backup`` row を 1 つの履歴カードとして必ず返す。
``Backup.id`` がそのカードの安定キーとなり、React の key にも使える。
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
    """UI に返す前に、内部用 (credentials 同梱) フィールドを落とす。"""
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
    """ローカル保存実体 1 件分を 1 source として生成する。

    実体がなくても UI に「削除済み」を伝えるため source 自体は返す。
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
) -> list[dict[str, Any]]:
    """``BackupProfile.storage_targets`` から外部保存先候補を生成する。

    ``available`` の初期値は ``None`` (未確認)。 ``check_existence`` 段階で
    並列に書き換える。
    """
    targets = StorageService.normalize_targets(profile_targets_raw)
    sources: list[dict[str, Any]] = []
    archive_filename = file_name
    if fmt and not archive_filename.endswith(f".{fmt}"):
        archive_filename = f"{file_name}.{fmt}"
    for t in targets:
        if not isinstance(t, dict):
            continue
        if not t.get("is_enabled", True):
            continue
        storage_type = t.get("storage_type")
        if not storage_type:
            continue
        remote_root = t.get("remote_path", "") or t.get("root_path_or_id", "")
        sources.append(
            {
                "kind": "destination",
                "label": t.get("name") or storage_type,
                "storage_type": storage_type,
                "destination_id": t.get("id"),
                "destination_name": t.get("name") or storage_type,
                "remote_root": remote_root,
                "remote_filename": archive_filename,
                "remote_path": (
                    _join_remote(remote_root, archive_filename)
                    if storage_type not in {"google_drive", "onedrive"}
                    else remote_root
                ),
                "available": None,
                "unavailable_reason": None,
                "_destination": {
                    "storage_type": storage_type,
                    "credentials": dict(t.get("credentials") or {}),
                    "remote_path": remote_root,
                },
            }
        )
    return sources


# ---------------------------------------------------------------------------
# 履歴一覧
# ---------------------------------------------------------------------------
def _build_entry(item: Any, profile_targets_raw: str | None) -> dict[str, Any]:
    """1 ``Backup`` row → 1 履歴エントリ (UI カード相当)。"""
    sources: list[dict[str, Any]] = []
    local_src = _local_source(item)
    if local_src:
        sources.append(local_src)
    sources.extend(
        _profile_destination_sources(
            profile_targets_raw,
            item.name or "",
            item.format or "",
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
        "sources": sources,
    }


async def list_backups(
    db,
    server_id: str,
    *,
    check_existence: bool = False,
) -> list[dict[str, Any]]:
    """バックアップ履歴を **集約せず 1 row = 1 カード** で返す。

    ``check_existence=True`` 時は外部保存先の実存チェックも並列実行する。
    並びは ``created_at DESC`` (最新が一番上)。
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
async def refresh_source_existence(
    profile_targets_raw: str | None,
    backup_local_path: str | None,
    backup_name: str,
    backup_format: str,
    source: dict[str, Any],
) -> dict[str, Any]:
    """1 件の source の存在チェックを再実行する。"""
    kind = (source or {}).get("kind") or "local"
    if kind == "local":
        path = (source or {}).get("remote_path") or backup_local_path or ""
        res = await check_source_existence({"kind": "local", "remote_path": path})
        return {
            "available": res.available,
            "unavailable_reason": res.reason,
            "size_bytes": res.size_bytes,
        }

    targets = StorageService.normalize_targets(profile_targets_raw)
    target_id = (source or {}).get("destination_id")
    target = next((t for t in targets if str(t.get("id")) == str(target_id)), None)
    if target is None:
        return {"available": False, "unavailable_reason": "missing", "size_bytes": None}

    storage_type = target.get("storage_type")
    archive_filename = backup_name or ""
    if backup_format and archive_filename and not archive_filename.endswith(f".{backup_format}"):
        archive_filename = f"{archive_filename}.{backup_format}"
    remote_root = target.get("remote_path", "") or target.get("root_path_or_id", "")
    remote_path = (
        source.get("remote_path")
        if storage_type in {"google_drive", "onedrive"} and source.get("remote_path")
        else _join_remote(remote_root, archive_filename)
    )

    payload = {
        "kind": "destination",
        "storage_type": storage_type,
        "remote_root": remote_root,
        "remote_filename": archive_filename,
        "remote_path": remote_path,
        "_destination": {
            "storage_type": storage_type,
            "credentials": dict(target.get("credentials") or {}),
            "remote_path": remote_root,
        },
    }
    res = await check_source_existence(payload)
    return {
        "available": res.available,
        "unavailable_reason": res.reason,
        "size_bytes": res.size_bytes,
    }


__all__ = [
    "list_backups",
    "refresh_source_existence",
]
