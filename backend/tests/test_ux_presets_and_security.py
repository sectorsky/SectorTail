# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Regression test suite verifying UX presets, streaming backup encryption, scoped permissions, i18n formatting, and input guards.
JA: UX プリセット、ストリーミング暗号化バックアップ、スコープ権限分離、多言語整形、および入力バリデーションを検証する回帰テスト。
"""

from __future__ import annotations

import asyncio
import time
import uuid
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from core import config as _config_mod
from core.crypto import encrypt_str
from core.security import create_access_token, decode_access_token, hash_password
from database import Base, get_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import (
    AppSetting,
    Backup,
    MinecraftServer,
    Notification,
    OAuthClientSecret,
    Permission,
    Role,
    RolePermission,
    RoleServerScope,
    User,
    UserRole,
)
from services import session_registry
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@asynccontextmanager
async def _isolated_db(tmp_path: Path, monkeypatch):
    """
    EN: Create an isolated temporary SQLite async database and restore FastAPI dependency overrides on exit.
    JA: 一時 SQLite 非同期データベースを構築し、終了時に依存性オーバーライドを復元する。
    """
    import database as db_module

    db_file = tmp_path / f"ux_sec_{id(tmp_path)}_{time.time_ns()}.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(engine, expire_on_commit=False)
    prev_overrides = dict(app.dependency_overrides)

    async def _override_get_db():
        async with session_maker() as s:
            yield s

    monkeypatch.setattr(db_module, "AsyncSessionLocal", session_maker)
    monkeypatch.setattr(db_module, "get_db", _override_get_db)
    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield session_maker
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(prev_overrides)
        await engine.dispose()


async def _create_user_with_role(
    db,
    username: str,
    perm_keys: list[str],
    *,
    role: str = "user",
    server_ids: list[str] | None = None,
    allow_all: bool = False,
) -> tuple[User, dict[str, str]]:
    """
    EN: Create a persistent user, optionally attach a custom scoped role, and build Bearer auth headers.
    JA: テスト用ユーザーと任意スコープ付きロールを作成し、Bearer 認証ヘッダーを返す。
    """
    uid = str(uuid.uuid4())
    user = User(
        id=uid,
        username=username,
        display_name=username,
        hashed_password=hash_password("StrongPass123!"),
        role=role,
        is_active=True,
    )
    db.add(user)
    await db.flush()

    if perm_keys:
        r = Role(name=f"role_{username}_{uuid.uuid4().hex[:6]}", description="test role", is_system_role=False)
        db.add(r)
        await db.flush()
        for key in perm_keys:
            perm = (await db.execute(select(Permission).where(Permission.key == key))).scalar_one_or_none()
            if perm is None:
                perm = Permission(key=key, description=key)
                db.add(perm)
                await db.flush()
            db.add(RolePermission(role_id=r.id, permission_id=perm.id))
        if allow_all:
            db.add(RoleServerScope(role_id=r.id, server_id=None, allow_all=True))
        elif server_ids:
            for sid in server_ids:
                db.add(RoleServerScope(role_id=r.id, server_id=sid, allow_all=False))
        db.add(UserRole(user_id=user.id, role_id=r.id))
    token = create_access_token({"sub": user.username, "role": user.role, "tv": 0})
    claims = decode_access_token(token)
    await session_registry.register_session(db, user, claims["jti"])
    await db.commit()
    return user, {"Authorization": f"Bearer {token}"}


def test_stenc1_streaming_multichunk_empty_tamper_and_cancel(tmp_path: Path):
    """
    EN: Verify STENC1 multi-chunk streaming roundtrip, empty file handling, tamper/truncation rejection, and cancel cleanup.
    JA: STENC1 の複数チャンク暗号化/復号、空ファイル処理、改ざん・切り詰め検知、およびキャンセル時の一時ファイル掃除を検証する。
    """
    from services.backup_runtime import (
        _STENC_MAGIC,
        BackupCancelled,
        decrypt_file_to,
        encrypt_file,
        encrypt_file_with_progress,
        is_encrypted_backup_file,
    )

    payload = (b"SectorTailBlock!" * 80000) + b"TAIL"  # > 1.2 MiB multi-chunk payload
    src = tmp_path / "world_backup.zip"
    src.write_bytes(payload)
    encrypt_file(str(src), "CorrectPass#42")

    raw_enc = src.read_bytes()
    assert raw_enc.startswith(_STENC_MAGIC)
    assert is_encrypted_backup_file(str(src)) is True

    dst = tmp_path / "decrypted.zip"
    decrypt_file_to(str(src), str(dst), "CorrectPass#42")
    assert dst.read_bytes() == payload

    with pytest.raises(ValueError, match="decryption_failed"):
        decrypt_file_to(str(src), str(tmp_path / "wrong.zip"), "WrongPass#99")

    # Tamper a byte near the end of ciphertext
    tampered = tmp_path / "tampered.zip.enc"
    buf = bytearray(raw_enc)
    buf[-10] ^= 0xFF
    tampered.write_bytes(bytes(buf))
    with pytest.raises(ValueError, match="decryption_failed"):
        decrypt_file_to(str(tampered), str(tmp_path / "tampered_out.zip"), "CorrectPass#42")

    # Truncate trailing bytes
    truncated = tmp_path / "truncated.zip.enc"
    truncated.write_bytes(raw_enc[:-8])
    with pytest.raises(ValueError, match="decryption_failed"):
        decrypt_file_to(str(truncated), str(tmp_path / "trunc_out.zip"), "CorrectPass#42")

    # Append trailing garbage bytes
    appended = tmp_path / "appended.zip.enc"
    appended.write_bytes(raw_enc + b"\x00\x01\x02")
    with pytest.raises(ValueError, match="decryption_failed"):
        decrypt_file_to(str(appended), str(tmp_path / "append_out.zip"), "CorrectPass#42")

    # Empty 0-byte file roundtrip
    empty = tmp_path / "empty.zip"
    empty.write_bytes(b"")
    encrypt_file(str(empty), "CorrectPass#42")
    assert is_encrypted_backup_file(str(empty)) is True
    empty_dec = tmp_path / "empty_out.zip"
    decrypt_file_to(str(empty), str(empty_dec), "CorrectPass#42")
    assert empty_dec.read_bytes() == b""

    # Cancellation during encryption leaves no leftover temp files
    cancel_src = tmp_path / "cancel_me.zip"
    cancel_src.write_bytes(b"x" * (1024 * 1024 + 512))
    with pytest.raises(BackupCancelled):
        encrypt_file_with_progress(str(cancel_src), "Pass123!", None, cancel_check=lambda: True)
    leftover_tmps = [p for p in tmp_path.iterdir() if "stenc.tmp" in p.name]
    assert leftover_tmps == []


@pytest.mark.asyncio
async def test_restore_safety_backup_no_deadlock_under_server_lock(tmp_path: Path, monkeypatch):
    """
    EN: Verify _create_safety_backup produces a valid snapshot while caller holds the server backup lock without deadlocking.
    JA: リストア処理でサーバーロック保持中に _create_safety_backup を呼び出してもデッドロックせず安全バックアップが生成されることを検証する。
    """
    from services import backup_restore, backup_state

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        monkeypatch.setattr(_config_mod.settings, "BACKUP_DIR", str(tmp_path / "backups"))
        srv_dir = tmp_path / "srv1"
        srv_dir.mkdir(parents=True)
        (srv_dir / "world").mkdir()
        (srv_dir / "world" / "level.dat").write_bytes(b"minecraft-level-data")

        async with session_maker() as db:
            db.add(
                MinecraftServer(
                    id="srv-lock-1",
                    name="srv1",
                    display_name="Srv1",
                    server_type="paper",
                    mc_version="1.21.1",
                    port=25565,
                    directory=str(srv_dir),
                )
            )
            await db.commit()

        async with backup_state.get_lock("srv-lock-1"):
            safety_info = await asyncio.wait_for(
                backup_restore._create_safety_backup("srv-lock-1", str(srv_dir), None),
                timeout=10.0,
            )

        assert safety_info is not None
        safety_path = safety_info["path"]
        assert Path(safety_path).is_file()
        with zipfile.ZipFile(safety_path, "r") as zf:
            assert any("level.dat" in name for name in zf.namelist())

        async with session_maker() as db:
            rows = (await db.execute(select(Backup).where(Backup.server_id == "srv-lock-1"))).scalars().all()
            assert len(rows) == 1
            assert rows[0].profile_id is None


@pytest.mark.asyncio
async def test_scoped_oauth_clients_vault_and_cloud_remote_path_precedence(tmp_path: Path, monkeypatch):
    """
    EN: Verify server-scoped backup users can inspect configured OAuth client IDs without secrets, and cloud adapters prefer remote_path.
    JA: バックアップ権限を持つ一般ユーザーがクライアントシークレットを除いた OAuth クライアントIDを取得でき、クラウド実装が remote_path を優先することを検証する。
    """
    from services.storage.cloud import DriveStorageAdapter, OneDriveStorageAdapter

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        async with session_maker() as db:
            db.add(
                OAuthClientSecret(
                    provider="google_drive",
                    client_id="vault-client-id-123",
                    client_secret_encrypted=encrypt_str("super-secret-value"),
                )
            )
            db.add(
                MinecraftServer(
                    id="srv-oauth-1",
                    name="o1",
                    display_name="O1",
                    server_type="paper",
                    mc_version="1.21.1",
                    port=25565,
                    directory=str(tmp_path / "srv_o1"),
                )
            )
            _, ok_headers = await _create_user_with_role(
                db, "backup_op", ["server.backup.create"], server_ids=["srv-oauth-1"]
            )
            _, denied_headers = await _create_user_with_role(
                db, "other_user", ["server.backup.read"], server_ids=["srv-oauth-1"]
            )

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r_ok = await client.get("/api/backup/srv-oauth-1/oauth-clients", headers=ok_headers)
            assert r_ok.status_code == 200
            clients = r_ok.json().get("clients", [])
            gd = next(c for c in clients if c["provider"] == "google_drive")
            assert gd["client_id"] == "vault-client-id-123"
            assert gd["has_client_secret"] is True
            assert "client_secret" not in gd
            assert "client_secret_encrypted" not in gd

            r_denied = await client.get("/api/backup/srv-oauth-1/oauth-clients", headers=denied_headers)
            assert r_denied.status_code == 403

    # Verify DriveStorageAdapter & OneDriveStorageAdapter remote_path priority over credentials.folder_id
    gd_adapter = DriveStorageAdapter(
        {
            "type": "google_drive",
            "name": "gd",
            "remote_path": "unified_drive_folder",
            "credentials": {"access_token": "tok", "folder_id": "older_folder_id"},
        }
    )
    assert gd_adapter._normalize_parent(gd_adapter.remote_path, gd_adapter.credentials) == "unified_drive_folder"

    od_adapter = OneDriveStorageAdapter(
        {
            "type": "onedrive",
            "name": "od",
            "remote_path": "unified_od_item",
            "credentials": {"access_token": "tok", "folder_id": "older_od_id"},
        }
    )
    assert (od_adapter.remote_path or od_adapter.credentials.get("folder_id")) == "unified_od_item"


@pytest.mark.asyncio
async def test_server_create_writes_eula_and_relaxed_system_info_and_discord_scope(tmp_path: Path, monkeypatch):
    """
    EN: Verify server creation writes eula.txt when accepted, system/info allows server.create, and discord credentials enforce scope isolation.
    JA: サーバー作成時の EULA 同意に伴う eula.txt 自動生成、system/info の作成権限許可、および Discord 資格情報のスコープ境界を検証する。
    """
    from routers import servers as servers_router

    async def _noop_download(*args, **kwargs):
        return None

    async def _noop_notify(*args, **kwargs):
        return None

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        monkeypatch.setattr(_config_mod.settings, "SERVERS_DIR", str(tmp_path / "servers"))
        monkeypatch.setattr(servers_router, "_download_jar_for_server", _noop_download)
        monkeypatch.setattr(servers_router.srvnotify, "notify_server_event", _noop_notify)

        async with session_maker() as db:
            db.add(
                MinecraftServer(
                    id="srv-disc-1",
                    name="d1",
                    display_name="D1",
                    server_type="paper",
                    mc_version="1.21.1",
                    port=25565,
                    directory=str(tmp_path / "servers" / "d1"),
                )
            )
            db.add(
                MinecraftServer(
                    id="srv-disc-2",
                    name="d2",
                    display_name="D2",
                    server_type="paper",
                    mc_version="1.21.1",
                    port=25566,
                    directory=str(tmp_path / "servers" / "d2"),
                )
            )
            _, creator_headers = await _create_user_with_role(
                db, "creator", ["server.create", "server.discord.manage"], server_ids=["srv-disc-1"]
            )
            _, plain_headers = await _create_user_with_role(db, "plain", [])

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r_info_ok = await client.get("/api/servers/system/info", headers=creator_headers)
            assert r_info_ok.status_code == 200
            assert "memory_total_mb" in r_info_ok.json()

            r_info_deny = await client.get("/api/servers/system/info", headers=plain_headers)
            assert r_info_deny.status_code == 403

            r_create = await client.post(
                "/api/servers",
                headers=creator_headers,
                json={
                    "name": "eula_world",
                    "display_name": "EULA World",
                    "server_type": "paper",
                    "mc_version": "1.21.1",
                    "port": 25575,
                    "max_memory": "2G",
                    "min_memory": "1G",
                    "eula_accepted": True,
                },
            )
            assert r_create.status_code == 200, r_create.text
            body = r_create.json()
            assert body["eula_accepted"] is True
            eula_txt = Path(tmp_path / "servers" / "eula_world" / "eula.txt")
            assert eula_txt.is_file()
            assert "eula=true" in eula_txt.read_text(encoding="utf-8")

            # Server Discord credential management with server.discord.manage permission
            r_dc_create = await client.post(
                "/api/servers/srv-disc-1/discord/credentials",
                headers=creator_headers,
                json={
                    "name": "Srv1 Hook",
                    "kind": "webhook",
                    "scope": "server",
                    "secret_value": "https://discord.com/api/webhooks/123456/abcdef",
                },
            )
            assert r_dc_create.status_code == 200, r_dc_create.text
            cred_id = r_dc_create.json()["id"]

            # Block cross-server read and global inherit scope escape
            r_dc_cross = await client.get("/api/servers/srv-disc-2/discord/credentials", headers=creator_headers)
            assert r_dc_cross.status_code == 403

            r_escape = await client.post(
                "/api/servers/srv-disc-1/discord/credentials",
                headers=creator_headers,
                json={
                    "name": "Global Escape",
                    "kind": "webhook",
                    "scope": "global",
                    "secret_value": "https://discord.com/api/webhooks/123456/abcdef",
                },
            )
            assert r_escape.status_code == 400

            r_dc_del = await client.delete(
                f"/api/servers/srv-disc-1/discord/credentials/{cred_id}",
                headers=creator_headers,
            )
            assert r_dc_del.status_code == 200


@pytest.mark.asyncio
async def test_localized_alerts_and_notification_csv_export_security(tmp_path: Path, monkeypatch):
    """
    EN: Verify localized alert notification text, i18n URI param resolution, CSV UTF-8 BOM, and formula escaping.
    JA: ローカライズ済みアラート通知文面、URL エンコード i18n パラメータ解決、CSV BOM 付与、および数式インジェクション無害化を検証する。
    """
    from services import alert_notify, i18n_helper

    # Unit check for i18n_helper.resolve_i18n_text
    resolved_en = i18n_helper.resolve_i18n_text(
        "i18n:alerts.backup_proposal.message?server=My%20Srv%20%26%201&metric=CPU%20Usage",
        "en_US",
    )
    assert "My Srv & 1" in resolved_en
    assert "CPU Usage" in resolved_en
    assert i18n_helper.resolve_i18n_text("plain alert text", "ja_JP") == "plain alert text"

    async def _mock_setting(key: str, default: str = "") -> str:
        return "ja_JP" if key == "language" else default

    monkeypatch.setattr(alert_notify, "_get_setting", _mock_setting)
    text_ja = await alert_notify.build_notification_text(
        kind="fire",
        severity="critical",
        server_name="Survival",
        metric="cpu_percent",
        value=92.5,
        unit="%",
        operator="ge",
        threshold=85.0,
        fired_at="2026-01-01T00:00:00Z",
    )
    assert "cpu_percent" not in text_ja["title"]
    assert "CPU 使用率" in text_ja["title"]
    assert "重大" in text_ja["title"]
    assert "条件: 85.0% 以上" in text_ja["body"]
    # EN: The recipient reads the time on the clock of the application, not in UTC.
    # JA: 受け取った人が、UTC ではなくアプリケーションの時刻で読めることを確認する。
    assert "2026-01-01 09:00" in text_ja["body"]

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        async with session_maker() as db:
            db.add(
                Notification(
                    id="n-csv-1",
                    type="alert",
                    status="success",
                    title="=SUM(A1:A2)",
                    message="i18n:alerts.backup_proposal.message?server=Main%20Srv&metric=TPS",
                    progress=100,
                )
            )
            db.add(
                Notification(
                    id="n-csv-2",
                    type="backup",
                    status="failed",
                    title="+cmd|' /C calc'!A0",
                    message="@danger",
                    progress=0,
                )
            )
            _, headers = await _create_user_with_role(db, "notif_viewer", ["menu.notifications.read"])

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r = await client.get("/api/notifications/export?lang=ja_JP", headers=headers)
            assert r.status_code == 200
            assert r.content.startswith(b"\xef\xbb\xbf")
            csv_text = r.content.decode("utf-8-sig")
            assert "'=SUM(A1:A2)" in csv_text
            assert "'+cmd|" in csv_text
            assert "'@danger" in csv_text
            assert "Main Srv" in csv_text
            assert "i18n:" not in csv_text
            assert "通知ルール" in csv_text
            assert "完了" in csv_text


@pytest.mark.asyncio
async def test_settings_range_validation_and_player_whitelist_and_bedrock_kick(tmp_path: Path, monkeypatch):
    """
    EN: Verify settings numeric range enforcement, Java/Bedrock/Proxy whitelist config API, and Bedrock kick quoting.
    JA: 設定数値範囲バリデーション、Java/Bedrock/Proxy ホワイトリスト設定 API、および Bedrock キックのゲーマータグ引用符処理を検証する。
    """
    from routers import players as players_router

    dispatched: list[str] = []

    class _DummyProc:
        status = "running"

        async def send_command(self, cmd: str):
            dispatched.append(cmd)
            return True

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        java_dir = tmp_path / "java_srv"
        bds_dir = tmp_path / "bds_srv"
        java_dir.mkdir(parents=True)
        bds_dir.mkdir(parents=True)

        async with session_maker() as db:
            db.add(AppSetting(key="backup_max_count", value="10"))
            db.add(
                MinecraftServer(
                    id="srv-wl-java",
                    name="j1",
                    display_name="J1",
                    server_type="paper",
                    mc_version="1.21.1",
                    port=25565,
                    directory=str(java_dir),
                )
            )
            db.add(
                MinecraftServer(
                    id="srv-wl-bds",
                    name="b1",
                    display_name="B1",
                    server_type="bedrock",
                    mc_version="1.21.50",
                    port=19132,
                    directory=str(bds_dir),
                )
            )
            db.add(
                MinecraftServer(
                    id="srv-wl-proxy",
                    name="p1",
                    display_name="P1",
                    server_type="velocity",
                    mc_version="3.3.0",
                    port=25577,
                    directory=str(tmp_path / "proxy_srv"),
                )
            )
            _, admin_headers = await _create_user_with_role(db, "cfg_admin", [], role="admin")

        monkeypatch.setattr(players_router.MinecraftManager, "get", staticmethod(lambda sid: _DummyProc() if sid in ("srv-wl-java", "srv-wl-bds") else None))

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # Invalid ranges
            for bad_payload in (
                {"backup_max_count": "0"},
                {"metrics_interval_seconds": "2"},
                {"alert_eval_interval_seconds": "99999"},
                {"alert_smtp_port": "70000"},
                {"backup_max_count": "not-an-int"},
            ):
                r_bad = await client.patch("/api/settings", headers=admin_headers, json=bad_payload)
                assert r_bad.status_code == 400
                assert "invalid_range" in r_bad.json()["detail"]

            r_ok = await client.patch(
                "/api/settings",
                headers=admin_headers,
                json={"backup_max_count": "7", "metrics_interval_seconds": "10", "alert_smtp_port": ""},
            )
            assert r_ok.status_code == 200

            # Java whitelist config toggle (live command)
            r_j_on = await client.patch(
                "/api/players/srv-wl-java/whitelist/config",
                headers=admin_headers,
                json={"enabled": True},
            )
            assert r_j_on.status_code == 200
            assert r_j_on.json()["property_key"] == "white-list"
            assert r_j_on.json()["applied"] == "live"
            assert "whitelist on" in dispatched

            r_j_get = await client.get("/api/players/srv-wl-java/whitelist/config", headers=admin_headers)
            assert r_j_get.status_code == 200
            assert r_j_get.json()["enabled"] is True

            # Bedrock allowlist toggle & gamertag quoting on kick
            r_b_on = await client.patch(
                "/api/players/srv-wl-bds/whitelist/config",
                headers=admin_headers,
                json={"enabled": True},
            )
            assert r_b_on.status_code == 200
            assert r_b_on.json()["property_key"] == "allow-list"
            assert r_b_on.json()["applied"] == "restart_required"
            assert "allowlist reload" in dispatched

            r_kick = await client.post(
                "/api/players/srv-wl-bds/kick",
                headers=admin_headers,
                json={"player": "Alex Smith", "reason": "AFK check"},
            )
            assert r_kick.status_code == 200
            assert 'kick "Alex Smith" AFK check' in dispatched

            # Proxy whitelist config unsupported
            r_p_get = await client.get("/api/players/srv-wl-proxy/whitelist/config", headers=admin_headers)
            assert r_p_get.status_code == 200
            assert r_p_get.json()["supported"] is False

            r_p_patch = await client.patch(
                "/api/players/srv-wl-proxy/whitelist/config",
                headers=admin_headers,
                json={"enabled": True},
            )
            assert r_p_patch.status_code == 400
