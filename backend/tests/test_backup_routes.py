# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Backup routes for archives without a local original: browsing, downloading, retained connections, and held backups.
JA: ローカルに原本がないバックアップ向けのルートの検証。中身の表示、ダウンロード、接続情報の保持、一時保管を対象とする。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from models import Backup, BackupProfile, MinecraftServer, Notification
from services import backup_connections, backup_fetch, backup_history, backup_restore
from services.notification_service import NotificationService
from sqlalchemy import select
from tests.backup_helpers import (
    api_client,
    backup_world,
    local_files,
    make_profile,
    run_backup,
    server_files,
)
from tests.storage_fakes import destination


@pytest.fixture(autouse=True)
def _forget_fetched_copies():
    backup_fetch._FETCHED.clear()
    yield
    backup_fetch._FETCHED.clear()


def _spoil(folder: Path) -> None:
    """
    EN: Change, delete, and add files, as playing on after the backup would.
    JA: バックアップの後に遊び続けたときのように、ファイルを変更・削除・追加する。
    """
    (folder / "world" / "level.dat").write_bytes(b"newer level")
    (folder / "plugins" / "config.yml").unlink()
    (folder / "world" / "new.mca").write_bytes(b"new")


async def _restore(db, record, target_id: str, **options):
    source = await backup_history.resolve_archive(db, "srv", record, target_id)
    server = await db.get(MinecraftServer, "srv")
    profile = await db.get(BackupProfile, record.profile_id) if record.profile_id else None
    notif = await NotificationService.create(db, type="restore", title="t", message="m", server_id="srv")
    result = await backup_restore.restore_backup(
        "srv", server.directory, record.path, notif.id, {"source": source, "_profile": profile, **options}
    )
    return result, await db.get(Notification, notif.id, populate_existing=True)


# ---------------------------------------------------------------------------
# EN: Routes
# JA: ルート
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["google_drive", "ftp"])
async def test_browsing_and_downloading_without_a_local_original(kind: str, tmp_path: Path, monkeypatch):
    """
    EN: ZIP contents appear at once where parts can be read; elsewhere, and for downloads, the archive is fetched first.
    JA: 部分的に読める保存先では ZIP の中身をすぐに表示する。それ以外の保存先とダウンロードでは、先に取得する。
    """
    async with destination(kind, tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _f, _p):
        _, record, _ = await run_backup(db, await make_profile(db, [remote.target], keep_local=False))
        body = {"backup_id": record.id, "source": {"kind": "destination", "destination_id": remote.target["id"]}}
        async with api_client(db) as client:
            preview = (await client.post("/api/backup/srv/preview", json=body)).json()
            assert preview.get("needs_fetch", False) is (kind == "ftp")
            ticket = await client.post("/api/backup/srv/download-ticket", json=body)
            assert (ticket.status_code, ticket.json()["detail"]) == (409, "i18n:backup.error_fetch_first")

            started = (await client.post("/api/backup/srv/fetch", json=body)).json()
            assert started["state"] == "running"
            state = (await client.post("/api/backup/srv/fetch-state", json=body)).json()
            assert state["state"] == "ready"
            preview = (await client.post("/api/backup/srv/preview", json=body)).json()
            assert preview["total_files"] == len(server_files())
            ticket = (await client.post("/api/backup/srv/download-ticket", json=body)).json()["ticket"]
            download = await client.get("/api/backup/srv/download", params={"ticket": ticket})
            assert [download.content] == list(remote.archives().values())
            assert Path(record.path).name in download.headers["content-disposition"]
            backup_fetch.forget("srv", record.id)
        assert local_files() == []


@pytest.mark.asyncio
async def test_settings_without_any_destination_are_refused(tmp_path: Path, monkeypatch):
    async with backup_world(tmp_path, monkeypatch) as (db, _f, _p), api_client(db) as client:

        def _targets(*kinds: str, enabled: bool = True) -> str:
            return json.dumps([{"id": k, "storage_type": k, "is_enabled": enabled, "credentials": {}} for k in kinds])

        cases = [
            ({"keep_local": False}, "error_no_destination"),
            ({"keep_local": False, "storage_targets": _targets("s3", enabled=False)}, "error_no_destination"),
            ({"keep_local": False, "write_mode": "direct", "storage_targets": _targets("onedrive")}, "error_direct_no_destination"),
            ({"keep_local": False, "write_mode": "direct", "format": "7z", "storage_targets": _targets("s3")}, "error_direct_format"),
            ({"keep_local": False, "write_mode": "direct", "storage_targets": _targets("onedrive", "s3")}, None),
            ({"keep_local": True}, None),
        ]
        for values, error in cases:
            res = await client.post("/api/backup/srv/profiles", json={"name": "p", **values})
            if error is None:
                assert res.status_code == 200, res.text
            else:
                assert (res.status_code, res.json()["detail"]) == (400, f"i18n:backup.{error}")
        assert (await client.post("/api/backup/srv/profiles", json={"name": "p", "freeze_limit_minutes": 0})).status_code == 422


@pytest.mark.asyncio
async def test_deleted_settings_leave_a_usable_connection(tmp_path: Path, monkeypatch):
    """
    EN: The connection outlives its settings only for backups that need it, stays encrypted, and disappears with them.
    JA: 接続情報は、必要とするバックアップがある間だけ設定より長く残る。暗号化したまま保持し、最後の 1 件とともに消える。
    """
    from models import RetainedBackupConnection

    async with destination("sftp", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, folder, _p):
        profile = await make_profile(db, [remote.target], keep_local=False)
        _, record, _ = await run_backup(db, profile)
        unused = await make_profile(db, [{**remote.target, "id": "unused"}])
        async with api_client(db) as client:
            [listed] = [p for p in (await client.get("/api/backup/srv/profiles")).json() if p["id"] == profile.id]
            assert (listed["external_only_count"], listed["external_only_by_target"]) == (1, {"dst-sftp": 1})
            res = await client.delete(f"/api/backup/srv/profiles/{unused.id}")
            assert res.json()["retained_connections"] == 0
            res = await client.delete(f"/api/backup/srv/profiles/{profile.id}")
            assert res.json()["retained_connections"] == 1

            found = (await client.get("/api/backup/srv/connections")).json()
            assert [(c["id"], c["backup_count"]) for c in found["connections"]] == [("dst-sftp", 1)]
            assert found["external_only_count"] == 1
            assert "secret" not in json.dumps(found)
            row = await db.get(RetainedBackupConnection, "dst-sftp", populate_existing=True)
            assert "secret" not in row.target_json

            record = await db.get(Backup, record.id, populate_existing=True)
            _spoil(folder)
            result, notif = await _restore(db, record, "dst-sftp")
            assert result["success"], notif.message

            remote.faults.refuse_delete = True
            body = {"backup_id": record.id, "delete_remote": True}
            res = await client.request("DELETE", "/api/backup/srv/delete", json=body)
            assert res.json() == {"success": False, "remaining": ["My sftp"]}
            assert len((await client.get("/api/backup/srv/connections")).json()["connections"]) == 1
            # EN: Removing it from the history only leaves the file, but the connection has no purpose any more.
            # JA: 履歴からだけ外すとファイルは残るが、接続情報は役目を終えるため消える。
            res = await client.request("DELETE", "/api/backup/srv/delete", json={"backup_id": record.id})
            assert res.json()["success"] is True
            assert (await client.get("/api/backup/srv/connections")).json()["connections"] == []
        assert len(remote.archives()) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("way", ["with_settings", "afterwards"])
async def test_connection_can_be_forgotten_at_once(way: str, tmp_path: Path, monkeypatch):
    async with destination("smb", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _f, _p):
        profile = await make_profile(db, [remote.target], keep_local=False)
        await run_backup(db, profile)
        async with api_client(db) as client:
            purge = way == "with_settings"
            await client.delete(f"/api/backup/srv/profiles/{profile.id}", params={"purge_connections": purge})
            if not purge:
                assert (await client.delete("/api/backup/srv/connections/dst-smb")).status_code == 200
                assert (await client.delete("/api/backup/srv/connections/dst-smb")).status_code == 404
            assert (await client.get("/api/backup/srv/connections")).json()["connections"] == []
            [entry] = (await client.get("/api/backup/srv/list")).json()["backups"]
            assert [(s["available"], s["unavailable_reason"]) for s in entry["sources"]] == [(False, "disconnected")]


@pytest.mark.asyncio
async def test_edited_destination_keeps_the_old_connection(tmp_path: Path, monkeypatch):
    """
    EN: Pointing a destination at another server must not cut off the backups on the old one.
    JA: 保存先の接続先を別のサーバーに変えても、以前のサーバーにあるバックアップは引き続き戻せる。
    """
    async with destination("sftp", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, folder, _p):
        profile = await make_profile(db, [remote.target], keep_local=False)
        _, record, _ = await run_backup(db, profile)
        moved = {**remote.target, "credentials": {**remote.target["credentials"], "host": "10.0.0.9"}}
        async with api_client(db) as client:
            payload = {"name": "Nightly", "keep_local": False, "storage_targets": json.dumps([moved])}
            assert (await client.patch(f"/api/backup/srv/profiles/{profile.id}", json=payload)).status_code == 200
            [kept] = (await client.get("/api/backup/srv/connections")).json()["connections"]
        record = await db.get(Backup, record.id, populate_existing=True)
        assert list(json.loads(record.remote_artifacts_json)) == [kept["id"]]
        await db.refresh(profile)
        found = await backup_connections.find_connection(db, "srv", kept["id"])
        assert found["credentials"]["host"] == "127.0.0.1"
        _spoil(folder)
        result, notif = await _restore(db, record, kept["id"])
        assert result["success"], notif.message


@pytest.mark.asyncio
async def test_requests_cannot_choose_foreign_files(tmp_path: Path, monkeypatch):
    """
    EN: For remote destinations only the recorded file is read, whatever path the request contains.
    JA: リモートの保存先では、リクエストにどのようなパスがあっても、記録済みのファイルだけを読む。
    """
    async with destination("s3", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _f, _p):
        _, record, _ = await run_backup(db, await make_profile(db, [remote.target], keep_local=False))
        remote.corrupt("theirs.zip", b"secret of another server")
        source = {
            "kind": "destination", "destination_id": "dst-s3", "remote_path": "backups/mc/theirs.zip",
            "remote_filename": "theirs.zip",
        }
        async with api_client(db) as client:
            preview = (await client.post("/api/backup/srv/preview", json={"backup_id": record.id, "source": source})).json()
            assert preview["total_files"] == len(server_files())


@pytest.mark.asyncio
async def test_held_backups_over_the_api(tmp_path: Path, monkeypatch):
    async with destination("smb", tmp_path, monkeypatch) as remote, backup_world(tmp_path, monkeypatch) as (db, _f, _p):
        remote.faults.unreachable = True
        profile = await make_profile(db, [remote.target], keep_local=False)
        _, record, _ = await run_backup(db, profile)
        async with api_client(db) as client:
            [entry] = (await client.get("/api/backup/srv/list")).json()["backups"]
            assert (entry["is_held"], entry["status"], entry["sources"][0]["kind"]) == (True, "failed", "local")
            assert entry["failed_destinations"][0]["name"] == "My smb"
            remote.faults.unreachable = False
            assert (await client.post(f"/api/backup/srv/held/{record.id}/resend")).status_code == 200
            [entry] = (await client.get("/api/backup/srv/list")).json()["backups"]
            assert (entry["is_held"], entry["status"], entry["failed_destinations"]) == (False, "done", [])
            assert (await client.delete(f"/api/backup/srv/held/{record.id}")).status_code == 409

            remote.faults.unreachable = True
            _, record, _ = await run_backup(db, profile)
            assert (await client.delete(f"/api/backup/srv/held/{record.id}")).status_code == 200
        assert local_files() == []
        assert len((await db.execute(select(Backup))).scalars().all()) == 1


@pytest.mark.asyncio
async def test_migration_keeps_existing_profiles_unchanged(tmp_path: Path):
    """
    EN: A database of v0.0.15 gains the new columns with values that mean "as before".
    JA: v0.0.15 のデータベースに、「従来どおり」を意味する値で新しい列を加える。
    """
    import database
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'old.db'}")
    new = {
        "backup_profiles": ["keep_local", "write_mode", "direct_server_mode", "freeze_limit_minutes", "verify_readback"],
        "backups": ["local_state", "purpose", "leftovers_json"],
        "minecraft_servers": ["incomplete_restore_json"],
    }
    try:
        async with engine.begin() as conn:
            await conn.run_sync(database.Base.metadata.create_all)
            for table, columns in new.items():
                for column in columns:
                    await conn.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))
            await conn.execute(text("DROP TABLE retained_backup_connections"))
            await conn.execute(text("PRAGMA foreign_keys=OFF"))
            await conn.execute(text(
                "INSERT INTO backup_profiles (id, server_id, name, target_include, target_exclude, max_keep_count,"
                " max_keep_bytes, max_keep_days, format, compression_mode, compression_preset, compression_level,"
                " pre_tasks, post_tasks, storage_path, storage_targets, retry_limit, encryption_password, created_at)"
                " VALUES ('p', 's', 'n', '[]', '[]', 0, 0, 0, 'zip', 'preset', 'medium', 6, '[]', '[]', '', '[]', 2, '',"
                " '2026-01-01 00:00:00')"
            ))
        for _ in range(2):
            async with engine.begin() as conn:
                await conn.run_sync(database.Base.metadata.create_all)
                await database._run_migrations(conn)
        async with async_sessionmaker(engine)() as db:
            profile = await db.get(BackupProfile, "p")
            assert (profile.keep_local, profile.write_mode, profile.direct_server_mode) == (True, "staged", "live")
            assert (profile.freeze_limit_minutes, profile.verify_readback) == (15, False)
    finally:
        await engine.dispose()
