# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Integration and unit tests covering v0.0.9 dynamic placeholder propagation across Bedrock,
    Java, and proxy editions, pure-BDS secondary avatar lookups, metrics/backup/alert/delivery
    fixes, and per-server Discord Bot credential set reference linking.
JA: v0.0.9 の統合版・Java 版・プロキシ全種別の動的プレースホルダー伝播、純粋 BDS セカンダリ
    アバター解決、メトリクス・バックアップ・アラート・配信修正、およびサーバー別 Discord Bot
    資格情報セット参照連携の単体・統合テストスイート。
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import database as db_mod
import httpx
import pytest
from core.crypto import encrypt_str
from core.security import create_access_token, decode_access_token, hash_password
from database import Base, _ensure_column, get_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import (
    Backup,
    BackupProfile,
    DiscordCredentialSet,
    DiscordMessageTemplate,
    MinecraftServer,
    Permission,
    Role,
    RolePermission,
    SchedulerProfile,
    User,
    UserRole,
)
from services import alert_notify, dashboard_ops_builders, metrics_service, server_clone_service, session_registry
from services import discord_avatar_service as av_svc
from services import discord_credentials as cred_svc
from services import discord_delivery_service as deliv_svc
from services import discord_placeholder_service as ph_svc
from services import discord_service as disc_svc
from services.backup_runtime import format_backup_size_bytes
from services.scheduler_engine.legacy_resource_monitor import _check_manual_condition_profile
from services.scheduler_engine.log_event_bridge import reset_log_index, scan_logs_and_record
from services.scheduler_engine.state_tracker import SchedulerStateTracker
from services.scheduler_engine.task_executor import TaskExecContext
from services.scheduler_engine.task_handlers import _h_backup_run_profile
from services.scheduler_service import SchedulerService
from services.server_properties import read_server_max_players_for_type
from sqlalchemy import event, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


async def _make_test_db(tmp_path: Path, filename: str = "v009.db", *, foreign_keys: bool = False):
    eng = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / filename}", echo=False)
    if foreign_keys:
        @event.listens_for(eng.sync_engine, "connect")
        def _set_fk_pragma(dbapi_conn, _conn_record):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sf = async_sessionmaker(eng, expire_on_commit=False)
    return eng, sf


def _patch_async_session(monkeypatch: pytest.MonkeyPatch, session_maker) -> None:
    monkeypatch.setattr(db_mod, "AsyncSessionLocal", session_maker)


async def _seed_admin(session_maker) -> tuple[str, dict[str, str]]:
    async with session_maker() as s:
        perms = [
            Permission(key="menu.servers.read", description="Servers Read"),
            Permission(key="menu.servers.write", description="Servers Write"),
            Permission(key="menu.settings.read", description="Settings Read"),
            Permission(key="menu.settings.write", description="Settings Write"),
            Permission(key="server.discord.manage", description="Discord Manage"),
            Permission(key="server.settings.write", description="Server Settings Write"),
            Permission(key="server.delete", description="Server Delete"),
        ]
        s.add_all(perms)
        role = Role(id="role-admin-v009", name="admin", description="admin role")
        s.add(role)
        await s.flush()
        for p in perms:
            s.add(RolePermission(role_id=role.id, permission_id=p.id))
        user = User(
            id="usr-admin-v009",
            username="admin_v009",
            display_name="Admin V009",
            hashed_password=hash_password("StrongPass123!"),
            role="admin",
            is_active=True,
            must_change_password=False,
        )
        s.add(user)
        await s.flush()
        s.add(UserRole(user_id=user.id, role_id=role.id))
        token = create_access_token({"sub": "admin_v009"})
        await session_registry.register_session(s, user, decode_access_token(token)["jti"])
        await s.commit()

    return "usr-admin-v009", {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_bedrock_end_to_end_placeholder_propagation_and_fifo_joins(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """
    EN: Trace Bedrock logs with NO LOG FILE prefix, dot ms, pfid, spaced gamertag, and Version banner
        end-to-end through scan_logs_and_record -> condition evaluation -> FIFO scheduler execution
        -> task_executor -> _h_discord_send, verifying both rapid joins arrive in order with full context.
    JA: NO LOG FILE プレフィックス・ドット ms・pfid・空白入りゲーマータグ・Version 行を含む統合版ログが
        検知から FIFO スケジューラ実行・Discord 送信まで一貫伝播し、連続参加の双方が欠落なく届くことを検証する。
    """
    av_svc.clear_avatar_caches()
    engine, session_maker = await _make_test_db(tmp_path, "bedrock_e2e.db")
    _patch_async_session(monkeypatch, session_maker)

    srv_dir = tmp_path / "bds"
    srv_dir.mkdir(parents=True)
    (srv_dir / "server.properties").write_text("max-players=12\n", encoding="utf-8")

    srv_id = "srv-bds-e2e"
    reset_log_index(srv_id)
    tracker = SchedulerStateTracker.instance()
    tracker.clear_tracked_online_players(srv_id)

    sent_payloads: list[dict] = []

    async def _fake_deliver_webhook(url: str, payload: dict, **_kwargs):
        sent_payloads.append({"url": url, "payload": payload})
        return True, 204, "ok", {"message_id": "m-1"}

    async def _fake_validate_url(_url: str, resolve_dns: bool = True):
        return True, "ok"

    async def _fake_avatar(**kwargs):
        p = kwargs["player_name"]
        x = kwargs.get("xuid") or ""
        return {
            "player": p,
            "player_uuid": f"00000000-0000-0000-0009-{int(x) if x.isdigit() else 1:012x}",
            "player_xuid": x,
            "player_edition": "Bedrock",
            "player_avatar_2d_url": f"https://mc-heads.net/avatar/{x or 'MHF_Steve'}/128",
            "player_avatar_3d_url": f"https://mc-heads.net/head/{x or 'MHF_Steve'}/128",
        }

    monkeypatch.setattr("services.scheduler_engine.task_handler_discord.deliver_via_webhook", _fake_deliver_webhook)
    monkeypatch.setattr("services.webhook_guard.validate_webhook_url", _fake_validate_url)
    monkeypatch.setattr(ph_svc, "resolve_player_identity_and_avatars", _fake_avatar)

    sched = SchedulerService()
    sched.tracker = tracker

    try:
        async with session_maker() as s:
            srv = MinecraftServer(
                id=srv_id,
                name="bds-main",
                display_name="Bedrock Main",
                server_type="bedrock",
                mc_version="",
                port=19132,
                directory=str(srv_dir),
                status="running",
            )
            trig = {
                "version": 2,
                "schedule": {"kind": "manual"},
                "conditions": {
                    "id": "g1",
                    "type": "group",
                    "op": "and",
                    "children": [
                        {
                            "id": "leaf-bds-join",
                            "type": "leaf",
                            "category": "player",
                            "kind": "join",
                            "operator": "occurred",
                            "target_server_id": srv_id,
                        }
                    ],
                },
                "execution": {},
                "targets": {"mode": "single", "server_ids": [srv_id]},
            }
            prof = SchedulerProfile(
                id="prof-bds-e2e",
                server_id=srv_id,
                name="Join Announcer",
                trigger_type="composite",
                trigger_config=json.dumps(trig),
                tasks=json.dumps(
                    [
                        {
                            "task_type": "discord_send",
                            "label": "Welcome Task",
                            "params": {
                                "mode": "webhook",
                                "webhook_url": "https://discord.com/api/webhooks/123456/token",
                                "content": (
                                    "{player}|{player_xuid}|{player_uuid}|{player_edition}|"
                                    "{mc_version}|{server_name}|{trigger_reason}|{task_name}|{profile_name}"
                                ),
                                "embed_enabled": True,
                                "embed_thumbnail_url": "{player_avatar_2d_url}",
                            },
                        }
                    ]
                ),
                is_enabled=True,
            )
            s.add_all([srv, prof])
            await s.commit()

        logs = [
            "NO LOG FILE! - [2026-12-22 10:00:00.123 INFO] Version: 1.21.90.3",
            "NO LOG FILE! - [2026-12-22 10:00:05.456 INFO] Player connected: Alice Craft, xuid: 2535400000000001, pfid: abc123",
            "NO LOG FILE! - [2026-12-22 10:00:06.789 INFO] Player connected: Bob Builder, xuid: 2535400000000002, pfid: def456",
        ]
        scan_logs_and_record(srv_id, logs, tracker, total_lines=len(logs))
        assert tracker.get_detected_version(srv_id) == "1.21.90.3"
        assert tracker.get_player_identity(srv_id, "Alice Craft")["xuid"] == "2535400000000001"

        await _check_manual_condition_profile(prof, tracker, sched._execute_profile, all_servers=[srv])
        for _ in range(80):
            await asyncio.sleep(0.05)
            if len(sent_payloads) >= 2 and "prof-bds-e2e" not in sched._running_tasks:
                break

        assert len(sent_payloads) == 2
        bodies = [p["payload"]["content"] for p in sent_payloads]
        assert bodies[0].startswith("Alice Craft|2535400000000001|00000000-0000-0000-0009-")
        assert "|Bedrock|1.21.90.3|Bedrock Main|player.join|Welcome Task|Join Announcer" in bodies[0]
        assert bodies[1].startswith("Bob Builder|2535400000000002|00000000-0000-0000-0009-")
        assert sent_payloads[0]["payload"]["embeds"][0]["thumbnail"]["url"].endswith("2535400000000001/128")
        assert sent_payloads[1]["payload"]["embeds"][0]["thumbnail"]["url"].endswith("2535400000000002/128")
    finally:
        reset_log_index(srv_id)
        tracker.clear_tracked_online_players(srv_id)
        await engine.dispose()


def test_java_proxy_log_parsing_and_max_players_configs(tmp_path: Path):
    """
    EN: Verify Java UUID caching (incl. Floodgate UUID->XUID), Geyser dotted/spaced names, Folia headers,
        anti-spoofing, proxy join/leave detection (Velocity/BungeeCord/Geyser/WaterdogPE), moderation events,
        and read_server_max_players_for_type across TOML/YAML/properties.
    JA: Java UUID キャッシュ（Floodgate UUID→XUID 含む）、Geyser ドット/空白名、Folia ヘッダ、なりすまし防止、
        主要 4 プロキシ入退室、kick/ban/whitelist イベント、および TOML/YAML/properties 最大人数読取を検証する。
    """
    tracker = SchedulerStateTracker.instance()
    java_id = "srv-java-v009"
    proxy_id = "srv-proxy-v009"
    reset_log_index(java_id)
    reset_log_index(proxy_id)
    tracker.clear_tracked_online_players(java_id)
    tracker.clear_tracked_online_players(proxy_id)

    try:
        java_lines = [
            "[12:00:01] [User Authenticator #1/INFO]: UUID of player .Cool Player is 00000000-0000-0000-0009-01f4a2b3c4d5",
            "[12:00:02] [Region Scheduler Thread #0/INFO]: .Cool Player joined the game",
            "[12:00:03] [Server thread/INFO]: [Not Secure] <Mallory> FakeGuy joined the game",
            "[12:00:04] [Server thread/INFO]: Steve was kicked by Admin",
            "[12:00:05] [Server thread/INFO]: Banned player Griefer",
            "[12:00:06] [Server thread/INFO]: Disconnecting Outsider (/127.0.0.1:5555): You are not white-listed on this server!",
        ]
        scan_logs_and_record(java_id, java_lines, tracker, total_lines=len(java_lines))
        ident = tracker.get_player_identity(java_id, ".Cool Player")
        assert ident["uuid"] == "00000000-0000-0000-0009-01f4a2b3c4d5"
        assert ident["xuid"] == str(int("000901f4a2b3c4d5", 16))
        assert ident["edition"] == "bedrock"
        assert ".Cool Player" in tracker.get_tracked_online_players(java_id)
        assert "FakeGuy" not in tracker.get_tracked_online_players(java_id)

        kick_ev = tracker.recent_event_records(java_id, "player.kick", 60)
        ban_ev = tracker.recent_event_records(java_id, "player.ban", 60)
        wl_ev = tracker.recent_event_records(java_id, "player.whitelist_reject", 60)
        assert kick_ev and kick_ev[-1]["meta"]["player"] == "Steve"
        assert ban_ev and ban_ev[-1]["meta"]["player"] == "Griefer"
        assert wl_ev and wl_ev[-1]["meta"]["player"] == "Outsider"

        proxy_lines = [
            "[12:01:00 INFO]: [connected player] VelUser (/127.0.0.1:12345) has connected",
            "[12:01:01 INFO]: [connected player] VelUser (/127.0.0.1:12345) has disconnected",
            "[12:01:02 INFO] [Geyser]: BedrockUser (logged in as: BedrockUser) has connected to the Java server",
            "[12:01:03 INFO]: Player WdpUser (xuid=2535499999999999) connected",
        ]
        scan_logs_and_record(proxy_id, proxy_lines, tracker, total_lines=len(proxy_lines))
        joins = tracker.recent_event_records(proxy_id, "player.join", 60)
        leaves = tracker.recent_event_records(proxy_id, "player.leave", 60)
        assert {e["meta"]["player"] for e in joins} >= {"VelUser", "BedrockUser", "WdpUser"}
        assert any(e["meta"]["player"] == "VelUser" for e in leaves)

        vel_dir = tmp_path / "vel"
        vel_dir.mkdir()
        (vel_dir / "velocity.toml").write_text('bind = "0.0.0.0:25577"\nshow-max-players = 250\n', encoding="utf-8")
        assert read_server_max_players_for_type(str(vel_dir), "velocity") == 250

        bc_dir = tmp_path / "bc"
        bc_dir.mkdir()
        (bc_dir / "config.yml").write_text("max_players: 120\n", encoding="utf-8")
        assert read_server_max_players_for_type(str(bc_dir), "bungeecord") == 120

        gey_dir = tmp_path / "gey"
        gey_dir.mkdir()
        (gey_dir / "config.yml").write_text("max-players: 75\n", encoding="utf-8")
        assert read_server_max_players_for_type(str(gey_dir), "geyser_standalone") == 75
    finally:
        reset_log_index(java_id)
        reset_log_index(proxy_id)
        tracker.clear_tracked_online_players(java_id)
        tracker.clear_tracked_online_players(proxy_id)


@pytest.mark.asyncio
async def test_pure_bds_secondary_avatars_and_allowlist():
    """
    EN: Verify secondary Bedrock avatar lookup accepts mcprofile texture_id, allowlisted Gamerpic,
        image-verified mc-api.io renders, rejects disallowed hosts, and falls back to MHF_Steve.
    JA: 純粋 BDS セカンダリアバター解決で mcprofile texture_id・許可 Gamerpic・画像確認済み mc-api.io を採用し、
        未許可ホストを拒否して MHF_Steve へフォールバックすることを検証する。
    """
    av_svc.clear_avatar_caches()

    async def _handler_gamerpic(request: httpx.Request) -> httpx.Response:
        if "api.geysermc.org" in str(request.url):
            return httpx.Response(404)
        if "mcprofile.io" in str(request.url):
            return httpx.Response(200, json={"icon": "https://images-eds-ssl.xboxlive.com/image?url=abc"})
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler_gamerpic)) as client:
        res = await av_svc.resolve_player_identity_and_avatars(
            player_name="XboxFriend",
            server_type="bedrock",
            xuid="2535400000000100",
            http_client=client,
        )
    assert res["player_avatar_2d_url"] == "https://images-eds-ssl.xboxlive.com/image?url=abc"

    av_svc.clear_avatar_caches()

    async def _handler_disallowed_then_mcapi(request: httpx.Request) -> httpx.Response:
        u = str(request.url)
        if "api.geysermc.org" in u:
            return httpx.Response(404)
        if "mcprofile.io" in u:
            return httpx.Response(200, json={"icon": "https://evil.example.com/avatar.png"})
        if "mc-api.io/render/FACE/" in u:
            return httpx.Response(200, content=b"\x89PNG", headers={"content-type": "image/png"})
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler_disallowed_then_mcapi)) as client:
        res2 = await av_svc.resolve_player_identity_and_avatars(
            player_name="PureBds",
            server_type="bedrock",
            xuid="2535400000000200",
            http_client=client,
        )
    assert res2["player_avatar_2d_url"] == "https://mc-api.io/render/FACE/2535400000000200?size=128"
    assert res2["player_avatar_3d_url"] == "https://mc-api.io/render/HEAD/2535400000000200?size=128"

    av_svc.clear_avatar_caches()

    async def _handler_all_fail(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not-an-image", headers={"content-type": "text/html"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler_all_fail)) as client:
        res3 = await av_svc.resolve_player_identity_and_avatars(
            player_name="FallbackPlayer",
            server_type="bedrock",
            xuid="2535400000000300",
            http_client=client,
        )
    assert "MHF_Steve" in res3["player_avatar_2d_url"]


@pytest.mark.asyncio
async def test_metrics_zero_players_no_stale_leak_backup_detail_embed_prune_and_alerts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """
    EN: Verify _LATEST_METRICS keys, 0-online player_list does not leak historical presence names,
        <60s uptime formatting, non-tracking mc_xbox_broadcast placeholders, backup_run_profile detail,
        empty Markdown-wrapped Embed field pruning, and alert_notify formatting/test server_name.
    JA: _LATEST_METRICS キー整合、0 人時に過去在席名が漏れないこと、60 秒未満 uptime 表記、
        非追跡種別 mc_xbox_broadcast の "-" 返却、backup_run_profile 詳細、空 Markdown Embed 除外、
        および alert_notify 数値整形・テスト server_name を検証する。
    """
    srv_id = "srv-metrics-v009"
    tracker = SchedulerStateTracker.instance()
    tracker.clear_tracked_online_players(srv_id)
    metrics_service._LATEST_METRICS[srv_id] = {
        "cpu_percent": 18.4,
        "memory_mb": 1536,
        "player_count": 0,
        "player_max": 30,
        "mc_tps": 19.8,
        "mc_mspt": 11.2,
    }
    monkeypatch.setattr("services.metrics_service.get_cached_player_snapshot", lambda _sid: {"count": 0, "names": []})
    monkeypatch.setattr("services.player_presence.get_recent_names", lambda *_a, **_kw: ["GhostPlayer"])
    monkeypatch.setattr(
        "services.minecraft.MinecraftManager.get",
        classmethod(lambda _cls, _sid: SimpleNamespace(started_at=datetime.now(timezone.utc), status="running")),
    )

    try:
        srv = SimpleNamespace(
            id=srv_id,
            name="survival",
            display_name="Survival",
            server_type="paper",
            mc_version="1.21.4",
            bedrock_version="",
            port=25565,
            directory=str(tmp_path),
            status="running",
        )
        ctx, _icon = await ph_svc.build_discord_placeholder_context(
            server=srv,
            server_id=srv_id,
            event="status",
            allow_network_avatar=False,
            lang="en_US",
        )
        assert ctx["online_players"] == "0"
        assert ctx["player_list"] == "None"
        assert "GhostPlayer" not in ctx["player_list"]
        assert ctx["max_players"] == "30"
        assert ctx["cpu_percent"] == "18.4%"
        assert ctx["memory_mb"] == "1536 MB"
        assert ctx["tps"] == "19.8"
        assert ctx["mspt"] == "11.2 ms"
        assert ctx["uptime"].endswith("s")

        xbox_srv = SimpleNamespace(
            id="srv-xbox-v009",
            name="xbox",
            display_name="XboxRelay",
            server_type="mc_xbox_broadcast",
            mc_version="",
            bedrock_version="",
            port=0,
            directory=str(tmp_path),
            status="running",
        )
        xbox_ctx, _ = await ph_svc.build_discord_placeholder_context(
            server=xbox_srv,
            server_id="srv-xbox-v009",
            event="status",
            allow_network_avatar=False,
        )
        assert xbox_ctx["server_port"] == "-"
        assert xbox_ctx["online_players"] == "-"

        payload, _atts = deliv_svc.render_discord_payload(
            {
                "content": "hello",
                "embed_enabled": True,
                "embed_title": "Test",
                "embed_fields": [
                    {"name": "UUID", "value": "`{player_uuid}`", "inline": True},
                    {"name": "Server", "value": "{server_name}", "inline": True},
                ],
            },
            {"player_uuid": "", "server_name": "Survival"},
        )
        assert [f["name"] for f in payload["embeds"][0]["fields"]] == ["Server"]

        assert format_backup_size_bytes(512) == "512 B"
        assert format_backup_size_bytes(2048) == "2.0 KB"
        assert format_backup_size_bytes(5 * 1024 * 1024) == "5.0 MB"
        assert alert_notify._format_alert_number(85.0, "%") == "85%"
        assert alert_notify._format_alert_number(85.234, "%") == "85.23%"

        captured_alert_ctx: dict = {}

        async def _fake_send_discord(_title, _body, _server_id=None, **_kw):
            captured_alert_ctx.update(_kw.get("alert_context") or {})
            return "ok"

        monkeypatch.setattr(alert_notify, "_send_discord", _fake_send_discord)
        await alert_notify.send_test_channel("discord", lang="en")
        assert captured_alert_ctx["server_name"] == "SectorTail Host"
        await alert_notify.send_test_channel("discord", lang="ja")
        assert captured_alert_ctx["server_name"] == "SectorTail ホスト"

        # Backup task propagates latest archive filename and formatted size
        engine, session_maker = await _make_test_db(tmp_path, "backup_detail.db")
        try:
            async with session_maker() as db:
                srv_row = MinecraftServer(
                    id=srv_id,
                    name="survival",
                    display_name="Survival",
                    server_type="paper",
                    port=25565,
                    directory=str(tmp_path),
                )
                bp_row = BackupProfile(id="bp-1", server_id=srv_id, name="Nightly BP")
                bk_row = Backup(
                    id="bk-v009-1",
                    server_id=srv_id,
                    profile_id="bp-1",
                    name="world-20261222.zip",
                    path=str(tmp_path / "world-20261222.zip"),
                    size_bytes=2048,
                    status="completed",
                )
                db.add_all([srv_row, bp_row, bk_row])
                await db.commit()

                async def _fake_exec_backup(*_a, **_kw):
                    return True

                monkeypatch.setattr("services.backup_service.execute_profile_backup", _fake_exec_backup)
                res = await _h_backup_run_profile(
                    TaskExecContext(
                        db=db,
                        profile=SimpleNamespace(id="p1", name="Nightly"),
                        notif_id="n-1",
                        task={"task_type": "backup_run_profile", "server_id": srv_id, "params": {"profile_id": "bp-1"}},
                        default_server=srv_row,
                        run_mode="normal",
                    )
                )
                assert res.ok is True
                assert res.detail["filename"] == "world-20261222.zip"
                assert res.detail["size"] == "2.0 KB"
        finally:
            await engine.dispose()
    finally:
        metrics_service._LATEST_METRICS.pop(srv_id, None)


@pytest.mark.asyncio
async def test_bot_credential_linking_lifecycle_and_delete_guard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """
    EN: Verify _ensure_column migration idempotency, Bot credential CRUD/linking (global & same-server),
        cross-server/webhook rejection, default_channel_id fallback, HTTP 409 delete guard, disable stop,
        token rotation active-only restart, dashboard count, clone clearing, and delete_server FK cleanup.
    JA: マイグレーション冪等性、Bot 資格情報連携（グローバル／同一サーバー）、他サーバー／Webhook 拒否、
        既定チャンネルフォールバック、削除時 HTTP 409 ガード、無効化時停止、トークン更新時稼働中のみ再起動、
        ダッシュボード集計、クローン時クリア、および FK 有効時サーバー削除を検証する。
    """
    engine, session_maker = await _make_test_db(tmp_path, "creds.db", foreign_keys=True)
    _patch_async_session(monkeypatch, session_maker)

    async def _override_get_db():
        async with session_maker() as s:
            yield s

    prev_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db

    stopped_bots: list[str] = []
    started_bots: list[tuple[str, bool]] = []
    runtime_updates: list[tuple[str, dict]] = []
    active_bots: set[str] = set()

    class _FakeDiscordSvc:
        def get_bot_status(self, sid: str, **_kw):
            running = sid in active_bots
            return {"status": "running" if running else "stopped", "running": running}

        async def stop_bot(self, sid: str):
            stopped_bots.append(sid)
            active_bots.discard(sid)

        async def start_bot(self, sid: str, _token: str, _ch: str, **_kw):
            started_bots.append((sid, bool(_kw.get("token_is_plain"))))
            active_bots.add(sid)

        def update_runtime_config(self, sid: str, **kw):
            runtime_updates.append((sid, kw))

    fake_discord = _FakeDiscordSvc()
    prev_app_discord = getattr(app.state, "discord", None)
    app.state.discord = fake_discord
    monkeypatch.setattr(disc_svc, "get_discord_service", lambda: fake_discord)

    try:
        # Idempotent column migration on legacy table
        leg_eng = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'legacy_cred.db'}", echo=False)
        try:
            async with leg_eng.begin() as conn:
                await conn.execute(text("CREATE TABLE minecraft_servers (id VARCHAR PRIMARY KEY, name VARCHAR(128))"))
                await _ensure_column(conn, "minecraft_servers", "discord_bot_credential_id", "VARCHAR(64)")
                await _ensure_column(conn, "minecraft_servers", "discord_bot_credential_id", "VARCHAR(64)")
                cols = {row[1] for row in (await conn.execute(text("PRAGMA table_info(minecraft_servers)"))).fetchall()}
            assert "discord_bot_credential_id" in cols
        finally:
            await leg_eng.dispose()

        _, headers = await _seed_admin(session_maker)

        async with session_maker() as s:
            s1 = MinecraftServer(
                id="srv-a",
                name="alpha",
                display_name="Alpha Server",
                server_type="paper",
                port=25565,
                directory=str(tmp_path / "srv_a"),
                discord_bot_token=encrypt_str("legacy-direct-token"),
                discord_channel_id="111111111111111111",
            )
            s2 = MinecraftServer(
                id="srv-b",
                name="beta",
                display_name="Beta Server",
                server_type="bedrock",
                port=19132,
                directory=str(tmp_path / "srv_b"),
                discord_channel_id="",
            )
            global_bot = DiscordCredentialSet(
                id="cred-g-bot",
                scope="global",
                server_id=None,
                name="Shared Bot",
                kind="bot",
                secret_value=encrypt_str("global-tok-v1"),
                default_channel_id="222222222222222222",
                is_enabled=True,
            )
            srv_b_bot = DiscordCredentialSet(
                id="cred-b-bot",
                scope="server",
                server_id="srv-b",
                name="Beta Bot",
                kind="bot",
                secret_value=encrypt_str("beta-tok-v1"),
                default_channel_id="333333333333333333",
                is_enabled=True,
            )
            wh_cred = DiscordCredentialSet(
                id="cred-wh",
                scope="global",
                server_id=None,
                name="Global Webhook",
                kind="webhook",
                secret_value=encrypt_str("https://discord.com/api/webhooks/1/a"),
                is_enabled=True,
            )
            tpl_b = DiscordMessageTemplate(
                id="tpl-b-1",
                scope="server",
                server_id="srv-b",
                name="Beta Template",
                category="scheduler",
                template_json="{}",
            )
            s.add_all([s1, s2, global_bot, srv_b_bot, wh_cred, tpl_b])
            await s.commit()

            # Legacy direct token backward compatibility
            auth_legacy = await cred_svc.resolve_server_bot_auth(s, s1)
            assert auth_legacy["token"] == "legacy-direct-token"
            assert auth_legacy["source"] == "direct"

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            # Reject webhook kind (400) and cross-server bot credential (403)
            r_wh = await ac.patch(
                "/api/servers/srv-a",
                json={"discord_bot_credential_id": "cred-wh"},
                headers=headers,
            )
            assert r_wh.status_code == 400
            r_cross = await ac.patch(
                "/api/servers/srv-a",
                json={"discord_bot_credential_id": "cred-b-bot"},
                headers=headers,
            )
            assert r_cross.status_code == 403

            # Link srv-a and srv-b to global_bot -> legacy token cleared on srv-a
            r_link_a = await ac.patch(
                "/api/servers/srv-a",
                json={"discord_bot_credential_id": "cred-g-bot"},
                headers=headers,
            )
            assert r_link_a.status_code == 200
            assert r_link_a.json()["discord_bot_token_source"] == "credential"
            assert r_link_a.json()["discord_bot_credential_id"] == "cred-g-bot"

            r_link_b = await ac.patch(
                "/api/servers/srv-b",
                json={"discord_bot_credential_id": "cred-g-bot"},
                headers=headers,
            )
            assert r_link_b.status_code == 200

            async with session_maker() as s:
                s1_db = await s.get(MinecraftServer, "srv-a")
                s2_db = await s.get(MinecraftServer, "srv-b")
                assert s1_db.discord_bot_token == ""
                auth_b = await cred_svc.resolve_server_bot_auth(s, s2_db)
                assert auth_b["token"] == "global-tok-v1"
                assert auth_b["channel_id"] == "222222222222222222"

            # List credentials reports linked server count and names
            r_list = await ac.get("/api/discord/credentials", headers=headers)
            assert r_list.status_code == 200
            g_item = next(x for x in r_list.json() if x["id"] == "cred-g-bot")
            assert g_item["linked_server_count"] == 2
            assert "Alpha Server" in g_item["linked_server_names"]

            # Delete linked credential returns HTTP 409 Conflict
            r_del = await ac.delete("/api/discord/credentials/cred-g-bot", headers=headers)
            assert r_del.status_code == 409
            assert "in_use_by_servers" in str(r_del.json())

            # Rotate token: only active bot (srv-a) restarts; stopped srv-b stays stopped
            active_bots.add("srv-a")
            r_rot = await ac.patch(
                "/api/discord/credentials/cred-g-bot",
                json={"secret_value": "global-tok-v2"},
                headers=headers,
            )
            assert r_rot.status_code == 200
            assert started_bots == [("srv-a", True)]

            # Updating default channel notifies runtime config for server without override channel
            r_ch = await ac.patch(
                "/api/discord/credentials/cred-g-bot",
                json={"default_channel_id": "444444444444444444"},
                headers=headers,
            )
            assert r_ch.status_code == 200
            assert ("srv-b", {"channel_id": "444444444444444444"}) in runtime_updates

            # Disable credential: active bot stops immediately
            r_dis = await ac.patch(
                "/api/discord/credentials/cred-g-bot",
                json={"is_enabled": False},
                headers=headers,
            )
            assert r_dis.status_code == 200
            assert "srv-a" in stopped_bots

            # Re-enable and verify dashboard_ops_builders counts linked Bot credentials
            await ac.patch("/api/discord/credentials/cred-g-bot", json={"is_enabled": True}, headers=headers)
            async with session_maker() as s:
                admin_user = await s.get(User, "usr-admin-v009")
                all_srvs = (await s.execute(select(MinecraftServer))).scalars().all()
                fake_req = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(discord=fake_discord)))
                widget = await dashboard_ops_builders.build_services_host_widget(
                    s, admin_user, fake_req, all_srvs, {}, is_admin=True
                )
                assert widget["discord_configured"] >= 2

            # delete_server clears link and removes server-scoped template/credential cleanly with FK ON
            from services import mfa_service

            reauth_tok = mfa_service.create_reauth_token("admin_v009")[0]
            del_headers = {**headers, "X-Reauth-Token": reauth_tok}
            r_srv_del = await ac.delete("/api/servers/srv-b", headers=del_headers)
            assert r_srv_del.status_code == 200
            async with session_maker() as s:
                assert await s.get(MinecraftServer, "srv-b") is None
                assert await s.get(DiscordMessageTemplate, "tpl-b-1") is None
                assert await s.get(DiscordCredentialSet, "cred-b-bot") is None

        # Clone clears discord_bot_credential_id
        assert "discord_bot_credential_id=None" in Path(server_clone_service.__file__).read_text(encoding="utf-8")
    finally:
        if prev_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = prev_override
        if prev_app_discord is None:
            if hasattr(app.state, "discord"):
                delattr(app.state, "discord")
        else:
            app.state.discord = prev_app_discord
        await engine.dispose()
