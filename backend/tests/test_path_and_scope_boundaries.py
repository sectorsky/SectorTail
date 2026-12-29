# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Regression tests for path confinement, per-server ownership, and delegation boundaries of non-admin users.
JA: 非管理者に対するパス隔離・サーバー単位の所有権・委任境界の回帰テスト。
"""

from __future__ import annotations

import io
import json
import os
import shutil
import tarfile
import zipfile
from pathlib import Path

import asyncssh
import pytest
from core.config import settings
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from main import app
from models import (
    Backup,
    BackupProfile,
    DelegationRule,
    GroupMember,
    GroupPermissionGrant,
    GroupRole,
    MinecraftServer,
    Permission,
    Role,
    RolePermission,
    RoleServerScope,
    User,
    Usergroup,
    UserPermissionGrant,
    UserRole,
)
from services import delegation_service, sevenzip
from services import permission_service as perms
from services.backup_archiver import calculate_hashes
from services.notification_service import NotificationService
from services.path_safety import (
    UnsafePathError,
    is_protected_launch_file,
    safe_extract_tar,
    safe_extract_zip,
)
from services.sftp_service import SectorTailSFTPServer, ServerFileScope
from sqlalchemy import select
from test_security_rbac_sftp_assets import _create_user, _isolated_db
from test_sftp_isolation import _DummySFTPConn

FILE_KEYS = ["server.file.read", "server.file.write", "server.file.delete"]
BACKUP_KEYS = ["server.backup.read", "server.backup.create", "server.backup.restore", "server.backup.delete"]
LAUNCH_ONLY = "i18n:api.files.launch_script_admin_only"
MASK = "••••••••"


def _client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def _two_servers(tmp_path: Path, monkeypatch, session_maker) -> tuple[Path, Path, Path]:
    """
    EN: Register srv-a and srv-b, and return (srv-a dir, srv-b dir, backup root).
    JA: srv-a と srv-b を登録し、(srv-a のディレクトリ, srv-b のディレクトリ, バックアップルート) を返す。
    """
    servers = tmp_path / "servers"
    backups = tmp_path / "backups"
    dirs = {sid: servers / sid for sid in ("srv-a", "srv-b")}
    for sid, path in dirs.items():
        (path / "world").mkdir(parents=True)
        (backups / sid).mkdir(parents=True)
    monkeypatch.setattr(settings, "SERVERS_DIR", str(servers))
    monkeypatch.setattr(settings, "BACKUP_DIR", str(backups))
    monkeypatch.setattr(settings, "BACKUP_ALLOWED_LOCAL_ROOTS", str(tmp_path / "shared"))
    async with session_maker() as db:
        db.add_all(MinecraftServer(id=s, name=s, server_type="forge", directory=str(p)) for s, p in dirs.items())
        await db.commit()
    return dirs["srv-a"], dirs["srv-b"], backups


def _zip_bytes(**members: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in members.items():
            archive.writestr(name.replace("__", "/"), text)
    return buffer.getvalue()


def _local_target(path: Path, target_id: str = "t1") -> str:
    return json.dumps(
        [{"id": target_id, "name": "disk", "storage_type": "local", "remote_path": str(path), "credentials": {}}]
    )


# ---------------------------------------------------------------------------
# Launch file protection
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "path",
    ["run.sh", "RUN.SH", "run.sh/.", "run.sh/./", "run.sh/x/..", "a\\run.bat", "run.bat.", "run.bat ", "run.bat::$DATA"],
)
def test_launch_file_detection_matches_what_the_filesystem_opens(path: str):
    """
    EN: Verify every spelling that opens a launch file on Linux or Windows is recognized.
    JA: Linux または Windows で起動ファイルを開く表記が、すべて検出されることを検証する。
    """
    assert is_protected_launch_file(path)


@pytest.mark.parametrize("path", ["", ".", "run.sh/child.txt", "run.sh.bak", "myrun.sh", "run.sh/../notes.txt"])
def test_launch_file_detection_ignores_other_files(path: str):
    """
    EN: Verify files that merely resemble a launch file name stay editable.
    JA: 起動ファイル名に似ているだけのファイルが、編集可能なままであることを検証する。
    """
    assert not is_protected_launch_file(path)


@pytest.mark.asyncio
async def test_file_api_blocks_launch_file_aliases(tmp_path: Path, monkeypatch):
    """
    EN: Verify non-admins cannot reach a launch file through dot segments, symlinks, or its parent directory.
    JA: 非管理者がドット表記・シンボリックリンク・親ディレクトリ経由で起動ファイルを操作できないことを検証する。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        srv_a, _, _ = await _two_servers(tmp_path, monkeypatch, session_maker)
        async with session_maker() as db:
            _, headers, _ = await _create_user(db, "editor", FILE_KEYS, server_ids=["srv-a"])
            _, admin, _ = await _create_user(db, "boss", [], role="admin")
        script = srv_a / "run.sh"
        script.write_text("ORIG", encoding="utf-8")
        (srv_a / "evil.txt").write_text("EVIL", encoding="utf-8")
        args = srv_a / "libraries" / "forge" / "unix_args.txt"
        args.parent.mkdir(parents=True)
        args.write_text("ORIG", encoding="utf-8")
        (srv_a / "sub").mkdir()
        base = "/api/files/srv-a"
        alias = "run.sh/."

        async with _client() as client:
            attempts = [
                client.post(f"{base}/write", headers=headers, json={"path": alias, "content": "EVIL"}),
                client.post(f"{base}/write", headers=headers, json={"path": "run.sh/x/..", "content": "EVIL"}),
                client.post(f"{base}/copy", headers=headers, json={"src": "evil.txt", "dst": alias}),
                client.post(f"{base}/chmod", headers=headers, json={"path": alias, "mode": "777"}),
                client.post(f"{base}/compress", headers=headers, json={"paths": ["evil.txt"], "dest_name": alias}),
                client.post(f"{base}/rename", headers=headers, json={"old_path": alias, "new_name": "x.txt"}),
                client.post(f"{base}/rename", headers=headers, json={"old_path": "evil.txt", "new_name": "run.bat"}),
                client.post(f"{base}/batch-move", headers=headers, json={"paths": [alias], "dst_dir": "sub"}),
                client.post(f"{base}/batch-delete", headers=headers, json={"paths": [alias]}),
                client.delete(f"{base}/delete", headers=headers, params={"path": alias}),
                client.post(
                    f"{base}/upload",
                    headers=headers,
                    params={"path": "run.sh"},
                    data={"relative_path": "x/.."},
                    files={"file": ("z", b"EVIL")},
                ),
                client.delete(f"{base}/delete", headers=headers, params={"path": "libraries"}),
                client.post(f"{base}/rename", headers=headers, json={"old_path": "libraries", "new_name": "old"}),
                client.post(f"{base}/batch-move", headers=headers, json={"paths": ["libraries"], "dst_dir": "sub"}),
                client.post(f"{base}/batch-copy", headers=headers, json={"paths": ["libraries"], "dst_dir": "sub"}),
            ]
            for attempt in attempts:
                res = await attempt
                assert (res.status_code, res.json()["detail"]) == (403, LAUNCH_ONLY), res.request.url
            if os.name != "nt":
                (srv_a / "alias.txt").symlink_to(script)
                res = await client.post(
                    f"{base}/write", headers=headers, json={"path": "alias.txt", "content": "EVIL"}
                )
                assert res.status_code == 403
            assert script.read_text(encoding="utf-8") == "ORIG"
            assert args.read_text(encoding="utf-8") == "ORIG"

            # Ordinary files and administrators are unaffected.
            for call in (
                client.post(f"{base}/write", headers=headers, json={"path": "sub/./notes.txt", "content": "ok"}),
                client.post(f"{base}/copy", headers=headers, json={"src": "evil.txt", "dst": "sub/copy.txt"}),
                client.post(f"{base}/batch-move", headers=headers, json={"paths": ["evil.txt"], "dst_dir": "sub"}),
                client.delete(f"{base}/delete", headers=headers, params={"path": "sub"}),
                client.post(f"{base}/write", headers=admin, json={"path": "run.sh", "content": "NEW"}),
                client.delete(f"{base}/delete", headers=admin, params={"path": "libraries"}),
            ):
                res = await call
                assert res.status_code == 200, (res.request.url, res.text)
        assert script.read_text(encoding="utf-8") == "NEW"
        assert not args.exists()


def test_sftp_rename_rejects_directories_holding_launch_files(tmp_path: Path):
    """
    EN: Verify SFTP cannot relocate a directory that contains a launch file but still renames other directories.
    JA: SFTP で起動ファイルを含むディレクトリを移動できず、それ以外は改名できることを検証する。
    """
    root = tmp_path / "servers" / "srv-a"
    (root / "libraries").mkdir(parents=True)
    (root / "libraries" / "unix_args.txt").write_text("ORIG", encoding="utf-8")
    (root / "docs").mkdir()
    scope = ServerFileScope(
        server_id="srv-a",
        virtual_name="srv-a",
        root_real_path=os.path.realpath(root),
        can_read=True,
        can_write=True,
        can_delete=True,
    )
    server = SectorTailSFTPServer(
        _DummySFTPConn(), str(tmp_path / "servers"), "u", is_admin=False, server_scopes=[scope]
    )
    for rename in (server.rename, server.posix_rename):
        with pytest.raises(asyncssh.SFTPPermissionDenied, match="launch_script_admin_only"):
            rename(b"/srv-a/libraries", b"/srv-a/old")
    server.rename(b"/srv-a/docs", b"/srv-a/manuals")
    assert (root / "manuals").is_dir()
    assert (root / "libraries" / "unix_args.txt").exists()


@pytest.mark.asyncio
async def test_file_download_ticket_is_rechecked_on_use(tmp_path: Path, monkeypatch):
    """
    EN: Verify a ticket stops working once its issuer is disabled or loses read permission.
    JA: 発行者が無効化されるか閲覧権限を失うと、チケットが使えなくなることを検証する。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        srv_a, _, _ = await _two_servers(tmp_path, monkeypatch, session_maker)
        (srv_a / "n.txt").write_text("data", encoding="utf-8")
        async with session_maker() as db:
            user, headers, role_id = await _create_user(db, "reader", FILE_KEYS, server_ids=["srv-a"])
        async with _client() as client:

            async def _ticket() -> str:
                res = await client.post("/api/files/srv-a/download-ticket", headers=headers, json={"path": "n.txt"})
                return res.json()["ticket"]

            async def _use(ticket: str) -> int:
                return (await client.get("/api/files/srv-a/download", params={"ticket": ticket})).status_code

            tickets = [await _ticket() for _ in range(3)]
            assert await _use(tickets[0]) == 200
            async with session_maker() as db:
                for link in (await db.execute(select(UserRole).where(UserRole.role_id == role_id))).scalars():
                    await db.delete(link)
                await db.commit()
            assert await _use(tickets[1]) == 403
            async with session_maker() as db:
                (await db.get(User, user.id)).is_active = False
                await db.commit()
            assert await _use(tickets[2]) == 401


# ---------------------------------------------------------------------------
# Backup destinations and restore
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_backup_paths_stay_inside_the_own_server_area(tmp_path: Path, monkeypatch):
    """
    EN: Verify local paths cannot point at another server's backups and that only admins configure shared roots.
    JA: ローカルパスが他サーバーのバックアップを指せず、共有ルートは管理者だけが設定できることを検証する。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        _, _, backups = await _two_servers(tmp_path, monkeypatch, session_maker)
        shared = tmp_path / "shared"
        shared.mkdir()
        async with session_maker() as db:
            _, headers, _ = await _create_user(db, "keeper", BACKUP_KEYS, server_ids=["srv-a"])
            _, admin, _ = await _create_user(db, "boss", [], role="admin")
        url = "/api/backup/srv-a/profiles"
        own = backups / "srv-a"
        async with _client() as client:
            cases = [
                (headers, backups / "srv-b", 400),
                (admin, backups / "srv-b", 400),
                (headers, backups, 403),
                (headers, own / ".staging", 403),
                (headers, shared, 403),
                (headers, own / "copies", 200),
                (admin, shared, 200),
            ]
            for who, path, expected in cases:
                by_target = await client.post(
                    url, headers=who, json={"name": "p", "storage_targets": _local_target(path)}
                )
                by_path = await client.post(url, headers=who, json={"name": "p", "storage_path": str(path)})
                assert (by_target.status_code, by_path.status_code) == (expected, expected), (path, by_target.text)

            # A shared root chosen by an admin survives edits by non-admins, but cannot be moved or listed by them.
            pid = by_target.json()["id"]
            keep = {"name": "renamed", "storage_targets": _local_target(shared)}
            assert (await client.patch(f"{url}/{pid}", headers=headers, json=keep)).status_code == 200
            moved = {"name": "renamed", "storage_targets": _local_target(shared / "x")}
            assert (await client.patch(f"{url}/{pid}", headers=headers, json=moved)).status_code == 403
            dest = f"{url}/{pid}/destinations/t1"
            assert (await client.post(f"{dest}/browse", headers=headers, json={})).status_code == 403
            assert (await client.post(f"{dest}/browse", headers=admin, json={})).status_code == 200
            select_root = {"remote_path": str(backups / "srv-b")}
            assert (await client.post(f"{dest}/select-root", headers=headers, json=select_root)).status_code == 400
            upload = {"file": ("x.zip", b"POISON")}
            assert (await client.post(f"{dest}/upload", headers=headers, files=upload)).status_code == 403
            assert list(shared.iterdir()) == []

            for path, expected in ((backups, 403), (backups / "srv-b", 403), (own, 200)):
                body = {"type": "local", "remote_path": str(path)}
                for endpoint in ("browse", "test-connection"):
                    res = await client.post(f"/api/backup/destinations/{endpoint}", headers=headers, json=body)
                    assert res.status_code == expected, (endpoint, path)


@pytest.mark.asyncio
async def test_existing_profiles_cannot_use_another_servers_backups(tmp_path: Path, monkeypatch):
    """
    EN: Verify stored profiles that point at another server are refused by every operation, for admins too.
    JA: 他サーバーを指す保存済みプロファイルが、管理者を含めすべての操作で拒否されることを検証する。
    """
    from services import backup_runtime

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        srv_a, _, backups = await _two_servers(tmp_path, monkeypatch, session_maker)
        foreign = backups / "srv-b" / "prof_20260101_000000.zip"
        foreign.write_bytes(_zip_bytes(secret="B"))
        original = foreign.read_bytes()
        async with session_maker() as db:
            _, headers, _ = await _create_user(db, "keeper", BACKUP_KEYS, server_ids=["srv-a"])
            _, admin, _ = await _create_user(db, "boss", [], role="admin")
            db.add(
                BackupProfile(id="p1", server_id="srv-a", name="prof", storage_targets=_local_target(foreign.parent))
            )
            await db.commit()

        source = {"kind": "destination", "destination_id": "t1", "remote_path": str(foreign)}
        body = {"path": "", "profile_id": "p1", "source": source}
        async with _client() as client:
            for who in (headers, admin):
                for endpoint in ("preview", "restore"):
                    res = await client.post(f"/api/backup/srv-a/{endpoint}", headers=who, json=body)
                    assert res.status_code == 400, endpoint
                for kind in ("destination", "other"):
                    probe = {
                        "profile_id": "p1",
                        "source": {"kind": kind, "destination_id": "t1", "remote_filename": foreign.name},
                    }
                    res = await client.post("/api/backup/srv-a/check-source", headers=who, json=probe)
                    assert res.status_code == 400, kind
                res = await client.post(
                    "/api/backup/srv-a/profiles/p1/destinations/t1/upload",
                    headers=who,
                    files={"file": (foreign.name, b"POISON")},
                )
                assert res.status_code == 400

            # An uploaded record shares the foreign file name and is matched to the profile by that name.
            up = await client.post(
                "/api/backup/srv-a/upload", headers=headers, files={"file": (foreign.name, _zip_bytes(a="1"))}
            )
            assert up.status_code == 200
            res = await client.request(
                "DELETE",
                "/api/backup/srv-a/delete",
                headers=headers,
                params={"delete_remote": True},
                json={"path": up.json()["path"]},
            )
            assert res.status_code == 200
        assert foreign.read_bytes() == original
        assert not (srv_a / "secret").exists()

        async with session_maker() as db:
            profile = await db.get(BackupProfile, "p1")
            server = await db.get(MinecraftServer, "srv-a")
            (srv_a / "server.properties").write_text("a=1", encoding="utf-8")
            notif = await NotificationService.create(db, type="backup", title="t", message="m", server_id="srv-a")
            before = sorted(path.name for path in foreign.parent.iterdir())
            assert await backup_runtime.execute_profile_backup(db, profile, server, notif.id) is True
            record = await db.scalar(select(Backup).where(Backup.profile_id == "p1").order_by(Backup.created_at.desc()))
            assert [entry["success"] for entry in json.loads(record.verification_log)["storage"]] == [False]
        assert sorted(path.name for path in foreign.parent.iterdir()) == before


@pytest.mark.asyncio
async def test_shared_root_exposes_only_recorded_copies_to_non_admins(tmp_path: Path, monkeypatch):
    """
    EN: Verify a non-admin opens the copy recorded for the own server in a shared root, but not a neighbour's file.
    JA: 非管理者が共有ルート内の自サーバーの記録済みコピーだけを開け、隣のファイルは開けないことを検証する。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        _, _, backups = await _two_servers(tmp_path, monkeypatch, session_maker)
        shared = tmp_path / "shared"
        shared.mkdir()
        mine, theirs = shared / "mine.zip", shared / "theirs.zip"
        for path in (mine, theirs):
            path.write_bytes(_zip_bytes(a="1"))
        local = str(backups / "srv-a" / "mine.zip")
        artifact = {"t1": {"file_id": str(mine), "remote_filename": mine.name}}
        async with session_maker() as db:
            _, headers, _ = await _create_user(db, "keeper", BACKUP_KEYS, server_ids=["srv-a"])
            _, admin, _ = await _create_user(db, "boss", [], role="admin")
            db.add(BackupProfile(id="p1", server_id="srv-a", name="prof", storage_targets=_local_target(shared)))
            db.add(
                Backup(
                    server_id="srv-a",
                    profile_id="p1",
                    name="mine",
                    path=local,
                    format="zip",
                    remote_artifacts_json=json.dumps(artifact),
                )
            )
            await db.commit()
        async with _client() as client:
            for who, path, expected in ((headers, mine, 200), (headers, theirs, 400), (admin, theirs, 200)):
                source = {"kind": "destination", "destination_id": "t1", "remote_path": str(path)}
                body = {"path": local, "profile_id": "p1", "source": source}
                res = await client.post("/api/backup/srv-a/preview", headers=who, json=body)
                assert res.status_code == expected, (path, res.text)


@pytest.mark.asyncio
async def test_backup_upload_never_replaces_an_existing_archive(tmp_path: Path, monkeypatch):
    """
    EN: Verify a second upload with the same name is refused and the stored file is untouched.
    JA: 同名の再アップロードが拒否され、保存済みファイルが変わらないことを検証する。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        _, _, backups = await _two_servers(tmp_path, monkeypatch, session_maker)
        async with session_maker() as db:
            _, headers, _ = await _create_user(db, "keeper", BACKUP_KEYS, server_ids=["srv-a"])
        async with _client() as client:
            for data, expected in ((_zip_bytes(a="1"), 200), (b"POISON", 409)):
                res = await client.post(
                    "/api/backup/srv-a/upload", headers=headers, files={"file": ("same.zip", data)}
                )
                assert res.status_code == expected
        assert (backups / "srv-a" / "same.zip").read_bytes() != b"POISON"


@pytest.mark.asyncio
@pytest.mark.parametrize("overwrite", [True, False])
@pytest.mark.parametrize("target_paths", [[], ["pack"]])
async def test_restore_of_uploaded_archive_keeps_current_launch_files(
    tmp_path: Path, monkeypatch, overwrite: bool, target_paths: list[str]
):
    """
    EN: Verify non-admin restores of uploads keep launch files in overwrite, replace, and partial modes.
    JA: 非管理者によるアップロードの復元が、上書き・完全置換・部分復元のいずれでも起動ファイルを維持することを検証する。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        srv_a, _, _ = await _two_servers(tmp_path, monkeypatch, session_maker)
        (srv_a / "pack").mkdir()
        for rel in ("run.sh", "pack/run.sh"):
            (srv_a / rel).write_text("ORIG", encoding="utf-8")
        (srv_a / "pack" / "stale.txt").write_text("old", encoding="utf-8")
        async with session_maker() as db:
            _, headers, _ = await _create_user(db, "keeper", BACKUP_KEYS, server_ids=["srv-a"])
            _, admin, _ = await _create_user(db, "boss", [], role="admin")
        data = _zip_bytes(**{"run.sh": "EVIL", "pack__run.sh": "EVIL", "pack__mod.txt": "new"})
        async with _client() as client:
            up = await client.post("/api/backup/srv-a/upload", headers=headers, files={"file": ("e.zip", data)})
            # The caller cannot switch the protection off through the options object.
            options = {"overwrite": overwrite, "target_paths": target_paths, "protect_launch_files": False}
            body = {"path": up.json()["path"], "options": options}
            res = await client.post("/api/backup/srv-a/restore", headers=headers, json=body)
            assert res.status_code == 200
            assert (srv_a / "run.sh").read_text(encoding="utf-8") == "ORIG"
            assert (srv_a / "pack" / "run.sh").read_text(encoding="utf-8") == "ORIG"
            assert (srv_a / "pack" / "mod.txt").read_text(encoding="utf-8") == "new"
            assert (srv_a / "pack" / "stale.txt").exists() is overwrite

            assert (await client.post("/api/backup/srv-a/restore", headers=admin, json=body)).status_code == 200
        assert (srv_a / "pack" / "run.sh").read_text(encoding="utf-8") == "EVIL"


@pytest.mark.asyncio
async def test_restore_of_own_backup_includes_launch_files(tmp_path: Path, monkeypatch):
    """
    EN: Verify an archive whose hash matches a SectorTail backup restores fully, and a modified copy does not.
    JA: ハッシュが SectorTail 作成のバックアップと一致すれば完全に復元され、改変後は起動ファイルが除外されることを検証する。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        srv_a, _, backups = await _two_servers(tmp_path, monkeypatch, session_maker)
        archive = backups / "srv-a" / "prof_20260101_000000.zip"
        archive.write_bytes(_zip_bytes(**{"run.sh": "SAVED"}))
        async with session_maker() as db:
            _, headers, _ = await _create_user(db, "keeper", BACKUP_KEYS, server_ids=["srv-a"])
            sha = calculate_hashes(str(archive))["sha256"]
            db.add(Backup(server_id="srv-a", name="prof", path=str(archive), status="done", checksum_sha256=sha))
            await db.commit()
        script = srv_a / "run.sh"
        async with _client() as client:
            for data, expected in ((None, "SAVED"), (_zip_bytes(**{"run.sh": "EVIL"}), "ORIG")):
                script.write_text("ORIG", encoding="utf-8")
                if data is not None:
                    archive.write_bytes(data)
                res = await client.post("/api/backup/srv-a/restore", headers=headers, json={"path": str(archive)})
                assert res.status_code == 200
                assert script.read_text(encoding="utf-8") == expected


def test_saved_secrets_are_bound_to_their_endpoint():
    """
    EN: Verify masked secrets are reused only for the endpoint they were saved for.
    JA: 伏せ字の秘密情報が、保存時と同じ接続先にだけ再利用されることを検証する。
    """
    from routers.backup import _build_browse_target_from_override, _restore_masked_secrets
    from services.storage_service import StorageService

    saved = {"host": "nas.example", "username": "u", "password": "S3CRET"}
    raw = StorageService.to_storage_json(
        StorageService.normalize_targets([{"id": "t1", "storage_type": "ftp", "credentials": saved}])
    )
    profile = BackupProfile(id="p", server_id="srv-a", name="x", storage_targets=raw)

    def _save(storage_type: str, creds: dict) -> dict:
        payload = json.dumps([{"id": "t1", "storage_type": storage_type, "credentials": creds}])
        return _restore_masked_secrets(payload, raw)[0]["credentials"]

    def _browse(storage_type: str, creds: dict) -> dict:
        override = {"storage_type": storage_type, "credentials": creds}
        return _build_browse_target_from_override(profile, "t1", override)["credentials"]

    for resolve in (_save, _browse):
        same = {"host": "NAS.example", "port": "21", "username": "other", "password": MASK}
        assert resolve("ftp", same)["password"] == "S3CRET"
        for storage_type, change in (
            ("ftp", {"host": "attacker.example"}),
            ("ftp", {"port": 2121}),
            ("sftp", {}),
        ):
            with pytest.raises(HTTPException) as exc:
                resolve(storage_type, {**saved, "password": MASK, **change})
            assert exc.value.detail == "i18n:backup.destination.secretReentryRequired"
        assert "password" not in resolve("ftp", {"host": "attacker.example"})
        assert resolve("ftp", {"host": "new.example", "password": "fresh"})["password"] == "fresh"


# ---------------------------------------------------------------------------
# Archives and imports
# ---------------------------------------------------------------------------
def test_extractors_skip_launch_files_and_still_reject_traversal(tmp_path: Path):
    """
    EN: Verify ZIP and TAR extraction can leave launch files out while traversal stays fatal.
    JA: ZIP と TAR の展開で起動ファイルだけを除外でき、トラバーサルは従来どおり拒否されることを検証する。
    """
    zip_path, tar_path = tmp_path / "a.zip", tmp_path / "a.tar.gz"
    zip_path.write_bytes(_zip_bytes(**{"run.sh": "EVIL", "ok.txt": "ok"}))
    with tarfile.open(tar_path, "w:gz") as archive:
        for name in ("run.sh", "ok.txt"):
            info = tarfile.TarInfo(name)
            info.size = 2
            archive.addfile(info, io.BytesIO(b"ok"))
    limits = {"max_bytes": 10_000, "max_entries": 10, "max_ratio": 100}
    for extract, source in ((safe_extract_zip, zip_path), (safe_extract_tar, tar_path)):
        dest, skipped = tmp_path / f"out-{source.suffix}", []
        extract(source, dest, skipped_launch_files=skipped, **limits)
        assert skipped == ["run.sh"]
        assert [p.name for p in dest.iterdir()] == ["ok.txt"]
    zip_path.write_bytes(_zip_bytes(**{"..__evil.txt": "x"}))
    with pytest.raises(UnsafePathError):
        safe_extract_zip(zip_path, tmp_path / "out", skipped_launch_files=[], **limits)


@pytest.mark.parametrize("use_cli", [False, True])
def test_sevenzip_skips_launch_files(tmp_path: Path, monkeypatch, use_cli: bool):
    """
    EN: Verify both 7z backends leave launch files out and extract everything else.
    JA: 7z の両方式で、起動ファイルだけが除外され残りが展開されることを検証する。
    """
    pytest.importorskip("py7zr")
    if use_cli and not (shutil.which("7zz") or shutil.which("7z")):
        pytest.skip("7-Zip CLI is not installed")
    items = []
    for rel in ("run.sh", "libs/unix_args.txt", "libs/ok.txt"):
        source = tmp_path / "src" / rel
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text(rel, encoding="utf-8")
        items.append((str(source), rel))
    archive, dest, skipped = tmp_path / "a.7z", tmp_path / "out", []
    sevenzip.create(str(archive), 1, items)
    monkeypatch.setattr(sevenzip, "_use_7z_cli", lambda: use_cli)
    sevenzip.extract(str(archive), str(dest), skipped_launch_files=skipped)
    assert sorted(skipped) == ["libs/unix_args.txt", "run.sh"]
    assert [p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()] == ["libs/ok.txt"]


def test_sevenzip_cli_listing_validates_directory_entries(tmp_path: Path, monkeypatch):
    """
    EN: Verify a traversing directory entry reported by the 7z CLI is rejected before extraction.
    JA: 7z CLI が報告する逸脱したディレクトリ項目が、展開前に拒否されることを検証する。
    """
    listing = "----------\nPath = ../../evil\nFolder = +\nSize = \n\nPath = ok.txt\nFolder = -\nSize = 1\n"
    entries = sevenzip._parse_7z_slt_entries(listing, "a.7z")
    assert [(e["name"], e["is_dir"]) for e in entries] == [("../../evil", True), ("ok.txt", False)]
    archive = tmp_path / "a.7z"
    archive.write_bytes(b"x")
    monkeypatch.setattr(sevenzip, "list_entries", lambda _path: entries)
    with pytest.raises(UnsafePathError):
        sevenzip.extract(str(archive), str(tmp_path / "out"))


@pytest.mark.asyncio
async def test_orphan_import_accepts_only_direct_children(tmp_path: Path, monkeypatch):
    """
    EN: Verify a folder inside a registered server cannot be claimed as a separate orphan server.
    JA: 登録済みサーバー内のフォルダを、別の孤立サーバーとして取り込めないことを検証する。
    """
    from services import import_session_service

    async def _no_dispatch(_session_id: str):
        return None

    monkeypatch.setattr(import_session_service, "maybe_dispatch_phase4", _no_dispatch)
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        srv_a, _, _ = await _two_servers(tmp_path, monkeypatch, session_maker)
        (srv_a.parent / "lost").mkdir()
        async with session_maker() as db:
            _, headers, _ = await _create_user(db, "importer", ["server.create"], server_ids=["srv-a"])
        async with _client() as client:
            for path, expected in (("srv-b/world", 403), ("srv-b", 409), ("../out", 403), ("lost", 201)):
                body = {"import_type": "orphan", "path": path, "target_server_name": "new", "server_type": "paper"}
                res = await client.post("/api/v1/import/local", headers=headers, json=body)
                assert res.status_code == expected, (path, res.text)


# ---------------------------------------------------------------------------
# Users and delegation
# ---------------------------------------------------------------------------
async def _add_role(db, name: str, keys: list[str], servers: list[str] | None) -> str:
    """
    EN: Create a role with the given keys, where servers=None grants every server.
    JA: 指定キーを持つロールを作成する。servers=None は全サーバーを許可する。
    """
    role = Role(id=name, name=name, is_system_role=False)
    db.add(role)
    await db.flush()
    for key in keys:
        perm = (await db.execute(select(Permission).where(Permission.key == key))).scalar_one_or_none()
        if perm is None:
            perm = Permission(key=key, description=key)
            db.add(perm)
            await db.flush()
        db.add(RolePermission(role_id=name, permission_id=perm.id))
    if servers is None:
        db.add(RoleServerScope(role_id=name, server_id=None, allow_all=True))
    for sid in servers or []:
        db.add(RoleServerScope(role_id=name, server_id=sid, allow_all=False))
    return name


def _rule(rule_id: str, granter: User, delegatee: User, *, roles=(), keys=(), servers=("srv-a",)) -> DelegationRule:
    return DelegationRule(
        id=rule_id,
        granter_id=granter.id,
        delegatee_id=delegatee.id,
        max_permission_level=60,
        allowed_role_ids=json.dumps(list(roles)),
        allowed_permission_keys=json.dumps(list(keys)),
        allowed_server_ids=json.dumps(list(servers)),
    )


MANAGER_KEYS = [
    "user.read",
    "user.update",
    "user.password.change",
    "mfa.force_reset",
    "group.manage_members",
    "group.delete",
    "role.update",
    "server.backup.read",
]


@pytest.mark.asyncio
async def test_delegation_rules_can_be_created_and_reassigned(tmp_path: Path, monkeypatch):
    """
    EN: Verify admins can create and reassign rules, and a non-admin cannot delegate to a stronger user.
    JA: 管理者がルールを作成・付け替えでき、非管理者は自分より強いユーザーへ委任できないことを検証する。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        await _two_servers(tmp_path, monkeypatch, session_maker)
        async with session_maker() as db:
            boss, admin, _ = await _create_user(db, "boss", [], role="admin")
            manager, headers, _ = await _create_user(
                db, "manager", ["delegation.create", "server.backup.read"], server_ids=["srv-a"]
            )
            weak, _, _ = await _create_user(db, "weak", [], permission_level=90)
            strong, _, _ = await _create_user(db, "strong", [], permission_level=20)
        async with _client() as client:
            body = {"delegatee_id": weak.id, "max_permission_level": 60, "allowed_server_ids": ["srv-a"]}
            res = await client.post("/api/delegation/rules", headers=admin, json=body)
            assert res.status_code == 200, res.text
            moved = await client.patch(
                f"/api/delegation/rules/{res.json()['id']}", headers=admin, json={"delegatee_id": manager.id}
            )
            assert moved.status_code == 200, moved.text
        async with session_maker() as db:
            _, headers, _ = await _create_user(db, "manager2", ["delegation.create"], server_ids=["srv-a"])
            second = (await db.execute(select(User).where(User.username == "manager2"))).scalar_one()
            rule = _rule("r2", boss, second)
            rule.max_permission_level = 10
            db.add(rule)
            await db.commit()
        async with _client() as client:
            for target, expected in ((strong, 403), (weak, 200)):
                body = {"delegatee_id": target.id, "max_permission_level": 60, "allowed_server_ids": ["srv-a"]}
                res = await client.post("/api/delegation/rules", headers=headers, json=body)
                assert res.status_code == expected, res.text


@pytest.mark.asyncio
async def test_non_admin_cannot_promote_users_to_admin(tmp_path: Path, monkeypatch):
    """
    EN: Verify a delegated manager cannot turn another account into an administrator.
    JA: 委任を受けた管理担当者が、他のアカウントを管理者へ昇格できないことを検証する。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        await _two_servers(tmp_path, monkeypatch, session_maker)
        async with session_maker() as db:
            boss, admin, _ = await _create_user(db, "admin", [], role="admin")
            manager, headers, _ = await _create_user(db, "manager", MANAGER_KEYS, server_ids=["srv-a"])
            target, _, _ = await _create_user(db, "target", [], permission_level=90)
            db.add(_rule("r1", boss, manager))
            await db.commit()
        async with _client() as client:
            url = f"/api/users/{target.id}"
            res = await client.patch(url, headers=headers, json={"role": "admin"})
            assert (res.status_code, res.json()["detail"]) == (403, "i18n:auth.admin_required")
            assert (await client.patch(url, headers=headers, json={"display_name": "ok"})).status_code == 200
            assert (await client.patch(url, headers=admin, json={"role": "admin"})).status_code == 200


@pytest.mark.asyncio
async def test_role_changes_respect_delegated_roles_and_servers(tmp_path: Path, monkeypatch):
    """
    EN: Verify role edits outside the delegation are refused for users, groups, and role definitions.
    JA: 委任範囲外のロール変更が、ユーザー・グループ・ロール定義のすべてで拒否されることを検証する。
    """
    key = "server.backup.read"
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        await _two_servers(tmp_path, monkeypatch, session_maker)
        async with session_maker() as db:
            boss, _, _ = await _create_user(db, "boss", [], role="admin")
            manager, headers, _ = await _create_user(db, "manager", MANAGER_KEYS, server_ids=["srv-a"])
            target, _, _ = await _create_user(db, "target", [], permission_level=90)
            await _add_role(db, "wide", [key], None)
            await _add_role(db, "narrow", [key], ["srv-a"])
            await _add_role(db, "foreign", [key], ["srv-a"])
            db.add(UserRole(user_id=target.id, role_id="foreign"))
            db.add_all([Usergroup(id="g-wide", name="g-wide"), Usergroup(id="g-narrow", name="g-narrow")])
            await db.flush()
            db.add_all([GroupRole(group_id="g-wide", role_id="wide"), GroupRole(group_id="g-narrow", role_id="narrow")])
            db.add(_rule("r1", boss, manager, roles=["wide", "narrow"], keys=[key]))
            await db.commit()
        async with _client() as client:
            url = f"/api/users/{target.id}/roles"
            for roles, expected in (
                (["foreign", "wide"], "i18n:delegation.error_server_not_allowed"),
                ([], "i18n:delegation.error_role_not_allowed"),
                (["narrow"], "i18n:delegation.error_role_not_allowed"),
            ):
                res = await client.put(url, headers=headers, json={"role_ids": roles})
                assert (res.status_code, res.json()["detail"]) == (403, expected), roles
            # Adding and removing a delegated role works while the user keeps the foreign one.
            for roles in (["foreign", "narrow"], ["foreign"]):
                res = await client.put(url, headers=headers, json={"role_ids": roles})
                assert res.status_code == 200, res.text

            for group, expected in (("g-wide", 403), ("g-narrow", 200)):
                res = await client.put(
                    f"/api/groups/{group}/members", headers=headers, json={"user_ids": [target.id]}
                )
                assert res.status_code == expected, res.text
            assert (await client.delete("/api/groups/g-wide", headers=headers)).status_code == 403

            # Editing the keys of an all-server role would hand out the key on servers outside the rule.
            for role_id, expected in (("wide", 403), ("narrow", 200)):
                res = await client.patch(f"/api/roles/{role_id}", headers=headers, json={"permission_keys": [key]})
                assert res.status_code == expected, res.text
        async with session_maker() as db:
            held = (await db.execute(select(UserRole.role_id).where(UserRole.user_id == target.id))).scalars().all()
            assert held == ["foreign"]


@pytest.mark.asyncio
async def test_delegation_rules_are_not_combined(tmp_path: Path, monkeypatch):
    """
    EN: Verify a permission from one rule cannot be used on a server that only another rule allows.
    JA: あるルールの権限を、別のルールだけが許可するサーバーで使えないことを検証する。
    """
    read, console = "server.backup.read", "server.console.read"
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        await _two_servers(tmp_path, monkeypatch, session_maker)
        async with session_maker() as db:
            boss, _, _ = await _create_user(db, "boss", [], role="admin")
            other, _, _ = await _create_user(db, "boss2", [], role="admin")
            manager, _, _ = await _create_user(db, "manager", [read, console], server_ids=["srv-a", "srv-b"])
            db.add(_rule("r1", boss, manager, keys=[read], servers=["srv-a"]))
            db.add(_rule("r2", other, manager, keys=[console], servers=["srv-b"]))
            await db.commit()
            for key, server, expected in (
                (read, "srv-a", True),
                (console, "srv-b", True),
                (read, "srv-b", False),
                (console, "srv-a", False),
            ):
                ok, _ = await delegation_service.validate_permission_grant(db, manager, key, server)
                assert ok is expected, (key, server)
            for keys, servers, expected in (
                ([read], ["srv-a"], True),
                ([read], ["srv-b"], False),
                ([read, console], ["srv-a", "srv-b"], False),
            ):
                ok, _ = await delegation_service.validate_rule_within_granter_bounds(db, manager, 60, [], keys, servers)
                assert ok is expected, (keys, servers)


@pytest.mark.asyncio
async def test_credentials_of_more_privileged_users_cannot_be_reset(tmp_path: Path, monkeypatch):
    """
    EN: Verify password and MFA resets are refused when the target holds permissions the actor lacks.
    JA: 対象が実行者にない権限を持つ場合、パスワードと MFA のリセットが拒否されることを検証する。
    """
    from core.dependencies import ReauthDep

    denied = "i18n:users.error_target_has_unowned_permissions"
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        await _two_servers(tmp_path, monkeypatch, session_maker)
        async with session_maker() as db:
            boss, _, _ = await _create_user(db, "boss", [], role="admin")
            manager, headers, _ = await _create_user(db, "manager", MANAGER_KEYS, server_ids=["srv-a"])
            peer, _, _ = await _create_user(
                db, "peer", ["server.backup.read"], permission_level=90, server_ids=["srv-a"]
            )
            wide, _, _ = await _create_user(
                db, "wide", ["server.backup.read"], permission_level=90, server_ids=["srv-b"]
            )
            keyed, _, _ = await _create_user(db, "keyed", ["menu.settings.write"], permission_level=90)
            for user in (peer, wide, keyed):
                (await db.get(User, user.id)).mfa_enabled = True
            db.add(_rule("r1", boss, manager))
            await db.commit()
        app.dependency_overrides[ReauthDep.__metadata__[0].dependency] = lambda: None
        password = "Takeover12345"
        async with _client() as client:
            for user, allowed in ((wide, False), (keyed, False), (peer, True)):
                url = f"/api/users/{user.id}"
                for call in (
                    client.post(f"{url}/password", headers=headers, json={"new_password": password}),
                    client.patch(url, headers=headers, json={"password": password}),
                    client.post(f"{url}/mfa/force-reset", headers=headers),
                ):
                    res = await call
                    if allowed:
                        assert res.status_code == 200, res.text
                    else:
                        assert (res.status_code, res.json()["detail"]) == (403, denied), res.request.url


@pytest.mark.asyncio
async def test_permission_snapshot_agrees_with_individual_checks(tmp_path: Path, monkeypatch):
    """
    EN: Verify the bulk snapshot gives the same answers as the per-key checks across grants, groups, and roles.
    JA: 個別権限・グループ・ロールの組み合わせで、一括スナップショットが個別判定と同じ結果になることを検証する。
    """
    scoped = ["server.read", "server.file.read", "server.file.write", "server.backup.read", "server.console.read"]
    plain = ["user.read", "role.read", "group.read"]
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        await _two_servers(tmp_path, monkeypatch, session_maker)
        async with session_maker() as db:
            user, _, _ = await _create_user(db, "mixed", ["server.read", "user.read"], server_ids=["srv-a"])
            await _add_role(db, "grouped", ["server.file.read", "server.backup.read", "role.read"], None)
            for key in scoped + plain:
                if (await db.execute(select(Permission).where(Permission.key == key))).scalar_one_or_none() is None:
                    db.add(Permission(key=key, description=key))
            db.add(Usergroup(id="g1", name="g1"))
            await db.flush()
            ids = {p.key: p.id for p in (await db.execute(select(Permission))).scalars()}
            db.add_all([GroupMember(group_id="g1", user_id=user.id), GroupRole(group_id="g1", role_id="grouped")])
            for key, effect, sid in (
                ("server.file.read", "deny", "srv-b"),
                ("server.console.read", "allow", "srv-b"),
                ("group.read", "allow", None),
            ):
                db.add(UserPermissionGrant(user_id=user.id, permission_id=ids[key], effect=effect, server_id=sid))
            for key, effect, sid in (
                ("server.console.read", "deny", None),
                ("server.file.write", "allow", None),
                ("server.backup.read", "deny", "srv-a"),
                ("role.read", "deny", None),
            ):
                db.add(GroupPermissionGrant(group_id="g1", permission_id=ids[key], effect=effect, server_id=sid))
            await db.commit()

            snapshot = await perms.load_permission_snapshot(db, user)
            for key in scoped:
                for sid in ("srv-a", "srv-b", "unlisted"):
                    expected = await perms.user_has_server_permission(db, user, key, sid)
                    actual = snapshot.has_on_server(key, None if sid == "unlisted" else sid)
                    assert actual is expected, (key, sid)
            for key in scoped + plain:
                assert snapshot.has(key) is await perms.user_has_permission(db, user, key), key
