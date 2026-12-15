# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Comprehensive regression tests for administrator emergency recovery, multi-instance guards,
    temporary password expiry, POSIX ownership protection, startup triggers, and live WS revocation.
JA: 管理者緊急回復 CLI・複数インスタンス誤操作防止・一時パスワード失効・POSIX 所有権保護・
    起動時トリガー・ライブ WebSocket 失効を網羅検証する回帰テスト。
"""

from __future__ import annotations

import asyncio
import importlib.util
import os
import shutil
import stat
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import database as db_mod
import pytest
from core.config import settings
from core.security import create_access_token, decode_access_token, hash_password, verify_password
from database import get_db
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from main import app
from models import AuditLog, LoginLockout, MinecraftServer, User, UserPasskey, UserSession
from services import session_registry, session_service, ws_ticket_service
from services.admin_recovery_service import (
    RECOVERY_PASSWORD_FILENAME,
    TRIGGER_FILENAME,
    OwnershipMismatchError,
    RecoveryOptions,
    RecoveryValidationError,
    consume_startup_recovery_trigger_if_present,
    create_isolated_sqlite_engine,
    ensure_recovery_schema,
    execute_admin_recovery,
    verify_posix_db_ownership,
)
from services.minecraft import MinecraftManager
from sqlalchemy import select
from starlette.websockets import WebSocketDisconnect

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_recover_cli_module():
    """
    EN: Load scripts/recover_admin.py directly for isolated CLI unit tests.
    JA: CLI 単体検証のために scripts/recover_admin.py モジュールを読み込む。
    """
    mod_path = REPO_ROOT / "scripts" / "recover_admin.py"
    spec = importlib.util.spec_from_file_location("recover_admin_cli_testmod", mod_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


async def _seed_instance_db(
    db_path: Path,
    *,
    admin_username: str = "admin",
    admin_password: str = "OldAdminPass123!",
    server_name: str = "SurvivalWorld",
    is_active: bool = True,
    mfa_enabled: bool = False,
    mfa_policy: str = "optional",
    add_passkey: bool = False,
    lockout_ips: tuple[str, ...] = (),
):
    """
    EN: Create an isolated SQLite DB containing an admin user, optional lockouts/passkeys, and a server.
    JA: 管理者ユーザー・任意のロックアウト/パスキー・サーバーレコードを含む分離 SQLite DB を構築する。
    """
    engine, sf = create_isolated_sqlite_engine(db_path)
    await ensure_recovery_schema(engine)
    async with sf() as db:
        user = User(
            username=admin_username,
            hashed_password=hash_password(admin_password),
            display_name="Admin",
            role="admin",
            is_active=is_active,
            mfa_enabled=mfa_enabled,
            mfa_policy=mfa_policy,
            mfa_secret="JBSWY3DPEHPK3PXP" if mfa_enabled else "",
            mfa_recovery_codes_json='["code1"]' if mfa_enabled else "[]",
            must_change_password=False,
        )
        db.add(user)
        await db.flush()
        for ip in lockout_ips:
            db.add(
                LoginLockout(
                    username=admin_username,
                    ip_address=ip,
                    failed_count=5,
                    locked_until=datetime.now(timezone.utc) + timedelta(minutes=15),
                )
            )
        if add_passkey:
            db.add(
                UserPasskey(
                    user_id=user.id,
                    credential_id=f"cred-{admin_username}",
                    public_key_cose="pub-key-cose-json",
                    label="Security Key",
                    cose_alg=-7,
                )
            )
        db.add(
            MinecraftServer(
                id=f"srv-{admin_username}",
                name=server_name,
                display_name=server_name,
                server_type="vanilla",
                mc_version="1.21.4",
                port=25565,
                directory=str(db_path.parent.parent / "servers" / server_name),
            )
        )
        await db.commit()
    return engine, sf


@pytest.mark.asyncio
async def test_recovery_direct_password_clears_lockouts_sessions_and_audits(tmp_path: Path):
    """
    EN: Verify direct password reset validates strength, clears multi-IP lockouts, revokes sessions/JWTs,
        and logs sanitized audit entries without exposing secret passwords.
    JA: 直接パスワード設定で強度検証・全 IP ロック解除・全セッション/JWT 失効・秘密値非含有の監査記録が行われることを検証する。
    """
    db_path = tmp_path / "data" / "sector_tail.db"
    data_dir = tmp_path / "data"
    log_dir = tmp_path / "logs"
    engine, sf = await _seed_instance_db(db_path, lockout_ips=("10.0.0.1", "192.168.1.50"))
    try:
        async with sf() as db:
            user = (await db.execute(select(User).where(User.username == "admin"))).scalar_one()
            old_token = create_access_token({"sub": user.username, "role": "admin"})
            old_claims = decode_access_token(old_token)
            await session_registry.register_session(db, user, old_claims["jti"])
            await db.commit()

        # EN: Reject weak passwords failing policy rules.
        # JA: 強度ポリシー違反の弱いパスワードを拒否する。
        with pytest.raises(RecoveryValidationError):
            await execute_admin_recovery(
                sf,
                options=RecoveryOptions(username="admin", new_password="weak", actor_os_user="tester"),
                data_dir=data_dir,
                db_path=db_path,
                log_dir=log_dir,
            )

        secret_pw = "NewStrongPass2026!"
        res = await execute_admin_recovery(
            sf,
            options=RecoveryOptions(username="admin", new_password=secret_pw, actor_os_user="tester"),
            data_dir=data_dir,
            db_path=db_path,
            log_dir=log_dir,
        )
        assert res.password_updated is True
        assert res.must_change_password is False
        assert res.cleared_lockouts == 2
        assert res.revoked_sessions == 1

        async with sf() as db:
            user = (await db.execute(select(User).where(User.username == "admin"))).scalar_one()
            assert verify_password(secret_pw, user.hashed_password)
            assert user.recovery_password_expires_at is None
            assert user.token_invalid_before is not None
            assert session_service.is_token_revoked(old_claims, user) is True

            lock_rows = (await db.execute(select(LoginLockout))).scalars().all()
            sess_rows = (await db.execute(select(UserSession))).scalars().all()
            assert lock_rows == []
            assert sess_rows == []

            audit = (
                await db.execute(select(AuditLog).where(AuditLog.action == "admin.emergency_recovery"))
            ).scalar_one()
            assert secret_pw not in (audit.detail or "")
            assert '"cleared_lockouts": 2' in (audit.detail or "")
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_recovery_temp_password_expiry_and_rotation_cleanup(tmp_path: Path, monkeypatch):
    """
    EN: Verify --generate-password issues a 0600 file that signs in before expiry, cleans up on rotation,
        and rejects expired temp passwords with i18n:auth.recovery_password_expired while wrong passwords stay generic.
    JA: 一時パスワードファイルの 0600 生成・期限内ログイン・パスワード変更時の削除と期限解除・
        期限切れ後の i18n:auth.recovery_password_expired 拒否および誤パスワードの汎用 401 維持を検証する。
    """
    db_path = tmp_path / "data" / "sector_tail.db"
    data_dir = tmp_path / "data"
    monkeypatch.setattr(settings, "DATA_DIR", str(data_dir))
    engine, sf = await _seed_instance_db(db_path)

    async def _override_get_db():
        async with sf() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        res = await execute_admin_recovery(
            sf,
            options=RecoveryOptions(username="admin", generate_temp_password=True, temp_ttl_minutes=30),
            data_dir=data_dir,
            db_path=db_path,
        )
        pw_file = data_dir / RECOVERY_PASSWORD_FILENAME
        assert res.temp_password_file == pw_file
        assert pw_file.is_file()
        if os.name != "nt":
            assert stat.S_IMODE(pw_file.stat().st_mode) == 0o600

        lines = pw_file.read_text(encoding="utf-8").splitlines()
        pw_line = next(line for line in lines if line.startswith("Password   : "))
        temp_pw = pw_line.split(": ", 1)[1].strip()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            login_resp = await client.post("/api/auth/login", data={"username": "admin", "password": temp_pw})
            assert login_resp.status_code == 200
            body = login_resp.json()
            access_token = body.get("access_token")
            assert access_token
            auth_headers = {"Authorization": f"Bearer {access_token}"}
            me_resp = await client.get("/api/auth/me", headers=auth_headers)
            assert me_resp.status_code == 200
            assert me_resp.json().get("must_change_password") is True
            csrf_token = client.cookies.get("st_csrf_token") or ""
            if csrf_token:
                auth_headers["X-CSRF-Token"] = csrf_token

            # EN: Rotating password clears recovery expiry and deletes admin_recovery_password.txt.
            # JA: パスワード変更を完了すると一時パスワード有効期限と一時ファイルが自動削除される。
            rot_resp = await client.post(
                "/api/users/me/password",
                json={"current_password": temp_pw, "new_password": "FinalRotatedPass2026!"},
                headers=auth_headers,
            )
            assert rot_resp.status_code == 200
            assert not pw_file.exists()

        async with sf() as db:
            user = (await db.execute(select(User).where(User.username == "admin"))).scalar_one()
            assert user.recovery_password_expires_at is None
            assert user.must_change_password is False

        # EN: Generate another temporary password, expire it, and verify wrong vs expired responses.
        # JA: 再度一時パスワードを発行して期限切れ状態にし、誤パスワードと期限切れエラーの挙動を検証する。
        await execute_admin_recovery(
            sf,
            options=RecoveryOptions(username="admin", generate_temp_password=True, temp_ttl_minutes=30),
            data_dir=data_dir,
            db_path=db_path,
        )
        assert pw_file.is_file()
        pw_line_2 = next(line for line in pw_file.read_text(encoding="utf-8").splitlines() if line.startswith("Password   : "))
        temp_pw_2 = pw_line_2.split(": ", 1)[1].strip()

        async with sf() as db:
            user = (await db.execute(select(User).where(User.username == "admin"))).scalar_one()
            user.recovery_password_expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
            await db.commit()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            bad_resp = await client.post("/api/auth/login", data={"username": "admin", "password": "WrongPassword99!"})
            assert bad_resp.status_code == 401
            assert bad_resp.json()["detail"] == "i18n:auth.invalid_login"

            exp_resp = await client.post("/api/auth/login", data={"username": "admin", "password": temp_pw_2})
            assert exp_resp.status_code == 401
            assert exp_resp.json()["detail"] == "i18n:auth.recovery_password_expired"
            assert not pw_file.exists()

        async with sf() as db:
            exp_audit = (
                await db.execute(select(AuditLog).where(AuditLog.action == "auth.recovery_password.expired"))
            ).scalar_one_or_none()
            assert exp_audit is not None
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()


@pytest.mark.asyncio
async def test_recovery_mfa_passkey_reactivate_create_and_non_admin_refusal(tmp_path: Path):
    """
    EN: Verify --reset-mfa preserves mfa_policy='required', --reset-passkeys removes WebAuthn keys,
        --no-password-reset preserves password, --reactivate restores disabled admins, --create-admin restores
        missing admin, and role!='admin' is rejected.
    JA: MFA 初期化（mfa_policy 維持）・パスキー削除・パスワード維持・無効アカウント再有効化・欠損管理者再作成・
        一般ユーザー拒否を検証する。
    """
    db_path = tmp_path / "data" / "sector_tail.db"
    data_dir = tmp_path / "data"
    engine, sf = await _seed_instance_db(
        db_path,
        admin_username="admin",
        admin_password="KeepThisPassword123!",
        is_active=False,
        mfa_enabled=True,
        mfa_policy="required",
        add_passkey=True,
    )
    async def _override_get_db():
        async with sf() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        async with sf() as db:
            db.add(
                User(
                    username="normal_user",
                    hashed_password=hash_password("NormalPass123!"),
                    role="user",
                    is_active=True,
                )
            )
            await db.commit()

        # EN: Reject non-admin account recovery and disabled admin without --reactivate.
        # JA: 一般アカウントおよび --reactivate 無しの無効管理者を拒否する。
        with pytest.raises(RecoveryValidationError):
            await execute_admin_recovery(
                sf,
                options=RecoveryOptions(username="normal_user", new_password="AnotherPass123!"),
                data_dir=data_dir,
            )
        with pytest.raises(RecoveryValidationError):
            await execute_admin_recovery(
                sf,
                options=RecoveryOptions(username="admin", no_password_reset=True),
                data_dir=data_dir,
            )

        # EN: Recover disabled admin keeping password while resetting MFA and Passkeys.
        # JA: パスワードを保持したままアカウント再有効化・MFA 初期化・Passkey 削除を行う。
        res = await execute_admin_recovery(
            sf,
            options=RecoveryOptions(
                username="admin",
                no_password_reset=True,
                reset_mfa=True,
                reset_passkeys=True,
                reactivate=True,
            ),
            data_dir=data_dir,
            db_path=db_path,
        )
        assert res.password_updated is False
        assert res.mfa_reset is True
        assert res.cleared_passkeys == 1
        assert res.reactivated is True

        async with sf() as db:
            admin = (await db.execute(select(User).where(User.username == "admin"))).scalar_one()
            assert verify_password("KeepThisPassword123!", admin.hashed_password)
            assert admin.is_active is True
            assert admin.mfa_enabled is False
            assert admin.mfa_policy == "required"
            assert (await db.execute(select(UserPasskey))).scalars().all() == []

        # EN: Login triggers mandatory MFA enrollment because mfa_policy='required' stayed intact.
        # JA: mfa_policy='required' が保持されているため次回ログイン時に MFA 再設定画面へ誘導される。
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/auth/login", data={"username": "admin", "password": "KeepThisPassword123!"})
            assert resp.status_code == 200
            assert resp.json().get("mfa_setup_required") is True

        # EN: Reject --create-admin + --no-password-reset combinations, allow valid --create-admin.
        # JA: --create-admin と --no-password-reset の併用は拒否し、正当な --create-admin は成功させる。
        with pytest.raises(RecoveryValidationError):
            await execute_admin_recovery(
                sf,
                options=RecoveryOptions(username="backup_admin", create_admin=True, no_password_reset=True, reset_mfa=True),
                data_dir=data_dir,
            )
        create_res = await execute_admin_recovery(
            sf,
            options=RecoveryOptions(username="backup_admin", create_admin=True, generate_temp_password=True),
            data_dir=data_dir,
            db_path=db_path,
        )
        assert create_res.created_new_admin is True
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()


def test_cli_multi_instance_isolation_and_guards(tmp_path: Path, monkeypatch, capsys):
    """
    EN: Verify multi-instance isolation (--app-dir), ambiguous CWD rejection, --yes safety check,
        --password CLI rejection, and read-only --list-admins / --dry-run modes.
    JA: 複数インスタンス環境での隔離動作・曖昧な CWD 拒否・--yes 安全制御・平文引数拒否・読み取り専用モードを検証する。
    """
    cli_mod = _load_recover_cli_module()

    inst_a = tmp_path / "inst_a"
    inst_b = tmp_path / "inst_b"
    for root_dir in (inst_a, inst_b):
        (root_dir / "data").mkdir(parents=True)
        (root_dir / "logs").mkdir(parents=True)
        (root_dir / ".env").write_text(
            "DATABASE_URL=sqlite+aiosqlite:///./data/sector_tail.db\nAPP_PORT=11443\nFRONTEND_PORT=3000\n",
            encoding="utf-8",
        )

    eng_a, sf_a = asyncio.run(_seed_instance_db(inst_a / "data" / "sector_tail.db", server_name="AlphaInstance"))
    eng_b, sf_b = asyncio.run(_seed_instance_db(inst_b / "data" / "sector_tail.db", server_name="BetaInstance"))
    asyncio.run(eng_a.dispose())
    asyncio.run(eng_b.dispose())

    # EN: Capture initial hash of instance A before operating on instance B.
    # JA: インスタンス B 操作前のインスタンス A のパスワードハッシュを記録しておく。
    async def _get_hash(sf_local):
        async with sf_local() as db:
            return (await db.execute(select(User.hashed_password).where(User.username == "admin"))).scalar_one()

    orig_hash_a = asyncio.run(_get_hash(sf_a))
    orig_hash_b = asyncio.run(_get_hash(sf_b))

    # 1. Plaintext --password CLI flag must be rejected with exit code 2.
    with pytest.raises(SystemExit) as pw_exc:
        cli_mod.main(["--app-dir", str(inst_b), "--password", "Plaintext123!"])
    assert pw_exc.value.code == cli_mod.EXIT_USAGE_OR_AMBIGUOUS

    # 2. Ambiguous CWD with instance markers must exit 2 when no explicit target flag is given.
    monkeypatch.chdir(inst_a)
    with pytest.raises(SystemExit) as amb_exc:
        cli_mod.main(["--list-admins"])
    assert amb_exc.value.code == cli_mod.EXIT_USAGE_OR_AMBIGUOUS

    # 3. Non-interactive --yes without explicit target flag must exit 2 (outside container).
    monkeypatch.delenv("SECTOR_TAIL_CONTAINER", raising=False)
    monkeypatch.chdir(REPO_ROOT)
    with pytest.raises(SystemExit) as yes_exc:
        cli_mod.main(["--generate-password", "--yes"])
    assert yes_exc.value.code == cli_mod.EXIT_USAGE_OR_AMBIGUOUS

    # 4. --list-admins and --dry-run must inspect inst_b without modifying either instance.
    assert cli_mod.main(["--app-dir", str(inst_b), "--list-admins"]) == 0
    assert "BetaInstance" in capsys.readouterr().out
    assert cli_mod.main(["--app-dir", str(inst_b), "--dry-run", "--generate-password"]) == 0
    assert asyncio.run(_get_hash(sf_b)) == orig_hash_b
    assert not (inst_b / "data" / RECOVERY_PASSWORD_FILENAME).exists()

    # 5. Execute recovery explicitly on inst_b; inst_a remains untouched.
    rc = cli_mod.main(["--app-dir", str(inst_b), "--generate-password", "--yes"])
    assert rc == 0
    assert (inst_b / "data" / RECOVERY_PASSWORD_FILENAME).is_file()
    assert not (inst_a / "data" / RECOVERY_PASSWORD_FILENAME).exists()
    assert asyncio.run(_get_hash(sf_a)) == orig_hash_a
    assert asyncio.run(_get_hash(sf_b)) != orig_hash_b


def test_posix_ownership_guard_shell_syntax_and_updater_whitelists(tmp_path: Path, monkeypatch):
    """
    EN: Verify POSIX UID mismatch blocks WAL corruption, shell wrapper syntax passes bash -n,
        and updater/rollback whitelists include CLI wrappers while protecting recovery files.
    JA: POSIX UID 不一致検出、recover-admin.sh の構文チェック、およびアップデータ／ロールバックの保護対象定義を検証する。
    """
    from services import update_archive

    spec = importlib.util.spec_from_file_location("rollback_update_testmod", REPO_ROOT / "scripts" / "rollback_update.py")
    assert spec is not None and spec.loader is not None
    rb_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rb_mod)

    assert "recover-admin.sh" in update_archive.APP_CODE_FILES
    assert "recover-admin.bat" in update_archive.APP_CODE_FILES
    assert "scripts" in update_archive.APP_CODE_DIRS
    assert "backend" in update_archive.APP_CODE_DIRS

    for rel in ("data/admin_recovery_password.txt", "data/RESET_ADMIN_REQUEST"):
        assert update_archive.is_protected_rel_path(rel) is True
        assert rel in rb_mod.PROTECTED_REL_PATHS

    sh_wrapper = REPO_ROOT / "recover-admin.sh"
    bat_wrapper = REPO_ROOT / "recover-admin.bat"
    assert sh_wrapper.read_text(encoding="utf-8").startswith("#!/usr/bin/env bash")
    assert r"scripts\recover_admin.py" in bat_wrapper.read_text(encoding="utf-8")

    if os.name != "nt":
        # EN: Skip bash -n on Windows where System32/bash.exe is a WSL stub that exits 1 without an installed distro.
        # JA: Windows では System32/bash.exe が未導入 WSL スタブとして終了コード 1 を返すため POSIX 環境でのみ bash -n を実行する。
        if shutil.which("bash"):
            res = subprocess.run(["bash", "-n", str(sh_wrapper)], check=False)
            assert res.returncode == 0

        db_file = tmp_path / "data" / "sector_tail.db"
        db_file.parent.mkdir(parents=True)
        db_file.write_bytes(b"sqlite")
        monkeypatch.setattr(os, "geteuid", lambda: 999999)
        with pytest.raises(OwnershipMismatchError):
            verify_posix_db_ownership(db_file, db_file.parent, tmp_path)

        cli_mod = _load_recover_cli_module()
        rc = cli_mod.main(["--app-dir", str(tmp_path), "--db-path", str(db_file), "--dry-run"])
        assert rc == cli_mod.EXIT_OWNERSHIP_MISMATCH


@pytest.mark.asyncio
async def test_startup_trigger_file_security_and_behaviors(tmp_path: Path, monkeypatch):
    """
    EN: Verify one-shot RESET_ADMIN_REQUEST empty/key=value execution, plaintext password rejection,
        symlink refusal, opt-out flag, unlink-before-DB-write abort, and invalid-target non-crash handling.
    JA: RESET_ADMIN_REQUEST の空ファイル/設定付き実行、平文パスワード拒否、シンボリックリンク拒否、
        無効化設定、削除失敗時の DB 更新中止、不正指定時の起動継続を検証する。
    """
    db_path = tmp_path / "data" / "sector_tail.db"
    data_dir = tmp_path / "data"
    engine, sf = await _seed_instance_db(db_path, admin_password="InitTriggerPass123!", is_active=False)
    monkeypatch.setattr(settings, "DATA_DIR", str(data_dir))
    monkeypatch.setattr(settings, "ADMIN_RECOVERY_TRIGGER_ENABLED", True)

    trigger_path = data_dir / TRIGGER_FILENAME
    try:
        # 1. Opt-out setting leaves trigger file and DB untouched.
        monkeypatch.setattr(settings, "ADMIN_RECOVERY_TRIGGER_ENABLED", False)
        trigger_path.write_text("", encoding="utf-8")
        assert await consume_startup_recovery_trigger_if_present(data_dir, sf, db_path) is None
        assert trigger_path.exists()
        trigger_path.unlink()

        # 2. Plaintext password= directive is ignored after trigger unlink without altering DB hash.
        monkeypatch.setattr(settings, "ADMIN_RECOVERY_TRIGGER_ENABLED", True)
        trigger_path.write_text("password=BadPlaintext123!\n", encoding="utf-8")
        assert await consume_startup_recovery_trigger_if_present(data_dir, sf, db_path) is None
        assert not trigger_path.exists()

        # 3. Unlink failure aborts before touching SQLite.
        trigger_path.write_text("reactivate=true\n", encoding="utf-8")
        orig_unlink = Path.unlink

        def _fail_unlink(self: Path, missing_ok: bool = False):
            if self == trigger_path:
                raise PermissionError("Read-only trigger mount")
            return orig_unlink(self, missing_ok=missing_ok)

        monkeypatch.setattr(Path, "unlink", _fail_unlink)
        assert await consume_startup_recovery_trigger_if_present(data_dir, sf, db_path) is None
        monkeypatch.setattr(Path, "unlink", orig_unlink)
        trigger_path.unlink()

        # 4. Symlink refusal (when OS permits creating symlinks).
        secret_src = tmp_path / "outside.txt"
        secret_src.write_text("reactivate=true\n", encoding="utf-8")
        try:
            trigger_path.symlink_to(secret_src)
            assert await consume_startup_recovery_trigger_if_present(data_dir, sf, db_path) is None
            assert trigger_path.is_symlink()
            trigger_path.unlink()
        except OSError:
            pass

        # 5. Missing target user logs error and returns None without crashing startup.
        trigger_path.write_text("username=missing_admin\n", encoding="utf-8")
        assert await consume_startup_recovery_trigger_if_present(data_dir, sf, db_path) is None
        assert not trigger_path.exists()

        # 6. Valid trigger reactivates admin, writes 0600 temp file, and unlinks trigger file.
        trigger_path.write_text("username=admin\nreactivate=true\nttl_minutes=20\n", encoding="utf-8")
        res = await consume_startup_recovery_trigger_if_present(data_dir, sf, db_path)
        assert res is not None
        assert res.reactivated is True
        assert res.temp_password_file is not None and res.temp_password_file.is_file()
        assert not trigger_path.exists()
    finally:
        await engine.dispose()


def test_console_ws_live_revocation_after_recovery(tmp_path: Path, monkeypatch):
    """
    EN: Verify an active Console WebSocket closes with 4001 before executing commands once
        execute_admin_recovery invalidates user sessions out-of-band.
    JA: 管理者緊急回復によりセッションが失効された直後、接続中の Console WebSocket がコマンド実行前に 4001 で切断されることを検証する。
    """
    db_path = tmp_path / "data" / "sector_tail.db"
    data_dir = tmp_path / "data"
    engine, sf = asyncio.run(_seed_instance_db(db_path, admin_username="ws_admin", admin_password="WsPassword123!"))

    async def _test_get_db():
        async with sf() as session:
            yield session

    monkeypatch.setattr(db_mod, "get_db", _test_get_db)
    monkeypatch.setattr(db_mod, "AsyncSessionLocal", sf)
    app.dependency_overrides[get_db] = _test_get_db
    asyncio.run(ws_ticket_service.clear_all_tickets())

    sent_commands: list[str] = []

    class _StubProc:
        def __init__(self):
            self.log_buffer = ["Server started"]

        def subscribe(self):
            return asyncio.Queue()

        def unsubscribe(self, _queue) -> None:
            return None

        async def send_command(self, cmd: str) -> None:
            sent_commands.append(cmd)

    MinecraftManager._processes["srv-ws_admin"] = _StubProc()
    tc = TestClient(app)
    try:
        async def _prepare_ticket():
            async with sf() as db:
                user = (await db.execute(select(User).where(User.username == "ws_admin"))).scalar_one()
                tok = create_access_token({"sub": user.username, "role": "admin"})
                jti = decode_access_token(tok)["jti"]
                await session_registry.register_session(db, user, jti)
                await db.commit()
                return tok, user.id

        token, user_id = asyncio.run(_prepare_ticket())
        t_resp = tc.post("/api/console/srv-ws_admin/ws-ticket", headers={"Authorization": f"Bearer {token}"})
        assert t_resp.status_code == 200
        ticket = t_resp.json()["ticket"]

        with tc.websocket_connect(f"/api/console/srv-ws_admin/ws?ticket={ticket}") as ws:
            hist = ws.receive_json()
            assert hist["type"] == "history"

            # EN: Run emergency recovery out-of-band while WebSocket remains connected.
            # JA: WebSocket 接続維持中に外部から緊急回復（セッション全失効）を実行する。
            asyncio.run(
                execute_admin_recovery(
                    sf,
                    options=RecoveryOptions(username="ws_admin", no_password_reset=True),
                    data_dir=data_dir,
                    db_path=db_path,
                )
            )
            ws.send_json({"type": "command", "command": "say should-not-run"})
            with pytest.raises(WebSocketDisconnect) as ws_exc:
                ws.receive_text()
            assert ws_exc.value.code == 4001

        assert sent_commands == []
    finally:
        MinecraftManager._processes.pop("srv-ws_admin", None)
        app.dependency_overrides.clear()
        asyncio.run(ws_ticket_service.clear_all_tickets())
        asyncio.run(engine.dispose())
