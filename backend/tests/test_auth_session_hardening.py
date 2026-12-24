# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Regression test suite verifying baseline security hardening, data integrity, notification scoping, analytics aggregation, and automation behaviors.
JA: セキュリティ強化、データ整合性、通知スコープ分離、分析集計、およびオートメーション動作を検証する回帰テストスイート。
"""

from __future__ import annotations

import json
import tarfile
import time
import zipfile
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
import pyotp
import pytest
from apscheduler.triggers.cron import CronTrigger
from automation_helpers import make_profile
from core import config as _config_mod
from core.crypto import decrypt_str, encrypt_str
from core.security import create_access_token, decode_access_token, get_current_user, hash_password, require_admin
from database import Base, get_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import (
    AlertIncident,
    AlertIncidentEntry,
    AlertRule,
    AppSetting,
    AuditLog,
    BackupProfile,
    MetricRollup,
    MinecraftServer,
    Notification,
    NotificationRead,
    Permission,
    Role,
    RolePermission,
    RoleServerScope,
    ServerMetric,
    User,
    UserRole,
    UserSession,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@asynccontextmanager
async def _isolated_db(tmp_path: Path, monkeypatch):
    """
    EN: Create an isolated temporary SQLite async database and restore FastAPI dependency overrides on exit.
    JA: 一時 SQLite 非同期データベースを構築し、終了時にエンジン破棄および FastAPI 依存性オーバーライドを復元する。
    """
    import database as db_module

    db_file = tmp_path / f"wave0_{id(tmp_path)}_{time.time_ns()}.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(db_module, "AsyncSessionLocal", session_maker)
    prev_overrides = dict(app.dependency_overrides)

    async def _override_get_db():
        async with session_maker() as s:
            yield s

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield session_maker
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(prev_overrides)
        await engine.dispose()


async def _grant_role(
    db,
    user: User,
    role_name: str,
    perm_keys: list[str],
    *,
    server_ids: list[str] | None = None,
    allow_all: bool = False,
) -> Role:
    """
    EN: Ensure permissions exist and assign a custom role with optional server scopes to a user.
    JA: 指定パーミッション群を持つロールを作成し、任意サーバー範囲付きでユーザーに割り当てる。
    """
    role = Role(name=role_name, description=role_name, is_system_role=False)
    db.add(role)
    await db.flush()
    for key in perm_keys:
        perm = (await db.execute(select(Permission).where(Permission.key == key))).scalar_one_or_none()
        if perm is None:
            perm = Permission(key=key, description=key)
            db.add(perm)
            await db.flush()
        db.add(RolePermission(role_id=role.id, permission_id=perm.id))
    if allow_all:
        db.add(RoleServerScope(role_id=role.id, server_id=None, allow_all=True))
    elif server_ids:
        for sid in server_ids:
            db.add(RoleServerScope(role_id=role.id, server_id=sid, allow_all=False))
    db.add(UserRole(user_id=user.id, role_id=role.id))
    await db.commit()
    return role


# ===========================================================================
# 1. Security, Reauth, MFA, Sessions, RBAC, and Properties
# ===========================================================================


def test_server_properties_rcon_secret_exclusion_and_custom_key_deletion(tmp_path: Path):
    """
    EN: Verify rcon.password exclusion, protected key deletion guards, physical custom key removal, and Bedrock allow-list spec.
    JA: rcon.password の露出・上書き防止、保護キー削除抑止、任意カスタムキー削除、および Bedrock allow-list 定義を検証する。
    """
    from services.server_properties import read_categorized_properties, save_categorized_properties
    from services.server_properties_specs import BEDROCK_PROPERTIES_SPEC

    bedrock_keys = {item["key"] for item in BEDROCK_PROPERTIES_SPEC}
    assert "allow-list" in bedrock_keys
    assert "white-list" not in bedrock_keys

    srv_dir = tmp_path / "java_srv"
    srv_dir.mkdir(parents=True)
    props_file = srv_dir / "server.properties"
    props_file.write_text(
        "#Test\n"
        "server-port=25565\n"
        "enable-rcon=true\n"
        "rcon.password=SuperSecret123\n"
        "custom.alpha=one\n"
        "custom.beta=two\n",
        encoding="utf-8",
    )
    server = SimpleNamespace(
        name="java_srv",
        server_type="paper",
        mc_version="1.21.1",
        directory=str(srv_dir),
        port=25565,
        motd="Hello",
    )

    loaded = read_categorized_properties(server)
    assert "rcon.password" not in loaded["properties"]
    assert "rcon.password" not in loaded["custom_properties"]
    assert loaded["custom_properties"] == {"custom.alpha": "one", "custom.beta": "two"}

    updated = save_categorized_properties(
        server,
        {"rcon.password": "AttemptedOverwrite", "custom.alpha": "updated"},
        deleted_keys=["custom.beta", "rcon.password", "server-port", "enable-rcon"],
    )
    assert "rcon.password" not in updated["custom_properties"]
    assert updated["custom_properties"] == {"custom.alpha": "updated"}

    raw_text = props_file.read_text(encoding="utf-8")
    assert "rcon.password=SuperSecret123" in raw_text
    assert "AttemptedOverwrite" not in raw_text
    assert "server-port=25565" in raw_text
    assert "enable-rcon=true" in raw_text
    assert "custom.beta=" not in raw_text


@pytest.mark.asyncio
async def test_properties_api_blocks_rcon_password_key_aliases(tmp_path: Path, monkeypatch):
    """
    EN: Ensure key spellings that Java reads as rcon.password cannot change the secret through the properties API.
    JA: Java が rcon.password と解釈するキー表記を使っても、プロパティ API から秘密情報を変更できないことを検証する。
    """
    from services.server_properties import sync_properties_to_db

    srv_dir = tmp_path / "java_srv"
    srv_dir.mkdir()
    props_file = srv_dir / "server.properties"
    original = "server-port=25565\nenable-rcon=true\nrcon.port=25575\nrcon.password=SuperSecret123\n"
    props_file.write_text(original, encoding="utf-8")

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        admin = User(id="adm-1", username="adm1", hashed_password=hash_password("pw"), role="admin", is_active=True)
        server = MinecraftServer(
            id="srv-1",
            name="java_srv",
            server_type="paper",
            mc_version="1.21.1",
            directory=str(srv_dir),
            port=25565,
            port_secondary=25565,
            rcon_enabled=True,
            rcon_port=25575,
            rcon_password=encrypt_str("SuperSecret123"),
        )
        async with session_maker() as db:
            db.add_all([admin, server])
            await db.commit()
        app.dependency_overrides[get_current_user] = lambda: admin

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # EN: Surrounding whitespace is trimmed, so the protected key is recognized and ignored.
            # JA: 前後の空白は除去されるため、保護対象キーと判定されて無視される。
            for key in ("rcon.password ", "\trcon.password", "\u3000rcon.password"):
                res = await client.put("/api/servers/srv-1/properties", json={"updates": {key: "evil"}})
                assert res.status_code == 200, (key, res.text)
                assert props_file.read_text(encoding="utf-8") == original

            for key in (
                "rcon.password=x",
                "rcon.password:x",
                "rcon.password x",
                "rcon\\.password",
                "\\u0072con.password",
                "rcon.password\x00",
                "a\nrcon.password",
                "#note",
                "  ",
            ):
                res = await client.put("/api/servers/srv-1/properties", json={"updates": {key: "evil"}})
                assert res.status_code == 400, (key, res.text)
                assert res.json()["detail"] == "i18n:api.servers.invalid_property_key"
                assert props_file.read_text(encoding="utf-8") == original

            res = await client.put("/api/servers/srv-1/properties", json={"updates": {" custom-mod.key_1 ": "ok"}})
            assert res.status_code == 200
            assert res.json()["custom_properties"] == {"custom-mod.key_1": "ok"}

        sync_properties_to_db(server)
        assert decrypt_str(server.rcon_password) == "SuperSecret123"


@pytest.mark.parametrize(
    ("server_type", "value", "stored"),
    [
        ("paper", "pack\\", "pack\\\\"),
        ("paper", "pack\\\\", "pack\\\\"),
        ("paper", "pack\\\\\\", "pack\\\\\\\\"),
        ("paper", "pack\\\x00", "pack\\\\"),
        ("paper", "\\u00A7aHi", "\\u00A7aHi"),
        ("bedrock", "pack\\", "pack\\"),
    ],
)
def test_property_value_trailing_backslash_does_not_swallow_next_line(
    tmp_path: Path, server_type: str, value: str, stored: str
):
    """
    EN: Verify an unpaired trailing backslash is escaped for Java so the following setting stays effective.
    JA: 末尾の対になっていないバックスラッシュが Java 版でエスケープされ、次行の設定が有効なまま残ることを検証する。
    """
    from services.server_properties import save_categorized_properties

    props_file = tmp_path / "server.properties"
    props_file.write_text("custom.alpha=one\nonline-mode=true\n", encoding="utf-8")
    server = SimpleNamespace(
        name="srv", server_type=server_type, mc_version="1.21.1", directory=str(tmp_path), port=25565, motd=""
    )
    save_categorized_properties(server, {"custom.alpha": value})
    assert props_file.read_text(encoding="utf-8") == f"custom.alpha={stored}\nonline-mode=true\n"


def test_motd_sync_escapes_trailing_backslash_and_is_stable(tmp_path: Path):
    """
    EN: Verify MOTD synchronization escapes a trailing backslash once and does not grow on repeated syncs.
    JA: MOTD 同期が末尾のバックスラッシュを一度だけエスケープし、同期を繰り返しても増えないことを検証する。
    """
    from services.server_properties import sync_properties_to_db, sync_server_properties

    props_file = tmp_path / "server.properties"
    props_file.write_text("motd=old\nonline-mode=true\n", encoding="utf-8")
    server = SimpleNamespace(
        name="srv",
        server_type="paper",
        mc_version="1.21.1",
        directory=str(tmp_path),
        port=25565,
        port_secondary=None,
        motd="Welcome\\",
        rcon_enabled=False,
        rcon_port=None,
        rcon_password="",
    )
    for _ in range(3):
        sync_server_properties(server)
        assert props_file.read_text(encoding="utf-8").startswith("motd=Welcome\\\\\nonline-mode=true\n")
        sync_properties_to_db(server)


@pytest.mark.asyncio
async def test_reauth_enforced_on_mfa_force_reset_and_system_update(tmp_path: Path, monkeypatch):
    """
    EN: Ensure step-up X-Reauth-Token is required on user MFA force-reset and system update/rollback routes.
    JA: ユーザー MFA 強制解除およびシステム更新/ロールバックエンドポイントが X-Reauth-Token を必須とすることを検証する。
    """
    from services import update_service
    from services.mfa_service import create_reauth_token

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        admin = User(id="adm-1", username="adm1", hashed_password=hash_password("pw"), role="admin", is_active=True)
        target = User(
            id="usr-1",
            username="usr1",
            hashed_password=hash_password("pw"),
            role="user",
            is_active=True,
            mfa_enabled=True,
            mfa_secret="JBSWY3DPEHPK3PXP",
        )
        async with session_maker() as db:
            db.add_all([admin, target])
            await db.commit()

        app.dependency_overrides[get_current_user] = lambda: admin
        app.dependency_overrides[require_admin] = lambda: admin

        async def _ok_online(db, *, actor, stop_running_servers=False, request=None):
            return {"job_id": "job-online", "status": "queued"}

        async def _ok_zip(db, *, upload_token, actor, stop_running_servers=False, request=None):
            return {"job_id": "job-zip", "status": "queued"}

        async def _ok_rollback(db, *, actor, restore_db=True, stop_running_servers=False, request=None):
            return {"job_id": "job-rb", "status": "queued"}

        monkeypatch.setattr(update_service, "start_online_update", _ok_online)
        monkeypatch.setattr(update_service, "apply_uploaded_update_zip", _ok_zip)
        monkeypatch.setattr(update_service, "start_rollback", _ok_rollback)

        reauth_tok, _ = create_reauth_token(admin.username)
        headers = {"X-Reauth-Token": reauth_tok}

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            for method_url, payload in (
                ("/api/users/usr-1/mfa/force-reset", {}),
                ("/api/system/update/apply", {"stop_running_servers": False}),
                ("/api/system/update/apply-zip", {"upload_token": "tok-1"}),
                ("/api/system/update/rollback", {"restore_db": False}),
            ):
                r_deny = await client.post(method_url, json=payload)
                assert r_deny.status_code == 403, f"Expected 403 without reauth on {method_url}, got {r_deny.status_code}"

            r1 = await client.post("/api/users/usr-1/mfa/force-reset", headers=headers)
            assert r1.status_code == 200
            r2 = await client.post("/api/system/update/apply", json={"stop_running_servers": False}, headers=headers)
            assert r2.status_code == 202
            r3 = await client.post("/api/system/update/apply-zip", json={"upload_token": "tok-1"}, headers=headers)
            assert r3.status_code == 202
            r4 = await client.post("/api/system/update/rollback", json={"restore_db": False}, headers=headers)
            assert r4.status_code == 202


@pytest.mark.asyncio
async def test_mfa_disable_and_recovery_regenerate_require_second_factor(tmp_path: Path, monkeypatch):
    """
    EN: Verify MFA disable and recovery-code regeneration enforce valid TOTP or recovery code in addition to password.
    JA: MFA 無効化およびリカバリコード再発行が、パスワードに加えて有効な TOTP またはリカバリコード検証を必須とすることを検証する。
    """
    from services import mfa_service

    secret = pyotp.random_base32()
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        rec_codes = mfa_service.generate_recovery_codes()
        user = User(
            id="mfa-u1",
            username="mfauser",
            hashed_password=hash_password("CorrectPass!1"),
            role="user",
            is_active=True,
            mfa_enabled=True,
            mfa_secret=secret,
            mfa_policy="optional",
            mfa_recovery_codes_json=mfa_service.hash_recovery_codes(rec_codes),
        )
        async with session_maker() as db:
            db.add(user)
            await db.commit()

        app.dependency_overrides[get_current_user] = lambda: user

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r_missing_regen = await client.post(
                "/api/security/mfa/recovery-codes/regenerate",
                json={"password": "CorrectPass!1"},
            )
            assert r_missing_regen.status_code == 401

            r_bad_regen = await client.post(
                "/api/security/mfa/recovery-codes/regenerate",
                json={"password": "CorrectPass!1", "totp_code": "000000"},
            )
            assert r_bad_regen.status_code == 401

            valid_code = pyotp.TOTP(secret).now()
            r_ok_regen = await client.post(
                "/api/security/mfa/recovery-codes/regenerate",
                json={"password": "CorrectPass!1", "totp_code": valid_code},
            )
            assert r_ok_regen.status_code == 200
            new_codes = r_ok_regen.json()["recovery_codes"]
            assert len(new_codes) == 10

            r_bad_dis = await client.post(
                "/api/security/mfa/disable",
                json={"password": "CorrectPass!1", "totp_code": "999999"},
            )
            assert r_bad_dis.status_code == 401

            r_ok_dis = await client.post(
                "/api/security/mfa/disable",
                json={"password": "CorrectPass!1", "totp_code": new_codes[0]},
            )
            assert r_ok_dis.status_code == 200

        async with session_maker() as db:
            refreshed = (await db.execute(select(User).where(User.id == user.id))).scalar_one()
            assert refreshed.mfa_enabled is False


@pytest.mark.asyncio
async def test_admin_revoke_user_session_blocks_current_session(tmp_path: Path, monkeypatch):
    """
    EN: Verify administrators cannot revoke their own currently active session jti while revoking others succeeds.
    JA: 管理者が現在使用中の自身のセッション jti を失効できず、別セッションのみ失効可能であることを検証する。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        admin = User(id="adm-sess", username="admsess", hashed_password=hash_password("pw"), role="admin", is_active=True)
        tok = create_access_token({"sub": admin.username, "role": "admin"})
        cur_jti = decode_access_token(tok)["jti"]
        other_jti = "other-session-jti-002"
        exp = datetime.now(timezone.utc) + timedelta(hours=1)
        async with session_maker() as db:
            db.add(admin)
            db.add(UserSession(user_id=admin.id, jti=cur_jti, expires_at=exp))
            db.add(UserSession(user_id=admin.id, jti=other_jti, expires_at=exp))
            await db.commit()

        app.dependency_overrides[get_current_user] = lambda: admin
        app.dependency_overrides[require_admin] = lambda: admin

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            headers = {"Authorization": f"Bearer {tok}"}
            r_self = await client.delete(f"/api/security/sessions/all/{admin.id}/{cur_jti}", headers=headers)
            assert r_self.status_code == 400
            r_other = await client.delete(f"/api/security/sessions/all/{admin.id}/{other_jti}", headers=headers)
            assert r_other.status_code == 200


@pytest.mark.asyncio
async def test_default_user_role_cleanup_is_one_time_idempotent(tmp_path: Path, monkeypatch):
    """
    EN: Verify DEFAULT_USER_ROLE_PERMISSIONS omits admin/automation reads and one-time startup migration preserves later re-grants.
    JA: DEFAULT_USER_ROLE_PERMISSIONS から管理閲覧権限が除外され、初回マイグレーション後の再付与が保持されることを検証する。
    """
    from services.permission_service import (
        DEFAULT_USER_ROLE_PERMISSIONS,
        cleanup_user_role_legacy_admin_permissions,
        seed_initial_permissions,
    )

    for forbidden in ("user.read", "role.read", "menu.automation.read"):
        assert forbidden not in DEFAULT_USER_ROLE_PERMISSIONS

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        async with session_maker() as db:
            await seed_initial_permissions(db)
            user_role = Role(name="user", description="Standard user", is_system_role=True)
            db.add(user_role)
            await db.flush()
            legacy_perms = (
                (await db.execute(select(Permission).where(Permission.key.in_(("user.read", "role.read", "menu.automation.read")))))
                .scalars()
                .all()
            )
            assert len(legacy_perms) == 3
            for p in legacy_perms:
                db.add(RolePermission(role_id=user_role.id, permission_id=p.id))
            await db.commit()

            await cleanup_user_role_legacy_admin_permissions(db)

            remaining = (
                (await db.execute(select(RolePermission).where(RolePermission.role_id == user_role.id)))
                .scalars()
                .all()
            )
            assert remaining == []
            marker = (
                await db.execute(
                    select(AppSetting).where(AppSetting.key == "migration_user_role_admin_reads_cleaned")
                )
            ).scalar_one_or_none()
            assert marker is not None and marker.value == "true"

            # EN: Re-grant user.read intentionally and ensure subsequent cleanup invocations preserve it.
            # JA: 管理者が user.read を意図的に再付与した後は、再実行しても権限が削除されないことを確認する。
            ur_perm = (await db.execute(select(Permission).where(Permission.key == "user.read"))).scalar_one()
            db.add(RolePermission(role_id=user_role.id, permission_id=ur_perm.id))
            await db.commit()

            await cleanup_user_role_legacy_admin_permissions(db)
            after_regrant = (
                (await db.execute(select(RolePermission).where(RolePermission.role_id == user_role.id)))
                .scalars()
                .all()
            )
            assert len(after_regrant) == 1


@pytest.mark.asyncio
async def test_backup_preview_and_automation_scoped_access(tmp_path: Path, monkeypatch):
    """
    EN: Verify backup/preview accepts server.backup.read and automation read routes accept server-scoped automation roles.
    JA: backup/preview が server.backup.read を受け入れ、automation 定義/プレビュー系 API がサーバー単位権限でアクセス可能なことを検証する。
    """
    srv_dir = tmp_path / "srv_perm"
    srv_dir.mkdir(parents=True)
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        operator = User(id="op-1", username="op1", hashed_password=hash_password("pw"), role="user", is_active=True)
        srv = MinecraftServer(id="srv-perm", name="srvperm", directory=str(srv_dir))
        async with session_maker() as db:
            db.add_all([operator, srv])
            await db.flush()
            await _grant_role(
                db,
                operator,
                "scoped-op",
                ["server.backup.read", "server.automation.read"],
                server_ids=["srv-perm"],
            )

        app.dependency_overrides[get_current_user] = lambda: operator
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r_prev = await client.post("/api/backup/srv-perm/preview", json={"path": "/nonexistent.zip"})
            assert r_prev.status_code != 403
            r_defs = await client.get("/api/automations/definitions")
            assert r_defs.status_code == 200
            r_cron = await client.post("/api/automations/cron/preview", json={"cron": "0 3 * * 1-5"})
            assert r_cron.status_code == 200
            r_prof = await client.post(
                "/api/automations/preview",
                json={"trigger": {"type": "schedule", "kind": "cron", "cron": "0 4 * * *"}},
            )
            assert r_prof.status_code == 200


@pytest.mark.asyncio
async def test_alert_approve_guards_and_auto_resolve_prev_status(tmp_path: Path, monkeypatch):
    """
    EN: Verify approve_incident_action returns 409 for closed or already-decided proposals, and auto-resolve logs accurate previous status and web detail.
    JA: 終了済みインシデントおよび既決定プロポーザルに対する approve の 409 拒否、自動解決時の遷移前ステータス記録、Web 通知詳細付与を検証する。
    """
    from services import alert_service

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        admin = User(id="adm-al", username="admal", hashed_password=hash_password("pw"), role="admin", is_active=True)
        srv = MinecraftServer(id="srv-al", name="srval", display_name="Alpha", directory=str(tmp_path / "srv_al"))
        rule = AlertRule(
            id="rule-al",
            server_id="srv-al",
            name="CPU Rule",
            metric="cpu_percent",
            operator="ge",
            threshold=80.0,
            recover_threshold=60.0,
            duration_seconds=0,
            severity="critical",
            channels='["web"]',
            action_config='{"action":"restart_proposal"}',
        )
        inc_closed = AlertIncident(
            id="inc-closed",
            rule_id="rule-al",
            server_id="srv-al",
            metric="cpu_percent",
            severity="warning",
            status="resolved",
        )
        inc_decided = AlertIncident(
            id="inc-decided",
            rule_id=None,
            server_id="srv-al",
            metric="cpu_percent",
            severity="critical",
            status="open",
        )
        inc_live = AlertIncident(
            id="inc-live",
            rule_id="rule-al",
            server_id="srv-al",
            metric="cpu_percent",
            severity="critical",
            status="open",
            fired_at=datetime.now(timezone.utc) - timedelta(minutes=5),
        )
        now = datetime.now(timezone.utc)
        async with session_maker() as db:
            db.add_all([admin, srv, rule, inc_closed, inc_decided, inc_live])
            db.add(
                AlertIncidentEntry(
                    incident_id="inc-decided",
                    entry_type="action",
                    actor="admal",
                    detail=json.dumps({"action": "restart", "decision": "rejected", "result": "rejected"}),
                )
            )
            db.add(
                ServerMetric(
                    server_id="srv-al",
                    timestamp=now,
                    sampled_at=now,
                    cpu_percent=15.0,
                    server_state="running",
                    collection_status="ok",
                )
            )
            await db.commit()

        app.dependency_overrides[get_current_user] = lambda: admin
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r1 = await client.post("/api/alerts/incidents/inc-closed/approve", json={"decision": "reject"})
            assert r1.status_code == 409
            r2 = await client.post("/api/alerts/incidents/inc-decided/approve", json={"decision": "reject"})
            assert r2.status_code == 409

        async with session_maker() as db:
            await alert_service._evaluate_pair(db, rule, "srv-al", "Alpha", 10, now)
            await db.commit()

            entries = (
                (await db.execute(select(AlertIncidentEntry).where(AlertIncidentEntry.incident_id == "inc-live")))
                .scalars()
                .all()
            )
            status_details = [json.loads(e.detail) for e in entries if e.entry_type == "status"]
            assert any(d.get("from") == "open" and d.get("to") == "resolved" for d in status_details)

            notifs = (await db.execute(select(Notification).where(Notification.type == "alert"))).scalars().all()
            details = [json.loads(n.detail) for n in notifs]
            assert any(
                d.get("incident_id") == "inc-live"
                and d.get("severity") == "critical"
                and d.get("kind") == "alert_resolved"
                for d in details
            )


# ===========================================================================
# 2. Backup OAuth, OneDrive, Archive Level, Bedrock Upgrade, Files, Modpacks
# ===========================================================================


@pytest.mark.asyncio
async def test_backup_oauth_secret_resolution_and_scope(tmp_path: Path, monkeypatch):
    """
    EN: Verify OAuth client_secret resolves inline, saved encrypted target (enforcing server.backup.create), or vault fallback.
    JA: OAuth client_secret が入力直接値・暗号化保存済みターゲット設定（権限検証付き）・金庫の順に解決されることを検証する。
    """
    from routers.backup import _enrich_oauth_secret_from_target
    from services import oauth_client_store
    from services.backup_destinations import _OAUTH_STATES, exchange_oauth_callback
    from services.storage_service import StorageService

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        admin = User(id="adm-oa", username="admoa", hashed_password=hash_password("pw"), role="admin", is_active=True)
        outsider = User(id="out-oa", username="outoa", hashed_password=hash_password("pw"), role="user", is_active=True)
        srv = MinecraftServer(id="srv-oa", name="srvoa", directory=str(tmp_path / "srvoa"))
        targets = [
            {
                "id": "tgt-1",
                "storage_type": "google_drive",
                "name": "GDrive",
                "credentials": {"client_id": "cid-1", "client_secret": "target-secret-xyz"},
            }
        ]
        stored_targets_json = StorageService.to_storage_json(targets)
        assert "enc:v1:" in stored_targets_json
        profile = BackupProfile(
            id="prof-oa",
            server_id="srv-oa",
            name="Default",
            storage_targets=stored_targets_json,
        )
        async with session_maker() as db:
            db.add_all([admin, outsider, srv, profile])
            await db.commit()

            with pytest.raises(Exception) as exc_info:
                await _enrich_oauth_secret_from_target(
                    db,
                    outsider,
                    {"profile_id": "prof-oa", "target_id": "tgt-1", "client_secret": "••••••••"},
                )
            assert getattr(exc_info.value, "status_code", None) == 403

            enriched = await _enrich_oauth_secret_from_target(
                db,
                admin,
                {"profile_id": "prof-oa", "target_id": "tgt-1", "client_secret": "••••••••"},
            )
            assert enriched["client_secret"] == "target-secret-xyz"

            captured_post: dict = {}

            class _FakeResp:
                status_code = 200
                is_success = True
                text = '{"access_token": "at-1", "expires_in": 3600}'

                def json(self):
                    return {"access_token": "at-1", "expires_in": 3600}

            class _FakeClient:
                def __init__(self, *a, **kw):
                    pass

                async def __aenter__(self):
                    return self

                async def __aexit__(self, *a):
                    return False

                async def post(self, url, data=None):
                    captured_post["url"] = url
                    captured_post["data"] = data
                    return _FakeResp()

            async def _no_vault(db_arg, st, cid):
                return "vault-fallback-secret"

            monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)
            monkeypatch.setattr(oauth_client_store, "get_secret", _no_vault)
            _OAUTH_STATES["st-inline"] = {
                "type": "google_drive",
                "redirect_uri": "https://app.local/cb",
                "created_at": time.time(),
            }
            out = await exchange_oauth_callback(
                {
                    "type": "google_drive",
                    "code": "auth-code",
                    "state": "st-inline",
                    "client_id": "cid-1",
                    "client_secret": "inline-wins",
                    "redirect_uri": "https://app.local/cb",
                },
                db,
            )
            assert out["access_token"] == "at-1"
            assert captured_post["data"]["client_secret"] == "inline-wins"


@pytest.mark.asyncio
async def test_onedrive_item_id_upload_urls(tmp_path: Path, monkeypatch):
    """
    EN: Verify OneDriveStorageAdapter sends small and session uploads to /items/{id} endpoints when remote_path is an Item ID.
    JA: OneDriveStorageAdapter がスラッシュ無しの remote_path を Item ID として扱い /items/{id} URL へアップロードすることを検証する。
    """
    from services.storage.cloud import OneDriveStorageAdapter

    small_file = tmp_path / "world.zip"
    small_file.write_bytes(b"hello-world-backup")
    adapter = OneDriveStorageAdapter(
        {
            "credentials": {"access_token": "od-tok", "client_id": "cid"},
            "remote_path": "01ABCITEMID999",
        }
    )

    seen_urls: list[tuple[str, str]] = []

    class _FakeResp:
        def __init__(self, payload: dict):
            self._payload = payload
            self.status_code = 200
            self.is_success = True
            self.content = b"{}"
            self.text = "{}"

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def put(self, url, headers=None, content=None):
            seen_urls.append(("PUT", url))
            return _FakeResp({"size": len(content or b""), "id": "uploaded-id", "webUrl": "https://od/item"})

        async def post(self, url, headers=None, json=None):
            seen_urls.append(("POST", url))
            return _FakeResp({"uploadUrl": "https://upload.session/chunk"})

    monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)
    res_small = await adapter.upload_file(str(small_file), "md5v", "sha256v")
    assert res_small.success is True
    assert seen_urls[0] == ("PUT", "https://graph.microsoft.com/v1.0/me/drive/items/01ABCITEMID999:/world.zip:/content")

    seen_urls.clear()
    await adapter._session_upload("od-tok", str(small_file), "01ABCITEMID999")
    assert seen_urls[0] == (
        "POST",
        "https://graph.microsoft.com/v1.0/me/drive/items/01ABCITEMID999:/world.zip:/createUploadSession",
    )


def test_backup_archiver_targz_passes_compresslevel(tmp_path: Path, monkeypatch):
    """
    EN: Ensure tar.gz archive creation passes requested compresslevel to tarfile.open.
    JA: tar.gz アーカイブ作成時に指定された圧縮レベルが tarfile.open の compresslevel へ渡されることを検証する。
    """
    from services.backup_archiver import create_archive

    src_dir = tmp_path / "srv"
    src_dir.mkdir()
    sample = src_dir / "data.txt"
    sample.write_text("payload", encoding="utf-8")
    out_tar = tmp_path / "out.tar.gz"

    recorded_levels: list[int] = []
    real_open = tarfile.open

    def _spy_open(*args, **kwargs):
        recorded_levels.append(kwargs.get("compresslevel"))
        return real_open(*args, **kwargs)

    monkeypatch.setattr(tarfile, "open", _spy_open)
    create_archive(str(src_dir), str(out_tar), "tar.gz", 2, [(str(sample), "data.txt")])
    assert recorded_levels == [2]
    assert out_tar.is_file()


@pytest.mark.asyncio
async def test_bedrock_upgrade_preserves_launch_file_and_clears_jar_file(tmp_path: Path, monkeypatch):
    """
    EN: Verify Bedrock server upgrade leaves jar_file empty, keeps launch_file intact, and skips .jar.bak creation.
    JA: Bedrock サーバーのバージョンアップ時に jar_file を空のまま維持し、launch_file を保持して .jar.bak を作成しないことを検証する。
    """
    from services.server_upgrade import upgrade_server_version

    srv_dir = tmp_path / "bedrock_srv"
    srv_dir.mkdir()
    srv = SimpleNamespace(
        id="br-1",
        name="bedrock1",
        server_type="bedrock",
        mc_version="1.21.50",
        directory=str(srv_dir),
        jar_file="",
        launch_file="bedrock_server",
        status="stopped",
    )
    res = await upgrade_server_version(srv, "1.21.60", target_type="bedrock", download_now=False)
    assert srv.jar_file == ""
    assert srv.launch_file == "bedrock_server"
    assert res["new_version"] == "1.21.60"
    assert not list(srv_dir.glob("*.jar.bak"))


@pytest.mark.asyncio
async def test_files_copy_endpoint_and_modpack_server_filter(tmp_path: Path, monkeypatch):
    """
    EN: Verify POST /api/files/{server_id}/copy duplicates files with audit logging, and Modrinth modpack skips server-unsupported files.
    JA: POST /api/files/{server_id}/copy のファイル複製・監査ログ記録、および Modrinth Modpack の server-unsupported 除外を検証する。
    """
    from services import modpack_worker

    srv_dir = tmp_path / "srv_files"
    srv_dir.mkdir(parents=True)
    (srv_dir / "config.yml").write_text("enabled: true\n", encoding="utf-8")

    mod_srv = tmp_path / "mod_srv"
    mod_srv.mkdir(parents=True)

    # EN: Build a synthetic Modrinth .mrpack zip containing one client-only mod and one supported mod.
    # JA: client 専用（server=unsupported）と対応モッドを含む合成 .mrpack を生成してインストール選別を検証する。
    pack_zip = tmp_path / "pack.mrpack"
    index_data = {
        "name": "TestPack",
        "files": [
            {
                "path": "mods/client-only.jar",
                "env": {"client": "required", "server": "unsupported"},
                "downloads": ["https://cdn.modrinth.com/data/test/client.jar"],
            },
            {
                "path": "mods/server-ok.jar",
                "env": {"client": "required", "server": "required"},
                "downloads": ["https://cdn.modrinth.com/data/test/server.jar"],
            },
        ],
    }
    with zipfile.ZipFile(pack_zip, "w") as zf:
        zf.writestr("modrinth.index.json", json.dumps(index_data))

    dl_requests: list[str] = []

    class _FakeResp:
        def __init__(self, body: bytes):
            self.content = body
            self.status_code = 200
            self.headers: dict[str, str] = {}

        def raise_for_status(self):
            return None

        @asynccontextmanager
        async def _stream_ctx(self):
            yield self

        async def aiter_bytes(self, chunk_size=None):
            yield self.content

    class _FakeHttpClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        def stream(self, method, url, **kwargs):
            if url.endswith(".mrpack"):
                return _FakeResp(pack_zip.read_bytes())._stream_ctx()
            dl_requests.append(url)
            return _FakeResp(b"JARBYTES")._stream_ctx()

        async def get(self, url):
            dl_requests.append(url)
            return _FakeResp(b"JARBYTES")

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        admin = User(id="adm-fl", username="admfl", hashed_password=hash_password("pw"), role="admin", is_active=True)
        srv = MinecraftServer(id="srv-fl", name="srvfl", server_type="paper", directory=str(srv_dir))
        srv_mp = MinecraftServer(id="srv-mp", name="srvmp", server_type="fabric", directory=str(mod_srv))
        async with session_maker() as db:
            db.add_all([admin, srv, srv_mp])
            await db.commit()

        app.dependency_overrides[get_current_user] = lambda: admin
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            res = await client.post(
                "/api/files/srv-fl/copy",
                json={"src": "config.yml", "dst": "nested/config.copy.yml"},
            )
            assert res.status_code == 200
            assert (srv_dir / "nested/config.copy.yml").read_text(encoding="utf-8") == "enabled: true\n"

        async with session_maker() as db:
            audits = (await db.execute(select(AuditLog))).scalars().all()
            assert any(a.action == "file.copy" and a.target == "config.yml" for a in audits)

        monkeypatch.setattr("services.webhook_guard.resolve_host_ips", lambda _h: ["104.21.0.1"])
        monkeypatch.setattr(modpack_worker, "AsyncSessionLocal", session_maker)
        monkeypatch.setattr(modpack_worker.httpx, "AsyncClient", _FakeHttpClient)
        await modpack_worker.run_modpack_install(
            "task-mp-1",
            "srv-mp",
            "https://cdn.modrinth.com/data/test/pack.mrpack",
            "modrinth",
            "admfl",
        )
        assert dl_requests == ["https://cdn.modrinth.com/data/test/server.jar"]
        assert (mod_srv / "mods/server-ok.jar").is_file()
        assert not (mod_srv / "mods/client-only.jar").exists()


def test_server_to_dict_includes_maintenance_mode(tmp_path: Path):
    """
    EN: Verify _server_to_dict serializes maintenance_mode accurately.
    JA: _server_to_dict が maintenance_mode フィールドを正しくシリアライズすることを検証する。
    """
    from routers.servers import _server_to_dict

    srv_dir = tmp_path / "mm_srv"
    srv_dir.mkdir()
    srv = MinecraftServer(
        id="srv-mm",
        name="mm",
        display_name="MM",
        server_type="vanilla",
        mc_version="1.21.1",
        directory=str(srv_dir),
        jar_file="server.jar",
        launch_file="server.jar",
        maintenance_mode=True,
    )
    payload = _server_to_dict(srv)
    assert payload["maintenance_mode"] is True


# ===========================================================================
# 3. Notifications: Per-user Read Receipts & Scoped Visibility
# ===========================================================================


@pytest.mark.asyncio
async def test_notifications_per_user_read_receipts_and_scope_isolation(tmp_path: Path, monkeypatch):
    """
    EN: Verify notification list/export/read isolation across server scopes and independent per-user read flags.
    JA: 通知一覧・CSV出力・既読操作におけるサーバースコープ隔離およびユーザー別既読管理の独立性と冪等性を検証する。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        u_a = User(id="u-a", username="usera", hashed_password=hash_password("pw"), role="user", is_active=True)
        u_b = User(id="u-b", username="userb", hashed_password=hash_password("pw"), role="user", is_active=True)
        s1 = MinecraftServer(id="s1", name="s1", directory=str(tmp_path / "s1"))
        s2 = MinecraftServer(id="s2", name="s2", directory=str(tmp_path / "s2"))
        async with session_maker() as db:
            db.add_all([u_a, u_b, s1, s2])
            await db.flush()
            await _grant_role(db, u_a, "role-a", ["menu.notifications.read", "server.read"], server_ids=["s1"])
            await _grant_role(db, u_b, "role-b", ["menu.notifications.read", "server.read"], server_ids=["s2"])
            db.add_all(
                [
                    Notification(id="n-s1", server_id="s1", type="backup", status="success", title="S1", message="m1"),
                    Notification(id="n-s2", server_id="s2", type="backup", status="success", title="S2", message="m2"),
                    Notification(id="n-glob", server_id=None, type="alert", status="success", title="Global", message="mg"),
                    Notification(id="n-upd", server_id=None, type="system_update", status="success", title="SysUpd", message="mu"),
                ]
            )
            await db.commit()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            app.dependency_overrides[get_current_user] = lambda: u_a
            res_a = await client.get("/api/notifications")
            assert res_a.status_code == 200
            ids_a = {item["id"] for item in res_a.json()}
            assert ids_a == {"n-s1", "n-glob"}
            assert all(item["is_read"] is False for item in res_a.json())

            r_forbidden_read = await client.post("/api/notifications/n-s2/read")
            assert r_forbidden_read.status_code == 404

            r_mark_one = await client.post("/api/notifications/n-s1/read")
            assert r_mark_one.status_code == 200
            r_mark_one_again = await client.post("/api/notifications/n-s1/read")
            assert r_mark_one_again.status_code == 200

            res_a2 = await client.get("/api/notifications")
            by_id_a = {item["id"]: item["is_read"] for item in res_a2.json()}
            assert by_id_a == {"n-s1": True, "n-glob": False}

            csv_a = await client.get("/api/notifications/export")
            assert csv_a.status_code == 200
            assert "S2" not in csv_a.text and "SysUpd" not in csv_a.text

            app.dependency_overrides[get_current_user] = lambda: u_b
            res_b = await client.get("/api/notifications")
            by_id_b = {item["id"]: item["is_read"] for item in res_b.json()}
            assert by_id_b == {"n-s2": False, "n-glob": False}

            r_all_b = await client.post("/api/notifications/read-all")
            assert r_all_b.status_code == 200 and r_all_b.json()["marked"] == 2
            r_all_b2 = await client.post("/api/notifications/read-all")
            assert r_all_b2.status_code == 200 and r_all_b2.json()["marked"] == 0

        async with session_maker() as db:
            rows_nr = (await db.execute(select(NotificationRead))).scalars().all()
            assert len(rows_nr) == 3


# ===========================================================================
# 4. Analytics Large-Window & JMX Settings
# ===========================================================================


@pytest.mark.asyncio
async def test_metrics_summary_and_aggregate_large_window(tmp_path: Path, monkeypatch):
    """
    EN: Verify summary tail/SQL-uptime calculation and aggregate rollup/streaming behavior when crossing raw-row thresholds.
    JA: 生行しきい値超過時でも summary の latest/稼働率算出および aggregate のロールアップ・ストリーミング集計が欠落なく動作することを検証する。
    """
    from routers import metrics as metrics_router
    from routers import metrics_export as metrics_export_router

    monkeypatch.setattr(metrics_router, "SUMMARY_MAX_SAMPLES", 3)
    monkeypatch.setattr(metrics_export_router, "AGGREGATE_INLINE_MAX_ROWS", 2)

    base_t = datetime(2026, 11, 20, 10, 0, 0, tzinfo=timezone.utc)
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        admin = User(id="adm-mt", username="admmt", hashed_password=hash_password("pw"), role="admin", is_active=True)
        srv = MinecraftServer(id="srv-mt", name="srvmt", directory=str(tmp_path / "srvmt"))
        async with session_maker() as db:
            db.add_all([admin, srv])
            await db.flush()
            # EN: Seed two 5m buckets (10:00 and 10:05) plus a precomputed rollup for 10:00.
            # JA: 2 バケット分 (10:00 / 10:05) の生メトリクスと 10:00 の事前ロールアップ行を作成する。
            for i in range(6):
                t = base_t + timedelta(minutes=(0 if i < 3 else 5), seconds=i * 10)
                db.add(
                    ServerMetric(
                        server_id="srv-mt",
                        timestamp=t,
                        sampled_at=t,
                        cpu_percent=10.0 * (i + 1),
                        memory_mb=1024.0,
                        player_count=i,
                        server_state="running",
                        collection_status="ok",
                    )
                )
            db.add(
                MetricRollup(
                    server_id="srv-mt",
                    granularity="5m",
                    bucket_start=base_t,
                    sample_count=3,
                    quality="ok",
                    metrics_json=json.dumps(
                        {
                            "cpu_percent": {
                                "min": 10.0,
                                "max": 30.0,
                                "avg": 20.0,
                                "p95": 29.0,
                                "measured_count": 3,
                                "missing_count": 0,
                            }
                        }
                    ),
                )
            )
            await db.commit()

        app.dependency_overrides[get_current_user] = lambda: admin
        start_iso = (base_t - timedelta(minutes=1)).isoformat()
        end_iso = (base_t + timedelta(minutes=10)).isoformat()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r_sum = await client.get(
                "/api/metrics/srv-mt/summary",
                params={"start": start_iso, "end": end_iso},
            )
            assert r_sum.status_code == 200
            sum_body = r_sum.json()
            assert sum_body["aggregates"]["cpu_percent"]["latest"] == 60.0
            assert sum_body["uptime"]["availability_percent"] == 100.0
            assert sum_body["uptime"]["unavailable_reason"] is None

            r_agg = await client.get(
                "/api/metrics/srv-mt/aggregate",
                params={
                    "granularity": "5m",
                    "fields": "cpu_percent",
                    "start": start_iso,
                    "end": end_iso,
                },
            )
            assert r_agg.status_code == 200
            buckets = r_agg.json()["buckets"]
            assert len(buckets) >= 2
            avgs = [b["metrics"]["cpu_percent"]["avg"] for b in buckets if b["sample_count"] > 0]
            assert 20.0 in avgs
            assert 50.0 in avgs


@pytest.mark.asyncio
async def test_settings_jmx_validation(tmp_path: Path, monkeypatch):
    """
    EN: Verify settings patch accepts loopback JMX endpoints and rejects remote hosts with 422.
    JA: 設定更新 API がループバック JMX エンドポイントを許可し、非ループバック URL を 422 で拒否することを検証する。
    """
    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        admin = User(id="adm-jmx", username="admjmx", hashed_password=hash_password("pw"), role="admin", is_active=True)
        async with session_maker() as db:
            db.add(admin)
            await db.commit()

        app.dependency_overrides[get_current_user] = lambda: admin
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r_bad = await client.patch(
                "/api/settings",
                json={"metrics_jmx_url": "http://169.254.169.254/latest"},
            )
            assert r_bad.status_code == 422
            assert r_bad.json()["detail"] == "i18n:settings.invalid_jmx_url"

            r_ok = await client.patch(
                "/api/settings",
                json={"metrics_jmx_enabled": True, "metrics_jmx_url": "http://127.0.0.1:9404/metrics"},
            )
            assert r_ok.status_code == 200


# ===========================================================================
# 5. Automation POSIX DOW / L / Timezone & Admin Log ZIP Downloads
# ===========================================================================


@pytest.mark.asyncio
async def test_automation_posix_dow_last_day_and_app_timezone(tmp_path: Path, monkeypatch):
    """
    EN: Verify POSIX day-of-week mapping, last-day 'L' normalization, and AppSetting.timezone fallback across trigger, preview, and dry-run.
    JA: POSIX 曜日変換・月末 'L' 正規化・AppSetting.timezone フォールバックがトリガー生成、プレビュー、ドライランで整合することを検証する。
    """
    from schemas import AutomationDryRunRequest
    from services.automation_engine.cron_utils import normalize_apscheduler_day, posix_dow_to_apscheduler
    from services.automation_engine.dry_run_simulator import simulate_profile_dry_run
    from services.automation_engine.models import ExecutionControl, ScheduleTrigger
    from services.automation_engine.state_tracker import AutomationStateTracker
    from services.automation_service import AutomationService

    assert posix_dow_to_apscheduler("0") == "sun"
    assert posix_dow_to_apscheduler("7") == "sun"
    assert posix_dow_to_apscheduler("1-5") == "mon-fri"
    assert posix_dow_to_apscheduler("0-6") == "*"
    assert posix_dow_to_apscheduler("0-5") == "sun,mon,tue,wed,thu,fri"
    assert posix_dow_to_apscheduler("6,0") == "sat,sun"
    assert normalize_apscheduler_day("L") == "last"

    for expr in ("0", "7", "1-5", "0-6", "0-5", "6,0"):
        CronTrigger(day=normalize_apscheduler_day("L"), day_of_week=posix_dow_to_apscheduler(expr))

    sched = AutomationService()
    trig = sched._build_trigger(
        ScheduleTrigger(kind="cron", cron="30 2 L * 0", timezone=""),
        ExecutionControl(),
        default_tz="America/New_York",
    )
    assert getattr(trig.timezone, "zone", str(trig.timezone)) == "America/New_York"

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        admin = User(id="adm-sc", username="admsc", hashed_password=hash_password("pw"), role="admin", is_active=True)
        weekly = {"type": "schedule", "kind": "cron", "cron": "0 3 * * 0", "timezone": ""}
        prof = make_profile("prof-tz", weekly, name="Nightly")
        async with session_maker() as db:
            db.add_all([admin, AppSetting(key="timezone", value="America/New_York"), prof])
            await db.commit()

            app.dependency_overrides[get_current_user] = lambda: admin
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                r_cp = await client.post("/api/automations/cron/preview", json={"cron": "0 3 * * 0", "timezone": ""})
                assert r_cp.status_code == 200
                runs_cp = r_cp.json()["next_runs"]
                assert runs_cp and all(datetime.fromisoformat(ts).hour in (7, 8) for ts in runs_cp)

                r_pp = await client.post(
                    "/api/automations/preview",
                    json={"trigger": weekly},
                )
                assert r_pp.status_code == 200
                runs_pp = r_pp.json()["next_runs"]
                assert runs_pp and all(datetime.fromisoformat(ts).hour in (7, 8) for ts in runs_pp)

            dry_res = await simulate_profile_dry_run(
                db,
                prof,
                AutomationDryRunRequest(),
                live_tracker=AutomationStateTracker(),
                run_history_status={},
            )
            assert dry_res["trigger_check"]["timezone"] == "America/New_York"
            runs_dry = dry_res["trigger_check"]["next_runs"]
            assert runs_dry and all(datetime.fromisoformat(ts).hour in (7, 8) for ts in runs_dry)


@pytest.mark.asyncio
async def test_admin_logs_zip_download_ignores_raw_format(tmp_path: Path, monkeypatch):
    """
    EN: Ensure downloading an archived .zip system log serves application/zip even when format=raw is requested.
    JA: アーカイブ済みシステムログ .zip のダウンロード要求において format=raw 指定時でも application/zip で返却されることを検証する。
    """
    log_root = tmp_path / "logs"
    archive_dir = log_root / "archive" / "2026-10"
    archive_dir.mkdir(parents=True)
    zip_path = archive_dir / "app_2026-10.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("api_2026-10-01.log", "INFO test\n")

    monkeypatch.setattr(_config_mod.settings, "LOG_DIR", str(log_root))

    async with _isolated_db(tmp_path, monkeypatch) as session_maker:
        admin = User(id="adm-lg", username="admlg", hashed_password=hash_password("pw"), role="admin", is_active=True)
        async with session_maker() as db:
            db.add(admin)
            await db.commit()

        app.dependency_overrides[get_current_user] = lambda: admin
        app.dependency_overrides[require_admin] = lambda: admin
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            res = await client.get("/api/admin/logs/download?filename=archive/2026-10/app_2026-10.zip&format=raw")
            assert res.status_code == 200
            assert res.headers["content-type"] == "application/zip"
            assert res.content == zip_path.read_bytes()
