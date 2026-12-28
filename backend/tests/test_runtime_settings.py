# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for settings that start from .env and can be changed in the app.
JA: .env を初期値とし、アプリ上で変更できる設定のテスト。
"""

from __future__ import annotations

import io
import json
import logging
import zipfile
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from core.config import _ENV_FILE, settings
from core.crypto import decrypt_strict, encrypt_str
from core.security import get_current_user, require_admin
from core.setting_registry import APP_SETTINGS, ENV_ONLY_SETTINGS, SPEC_BY_NAME
from main import app
from models import AppSetting, AuditLog, MinecraftServer, User
from services import import_batch_service, mfa_service, runtime_settings
from services.app_settings_helper import get_app_setting_int
from sqlalchemy import select


def _reauth(user: User) -> dict[str, str]:
    return {"X-Reauth-Token": mfa_service.create_reauth_token(user.username)[0]}


async def _rows(db) -> dict[str, str]:
    return {row.key: row.value for row in (await db.execute(select(AppSetting))).scalars()}


async def _listed(client) -> dict[str, dict]:
    response = await client.get("/api/settings/runtime")
    assert response.status_code == 200
    return {item["name"]: item for item in response.json()["settings"]}


@pytest.mark.parametrize("spec", [spec for spec in APP_SETTINGS if spec.kind == "int"], ids=lambda spec: spec.name)
def test_number_limits(spec):
    """
    EN: Every number accepts both ends of its range and rejects values just outside, text, and booleans.
    JA: どの数値も、範囲の両端を受け付け、範囲外の値・文字・真偽値を拒否する。
    """
    assert spec.parse(str(spec.minimum)) == spec.minimum
    assert spec.parse(spec.maximum) == spec.maximum
    for bad in (spec.minimum - 1, spec.maximum + 1, "", "1.5", "abc", None, True, "9" * 40, "１０"):
        with pytest.raises(ValueError):
            spec.parse(bad)


def test_text_and_choice_values():
    """
    EN: Text that would break an authenticator entry or an HTTP header is rejected.
    JA: 認証アプリの登録や HTTP ヘッダーを壊す文字列を拒否する。
    """
    assert SPEC_BY_NAME["MFA_ISSUER_NAME"].parse(" 我が家 ") == "我が家"
    for bad in ("", "a:b", "x" * 65, "a\nb"):
        with pytest.raises(ValueError):
            SPEC_BY_NAME["MFA_ISSUER_NAME"].parse(bad)
    for bad in ("key with space", "キー", "a\r\nX-Injected: 1"):
        with pytest.raises(ValueError):
            SPEC_BY_NAME["GITHUB_TOKEN"].parse(bad)
    with pytest.raises(ValueError):
        SPEC_BY_NAME["SFTP_HOST"].parse("192.168.1.5")


def test_defaults_can_be_saved_in_the_app():
    """
    EN: The built-in default of every number lies within the range offered in the app.
    JA: すべての数値について、コードの既定値がアプリで選べる範囲に収まっている。
    """
    defaults = type(settings).model_fields
    for spec in APP_SETTINGS:
        if spec.kind != "secret":
            spec.parse(defaults[spec.name].default)


@pytest.mark.asyncio
async def test_change_and_reset_without_touching_env_file(async_client, db_session, monkeypatch):
    """
    EN: A change is stored alone, takes effect at once, and disappears on reset. The .env file stays as it was.
    JA: 変更した設定だけが保存されてすぐに反映され、リセットで元に戻る。.env ファイルは変わらない。
    """
    before = _ENV_FILE.read_bytes() if _ENV_FILE.exists() else None
    monkeypatch.setattr(settings, "BACKUP_MAX_COUNT", 25)
    listed = await _listed(async_client)
    assert (listed["BACKUP_MAX_COUNT"]["value"], listed["BACKUP_MAX_COUNT"]["changed"]) == (25, False)
    assert (await async_client.get("/api/settings")).json()["backup_max_count"] == "25"

    response = await async_client.patch("/api/settings/runtime", json={"values": {"BACKUP_MAX_COUNT": 40}})
    assert response.status_code == 200
    item = {entry["name"]: entry for entry in response.json()["settings"]}["BACKUP_MAX_COUNT"]
    assert (item["value"], item["initial"], item["changed"]) == (40, 25, True)
    assert await _rows(db_session) == {"backup_max_count": "40"}
    assert settings.BACKUP_MAX_COUNT == 40
    assert await get_app_setting_int("backup_max_count", 1, db=db_session) == 40
    assert (await async_client.get("/api/settings")).json()["backup_max_count"] == "40"

    response = await async_client.patch("/api/settings/runtime", json={"reset": ["BACKUP_MAX_COUNT"]})
    assert response.status_code == 200
    assert await _rows(db_session) == {}
    assert settings.BACKUP_MAX_COUNT == 25
    assert await get_app_setting_int("backup_max_count", 1, db=db_session) == 25
    assert before == (_ENV_FILE.read_bytes() if _ENV_FILE.exists() else None)


@pytest.mark.asyncio
async def test_older_settings_api_uses_the_same_storage(async_client, db_session):
    """
    EN: PATCH /api/settings and the shared API change the same row, and a rejected request saves nothing.
    JA: PATCH /api/settings と共通の API は同じ行を変更し、拒否されたリクエストは何も保存しない。
    """
    ok = await async_client.patch("/api/settings", json={"metrics_interval_seconds": "20", "timezone": "UTC"})
    assert ok.status_code == 200
    assert (await _listed(async_client))["METRICS_INTERVAL_SECONDS"]["value"] == 20

    for bad in ({"timezone": "Asia/Tokyo", "backup_max_count": "0"}, {"backup_max_count": "5", "timezone": "Nowhere"}):
        assert (await async_client.patch("/api/settings", json=bad)).status_code == 400
    assert await _rows(db_session) == {"metrics_interval_seconds": "20", "timezone": "UTC"}


@pytest.mark.asyncio
async def test_one_bad_value_saves_nothing(async_client, db_session):
    """
    EN: All values are checked before anything is written, and the error names the allowed range.
    JA: 何かを書き込む前にすべての値を検証し、エラーには許容範囲を含める。
    """
    response = await async_client.patch(
        "/api/settings/runtime", json={"values": {"IMPORT_FOLDER_PARALLEL": 2, "UPDATE_MAX_ZIP_SIZE_MB": 1}}
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "i18n:api.settings.invalid_range?key=update_max_zip_size_mb&min=50&max=2048"
    for name in ("SECRET_KEY", "GITHUB_REPO", "LOG_LEVEL", "NO_SUCH_SETTING"):
        assert (await async_client.patch("/api/settings/runtime", json={"values": {name: "1"}})).status_code == 400
        assert (await async_client.patch("/api/settings/runtime", json={"reset": [name]})).status_code == 400
    assert await _rows(db_session) == {}
    assert (await db_session.execute(select(AuditLog))).scalars().all() == []


@pytest.mark.asyncio
async def test_protected_settings_need_admin_and_confirmation(async_client, db_session, admin_user):
    """
    EN: Protected settings demand a fresh confirmation, and a settings manager who is not an administrator is refused.
    JA: 保護された設定は直前の本人確認を要求し、管理者でない設定担当者による変更を拒否する。
    """
    protected = {spec.name for spec in APP_SETTINGS if spec.protected}
    assert protected == {
        "BACKUP_ALLOW_PRIVATE_NETWORK", "CURSEFORGE_API_KEY", "GITHUB_TOKEN", "SFTP_ENABLED", "SFTP_PORT",
        "SFTP_HOST", "JWT_EXPIRE_MINUTES", "HSTS_ENABLED", "HSTS_MAX_AGE",
    }  # fmt: skip
    for body in ({"values": {"JWT_EXPIRE_MINUTES": 60, "IMPORT_GC_INTERVAL_SECONDS": 90}}, {"reset": ["HSTS_MAX_AGE"]}):
        refused = await async_client.patch("/api/settings/runtime", json=body)
        assert (refused.status_code, refused.json()["detail"]) == (403, "i18n:auth.reauth_required")
    assert await _rows(db_session) == {}

    allowed = await async_client.patch(
        "/api/settings/runtime", json={"values": {"JWT_EXPIRE_MINUTES": 60}}, headers=_reauth(admin_user)
    )
    assert allowed.status_code == 200
    assert settings.JWT_EXPIRE_MINUTES == 60

    manager = User(id="manager", username="manager", hashed_password="x", role="user", is_active=True)
    app.dependency_overrides[get_current_user] = lambda: manager
    app.dependency_overrides.pop(require_admin, None)
    assert (await async_client.get("/api/settings/runtime")).status_code == 403


@pytest.mark.asyncio
async def test_settings_manager_cannot_change_protected_settings(async_client, monkeypatch):
    """
    EN: The permission to change settings covers ordinary settings only, even with a valid confirmation.
    JA: 設定を変更する権限で変えられるのは通常の設定だけで、本人確認が有効でも保護された設定は変えられない。
    """
    from services import permission_service

    manager = User(id="manager", username="manager", hashed_password="x", role="user", is_active=True)
    app.dependency_overrides[get_current_user] = lambda: manager
    monkeypatch.setattr(permission_service, "user_has_permission", AsyncMock(return_value=True))
    ordinary = await async_client.patch("/api/settings/runtime", json={"values": {"IMPORT_PORT_SCAN_LIMIT": 50}})
    assert ordinary.status_code == 200
    refused = await async_client.patch(
        "/api/settings/runtime", json={"values": {"SFTP_ENABLED": True}}, headers=_reauth(manager)
    )
    assert (refused.status_code, refused.json()["detail"]) == (403, "i18n:auth.admin_required")


@pytest.mark.asyncio
async def test_secret_is_encrypted_masked_and_kept_out_of_records(async_client, db_session, admin_user, caplog):
    """
    EN: A key is stored encrypted, shown only by its last characters, and never written to records or logs.
    JA: キーは暗号化して保存し、末尾だけを表示し、監査記録とログには残さない。
    """
    secret = "ghp_abcdefghijklmnop1234"
    with caplog.at_level(logging.DEBUG):
        response = await async_client.patch(
            "/api/settings/runtime", json={"values": {"GITHUB_TOKEN": secret}}, headers=_reauth(admin_user)
        )
    assert response.status_code == 200
    assert settings.GITHUB_TOKEN == secret
    stored = (await _rows(db_session))["github_token"]
    assert secret not in stored
    assert decrypt_strict(stored) == secret
    assert secret not in response.text
    assert (await _listed(async_client))["GITHUB_TOKEN"]["value"] == "******1234"
    records = (await db_session.execute(select(AuditLog).where(AuditLog.target == "GITHUB_TOKEN"))).scalars().all()
    assert [json.loads(record.detail) for record in records] == [{"name": "GITHUB_TOKEN", "reset": False}]
    assert secret not in caplog.text


@pytest.mark.asyncio
async def test_audit_keeps_old_and_new_values(async_client, db_session):
    """
    EN: Each changed setting leaves its own record with the value before and after.
    JA: 変更した設定ごとに、変更前後の値を含む記録を 1 件ずつ残す。
    """
    await async_client.patch(
        "/api/settings/runtime", json={"values": {"IMPORT_FOLDER_PARALLEL": 2, "UPDATE_CHECK_CACHE_TTL": 60}}
    )
    await async_client.patch("/api/settings/runtime", json={"reset": ["IMPORT_FOLDER_PARALLEL"]})
    initial = settings.IMPORT_FOLDER_PARALLEL
    records = (
        (await db_session.execute(select(AuditLog).where(AuditLog.target == "IMPORT_FOLDER_PARALLEL"))).scalars().all()
    )
    details = [json.loads(record.detail) for record in records]
    assert sorted(details, key=lambda entry: entry["reset"]) == [
        {"name": "IMPORT_FOLDER_PARALLEL", "reset": False, "from": initial, "to": 2},
        {"name": "IMPORT_FOLDER_PARALLEL", "reset": True, "from": 2, "to": initial},
    ]


@pytest.mark.asyncio
async def test_startup_applies_saved_values_and_skips_unusable_ones(db_session, caplog):
    """
    EN: Saved changes return after a restart. Rows that are out of range or cannot be decrypted are ignored.
    JA: 保存した変更は再起動後も有効になる。範囲外の行や復号できない行は無視する。
    """
    initial_port, initial_token = settings.SFTP_PORT, settings.GITHUB_TOKEN
    db_session.add_all([
        AppSetting(key="import_max_entries", value="5000"),
        AppSetting(key="sftp_port", value="80"),
        AppSetting(key="github_token", value="not-a-fernet-token"),
        AppSetting(key="curseforge_api_key", value=encrypt_str("cf-key")),
        AppSetting(key="hsts_enabled", value="perhaps"),
    ])  # fmt: skip
    await db_session.commit()
    with caplog.at_level(logging.WARNING):
        await runtime_settings.load(db_session)
    assert (settings.IMPORT_MAX_ENTRIES, settings.CURSEFORGE_API_KEY) == (5000, "cf-key")
    assert (settings.SFTP_PORT, settings.GITHUB_TOKEN) == (initial_port, initial_token)
    assert not runtime_settings.is_changed(SPEC_BY_NAME["SFTP_PORT"])
    for name in ("SFTP_PORT", "GITHUB_TOKEN", "HSTS_ENABLED"):
        assert f"Saved value of {name} cannot be used" in caplog.text
    assert "not-a-fernet-token" not in caplog.text


@pytest.mark.asyncio
async def test_log_settings_survive_a_restart(async_client, db_session):
    """
    EN: Log settings saved on the log screen are applied to the live handlers again at the next start.
    JA: ログ画面で保存した設定を、次の起動時にも稼働中のハンドラへ適用する。
    """
    root = logging.getLogger()
    states = [(handler, handler.level) for handler in root.handlers]
    root_level = root.level
    handler = logging.StreamHandler(io.StringIO())
    root.addHandler(handler)
    try:
        saved = await async_client.patch(
            "/api/admin/logs/settings", json={"log_level": "ERROR", "log_retention_days": 3, "log_max_bytes": 0}
        )
        assert saved.json() == {"log_level": "ERROR", "log_retention_days": 3, "log_max_bytes": 0}
        runtime_settings.restore_initial_values()
        handler.setLevel(logging.INFO)

        await runtime_settings.load(db_session)
        assert handler.level == logging.ERROR
        assert (await async_client.get("/api/admin/logs/settings")).json() == saved.json()
    finally:
        root.removeHandler(handler)
        root.setLevel(root_level)
        for known, level in states:
            known.setLevel(level)


@pytest.mark.asyncio
async def test_retention_default_comes_from_env(db_session, monkeypatch):
    """
    EN: METRICS_RETENTION_DAYS decides how long records are kept until a value is saved in the app.
    JA: アプリで保存するまでは、METRICS_RETENTION_DAYS が記録を残す日数を決める。
    """
    monkeypatch.setattr(settings, "METRICS_RETENTION_DAYS", 12)
    assert await get_app_setting_int("metrics_retention_days_default", 30, db=db_session) == 12
    changes = await runtime_settings.stage(db_session, {"METRICS_RETENTION_DAYS": 0})
    await db_session.commit()
    assert runtime_settings.apply(changes) == {"METRICS_RETENTION_DAYS"}
    assert await get_app_setting_int("metrics_retention_days_default", 30, db=db_session) == 0


@pytest.mark.asyncio
async def test_sftp_restarts_only_when_its_values_change(async_client, admin_user, monkeypatch):
    """
    EN: Changing an SFTP setting restarts the SFTP server once. Saving the same value again leaves sessions alone.
    JA: SFTP の設定を変えると SFTP サーバーを 1 回再起動する。同じ値の保存では、接続中のセッションに影響しない。
    """
    sftp = SimpleNamespace(restart=AsyncMock(return_value=True))
    monkeypatch.setattr(app.state, "sftp", sftp, raising=False)
    monkeypatch.setattr(settings, "SFTP_PORT", 2222)
    for body, restarts in (
        ({"values": {"SFTP_PORT": 2022, "SFTP_HOST": "0.0.0.0"}}, 1),
        ({"values": {"SFTP_PORT": 2022}}, 1),
        ({"values": {"JWT_EXPIRE_MINUTES": 90}}, 1),
        ({"reset": ["SFTP_PORT"]}, 2),
    ):
        response = await async_client.patch("/api/settings/runtime", json=body, headers=_reauth(admin_user))
        assert response.status_code == 200
        assert sftp.restart.await_count == restarts


def test_lowered_batch_size_still_accepts_running_transfers(monkeypatch):
    """
    EN: A transfer that began with a larger batch size is not cut off when the size is lowered.
    JA: 送信量を下げても、大きい値で始まった転送を途中で拒否しない。
    """
    monkeypatch.setattr(settings, "IMPORT_CHUNK_SIZE_BYTES", 8 * 1024 * 1024)
    before = import_batch_service._batch_limit()
    spec = SPEC_BY_NAME["IMPORT_CHUNK_SIZE_BYTES"]
    runtime_settings.apply([runtime_settings.SettingChange(spec, settings.IMPORT_CHUNK_SIZE_BYTES, spec.minimum)])
    assert settings.IMPORT_CHUNK_SIZE_BYTES == spec.minimum
    assert import_batch_service._batch_limit() == before


@pytest.mark.asyncio
async def test_env_only_list_gives_reasons_and_withholds_values(async_client):
    """
    EN: The list of .env-only settings names a reason for each and reveals neither secrets nor paths.
    JA: .env でだけ変更できる設定の一覧は、それぞれの理由を示し、秘密の値やパスを含めない。
    """
    response = await async_client.get("/api/settings/env")
    rows = {row["key"]: row for row in response.json()["env"]}
    assert set(rows) == set(ENV_ONLY_SETTINGS)
    assert rows["APP_PORT"]["value"] == str(settings.APP_PORT)
    assert (rows["SECRET_KEY"]["value"], rows["SECRET_KEY"]["masked"], rows["SECRET_KEY"]["is_set"]) == ("", True, True)
    assert settings.SECRET_KEY not in response.text
    assert rows["DATABASE_URL"]["value"] == ""


@pytest.mark.asyncio
async def test_world_archive_can_be_imported(async_client, db_session, tmp_path, monkeypatch):
    """
    EN: A world archive is accepted through the API, and one above the extraction limit is refused.
    JA: ワールドの圧縮ファイルを API から取り込め、展開後の上限を超えるものは拒否する。
    """
    server_dir = tmp_path / "world-server"
    (server_dir / "world").mkdir(parents=True)
    (server_dir / "server.properties").write_text("level-name=world\n", encoding="utf-8")
    db_session.add(
        MinecraftServer(
            id="world-import",
            name="world-import",
            display_name="World",
            server_type="vanilla",
            mc_version="1.21",
            port=25565,
            directory=str(server_dir),
        )
    )
    await db_session.commit()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("world/level.dat", b"new world")
    files = {"file": ("world.zip", buffer.getvalue(), "application/zip")}
    response = await async_client.post("/api/servers/world-import/world/import", files=files)
    assert response.status_code == 200, response.text
    assert (server_dir / "world" / "level.dat").read_bytes() == b"new world"

    monkeypatch.setattr(settings, "IMPORT_MAX_EXTRACT_BYTES", 10)
    assert (await async_client.post("/api/servers/world-import/world/import", files=files)).status_code == 413


@pytest.mark.asyncio
async def test_panel_forwarding_uses_the_configured_port(db_session, monkeypatch):
    """
    EN: Forwarding for the management panel follows APP_PORT.
    JA: 管理画面のポート開放は APP_PORT に従う。
    """
    from services import port_mapping_manager as manager

    await manager.save_network_settings(db_session, panel_upnp_enabled=True, lease_seconds=3600)
    monkeypatch.setattr(settings, "APP_PORT", 12443)
    monkeypatch.setattr(manager.upnp_service, "discover_upnp_gateway", AsyncMock(return_value=None))
    monkeypatch.setattr(manager.upnp_service, "detect_default_gateway_ip", lambda: "192.168.1.1")
    monkeypatch.setattr(manager.upnp_service, "detect_local_lan_ip", lambda _gateway: "192.168.1.2")
    mapped = AsyncMock()
    monkeypatch.setattr(manager, "_map_single_port", mapped)
    await manager.sync_panel_upnp(db_session)
    assert mapped.await_args.kwargs["port"] == 12443
