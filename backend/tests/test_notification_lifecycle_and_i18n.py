# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests verifying one-shot notification lifecycle completion, legacy DB reconciliation, and i18n key parity.
JA: ワンショット通知の完了遷移、滞留レコードの起動時自動修復、および i18n 辞書整合性の検証テスト。
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from models import (
    AutomationConfirmation,
    AutomationProfile,
    Base,
    MinecraftServer,
    Notification,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.anyio
async def test_reconcile_stuck_one_shot_notifications_fixes_legacy_rows(tmp_path):
    """
    EN: Verify startup DB reconciliation settles stuck 0% one-shot rows while preserving live background tasks.
    JA: 起動時修復処理が進行中・0% のまま滞留したワンショット通知を修復し、実稼働中タスクや保留承認は維持することを検証する。
    """
    from database import _reconcile_stuck_one_shot_notifications

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'reconcile_notifs.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    now = datetime.now(timezone.utc)
    async with session_factory() as s:
        s.add(MinecraftServer(id="srv-rec", name="Paper", port=25570, server_type="paper", directory=str(tmp_path)))
        s.add(AutomationProfile(id="prof-rec", server_id="srv-rec", name="Nightly", is_enabled=True))
        s.add_all(
            [
                AutomationConfirmation(
                    id="conf-approved",
                    profile_id="prof-rec",
                    server_id="srv-rec",
                    status="approved",
                    expires_at=now + timedelta(minutes=10),
                ),
                AutomationConfirmation(
                    id="conf-pending",
                    profile_id="prof-rec",
                    server_id="srv-rec",
                    status="pending",
                    expires_at=now + timedelta(minutes=10),
                ),
            ]
        )
        s.add_all(
            [
                Notification(
                    id="stuck-auto",
                    server_id="srv-rec",
                    type="server_auto_start",
                    status="running",
                    progress=0,
                    title="i18n:notifications.auto_start_skipped_title?server=Paper",
                    message="i18n:notifications.auto_start_skipped_port_in_use?server=Paper&port=25570",
                ),
                Notification(
                    id="stuck-crash",
                    server_id="srv-rec",
                    type="server_crash",
                    status="running",
                    progress=0,
                    title="i18n:notifications.crash_limit_reached_title?server=Paper",
                    message="",
                ),
                Notification(
                    id="stuck-supp",
                    server_id="srv-rec",
                    type="automation_skipped",
                    status="running",
                    progress=0,
                    title="i18n:automation.notif_suppressed_title?profile=Nightly",
                    message="",
                ),
                Notification(
                    id="stuck-resync",
                    server_id="srv-rec",
                    type="backup",
                    status="running",
                    progress=0,
                    title="i18n:backup.notif_port_resynced_title",
                    message="i18n:backup.notif_port_resynced_body?old_port=25565&new_port=25570",
                ),
                Notification(
                    id="live-backup",
                    server_id="srv-rec",
                    type="backup",
                    status="running",
                    progress=40,
                    title="i18n:backup.notif_title?profile=Daily",
                    message="i18n:backup.notif.starting",
                ),
                Notification(
                    id="stuck-conf-done",
                    server_id="srv-rec",
                    type="automation_confirmation",
                    status="running",
                    progress=0,
                    title="i18n:automation.notif_confirmation_title?profile=Nightly",
                    detail=json.dumps({"confirmation_id": "conf-approved"}),
                ),
                Notification(
                    id="live-conf-pending",
                    server_id="srv-rec",
                    type="automation_confirmation",
                    status="running",
                    progress=0,
                    title="i18n:automation.notif_confirmation_title?profile=Nightly",
                    detail=json.dumps({"confirmation_id": "conf-pending"}),
                ),
            ]
        )
        await s.commit()

    async with engine.begin() as conn:
        await _reconcile_stuck_one_shot_notifications(conn)

    async with session_factory() as s:
        by_id = {n.id: n for n in (await s.execute(select(Notification))).scalars().all()}
        assert by_id["stuck-auto"].status == "failed" and by_id["stuck-auto"].progress == 100
        assert by_id["stuck-auto"].completed_at is not None
        assert by_id["stuck-crash"].status == "failed" and by_id["stuck-crash"].progress == 100
        assert by_id["stuck-supp"].status == "failed" and by_id["stuck-supp"].progress == 100
        assert by_id["stuck-resync"].status == "success" and by_id["stuck-resync"].progress == 100
        assert by_id["live-backup"].status == "running" and by_id["live-backup"].progress == 40
        assert by_id["stuck-conf-done"].status == "success" and by_id["stuck-conf-done"].progress == 100
        assert json.loads(by_id["stuck-conf-done"].detail)["decision"] == "approved"
        assert by_id["live-conf-pending"].status == "running"
    await engine.dispose()


@pytest.mark.anyio
async def test_automation_suppression_and_confirmation_notification_transitions(tmp_path, monkeypatch):
    """
    EN: Verify skipped runs create failed/100% notices and confirmations settle on approve/reject/expire.
    JA: 見送り通知の failed/100% 生成と、確認リクエストの承認・拒否・期限切れ時の通知完了遷移を検証する。
    """
    from services.automation_service import AutomationService

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'sched_notif.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as s:
        s.add(MinecraftServer(id="srv-sc", name="SchedSrv", port=25590, server_type="paper", directory=str(tmp_path)))
        prof = AutomationProfile(id="prof-1", server_id="srv-sc", name="Auto Backup & Clean", is_enabled=True)
        s.add(prof)
        await s.commit()

    monkeypatch.setattr("database.AsyncSessionLocal", session_factory)

    svc = AutomationService()
    svc.execute = AsyncMock(return_value={"ok": True})  # type: ignore[method-assign]

    async with session_factory() as s:
        await svc._skip(s, prof, "exclusive_group_busy", "normal", {})

    async with session_factory() as s:
        cid1 = await svc._create_pending_confirmation(s, prof, run_mode="manual", server_id="srv-sc")
        ok, _, _ = await svc.approve_confirmation(s, cid1, decided_by="admin")
        assert ok
        await s.commit()

        cid2 = await svc._create_pending_confirmation(s, prof, run_mode="manual", server_id="srv-sc")
        ok2, _, _ = await svc.reject_confirmation(s, cid2, decided_by="admin")
        assert ok2
        await s.commit()

        cid3 = await svc._create_pending_confirmation(s, prof, run_mode="manual", server_id="srv-sc")
        conf3 = (await s.execute(select(AutomationConfirmation).where(AutomationConfirmation.id == cid3))).scalar_one()
        conf3.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        await s.commit()
        expired_count = await svc.expire_confirmations(s)
        assert expired_count == 1

    async with session_factory() as s:
        notifs = (await s.execute(select(Notification))).scalars().all()
        supp = next(n for n in notifs if n.type == "automation_skipped")
        assert supp.status == "failed" and supp.progress == 100 and supp.completed_at is not None
        assert "Auto%20Backup" in supp.title or "Auto+Backup" in supp.title

        conf_by_cid = {json.loads(n.detail)["confirmation_id"]: n for n in notifs if n.type == "automation_confirmation"}
        assert conf_by_cid[cid1].status == "success" and conf_by_cid[cid1].progress == 100
        assert conf_by_cid[cid2].status == "cancelled" and conf_by_cid[cid2].progress == 100
        assert conf_by_cid[cid3].status == "failed" and conf_by_cid[cid3].progress == 100
    await engine.dispose()


@pytest.mark.anyio
async def test_backup_restore_port_resync_notification_format(tmp_path, monkeypatch):
    """
    EN: Verify restore_backup emits completed success port-resync notice with ?old_port=&new_port= parameters.
    JA: リストア時のポート再同期通知が success・進捗 100%・?old_port=&new_port= 形式で発行されることを検証する。
    """
    import zipfile

    from services import backup_restore

    server_dir = tmp_path / "srv_restore_dir"
    server_dir.mkdir(parents=True)
    archive_path = tmp_path / "restore_test.zip"
    with zipfile.ZipFile(archive_path, "w") as zf:
        zf.writestr("server.properties", "server-port=25599\n")

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'restore_resync.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as s:
        s.add(
            MinecraftServer(
                id="srv-resync-1",
                name="PaperRestore",
                display_name="Paper Restore",
                server_type="paper",
                port=25565,
                status="stopped",
                directory=str(server_dir),
            )
        )
        await s.commit()

    monkeypatch.setattr("database.AsyncSessionLocal", session_factory)
    monkeypatch.setattr("core.config.settings.BACKUP_DIR", str(tmp_path))

    res = await backup_restore.restore_backup(
        "srv-resync-1",
        str(server_dir),
        str(archive_path),
        "notif-restore-placeholder",
        {"overwrite": True, "force": True},
    )
    assert res["success"] is True

    async with session_factory() as s:
        notifs = (
            await s.execute(select(Notification).where(Notification.server_id == "srv-resync-1"))
        ).scalars().all()
        resync = next(n for n in notifs if n.title == "i18n:backup.notif_port_resynced_title")
        assert resync.type == "backup"
        assert resync.status == "success"
        assert resync.progress == 100
        assert resync.completed_at is not None
        assert resync.message == "i18n:backup.notif_port_resynced_body?old_port=25565&new_port=25599"
        detail = json.loads(resync.detail)
        assert detail["server_name"] == "Paper Restore"
        assert detail["old_port"] == 25565 and detail["new_port"] == 25599
    await engine.dispose()


def test_notification_i18n_keys_and_params_consistency():
    """
    EN: Verify notification i18n keys and interpolation parameters match across backend, JSON dicts, and TS fallbacks.
    JA: バックエンドが発行する通知 i18n キーとパラメータが日英 JSON 辞書および TS フォールバックへ網羅定義されていることを検証する。
    """
    ja = json.loads((ROOT / "data/lang/ja_JP.json").read_text(encoding="utf-8"))
    en = json.loads((ROOT / "data/lang/en_US.json").read_text(encoding="utf-8"))
    fallbacks_src = (ROOT / "frontend/src/contexts/i18nFallbacks.ts").read_text(encoding="utf-8")

    expected_notif_keys: dict[str, set[str]] = {
        "auto_start_skipped_title": {"server"},
        "auto_start_skipped_conflict": {"server", "port", "conflict"},
        "auto_start_skipped_port_in_use": {"server", "port"},
        "auto_start_skipped_port_in_use_by": {"server", "port", "process"},
        "auto_start_skipped_already_running": {"server", "port", "process"},
        "server_launch_failed_title": {"server"},
        "server_launch_failed_port": {"port"},
        "server_launch_failed": set(),
        "orphan_recovered_title": {"server"},
        "orphan_recovered_body": {"server", "process"},
        "crash_limit_reached_title": {"server"},
        "crash_limit_reached_body": {"server", "max"},
        "cpu_quota_exceeded_title": {"server"},
        "cpu_quota_exceeded_body": {"server", "cpu", "quota", "seconds"},
        "type_server_auto_start": set(),
        "type_server_crash": set(),
    }

    for key, params in expected_notif_keys.items():
        for lang_name, d in (("ja_JP", ja), ("en_US", en)):
            assert key in d["notifications"], f"Missing notifications.{key} in {lang_name}"
            text_val = d["notifications"][key]
            for param in params:
                assert f"{{{param}}}" in text_val, f"Missing {{{param}}} in {lang_name}.notifications.{key}"
        assert f"{key}:" in fallbacks_src, f"Missing {key} in frontend i18nFallbacks.ts"

    # EN: Ensure restore port-resync message uses query parameters matching frontend parsers and JSON dicts.
    # JA: リストア時ポート再同期通知がパイプ区切りではなく ?old_port=&new_port= を用いることを検証する。
    restore_src = (ROOT / "backend/services/backup_restore.py").read_text(encoding="utf-8")
    assert "notif_port_resynced_body|" not in restore_src
    assert "?old_port=" in restore_src and "&new_port=" in restore_src
    for d in (ja, en):
        assert "{old_port}" in d["backup"]["notif_port_resynced_body"]
        assert "{new_port}" in d["backup"]["notif_port_resynced_body"]
        assert "confirmation_expired" in d["automation"]

    # EN: Verify every static i18n:notifications.<key> string in backend resolves in both dictionaries.
    # JA: バックエンド内の静的 i18n:notifications.<key> 指定がすべて日英辞書に存在することを検証する。
    notif_ref_re = re.compile(r"i18n:notifications\.([a-zA-Z0-9_]+)")
    for py_file in (ROOT / "backend").rglob("*.py"):
        if ".venv" in py_file.parts:
            continue
        src = py_file.read_text(encoding="utf-8")
        for m in notif_ref_re.finditer(src):
            k = m.group(1)
            assert k in ja["notifications"], f"Missing ja_JP notifications.{k} referenced in {py_file.name}"
            assert k in en["notifications"], f"Missing en_US notifications.{k} referenced in {py_file.name}"


@pytest.mark.asyncio
async def test_notification_delete_and_clear_finished_rbac_and_guards(async_client, db_session, admin_user):
    """
    EN: Verify individual and bulk notification deletion respect RBAC ownership, active-task 409 guards,
        security-notification isolation, and trailing-slash parity without 307 redirects.
    JA: 通知の個別削除・一括クリアが権限（管理者/本人所有）、実行中 409 保護、セキュリティ通知隔離、
        および末尾スラッシュ有無の双方で 307 リダイレクトなく機能することを検証する。
    """
    from core.security import get_current_user
    from main import app
    from models import NotificationRead, Permission, Role, RolePermission, User, UserRole

    perm = Permission(key="menu.notifications.read", description="read notifs")
    role = Role(name="NotifViewer", description="notif viewer")
    member = User(username="notif_member", hashed_password="x", role="user", is_active=True)
    db_session.add_all([perm, role, member])
    await db_session.flush()
    db_session.add_all(
        [
            RolePermission(role_id=role.id, permission_id=perm.id),
            UserRole(user_id=member.id, role_id=role.id),
        ]
    )

    shared_failed = Notification(
        id="del-shared-fail",
        type="server",
        status="failed",
        progress=0,
        title="Shared Failure",
        message="Err",
    )
    member_done = Notification(
        id="del-member-done",
        user_id=member.id,
        type="file",
        status="success",
        progress=100,
        title="Own Success",
    )
    active_job = Notification(
        id="del-active-run",
        type="server",
        status="running",
        progress=50,
        title="Active",
    )
    sec_notice = Notification(
        id="del-sec-hidden",
        type="security",
        status="failed",
        progress=100,
        title="Security Notice",
    )
    db_session.add_all([shared_failed, member_done, active_job, sec_notice])
    await db_session.flush()
    db_session.add(NotificationRead(notification_id=shared_failed.id, user_id=admin_user.id))
    await db_session.commit()

    try:
        # EN: Non-admin user cannot delete shared notification (403) and bulk clear removes only personal finished ones.
        # JA: 非管理者は共有通知を削除できず (403)、一括削除では自分宛て終了済み通知のみが削除される。
        app.dependency_overrides[get_current_user] = lambda: member
        r_forbid = await async_client.delete("/api/notifications/del-shared-fail")
        assert r_forbid.status_code == 403
        assert r_forbid.json()["detail"] == "i18n:notifications.delete_forbidden"

        r_member_clear = await async_client.delete("/api/notifications/", follow_redirects=False)
        assert r_member_clear.status_code == 200
        assert r_member_clear.json()["deleted"] == 1
        assert (
            await db_session.execute(select(Notification).where(Notification.id == "del-shared-fail"))
        ).scalar_one_or_none() is not None

        # EN: Admin cannot delete active running notification (409) or security notification (404).
        # JA: 管理者でも実行中通知は 409、セキュリティ通知は 404 で削除保護される。
        app.dependency_overrides[get_current_user] = lambda: admin_user
        r_active = await async_client.delete("/api/notifications/del-active-run")
        assert r_active.status_code == 409
        assert r_active.json()["detail"] == "i18n:notifications.cannot_delete_active"

        r_clear_active = await async_client.delete("/api/notifications?status=running")
        assert r_clear_active.status_code == 409

        r_sec = await async_client.delete("/api/notifications/del-sec-hidden")
        assert r_sec.status_code == 404

        r_admin_del = await async_client.delete("/api/notifications/del-shared-fail")
        assert r_admin_del.status_code == 200
        assert r_admin_del.json() == {"id": "del-shared-fail", "deleted": True}

        r_admin_clear = await async_client.delete("/api/notifications", follow_redirects=False)
        assert r_admin_clear.status_code == 200
        assert r_admin_clear.json()["deleted"] == 0
        assert (
            await db_session.execute(select(Notification).where(Notification.id == "del-active-run"))
        ).scalar_one_or_none() is not None
        assert (
            await db_session.execute(select(Notification).where(Notification.id == "del-sec-hidden"))
        ).scalar_one_or_none() is not None
    finally:
        app.dependency_overrides[get_current_user] = lambda: admin_user
