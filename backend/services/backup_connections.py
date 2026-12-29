# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Finds the connection a stored backup was sent through, and keeps connections that settings no longer use for as
    long as some backup exists only there.
JA: 保存済みバックアップを送ったときの接続情報を探す。設定から外れた接続情報も、そこにしかないバックアップがある間は
    保持する。
"""

from __future__ import annotations

import json
import uuid
from collections import defaultdict
from collections.abc import Iterable
from datetime import timezone
from typing import Any

from core.logging import get_logger
from models import Backup, BackupProfile, RetainedBackupConnection
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from services.backup_records import LOCAL_KEPT, stored_copies
from services.backup_scope import endpoint_identity
from services.storage_service import StorageService

logger = get_logger("tasks.backup")

_LOCATION_FIELDS = ("bucket", "share")


def connection_identity(target: dict[str, Any]) -> tuple[str, ...]:
    """
    EN: Return what decides where files end up. Another folder on the same service does not count, because every
        backup records its own full location.
    JA: ファイルの保存先を決める値を返す。同じサービス内の別フォルダは区別しない。バックアップごとに完全な場所を
        記録しているためである。
    """
    credentials = target.get("credentials") or {}
    extra = (str(credentials.get(name) or "").strip().lower() for name in _LOCATION_FIELDS)
    return (*endpoint_identity(str(target.get("storage_type") or ""), credentials), *extra)


async def dependents_by_target(db: AsyncSession, server_id: str, *, include_leftovers: bool = False) -> dict[str, set[str]]:
    """
    EN: Return, per destination, the IDs of backups that have no local copy and would become unreachable without it.
        Unfinished uploads that still have to be removed there can be included.
    JA: 保存先ごとに、ローカルにコピーがなく、その接続情報がないと取り出せなくなるバックアップの ID を返す。まだ消せて
        いない書きかけの送信も含められる。
    """
    found: dict[str, set[str]] = defaultdict(set)
    rows = await db.execute(select(Backup).where(Backup.server_id == server_id))
    for backup in rows.scalars():
        ids = set(stored_copies(backup)) if backup.local_state != LOCAL_KEPT else set()
        if include_leftovers and backup.leftovers_json:
            ids |= set(json.loads(backup.leftovers_json))
        for target_id in ids:
            found[target_id].add(backup.id)
    return found


async def count_dependents(
    db: AsyncSession, server_id: str, target_ids: Iterable[str], *, include_leftovers: bool = False
) -> dict[str, int]:
    found = await dependents_by_target(db, server_id, include_leftovers=include_leftovers)
    return {target_id: len(found[target_id]) for target_id in map(str, target_ids) if target_id in found}


async def retain(db: AsyncSession, server_id: str, targets: Iterable[dict[str, Any]]) -> int:
    """
    EN: Keep the connections among targets that some backup depends on. Returns how many were kept.
    JA: targets のうち、依存するバックアップがある接続情報を保持する。保持した件数を返す。
    """
    by_id = {str(target.get("id") or ""): target for target in targets}
    kept = 0
    for target_id in await count_dependents(db, server_id, by_id, include_leftovers=True):
        await db.merge(_retained_row(server_id, target_id, by_id[target_id]))
        kept += 1
    return kept


def _retained_row(server_id: str, row_id: str, target: dict[str, Any]) -> RetainedBackupConnection:
    return RetainedBackupConnection(
        id=row_id,
        server_id=server_id,
        name=str(target.get("name") or "")[:128],
        storage_type=str(target.get("storage_type") or ""),
        target_json=StorageService.to_storage_json([{**target, "id": row_id}]),
    )


async def retain_replaced(
    db: AsyncSession, server_id: str, previous: list[dict[str, Any]], current: list[dict[str, Any]]
) -> int:
    """
    EN: Keep connections that an edit removed or pointed at another place. An edited one keeps its ID for new backups,
        so the old backups are moved to a new ID.
    JA: 設定の編集で外れた接続情報と、別の場所を指すようになった接続情報を保持する。編集後のものは新しいバックアップで
        同じ ID を使い続けるため、以前のバックアップを新しい ID に付け替える。
    """
    now = {str(target.get("id") or ""): target for target in current}
    kept = await retain(db, server_id, [old for old in previous if str(old.get("id") or "") not in now])
    moved = {
        str(old["id"]): old
        for old in previous
        if str(old.get("id") or "") in now and connection_identity(old) != connection_identity(now[str(old["id"])])
    }
    for target_id in await count_dependents(db, server_id, moved, include_leftovers=True):
        new_id = f"kept-{uuid.uuid4().hex[:12]}"
        db.add(_retained_row(server_id, new_id, moved[target_id]))
        rows = await db.execute(select(Backup).where(Backup.server_id == server_id))
        for backup in rows.scalars():
            copies = stored_copies(backup)
            if target_id in copies:
                copies[new_id] = copies.pop(target_id)
                backup.remote_artifacts_json = json.dumps(copies, ensure_ascii=False)
            leftovers = json.loads(backup.leftovers_json or "{}")
            if target_id in leftovers:
                leftovers[new_id] = leftovers.pop(target_id)
                backup.leftovers_json = json.dumps(leftovers, ensure_ascii=False)
        kept += 1
    return kept


async def find_connection(
    db: AsyncSession, server_id: str, target_id: str, profile_id: str | None = None
) -> dict[str, Any] | None:
    """
    EN: Return the destination with this ID from the backup's own profile, any other profile of the server, or the
        retained connections, in that order.
    JA: この ID の保存先を、バックアップを作った設定、サーバーのほかの設定、保持中の接続情報の順に探して返す。
    """
    rows = (await db.execute(select(BackupProfile).where(BackupProfile.server_id == server_id))).scalars().all()
    for profile in sorted(rows, key=lambda row: row.id != profile_id):
        for target in StorageService.normalize_targets(profile.storage_targets):
            if str(target.get("id")) == target_id:
                return target
    kept = await db.get(RetainedBackupConnection, target_id)
    if kept is None or kept.server_id != server_id:
        return None
    return next(iter(StorageService.normalize_targets(kept.target_json)), None)


async def save_refreshed_tokens(db: AsyncSession, server_id: str, targets: Iterable[dict[str, Any]]) -> None:
    """
    EN: Store access tokens that were renewed while using these destinations, wherever the connection is kept.
    JA: 保存先を使う間に更新されたアクセストークンを、その接続情報の保管場所に保存する。
    """
    renewed = {str(t.get("id") or ""): t for t in targets if t.pop("_token_refreshed", False)}
    if not renewed:
        return
    try:
        rows = await db.execute(select(BackupProfile).where(BackupProfile.server_id == server_id))
        for profile in rows.scalars():
            stored = StorageService.normalize_targets(profile.storage_targets)
            if renewed.keys() & {str(target.get("id")) for target in stored}:
                merged = [_with_new_tokens(target, renewed.get(str(target.get("id")))) for target in stored]
                profile.storage_targets = StorageService.to_storage_json(merged)
        for target_id, target in renewed.items():
            row = await db.get(RetainedBackupConnection, target_id)
            if row is not None and row.server_id == server_id:
                stored = StorageService.normalize_targets(row.target_json)
                row.target_json = StorageService.to_storage_json([_with_new_tokens(t, target) for t in stored])
        await db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Renewed tokens could not be stored: %s", str(exc))


def _with_new_tokens(stored: dict[str, Any], renewed: dict[str, Any] | None) -> dict[str, Any]:
    if renewed is None:
        return stored
    old, new = dict(stored.get("credentials") or {}), dict(renewed.get("credentials") or {})
    # EN: Services often omit the refresh token when it stays the same.
    # JA: リフレッシュトークンが変わらない場合、サービスは省略することが多い。
    if not new.get("refresh_token") and old.get("refresh_token"):
        new["refresh_token"] = old["refresh_token"]
    return {**stored, "credentials": new}


async def list_retained(db: AsyncSession, server_id: str) -> list[dict[str, Any]]:
    rows = (
        (await db.execute(select(RetainedBackupConnection).where(RetainedBackupConnection.server_id == server_id)))
        .scalars()
        .all()
    )
    counts = await count_dependents(db, server_id, [row.id for row in rows])
    return [
        {
            "id": row.id,
            "name": row.name,
            "storage_type": row.storage_type,
            "backup_count": counts.get(row.id, 0),
            "created_at": row.created_at.replace(tzinfo=timezone.utc).isoformat(),
        }
        for row in rows
    ]


async def forget_unused(db: AsyncSession, server_id: str) -> None:
    """
    EN: Delete retained connections that no backup depends on any more. The caller commits.
    JA: 依存するバックアップがなくなった接続情報を削除する。コミットは呼び出し側が行う。
    """
    await db.flush()
    kept = select(RetainedBackupConnection.id).where(RetainedBackupConnection.server_id == server_id)
    ids = set((await db.execute(kept)).scalars())
    unused = ids - set(await count_dependents(db, server_id, ids, include_leftovers=True))
    if unused:
        await db.execute(delete(RetainedBackupConnection).where(RetainedBackupConnection.id.in_(unused)))
        logger.info("Deleted %d retained connection(s) of server %s", len(unused), server_id)


async def purge(db: AsyncSession, server_id: str, connection_id: str) -> bool:
    row = await db.get(RetainedBackupConnection, connection_id)
    if row is None or row.server_id != server_id:
        return False
    await db.delete(row)
    return True


__all__ = [
    "connection_identity",
    "count_dependents",
    "dependents_by_target",
    "find_connection",
    "forget_unused",
    "list_retained",
    "purge",
    "retain",
    "retain_replaced",
    "save_refreshed_tokens",
]
