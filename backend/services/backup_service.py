"""
バックアップ履歴 / リストア用の集約サービス。

不具合 ② (今回): 同一バックアップが複数の保存先に存在する場合でも、
  履歴リスト上は重複表示しないこと、ただしそれぞれの保存先がどこなのかを
  バックアップ単位で UI が確認できる必要がある。

実装方針:
  - DB 上は従来どおり Backup 1 行 = 1 ジョブ (= 1 ファイル名 / checksum 単位)
    で持つ。
  - 同一プロファイル + 同一ファイル名 + 同一サイズ (もしくは sha256 が一致)
    で重複しているローカル行は集約し、`sources` フィールドにまとめる。
  - 各 BackupProfile.storage_targets で構成された外部保存先 (S3 / GDrive 等)
    を仮想的な「source」として履歴各行に追加する。
    これは「実際に外部にアップロードされたかどうか」までは DB 上の情報からは
    厳密に保証できないため、UI 上ではあくまで「設定された保存先候補」として
    扱い、リストア時のソース選択に使う。
  - ただし「ローカル元」だけは os.path.exists() で実存確認する。
"""
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select

from services.backup_destinations import parse_targets_raw
from services.backup_restore import (
    check_server_running,
    preview_backup,
    restore_backup,
)
from services.backup_runtime import cleanup_old_backups, execute_profile_backup
from services.storage_service import StorageService

logger = logging.getLogger(__name__)


def _ensure_utc_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.isoformat()


def _aggregate_key(item: Any) -> str:
    """
    重複判定キー。
      - sha256 が取れていれば sha256 を最優先 (= 同一バイト列)
      - 取れていなければ profile_id + 名前 (= 同じプロファイルで同名なら同一とみなす)
    """
    sha256 = (getattr(item, "checksum_sha256", "") or "").strip().lower()
    if sha256:
        return f"sha256:{sha256}"
    profile = getattr(item, "profile_id", None) or "noprof"
    return f"name:{profile}:{getattr(item, 'name', '') or ''}:{getattr(item, 'format', '') or ''}"


def _local_source(item: Any) -> dict[str, Any] | None:
    """ローカルファイルが実存していれば 1 件の source として返す。"""
    path = getattr(item, "path", "") or ""
    if path and os.path.exists(path):
        return {
            "kind": "local",
            "label": "Local",
            "storage_type": "local",
            "destination_id": None,
            "destination_name": "Local",
            "remote_path": path,
            "size_bytes": getattr(item, "size_bytes", 0) or 0,
            "available": True,
        }
    return None


def _profile_destination_sources(profile_targets_raw: str | None, file_name: str, fmt: str) -> list[dict[str, Any]]:
    """
    BackupProfile.storage_targets で設定された外部保存先 1 件 1 件を、
    リストア候補ソースとして列挙する。
    """
    targets = parse_targets_raw(profile_targets_raw)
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
        # remote_path はファイル名を含めずに「保存ルート」のことを指す。
        # 取得時 (download) はこのルート + ファイル名で組み立てる必要があるため、
        # 候補としてはルートとファイル名を分けて持っておく。
        sources.append({
            "kind": "destination",
            "label": t.get("name") or storage_type,
            "storage_type": storage_type,
            "destination_id": t.get("id"),
            "destination_name": t.get("name") or storage_type,
            "remote_root": t.get("remote_path", "") or t.get("root_path_or_id", ""),
            "remote_filename": archive_filename,
            # available は「実在するかは取得時にしか分からない」ため None。
            # UI は available=null を「未確認」として表示する。
            "available": None,
        })
    return sources


async def list_backups(db, server_id: str) -> list[dict[str, Any]]:
    """
    バックアップ履歴を集約して返す。

    各エントリ:
      {
        "id": ..., "name": ..., "path": ..., "size_bytes": ...,
        "created_at": ..., "status": ..., "profile_id": ..., "profile_name": ...,
        "format": ...,
        "checksum_md5": ..., "checksum_sha256": ..., "checksum_verified": ...,
        "sources": [
          {"kind":"local","storage_type":"local","destination_name":"Local",...},
          {"kind":"destination","storage_type":"google_drive","destination_id":"<uuid>",
           "destination_name":"Drive 本番","remote_root":"<id>","remote_filename":"<name>.zip"},
          ...
        ],
        "storage_types": ["local","google_drive",...]   # 履歴フィルタ用
      }
    """
    from models import Backup, BackupProfile

    result = await db.execute(
        select(Backup).where(Backup.server_id == server_id).order_by(Backup.created_at.desc())
    )
    backups = result.scalars().all()

    # プロファイル ID → storage_targets のマップを 1 度だけ引く
    profile_result = await db.execute(
        select(BackupProfile).where(BackupProfile.server_id == server_id)
    )
    profiles = {p.id: p for p in profile_result.scalars().all()}

    aggregated: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for item in backups:
        key = _aggregate_key(item)
        profile = profiles.get(item.profile_id) if item.profile_id else None
        local_src = _local_source(item)
        dest_sources = _profile_destination_sources(
            getattr(profile, "storage_targets", "[]") if profile else "[]",
            item.name or "",
            item.format or "",
        ) if profile else []

        if key in aggregated:
            entry = aggregated[key]
            existing_src_keys = {
                (s.get("kind"), s.get("destination_id"), s.get("remote_path")) for s in entry["sources"]
            }
            for s in [local_src, *dest_sources]:
                if not s:
                    continue
                k = (s.get("kind"), s.get("destination_id"), s.get("remote_path"))
                if k not in existing_src_keys:
                    entry["sources"].append(s)
                    existing_src_keys.add(k)
            # ステータス: success > done > running > その他 を優先
            entry["status"] = entry.get("status") or item.status
        else:
            sources: list[dict[str, Any]] = []
            if local_src:
                sources.append(local_src)
            sources.extend(dest_sources)
            aggregated[key] = {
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
            order.append(key)

    # storage_types フィルタ用キーを最後に追加
    out: list[dict[str, Any]] = []
    for key in order:
        entry = aggregated[key]
        entry["storage_types"] = sorted({s.get("storage_type") for s in entry["sources"] if s.get("storage_type")})
        out.append(entry)
    return out


async def delete_backup(db, backup_path: str) -> bool:
    from models import Backup

    result = await db.execute(select(Backup).where(Backup.path == backup_path))
    backup = result.scalar_one_or_none()
    try:
        if os.path.exists(backup_path):
            os.remove(backup_path)
        if backup:
            await db.delete(backup)
            await db.commit()
        return True
    except Exception as exc:
        logger.error("Delete backup error: %s", exc)
        return False


__all__ = [
    "check_server_running",
    "cleanup_old_backups",
    "delete_backup",
    "execute_profile_backup",
    "list_backups",
    "preview_backup",
    "restore_backup",
]
