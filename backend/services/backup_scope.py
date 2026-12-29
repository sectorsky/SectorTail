# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Per-server ownership rules for local backup paths and stored destination credentials.
JA: ローカルバックアップパスと保存済み接続資格情報に対する、サーバー単位の所有権ルール。
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from core.config import settings
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from services.path_safety import UnsafePathError, resolve_within, validate_local_backup_path

I18N_PATH_NOT_ALLOWED = "i18n:backup.error_local_path_not_allowed"

# EN: Snapshot staging holds files that are about to be archived, so it is never a valid destination.
# JA: ステージングはアーカイブ直前のファイルを保持するため、保存先としては認めない。
STAGING_DIR_NAME = ".staging"

# EN: Port assumed when the field is blank, so that filling in the default does not look like a new endpoint.
# JA: 空欄時に使われるポート。既定値を明記しただけで別の接続先とみなさないために用いる。
_DEFAULT_PORTS = {"ftp": "21", "ftps": "21", "sftp": "22", "smb": "445"}
_ENDPOINT_FIELDS = ("host", "server", "endpoint_url", "url", "base_url")


def _backup_root() -> Path:
    return Path(str(getattr(settings, "BACKUP_DIR", "") or "./backups").strip()).resolve()


def backup_area_owner(path: Path) -> str | None:
    """
    EN: Return the first directory name below BACKUP_DIR, which is the owning server ID, or None outside it.
    JA: BACKUP_DIR 直下の最初のディレクトリ名（所有サーバー ID）を返す。範囲外または直下自体の場合は None。
    """
    try:
        parts = path.relative_to(_backup_root()).parts
    except ValueError:
        return None
    return parts[0] if parts else None


def is_own_backup_area(path: Path, server_id: str) -> bool:
    """
    EN: Check whether a resolved path lies in BACKUP_DIR/<server_id> and outside the snapshot staging directory.
    JA: 解決済みパスが BACKUP_DIR/<server_id> 配下にあり、ステージング領域の外であるかを判定する。
    """
    try:
        own_root = resolve_within(_backup_root(), str(server_id))
        parts = path.relative_to(own_root).parts
    except ValueError:
        return False
    return own_root != _backup_root() and STAGING_DIR_NAME not in parts


async def ensure_not_foreign_area(db: AsyncSession, server_id: str, path: Path) -> None:
    """
    EN: Reject a resolved path inside the backup directory of another registered server, for every role.
    JA: 他の登録済みサーバーのバックアップ領域に入る解決済みパスを、ロールを問わず拒否する。
    """
    from models import MinecraftServer

    owner = backup_area_owner(path)
    if owner is None or owner == str(server_id):
        return
    # EN: Compare case-insensitively because Windows opens the same directory regardless of letter case.
    # JA: Windows では大文字小文字を問わず同じディレクトリが開くため、区別せずに比較する。
    ids = (await db.execute(select(MinecraftServer.id))).scalars().all()
    if owner.casefold() in {str(sid).casefold() for sid in ids if str(sid) != str(server_id)}:
        raise UnsafePathError(I18N_PATH_NOT_ALLOWED)


def local_target_path(target: dict[str, Any]) -> str:
    """
    EN: Return the raw root path a local target resolves to, or an empty string for other storage types.
    JA: local 種別の保存先が参照するルートパスを返す。それ以外の種別では空文字を返す。
    """
    if str(target.get("storage_type") or "") != "local":
        return ""
    credentials = target.get("credentials")
    fallback = credentials.get("path") if isinstance(credentials, dict) else ""
    return str(target.get("remote_path") or fallback or "").strip()


async def ensure_local_target_usable(db: AsyncSession, server_id: str, target: dict[str, Any]) -> None:
    """
    EN: Refuse to run any operation against a local target placed in another server's backup area.
    JA: 他サーバーのバックアップ領域に置かれた local 保存先に対する操作を拒否する。
    """
    raw = local_target_path(target)
    if raw:
        await ensure_not_foreign_area(db, server_id, validate_local_backup_path(raw))


def is_manual_upload(backup: Any) -> bool:
    """
    EN: Tell whether a backup record was registered from a user upload rather than created by SectorTail.
    JA: バックアップ記録が SectorTail の作成物ではなく、利用者のアップロードから登録されたものかを判定する。
    """
    try:
        log = json.loads(getattr(backup, "verification_log", "") or "{}")
    except (TypeError, ValueError):
        return False
    return isinstance(log, dict) and bool(log.get("manual_upload"))


def remote_delete_reference(backup: Any, target_id: str, extension: str) -> tuple[str, str]:
    """
    EN: Return (file_id, filename) identifying the remote copy of a backup, or empty strings when none is known.
        Uploads carry a user-chosen name and were never sent to a destination, so their name must not be used
        to guess a remote file.
    JA: バックアップの遠隔コピーを示す (ファイル ID, ファイル名) を返す。不明な場合は空文字を返す。
        アップロードされた記録は名前を利用者が決めており、保存先へ送られてもいないため、名前から推測しない。
    """
    from services.backup_records import parse_remote_artifacts

    artifact = parse_remote_artifacts(getattr(backup, "remote_artifacts_json", None)).get(target_id) or {}
    file_id = str(artifact.get("file_id") or artifact.get("location") or "")
    filename = str(artifact.get("remote_filename") or "")
    if not filename and not is_manual_upload(backup):
        filename = os.path.basename(getattr(backup, "path", "") or "")
        if not filename and getattr(backup, "name", ""):
            filename = f"{backup.name}.{extension}"
    return file_id, filename


def is_recorded_local_copy(backup: Any, target_id: str, path: Path) -> bool:
    """
    EN: Check that path is the exact local copy SectorTail recorded for this backup and target.
    JA: path が、このバックアップと保存先に対して SectorTail が記録したローカルコピーそのものかを確認する。
    """
    from services.backup_records import parse_remote_artifacts

    if backup is None:
        return False
    artifact = parse_remote_artifacts(getattr(backup, "remote_artifacts_json", None)).get(target_id) or {}
    recorded = str(artifact.get("file_id") or artifact.get("location") or "").removeprefix("file://")
    return bool(recorded) and Path(recorded).resolve() == path


async def is_trusted_archive(db: AsyncSession, server_id: str, sha256: str) -> bool:
    """
    EN: Check whether an archive hash matches a backup that SectorTail itself created for this server.
    JA: アーカイブのハッシュが、このサーバー向けに SectorTail 自身が作成したバックアップと一致するかを確認する。
    """
    from models import Backup

    if not sha256:
        return False
    stmt = select(Backup).where(
        Backup.server_id == server_id,
        Backup.checksum_sha256 == sha256,
        # EN: A held backup counts as failed only because no destination accepted it; its content was verified.
        # JA: 一時保管中のバックアップは、保存先に届かなかったため失敗扱いなだけで、内容は検証済みである。
        or_(Backup.status == "done", Backup.local_state == "held"),
    )
    return any(not is_manual_upload(row) for row in (await db.execute(stmt)).scalars().all())


def endpoint_identity(storage_type: str, credentials: dict[str, Any]) -> tuple[str, ...]:
    """
    EN: Return the values that decide which host receives the credentials.
    JA: 資格情報の送信先ホストを決める値の組を返す。
    """
    port = str(credentials.get("port") or _DEFAULT_PORTS.get(storage_type, "")).strip()
    fields = (str(credentials.get(key) or "").strip().rstrip("/").lower() for key in _ENDPOINT_FIELDS)
    return (storage_type, port, *fields)


__all__ = [
    "backup_area_owner",
    "endpoint_identity",
    "ensure_local_target_usable",
    "ensure_not_foreign_area",
    "is_manual_upload",
    "is_own_backup_area",
    "is_recorded_local_copy",
    "is_trusted_archive",
    "local_target_path",
    "remote_delete_reference",
]
