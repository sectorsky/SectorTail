# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Integration and unit tests covering backup Fernet encryption/decryption, profile password
    at-rest protection, cloud UploadResult.file_id tracking and existence/delete handling,
    OAuth credential hydration/refresh, and post-restore server port synchronization.
JA: バックアップの Fernet 暗号化・復号、プロファイルパスワードの保存時暗号化、クラウド保存先の
    UploadResult.file_id 追跡と存在確認・削除連動、OAuth 認証情報の補完・更新、および
    リストア後ポート再同期を検証する統合・単体テスト。
"""

from __future__ import annotations

import io
import json
import shutil
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from core.config import settings
from core.security import create_access_token, decode_access_token
from database import Base, get_db
from httpx import ASGITransport, AsyncClient, Response
from main import app
from models import Backup, BackupProfile, MinecraftServer, User
from services import (
    backup_existence,
    backup_history,
    backup_restore,
    backup_runtime,
    session_registry,
)
from services.path_safety import UnsafePathError
from services.storage.base import UploadResult
from services.storage.cloud import DriveStorageAdapter, DropboxStorageAdapter, OneDriveStorageAdapter
from services.storage.local import LocalStorageAdapter
from services.storage_service import StorageService
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


async def _make_isolated_db(tmp_path: Path, name: str = "wave3.db"):
    """
    EN: Create an isolated temporary async SQLite engine and session maker for backup tests.
    JA: バックアップテスト用の一時非同期 SQLite エンジンとセッションファクトリを作成する。
    """
    db_file = tmp_path / name
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    return engine, session_factory


@asynccontextmanager
async def _real_jwt_client(session_factory, monkeypatch):
    """
    EN: Yield an AsyncClient using real JWT Bearer auth bound to the isolated test database.
    JA: テスト用データベースに接続された実 JWT 認証付きの AsyncClient を返す。
    """
    import database as db_mod
    import services.backup_restore as br_mod

    async def _test_get_db():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(db_mod, "get_db", _test_get_db)
    monkeypatch.setattr(db_mod, "AsyncSessionLocal", session_factory)
    monkeypatch.setattr(br_mod, "AsyncSessionLocal", session_factory, raising=False)
    app.dependency_overrides[get_db] = _test_get_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)


def _create_sample_zip(dest_path: Path, files: dict[str, bytes]) -> None:
    """
    EN: Create a valid ZIP archive on disk containing the specified relative member files.
    JA: 指定された相対パス・内容を含む ZIP アーカイブをディスク上に作成する。
    """
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel, content in files.items():
            zf.writestr(rel, content)


async def _seed_admin_and_server(
    session_factory,
    server_dir: Path,
    server_id: str = "srv-wave3",
) -> dict[str, str]:
    """
    EN: Seed an active admin user and MinecraftServer record and return auth headers.
    JA: 管理者ユーザーおよび MinecraftServer レコードを作成し認証ヘッダを返す。
    """
    server_dir.mkdir(parents=True, exist_ok=True)
    async with session_factory() as db:
        user = User(
            id="usr-admin-w3",
            username="admin_w3",
            hashed_password="x",
            role="admin",
            is_active=True,
        )
        server = MinecraftServer(
            id=server_id,
            name="Wave3 Test Server",
            server_type="vanilla",
            mc_version="1.20.4",
            port=25565,
            max_memory="1024M",
            min_memory="512M",
        )
        db.add_all([user, server])
        await db.flush()
        token = create_access_token({"sub": "admin_w3", "role": "admin"})
        claims = decode_access_token(token)
        await session_registry.register_session(db, user, claims["jti"])
        await db.commit()
    return {"Authorization": f"Bearer {token}"}


def test_fernet_archive_and_profile_password_roundtrip(tmp_path: Path):
    """
    EN: Verify Fernet archive encryption/decryption, wrong-password errors, and profile password at-rest helpers.
    JA: アーカイブの Fernet 暗号化・復号、誤パスワード時のエラーコード、およびプロファイルパスワード暗号化を検証する。
    """
    src_zip = tmp_path / "plain.zip"
    enc_zip = tmp_path / "enc.zip"
    dec_zip = tmp_path / "dec.zip"
    _create_sample_zip(src_zip, {"server.properties": b"server-port=25566\n", "world/level.dat": b"abc"})

    assert backup_runtime.is_fernet_encrypted_file(str(src_zip)) is False
    shutil.copy2(src_zip, enc_zip)
    backup_runtime.encrypt_file_with_progress(str(enc_zip), "pw-secret-123", None)
    assert backup_runtime.is_fernet_encrypted_file(str(enc_zip)) is True
    assert enc_zip.read_bytes().startswith(b"STENC1\x00\x01")

    with pytest.raises(ValueError, match="decryption_failed"):
        backup_runtime.decrypt_file_to(str(enc_zip), str(dec_zip), "wrong-pw")

    backup_runtime.decrypt_file_to(str(enc_zip), str(dec_zip), "pw-secret-123")
    assert backup_runtime.is_fernet_encrypted_file(str(dec_zip)) is False
    with zipfile.ZipFile(dec_zip, "r") as zf:
        assert zf.read("server.properties") == b"server-port=25566\n"

    stored = backup_runtime.encrypt_profile_password("pw-secret-123")
    assert stored != "pw-secret-123"
    assert stored != ""
    assert backup_runtime.decrypt_profile_password(stored) == "pw-secret-123"
    assert backup_runtime.decrypt_profile_password("") == ""


def test_legacy_fernet_archive_decrypt_compatibility(tmp_path: Path):
    """
    EN: Verify decrypt_file_to maintains backward compatibility with Fernet (gAAAAA) encrypted archives.
    JA: decrypt_file_to が従来の Fernet（gAAAAA）形式暗号化アーカイブの後方互換復号を維持することを検証する。
    """
    import base64
    import hashlib

    from cryptography.fernet import Fernet

    src_zip = tmp_path / "legacy_plain.zip"
    enc_zip = tmp_path / "legacy_enc.zip"
    dec_zip = tmp_path / "legacy_dec.zip"
    _create_sample_zip(src_zip, {"server.properties": b"motd=legacy\n"})
    key = base64.urlsafe_b64encode(hashlib.sha256(b"legacy-pw").digest())
    enc_zip.write_bytes(Fernet(key).encrypt(src_zip.read_bytes()))
    assert enc_zip.read_bytes().startswith(b"gAAAAA")
    assert backup_runtime.is_fernet_encrypted_file(str(enc_zip)) is True

    backup_runtime.decrypt_file_to(str(enc_zip), str(dec_zip), "legacy-pw")
    with zipfile.ZipFile(dec_zip, "r") as zf:
        assert zf.read("server.properties") == b"motd=legacy\n"


@pytest.mark.asyncio
async def test_profile_encryption_password_at_rest_and_mask_preservation(tmp_path: Path, monkeypatch):
    """
    EN: Verify POST/PUT profile endpoints encrypt encryption_password in DB and preserve placeholder masks.
    JA: プロファイル作成・更新 API が encryption_password を DB 内で暗号化しマスク値を保持することを検証する。
    """
    engine, session_factory = await _make_isolated_db(tmp_path, "profile_pw.db")
    try:
        headers = await _seed_admin_and_server(session_factory, tmp_path / "servers" / "srv-wave3")
        async with _real_jwt_client(session_factory, monkeypatch) as client:
            resp = await client.post(
                "/api/backup/srv-wave3/profiles",
                headers=headers,
                json={
                    "name": "Encrypted Daily",
                    "encryption_password": "top-secret-archive-pw",
                    "remote_retention_enabled": False,
                },
            )
            assert resp.status_code == 200, resp.text
            created = resp.json()
            assert created["encryption_password"] == "••••••••"
            assert created["has_encryption_password"] is True
            assert created["remote_retention_enabled"] is False

            async with session_factory() as db:
                row = (
                    await db.execute(select(BackupProfile).where(BackupProfile.id == created["id"]))
                ).scalar_one()
                assert row.encryption_password != "top-secret-archive-pw"
                assert backup_runtime.decrypt_profile_password(row.encryption_password) == "top-secret-archive-pw"
                original_cipher = row.encryption_password

            # EN: Updating unrelated fields while sending the mask placeholder must preserve DB ciphertext.
            # JA: マスク文字を送信したまま別フィールドを更新した場合、DB 内の暗号文が維持されること。
            resp_keep = await client.patch(
                f"/api/backup/srv-wave3/profiles/{created['id']}",
                headers=headers,
                json={
                    "name": "Encrypted Daily v2",
                    "encryption_password": "••••••••",
                    "remote_retention_enabled": True,
                },
            )
            assert resp_keep.status_code == 200
            kept = resp_keep.json()
            assert kept["has_encryption_password"] is True
            assert kept["remote_retention_enabled"] is True

            async with session_factory() as db:
                row = (
                    await db.execute(select(BackupProfile).where(BackupProfile.id == created["id"]))
                ).scalar_one()
                assert row.encryption_password == original_cipher

            # EN: Sending empty string clears the stored password.
            # JA: 空文字を送信した場合は保存済み暗号化パスワードが解除されること。
            resp_clear = await client.patch(
                f"/api/backup/srv-wave3/profiles/{created['id']}",
                headers=headers,
                json={
                    "name": "Encrypted Daily v2",
                    "encryption_password": "",
                    "remote_retention_enabled": True,
                },
            )
            assert resp_clear.status_code == 200
            assert resp_clear.json()["has_encryption_password"] is False
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_encrypted_preview_download_restore_and_port_resync(tmp_path: Path, monkeypatch):
    """
    EN: Verify preview/download/restore handle Fernet-encrypted archives with manual or profile passwords and resync server.port.
    JA: 暗号化バックアップのプレビュー・復号ダウンロード・リストア、および復元後の server.port 再同期を検証する。
    """
    import database as db_mod

    engine, session_factory = await _make_isolated_db(tmp_path, "restore_enc.db")
    monkeypatch.setattr(settings, "BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setattr(settings, "SERVERS_DIR", str(tmp_path / "servers"))
    monkeypatch.setattr(db_mod, "AsyncSessionLocal", session_factory)

    server_dir = tmp_path / "servers" / "srv-wave3"
    enc_path = tmp_path / "backups" / "srv-wave3" / "enc-2026.zip"
    enc_path.parent.mkdir(parents=True, exist_ok=True)
    _create_sample_zip(enc_path, {"server.properties": b"server-port=25599\n", "notes.txt": b"hello world"})
    backup_runtime.encrypt_file_with_progress(str(enc_path), "vault-pass-99", None)

    try:
        headers = await _seed_admin_and_server(session_factory, server_dir)
        async with session_factory() as db:
            prof = BackupProfile(
                id="prof-enc-1",
                server_id="srv-wave3",
                name="Encrypted Profile",
                encryption_password=backup_runtime.encrypt_profile_password("vault-pass-99"),
            )
            rec = Backup(
                id="bk-enc-1",
                server_id="srv-wave3",
                profile_id="prof-enc-1",
                name="enc-2026",
                path=str(enc_path),
                format="zip",
                size_bytes=enc_path.stat().st_size,
                status="done",
                is_encrypted=True,
                checksum_md5="md5",
                checksum_sha256="sha",
            )
            db.add_all([prof, rec])
            await db.commit()

        # 1. Unit checks on preview_backup: orphan encrypted archive vs profile-linked & wrong password
        orphan_enc = tmp_path / "backups" / "srv-wave3" / "orphan-enc.zip"
        _create_sample_zip(orphan_enc, {"notes.txt": b"orphan"})
        backup_runtime.encrypt_file_with_progress(str(orphan_enc), "orphan-pw", None)
        with pytest.raises(ValueError, match="decryption_password_required"):
            await backup_restore.preview_backup(str(orphan_enc))
        with pytest.raises(ValueError, match="decryption_failed"):
            await backup_restore.preview_backup(str(enc_path), decryption_password="bad")

        # Profile-linked archive decrypts automatically from DB even when decryption_password is omitted
        preview_auto = await backup_restore.preview_backup(str(enc_path))
        assert preview_auto["is_encrypted"] is True

        preview_ok = await backup_restore.preview_backup(str(enc_path), decryption_password="vault-pass-99")
        assert preview_ok["is_encrypted"] is True
        assert any(item["name"] == "notes.txt" for item in preview_ok["items"])

        # 2. HTTP download & preview endpoints
        async with _real_jwt_client(session_factory, monkeypatch) as client:
            # Preview wrong explicit password
            r_prev_bad = await client.post(
                "/api/backup/srv-wave3/preview",
                headers=headers,
                json={"path": str(enc_path), "password": "wrong-password"},
            )
            assert r_prev_bad.status_code == 400
            assert r_prev_bad.json()["detail"] == "i18n:backup.notif.decryption_failed"

            # Preview via linked profile password (no explicit password in request)
            r_prev_prof = await client.post(
                "/api/backup/srv-wave3/preview",
                headers=headers,
                json={"path": str(enc_path), "profile_id": "prof-enc-1"},
            )
            assert r_prev_prof.status_code == 200
            assert r_prev_prof.json()["is_encrypted"] is True

            # Download raw returns STENC1 encrypted archive bytes
            r_dl_raw = await client.get(
                "/api/backup/srv-wave3/download",
                headers=headers,
                params={"path": str(enc_path)},
            )
            assert r_dl_raw.status_code == 200
            assert r_dl_raw.content.startswith(b"STENC1\x00\x01")

            # Passing ?password= in query string must be rejected
            r_dl_bad = await client.get(
                "/api/backup/srv-wave3/download",
                headers=headers,
                params={"path": str(enc_path), "decrypt": "true", "password": "wrong"},
            )
            assert r_dl_bad.status_code == 400
            assert r_dl_bad.json()["detail"] == "i18n:backup.error_password_query_forbidden"

            # Download decrypted with wrong password via ticket fails cleanly
            r_t_bad = await client.post(
                "/api/backup/srv-wave3/download-ticket",
                headers=headers,
                json={"path": str(enc_path), "decrypt": True, "password": "wrong"},
            )
            assert r_t_bad.status_code == 200
            r_dl_t_bad = await client.get(
                "/api/backup/srv-wave3/download",
                headers=headers,
                params={"ticket": r_t_bad.json()["ticket"]},
            )
            assert r_dl_t_bad.status_code == 400
            assert r_dl_t_bad.json()["detail"] == "i18n:backup.notif.decryption_failed"

            # Download decrypted via single-use ticket with correct password succeeds once
            r_t_ok = await client.post(
                "/api/backup/srv-wave3/download-ticket",
                headers=headers,
                json={"path": str(enc_path), "decrypt": True, "password": "vault-pass-99"},
            )
            assert r_t_ok.status_code == 200
            ticket_val = r_t_ok.json()["ticket"]
            r_dl_unauth = await client.get(
                "/api/backup/srv-wave3/download",
                params={"ticket": ticket_val},
            )
            assert r_dl_unauth.status_code == 401
            r_dl_t_ok = await client.get(
                "/api/backup/srv-wave3/download",
                headers=headers,
                params={"ticket": ticket_val},
            )
            assert r_dl_t_ok.status_code == 200
            with zipfile.ZipFile(io.BytesIO(r_dl_t_ok.content), "r") as zf:
                assert zf.read("notes.txt") == b"hello world"
            r_dl_replay = await client.get(
                "/api/backup/srv-wave3/download",
                headers=headers,
                params={"ticket": ticket_val},
            )
            assert r_dl_replay.status_code == 403
            assert r_dl_replay.json()["detail"] == "i18n:backup.error_invalid_download_ticket"

            # Download decrypted using profile DB password succeeds and yields plaintext ZIP
            r_dl_ok = await client.get(
                "/api/backup/srv-wave3/download",
                headers=headers,
                params={"path": str(enc_path), "decrypt": "true"},
            )
            assert r_dl_ok.status_code == 200
            with zipfile.ZipFile(io.BytesIO(r_dl_ok.content), "r") as zf:
                assert zf.read("notes.txt") == b"hello world"

        # 3. Restore encrypted archive and confirm port resync writes back server.port
        restore_result = await backup_restore.restore_backup(
            "srv-wave3",
            str(server_dir),
            str(enc_path),
            "notif-w3-1",
            {
                "overwrite": True,
                "force": True,
                "decryption_password": "vault-pass-99",
            },
        )
        assert restore_result["success"] is True
        assert (server_dir / "notes.txt").read_bytes() == b"hello world"
        async with session_factory() as db:
            srv = (await db.execute(select(MinecraftServer).where(MinecraftServer.id == "srv-wave3"))).scalar_one()
            assert srv.port == 25599
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_cloud_file_ids_delete_remote_and_retention_cleanup(tmp_path: Path, monkeypatch):
    """
    EN: Verify cloud UploadResult.file_id capture, existence checks, remote_retention_enabled cleanup, and delete_remote.
    JA: クラウド保存先の UploadResult.file_id 記録・存在確認、世代整理時のリモート削除、および個別リモート削除を検証する。
    """
    # 1. Verify Drive / OneDrive / Dropbox upload_file sets file_id and delete_file targets it
    sample = tmp_path / "world.zip"
    sample.write_bytes(b"zip-bytes")

    class _DummyAsyncClient:
        requests_made: list[tuple[str, str]] = []

        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, **kwargs):
            _DummyAsyncClient.requests_made.append(("POST", url))
            if "googleapis.com/upload" in url:
                return Response(200, json={"id": "drv_file_99", "size": "9"})
            if "dropboxapi.com/2/files/upload" in url:
                return Response(200, json={"id": "id:dbx_77", "path_display": "/backups/world.zip", "size": 9})
            if "files/delete_v2" in url:
                return Response(200, json={"metadata": {"id": "id:dbx_77"}})
            return Response(404)

        async def put(self, url, **kwargs):
            _DummyAsyncClient.requests_made.append(("PUT", url))
            if "graph.microsoft.com" in url:
                return Response(201, json={"id": "od_file_88", "name": "world.zip", "size": 9})
            return Response(404)

        async def delete(self, url, **kwargs):
            _DummyAsyncClient.requests_made.append(("DELETE", url))
            return Response(204)

    monkeypatch.setattr("httpx.AsyncClient", _DummyAsyncClient)

    drv = DriveStorageAdapter({
        "storage_type": "google_drive",
        "credentials": {"access_token": "tok"},
        "remote_path": "parent_folder_id",
    })
    up_drv = await drv.upload_file(str(sample), "m", "s")
    assert up_drv.success is True
    assert up_drv.file_id == "drv_file_99"
    assert await drv.delete_file(up_drv.file_id) is True
    assert ("DELETE", "https://www.googleapis.com/drive/v3/files/drv_file_99") in _DummyAsyncClient.requests_made

    od = OneDriveStorageAdapter({
        "storage_type": "onedrive",
        "credentials": {"access_token": "tok"},
        "remote_path": "folder_id",
    })
    up_od = await od.upload_file(str(sample), "m", "s")
    assert up_od.success is True
    assert up_od.file_id == "od_file_88"
    assert await od.delete_file(up_od.file_id) is True
    assert ("DELETE", "https://graph.microsoft.com/v1.0/me/drive/items/od_file_88") in _DummyAsyncClient.requests_made

    dbx = DropboxStorageAdapter({
        "storage_type": "dropbox",
        "credentials": {"access_token": "tok"},
        "remote_path": "/backups",
    })
    up_dbx = await dbx.upload_file(str(sample), "m", "s")
    assert up_dbx.success is True
    assert up_dbx.file_id == "id:dbx_77"
    assert await dbx.delete_file(up_dbx.file_id) is True
    assert ("POST", "https://api.dropboxapi.com/2/files/delete_v2") in _DummyAsyncClient.requests_made

    # 2. Verify LocalStorageAdapter upload_file + delete_file confinement
    outside_root = tmp_path / "outside_dest"
    loc_outside = LocalStorageAdapter({
        "storage_type": "local",
        "credentials": {},
        "remote_path": str(outside_root),
    })
    with pytest.raises(UnsafePathError):
        await loc_outside.upload_file(str(sample), "m", "s")

    local_root = tmp_path / "local_dest"
    monkeypatch.setattr(settings, "BACKUP_ALLOWED_LOCAL_ROOTS", str(local_root))
    loc = LocalStorageAdapter({
        "storage_type": "local",
        "credentials": {},
        "remote_path": str(local_root),
    })
    up_loc = await loc.upload_file(str(sample), "m", "s")
    assert up_loc.success is True and up_loc.file_id
    assert Path(up_loc.file_id).exists()
    assert await loc.delete_file(up_loc.file_id) is True
    assert not Path(up_loc.file_id).exists()
    monkeypatch.setattr(settings, "BACKUP_ALLOWED_LOCAL_ROOTS", "")

    # 3. Verify remote_artifacts_json -> list_backups -> check_source_existence -> delete_remote & retention
    engine, session_factory = await _make_isolated_db(tmp_path, "artifacts.db")
    monkeypatch.setattr(settings, "BACKUP_DIR", str(tmp_path / "bkdir"))
    try:
        headers = await _seed_admin_and_server(session_factory, tmp_path / "servers" / "srv-wave3")
        bk1 = tmp_path / "bkdir" / "srv-wave3" / "b1.zip"
        bk2 = tmp_path / "bkdir" / "srv-wave3" / "b2.zip"
        _create_sample_zip(bk1, {"a.txt": b"1"})
        _create_sample_zip(bk2, {"b.txt": b"2"})

        targets_json = json.dumps([
            {
                "id": "dst-gd-1",
                "name": "GDrive Dest",
                "storage_type": "google_drive",
                "remote_path": "folder_parent",
                "credentials": {"access_token": "tok"},
                "enabled": True,
                "priority": 1,
            }
        ])
        artifacts_1 = json.dumps([
            {
                "destination_id": "dst-gd-1",
                "storage_type": "google_drive",
                "file_id": "drv_b1_file",
                "location": "drive://drv_b1_file",
                "remote_path": "folder_parent",
                "remote_filename": "b1.zip",
            }
        ])
        artifacts_2 = json.dumps([
            {
                "destination_id": "dst-gd-1",
                "storage_type": "google_drive",
                "file_id": "drv_b2_file",
                "location": "drive://drv_b2_file",
                "remote_path": "folder_parent",
                "remote_filename": "b2.zip",
            }
        ])

        async with session_factory() as db:
            prof = BackupProfile(
                id="prof-gd-1",
                server_id="srv-wave3",
                name="GDrive Retention",
                max_keep_count=1,
                remote_retention_enabled=True,
                storage_targets=targets_json,
            )
            rec1 = Backup(
                id="rec-1",
                server_id="srv-wave3",
                profile_id="prof-gd-1",
                name="b1",
                path=str(bk1),
                format="zip",
                size_bytes=bk1.stat().st_size,
                status="done",
                remote_artifacts_json=artifacts_1,
            )
            rec2 = Backup(
                id="rec-2",
                server_id="srv-wave3",
                profile_id="prof-gd-1",
                name="b2",
                path=str(bk2),
                format="zip",
                size_bytes=bk2.stat().st_size,
                status="done",
                remote_artifacts_json=artifacts_2,
            )
            db.add_all([prof, rec1, rec2])
            await db.commit()

            rows = await backup_history.list_backups(db, "srv-wave3", check_existence=False)
            rec1_item = next(item for item in rows if item["id"] == "rec-1")
            gd_source = next(s for s in rec1_item["sources"] if s["destination_id"] == "dst-gd-1")
            assert gd_source["remote_file_id"] == "drv_b1_file"

            # Verify check_source_existence uses remote_file_id instead of checking parent folder only
            seen_file_ids: list[str] = []

            async def _fake_gd_exists(creds, file_id_or_path):
                seen_file_ids.append(file_id_or_path)
                return backup_existence.ExistenceResult(file_id_or_path == "drv_b1_file", None, 12)

            monkeypatch.setattr(backup_existence, "_check_google_drive", _fake_gd_exists)
            ex = await backup_existence.check_source_existence({
                **gd_source,
                "credentials": {"access_token": "tok"},
            })
            assert ex.available is True
            assert seen_file_ids == ["drv_b1_file"]

        # Delete b1 via delete_remote=True HTTP endpoint and track StorageService.delete_remote_file
        deleted_remote_calls: list[dict] = []

        async def _fake_delete_remote(target, file_id_or_path, remote_filename=None, *, db=None):
            deleted_remote_calls.append({
                "target_id": target.get("id"),
                "file_id": file_id_or_path,
                "filename": remote_filename,
            })
            return True

        monkeypatch.setattr(StorageService, "delete_remote_file", _fake_delete_remote)
        async with _real_jwt_client(session_factory, monkeypatch) as client:
            del_resp = await client.request(
                "DELETE",
                "/api/backup/srv-wave3/delete",
                headers=headers,
                json={"path": str(bk1), "delete_remote": True},
            )
            assert del_resp.status_code == 200
            assert del_resp.json()["success"] is True
            assert not bk1.exists()
            assert deleted_remote_calls == [
                {"target_id": "dst-gd-1", "file_id": "drv_b1_file", "filename": "b1.zip"}
            ]

        # Add a newer b3 so cleanup_old_backups prunes b2 and also invokes delete_remote_file when enabled
        deleted_remote_calls.clear()
        bk3 = tmp_path / "bkdir" / "srv-wave3" / "b3.zip"
        _create_sample_zip(bk3, {"c.txt": b"3"})
        async with session_factory() as db:
            prof = (await db.execute(select(BackupProfile).where(BackupProfile.id == "prof-gd-1"))).scalar_one()
            rec3 = Backup(
                id="rec-3",
                server_id="srv-wave3",
                profile_id="prof-gd-1",
                name="b3",
                path=str(bk3),
                format="zip",
                size_bytes=bk3.stat().st_size,
                status="done",
            )
            db.add(rec3)
            await db.commit()
            await backup_runtime.cleanup_old_backups(db, "srv-wave3", prof)
            assert not bk2.exists()
            assert bk3.exists()
            assert deleted_remote_calls == [
                {"target_id": "dst-gd-1", "file_id": "drv_b2_file", "filename": "b2.zip"}
            ]
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_ensure_oauth_credentials_fills_secret_and_refreshes_expired(tmp_path: Path, monkeypatch):
    """
    EN: Verify StorageService.ensure_oauth_credentials hydrates client_secret and refreshes expired tokens.
    JA: StorageService.ensure_oauth_credentials が client_secret 補完と期限切れトークン更新を行うことを検証する。
    """
    import services.oauth_client_store as ocs_mod

    engine, session_factory = await _make_isolated_db(tmp_path, "oauth_w3.db")
    try:
        async def _fake_get_secret(db, storage_type, client_id):
            return f"vault-secret-for-{storage_type}-{client_id}"

        async def _fake_refresh_auth(self):
            assert self.credentials["client_secret"] == "vault-secret-for-google_drive-cid-1"
            return {
                "access_token": "new-access-token",
                "refresh_token": "ref-1",
                "expires_in": 3600,
            }

        monkeypatch.setattr(ocs_mod, "get_secret", _fake_get_secret)
        monkeypatch.setattr(DriveStorageAdapter, "refresh_auth", _fake_refresh_auth)

        async with session_factory() as db:
            target = {
                "id": "dst-oauth",
                "storage_type": "google_drive",
                "credentials": {
                    "client_id": "cid-1",
                    "access_token": "old-access-token",
                    "refresh_token": "ref-1",
                    "expires_at": 100,
                },
            }
            hydrated = await StorageService.ensure_oauth_credentials(target, db=db, refresh_if_expired=True)
            assert hydrated["credentials"]["client_secret"] == "vault-secret-for-google_drive-cid-1"
            assert hydrated["credentials"]["access_token"] == "new-access-token"
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_upload_result_preserves_backward_compatibility():
    """
    EN: Verify UploadResult defaults file_id cleanly when adapters construct 4-argument results.
    JA: UploadResult が 4 引数構築時にも file_id の既定値を保持し後方互換性を保つことを検証する。
    """
    res = UploadResult(True, "/tmp/a.zip", True, "ok")
    assert res.file_id == ""
    assert res.success is True


@pytest.mark.asyncio
async def test_sub_reporter_isolates_async_session_during_concurrent_updates(tmp_path: Path):
    """
    EN: Verify _SubReporter progress emissions never corrupt the caller AsyncSession during concurrent DB updates.
    JA: _SubReporter の進捗通知が並列実行中でも呼び出し元の AsyncSession を破損させないことを検証する。
    """
    import asyncio

    from models import Notification
    from services.notification_service import NotificationService

    engine, session_factory = await _make_isolated_db(tmp_path, "sub_reporter_concurrent.db")
    try:
        async with session_factory() as db:
            notif = await NotificationService.create(db, type="backup", title="Concurrency Check", progress=0)
            reporter = backup_runtime._SubReporter(
                db,
                notif.id,
                base=10,
                span=30,
                label_key="backup.sub.staging",
                task_index=3,
                task_total=8,
                min_interval=0.0,
            )
            reporter.start()

            # EN: Emit progress from a worker thread while concurrently mutating the notification on the main session.
            # JA: メインセッション上で更新を行うのと同時にワーカースレッドから複数回の進捗通知を発行する。
            def _worker_emits():
                for step in range(1, 11):
                    reporter.emit(step, 10)

            await asyncio.gather(
                asyncio.to_thread(_worker_emits),
                NotificationService.update(
                    db,
                    notif.id,
                    sub_label_key="backup.sub.staging",
                    sub_progress=0,
                    task_index=3,
                    task_total=8,
                ),
            )
            await reporter.finish()

            notif_id = notif.id
            # EN: Main session must stay usable for subsequent updates after worker emissions finish.
            # JA: 進捗通知完了後も呼び出し元 AsyncSession が正常に後続トランザクションを実行できること。
            await NotificationService.update(db, notif_id, progress=40, message="done")
            stored_detail, stored_progress = (
                await db.execute(
                    select(Notification.detail, Notification.progress).where(Notification.id == notif_id)
                )
            ).one()
            detail = json.loads(stored_detail)
            assert detail.get("sub_progress") == 100
            assert stored_progress == 40
    finally:
        await engine.dispose()
