# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Integration and unit tests for OS CPU quota enforcement, sustained-CPU watchdog alerts,
    and unified Discord Bot slash commands, RBAC, chat relay, lifecycle hooks, and settings API.
JA: OS レベル CPU クォータ強制、連続 CPU 超過 Watchdog アラート、および統合 Discord Bot の
    スラッシュコマンド・RBAC・双方向チャット中継・連動起動停止・設定永続化 API のテストスイート。
"""

from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import database as db_module
import pytest
from core import platform_utils
from core.crypto import decrypt_str, encrypt_str
from models import AuditLog, MinecraftServer, Notification
from services import minecraft as mc_module
from services.discord_service import (
    DiscordService,
    extract_mc_chat_message,
    format_discord_to_mc_command,
    is_discord_interaction_authorized,
    neutralize_discord_mentions,
    parse_allowed_discord_ids,
)
from services.scheduler_engine import task_handler_discord
from services.scheduler_engine.definitions import CONDITION_KINDS
from services.scheduler_engine.state_tracker import SchedulerStateTracker
from services.scheduler_engine.task_handlers import TaskExecContext
from sqlalchemy import select


def test_cpu_quota_mode_detection_and_fallbacks(monkeypatch):
    """
    EN: Verify CPU quota mode detection and apply/release lifecycle across hard-cap and priority fallbacks.
    JA: ハード上限方式および優先度低下フォールバックにおける CPU 制限モード検出と適用・解放ライフサイクルを検証する。
    """
    monkeypatch.setattr(platform_utils, "is_windows", lambda: False)
    monkeypatch.setattr(platform_utils, "is_linux", lambda: True)
    monkeypatch.setattr(platform_utils, "is_termux", lambda: False)
    monkeypatch.setattr(platform_utils, "_find_writable_cgroup_v2_parent", lambda: None)
    monkeypatch.setattr(platform_utils.shutil, "which", lambda cmd: "/usr/bin/cpulimit" if cmd == "cpulimit" else None)
    assert platform_utils.detect_cpu_quota_enforcement_mode() == "os_hard_cap"

    monkeypatch.setattr(platform_utils.shutil, "which", lambda _cmd: None)
    assert platform_utils.detect_cpu_quota_enforcement_mode() == "priority_and_watchdog"

    # EN: Exercise cpulimit subprocess spawning and cleanup on release.
    # JA: cpulimit サブプロセス起動と解放時の終了クリーンアップを検証する。
    fake_cpulimit_proc = MagicMock()
    fake_cpulimit_proc.poll.return_value = None
    monkeypatch.setattr(platform_utils, "_apply_cgroup_v2_cpu_quota", lambda pid, pct: None)
    monkeypatch.setattr(platform_utils.shutil, "which", lambda cmd: "/usr/bin/cpulimit" if cmd == "cpulimit" else None)
    monkeypatch.setattr(platform_utils.subprocess, "Popen", lambda *a, **kw: fake_cpulimit_proc)

    mode = platform_utils.apply_process_cpu_quota(43210, 150)
    assert mode == "os_hard_cap"
    assert 43210 in platform_utils._ACTIVE_CPU_QUOTA_HANDLES
    platform_utils.release_process_cpu_quota(43210)
    fake_cpulimit_proc.terminate.assert_called_once()
    assert 43210 not in platform_utils._ACTIVE_CPU_QUOTA_HANDLES

    # EN: Exercise priority lowering fallback when neither cgroup v2 nor cpulimit is available.
    # JA: cgroup v2 および cpulimit の双方が利用できない場合の優先度低下フォールバックを検証する。
    monkeypatch.setattr(platform_utils.shutil, "which", lambda _cmd: None)
    fake_ps_proc = MagicMock()
    fake_ps_proc.nice.side_effect = [0, None]
    import psutil

    monkeypatch.setattr(psutil, "Process", lambda pid: fake_ps_proc)
    fallback_mode = platform_utils.apply_process_cpu_quota(43211, 80)
    assert fallback_mode == "priority_and_watchdog"
    fake_ps_proc.nice.assert_any_call(10)
    platform_utils.release_process_cpu_quota(43211)


@pytest.mark.asyncio
async def test_neoforge_start_spawns_watchdog_and_sustained_cpu_alert(tmp_path, db_session, monkeypatch):
    """
    EN: Verify NeoForge spawns resource watchdog and sustained 60s CPU exceedance triggers console/notification/scheduler/alert signals.
    JA: NeoForge 起動時のリソース監視タスク生成と、60秒連続 CPU 超過による各種通知・スケジューライベント発火を検証する。
    """
    server_dir = tmp_path / "nf_srv"
    server_dir.mkdir(parents=True, exist_ok=True)

    srv = MinecraftServer(
        id="srv-nf-watch",
        name="NeoForge Watchdog Test",
        server_type="neoforge",
        mc_version="1.21.1",
        directory=str(server_dir),
        port=25575,
        cpu_quota_percent=100,
    )
    db_session.add(srv)
    await db_session.commit()

    # EN: Redirect background NotificationService DB writes to the isolated test SQLite session maker.
    # JA: NotificationService の非同期書き込み先を分離されたテスト用 SQLite セッションへ差し替える。
    from sqlalchemy.ext.asyncio import async_sessionmaker

    session_factory = async_sessionmaker(db_session.bind, expire_on_commit=False)
    monkeypatch.setattr(db_module, "AsyncSessionLocal", session_factory)

    # EN: Verify NeoForgeProcess.start spawns _resource_watchdog_task when cpu_quota_percent is configured.
    # JA: cpu_quota_percent 設定時に NeoForgeProcess.start が _resource_watchdog_task を起動することを確認する。
    nf = mc_module.NeoForgeProcess(
        server_id="srv-nf-watch",
        server_dir=str(server_dir),
        jar_file="server.jar",
        java_path="java",
        min_mem="1G",
        max_mem="2G",
        jvm_args="",
        server_type="neoforge",
        cpu_quota_percent=100,
    )
    fake_async_proc = MagicMock()
    fake_async_proc.pid = 55501
    fake_async_proc.returncode = None
    monkeypatch.setattr(mc_module.asyncio, "create_subprocess_exec", AsyncMock(return_value=fake_async_proc))
    monkeypatch.setattr(mc_module, "build_launch_argv", lambda *a, **kw: ["java", "-version"])
    monkeypatch.setattr(mc_module, "_absolutize_executable_path", lambda p: p)
    monkeypatch.setattr(nf, "_read_output", AsyncMock())
    monkeypatch.setattr(nf, "_watch_process", AsyncMock())
    monkeypatch.setattr(nf, "_monitor_stability", AsyncMock())
    watchdog_mock = AsyncMock()
    monkeypatch.setattr(nf, "_monitor_resource_limits", watchdog_mock)

    started = await nf.start()
    assert started is True
    assert nf._resource_watchdog_task is not None
    await asyncio.sleep(0)
    watchdog_mock.assert_awaited_once()
    nf._cancel_lifecycle_tasks()

    # EN: Verify sustained 60s CPU exceedance inside _monitor_resource_limits fires once per cooldown.
    # JA: _monitor_resource_limits が 60秒連続 CPU 超過を検知した際にクールダウン内で1度だけ警告イベント群を発行することを検証する。
    proc = mc_module.MinecraftProcess(
        server_id="srv-nf-watch",
        server_dir=str(server_dir),
        jar_file="server.jar",
        java_path="java",
        min_mem="1G",
        max_mem="2G",
        jvm_args="",
        cpu_quota_percent=100,
    )
    proc.pid = 55502
    proc.status = "running"

    released_pids: list[int] = []
    monkeypatch.setattr(mc_module, "apply_process_cpu_quota", lambda pid, pct: "priority_and_watchdog")
    monkeypatch.setattr(
        mc_module,
        "release_process_cpu_quota",
        lambda pid: released_pids.append(pid) if pid is not None else None,
    )

    import psutil

    fake_ps = MagicMock()
    fake_ps.is_running.return_value = True
    monkeypatch.setattr(psutil, "Process", lambda pid: fake_ps)
    monkeypatch.setattr(proc, "_sample_process_tree_cpu", lambda p, cache: 185.4)

    broadcasted: list[str] = []

    async def _cap_broadcast(msg: str) -> None:
        broadcasted.append(msg)

    monkeypatch.setattr(proc, "_broadcast", _cap_broadcast)

    emitted_alerts: list[tuple[str, dict]] = []

    async def _cap_emit_event(event_key: str, *, server_id=None, label="", detail=None):
        emitted_alerts.append((event_key, {"server_id": server_id, "label": label, "detail": detail}))

    from services import alert_events

    monkeypatch.setattr(alert_events, "emit_event", _cap_emit_event)

    tracker = SchedulerStateTracker.instance()
    tracker._events.pop("srv-nf-watch", None)

    sleep_calls = 0

    async def _fast_sleep(_sec: float) -> None:
        nonlocal sleep_calls
        sleep_calls += 1
        # EN: 14 polls at 5s interval = 70s continuous overage, covering initial fire + cooldown suppression.
        # JA: 5秒間隔で14回（70秒相当）の連続超過をシミュレートし、初回発火とクールダウン抑制の両方を検証する。
        if sleep_calls >= 15:
            proc.status = "stopped"

    monkeypatch.setattr(mc_module.asyncio, "sleep", _fast_sleep)
    monotonic_base = time.monotonic()
    monkeypatch.setattr(mc_module.time, "monotonic", lambda: monotonic_base + (sleep_calls * 5.0))

    await proc._monitor_resource_limits()

    assert 55502 in released_pids
    assert len(broadcasted) == 1
    assert "console.watchdog_cpu_exceeded" in broadcasted[0]
    assert len(emitted_alerts) == 1
    assert emitted_alerts[0][0] == "watchdog.cpu_quota_exceeded"
    assert emitted_alerts[0][1]["server_id"] == "srv-nf-watch"
    assert tracker.last_event_at("srv-nf-watch", "server_state.cpu_quota_exceeded") is not None
    assert any(
        c.get("category") == "server_state" and c.get("id") == "cpu_quota_exceeded"
        for c in CONDITION_KINDS
    )

    async with session_factory() as check_session:
        notif_rows = (
            await check_session.execute(
                select(Notification).where(Notification.server_id == "srv-nf-watch", Notification.type == "alert")
            )
        ).scalars().all()
    assert len(notif_rows) == 1
    assert "notifications.cpu_quota_exceeded_title" in notif_rows[0].title


@pytest.mark.asyncio
async def test_system_info_and_discord_settings_persistence_api(async_client, db_session, tmp_path):
    """
    EN: Verify /api/servers/system/info returns cpu_quota_mode and server Discord settings persist securely with SSRF checks.
    JA: /api/servers/system/info の cpu_quota_mode 返却およびサーバー Discord 設定の暗号化保存・SSRF 検証を確認する。
    """
    sys_res = await async_client.get("/api/servers/system/info")
    assert sys_res.status_code == 200
    assert sys_res.json()["cpu_quota_mode"] in {"os_hard_cap", "priority_and_watchdog"}

    server_dir = tmp_path / "srv_discord_api"
    server_dir.mkdir(parents=True, exist_ok=True)
    srv = MinecraftServer(
        id="srv-dc-api",
        name="Discord API Test",
        server_type="paper",
        mc_version="1.21.1",
        directory=str(server_dir),
        port=25580,
    )
    db_session.add(srv)
    await db_session.commit()

    # EN: Unsafe loopback webhook URL must be rejected by SSRF guard.
    # JA: ループバック等の危険な Webhook URL は SSRF ガードにより拒否される必要がある。
    bad_res = await async_client.patch(
        "/api/servers/srv-dc-api",
        json={"discord_webhook_url": "http://127.0.0.1:9999/hook"},
    )
    assert bad_res.status_code in (400, 422)

    ok_res = await async_client.patch(
        "/api/servers/srv-dc-api",
        json={
            "discord_bot_token": "plain-discord-token-123",
            "discord_channel_id": "111222333444555666",
            "discord_webhook_url": "https://discord.com/api/webhooks/123456/abcdef",
            "discord_auto_start_mode": "server_lifecycle",
            "discord_chat_relay_enabled": True,
            "discord_allowed_role_ids": "999888777, 111222333",
        },
    )
    assert ok_res.status_code == 200
    body = ok_res.json()
    assert body["discord_bot_token_set"] is True
    assert body["discord_channel_id"] == "111222333444555666"
    assert body["discord_webhook_url"] == "https://discord.com/api/webhooks/123456/abcdef"
    assert body["discord_auto_start_mode"] == "server_lifecycle"
    assert body["discord_chat_relay_enabled"] is True
    assert body["discord_allowed_role_ids"] == "999888777, 111222333"
    assert "plain-discord-token-123" not in str(body)

    await db_session.refresh(srv)
    assert srv.discord_bot_token != "plain-discord-token-123"
    assert decrypt_str(srv.discord_bot_token) == "plain-discord-token-123"

    status_res = await async_client.get("/api/discord/srv-dc-api/status")
    assert status_res.status_code == 200
    assert status_res.json()["auto_start_mode"] == "server_lifecycle"
    assert status_res.json()["chat_relay_enabled"] is True


def test_discord_pure_helpers_rbac_mentions_and_chat_parsing():
    """
    EN: Verify fail-closed Discord RBAC helpers, @mention neutralization, chat line parsing, and Vanilla/Bedrock commands.
    JA: Fail-Closed 型 Discord RBAC 判定、メンション無害化、ログチャット抽出、および Java/Bedrock コマンド変換を検証する。
    """
    # EN: Empty allowlist must fail closed for all Discord actors.
    # JA: 許可ロール/ユーザー ID 未設定時は全アクターに対して拒否（Fail-Closed）となること。
    assert parse_allowed_discord_ids("") == set()
    assert is_discord_interaction_authorized(set(), "123", ["456"]) is False

    allowed = parse_allowed_discord_ids("1001, 2002;3003")
    assert allowed == {"1001", "2002", "3003"}
    assert is_discord_interaction_authorized(allowed, "1001", []) is True
    assert is_discord_interaction_authorized(allowed, "9999", ["2002"]) is True
    assert is_discord_interaction_authorized(allowed, "9999", ["8888"]) is False

    sanitized = neutralize_discord_mentions("hello @everyone @here <@123> <@&456>")
    assert "@everyone" not in sanitized
    assert "@here" not in sanitized
    assert "<@123>" not in sanitized
    assert "<@&456>" not in sanitized

    java_cmd = format_discord_to_mc_command("paper", "Alice", 'hi "world" @a')
    assert java_cmd is not None and java_cmd.startswith("tellraw @a ")
    bedrock_cmd = format_discord_to_mc_command("bedrock", "Alice", "hi bedrock")
    assert bedrock_cmd is not None and bedrock_cmd.startswith("say [Discord] ")

    assert extract_mc_chat_message("[12:00:00 INFO]: <Steve> Hello @everyone!") == ("Steve", "Hello @everyone!")
    assert extract_mc_chat_message("[12:00:00] [Server thread/INFO]: [Not Secure] <Alex> test") == ("Alex", "test")
    assert extract_mc_chat_message("[12:00:00 INFO]: [Discord | Bob] echo") is None
    assert extract_mc_chat_message("[12:00:00 INFO]: Server thread started") is None


@pytest.mark.asyncio
async def test_discord_slash_commands_chat_relay_lifecycle_and_scheduler_reuse(db_session, tmp_path, monkeypatch):
    """
    EN: Verify slash command RBAC + audit logs, bidirectional chat relay, server lifecycle auto-start/stop, and scheduler bot reuse.
    JA: スラッシュコマンド RBAC と監査ログ記録、双方向チャット中継、MC サーバー連動起動停止、およびスケジューラ Bot 再利用を検証する。
    """
    from services.minecraft import MinecraftManager
    from services.minecraft_control import ServerControlResult
    from sqlalchemy.ext.asyncio import async_sessionmaker

    session_factory = async_sessionmaker(db_session.bind, expire_on_commit=False)
    monkeypatch.setattr(db_module, "AsyncSessionLocal", session_factory)

    server_dir = tmp_path / "srv_discord_svc"
    server_dir.mkdir(parents=True, exist_ok=True)
    srv = MinecraftServer(
        id="srv-dc-svc",
        name="Discord Service Test",
        server_type="paper",
        mc_version="1.21.1",
        directory=str(server_dir),
        port=25581,
        discord_bot_token=encrypt_str("secret-bot-token"),
        discord_channel_id="777888999",
        discord_auto_start_mode="server_lifecycle",
        discord_chat_relay_enabled=True,
        discord_allowed_role_ids="555000",
    )
    db_session.add(srv)
    await db_session.commit()

    svc = DiscordService()
    svc.bot_states["srv-dc-svc"] = {
        "status": "running",
        "last_error": None,
        "task": None,
        "channel_id": "777888999",
        "chat_relay_enabled": True,
        "allowed_role_ids": "555000",
    }

    # EN: Unauthorized Discord user must be rejected without calling start/stop.
    # JA: 権限のない Discord ユーザーからの起動要求はブロックされる。
    denied_ok, _ = await svc._execute_slash_server_action(
        "srv-dc-svc", "start", "999111", "Intruder", ["111"], db=db_session
    )
    assert denied_ok is False

    # EN: Authorized role executes start and records an audit log entry.
    # JA: 許可ロールによる /server start は実行され、監査ログが記録される。
    import services.minecraft_control as mc_ctrl

    start_mock = AsyncMock(return_value=ServerControlResult(ok=True, message="started"))
    monkeypatch.setattr(mc_ctrl, "perform_server_start", start_mock)
    allowed_ok, allowed_msg = await svc._execute_slash_server_action(
        "srv-dc-svc", "start", "12345", "Moderator", ["555000"], db=db_session
    )
    assert allowed_ok is True
    assert "起動しました" in allowed_msg
    start_mock.assert_awaited_once()

    audits = (
        await db_session.execute(
            select(AuditLog).where(AuditLog.server_id == "srv-dc-svc", AuditLog.action == "discord.slash.server_start")
        )
    ).scalars().all()
    assert len(audits) == 1

    # EN: Verify /players uses real process query methods and incoming/outgoing chat relay sanitizes mentions.
    # JA: /players が実プロセスクエリを利用し、双方向チャット中継でメンション無害化が行われることを確認する。
    fake_proc = MagicMock()
    fake_proc.status = "running"
    fake_proc.server_type = "paper"
    fake_proc.get_online_player_names = AsyncMock(return_value=["Steve", "Alex"])
    fake_proc.send_command = AsyncMock(return_value=True)
    MinecraftManager._processes["srv-dc-svc"] = fake_proc
    try:
        players_reply = await svc._execute_slash_players("srv-dc-svc")
        assert "(2): Steve, Alex" in players_reply

        relayed_in = await svc._handle_incoming_discord_message(
            "srv-dc-svc", "777888999", "Bob", "Hello MC!", is_bot=False
        )
        assert relayed_in is True
        fake_proc.send_command.assert_awaited_once()

        bot_ignore = await svc._handle_incoming_discord_message(
            "srv-dc-svc", "777888999", "OtherBot", "Ignore me", is_bot=True
        )
        assert bot_ignore is False

        sent_channel = MagicMock()
        sent_channel.send = AsyncMock()
        fake_bot = MagicMock()
        fake_bot.is_closed.return_value = False
        fake_bot.get_channel.return_value = sent_channel
        svc.bots["srv-dc-svc"] = fake_bot

        relayed_out = await svc.relay_mc_chat_to_discord("srv-dc-svc", "Steve", "ping @everyone")
        assert relayed_out is True
        sent_channel.send.assert_awaited_once()
        sent_content = sent_channel.send.call_args.kwargs["content"]
        assert "@everyone" not in sent_content

        # EN: Verify scheduler task_handler_discord sends directly over Discord REST API without managed bot hijacking.
        # JA: スケジューラの Discord 送信ハンドラが稼働中別 Bot へ相乗りせず Discord REST API 経由で送信することを検証する。
        from services.scheduler_engine import task_handler_discord as thd

        captured_rest: dict[str, object] = {}

        class _FakeRestResp:
            status_code = 200
            text = '{"id": "999888777666555444"}'

        class _FakeAsyncClient:
            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def post(self, url, *, headers=None, json=None):
                captured_rest["url"] = url
                captured_rest["headers"] = dict(headers or {})
                captured_rest["json"] = dict(json or {})
                return _FakeRestResp()

        monkeypatch.setattr(thd.httpx, "AsyncClient", _FakeAsyncClient)
        ctx = TaskExecContext(
            db=db_session,
            profile=SimpleNamespace(id="prof-1"),
            notif_id="notif-1",
            task={"id": "task-1", "params": {"server_id": "srv-dc-svc"}},
            default_server=srv,
        )
        ok_rest, msg_rest, detail_rest = await task_handler_discord._send_via_bot(
            ctx,
            "  Bot cred-secret-token  ",
            "777888999000111222",
            {"content": "Scheduled alert"},
        )
        assert ok_rest is True
        assert msg_rest == "sent"
        assert detail_rest["status_code"] == 200
        assert captured_rest["url"] == "https://discord.com/api/v10/channels/777888999000111222/messages"
        assert captured_rest["headers"]["Authorization"] == "Bot cred-secret-token"
        assert captured_rest["json"] == {"content": "Scheduled alert"}
    finally:
        MinecraftManager._processes.pop("srv-dc-svc", None)

    # EN: Verify server_lifecycle auto-start/stop hooks trigger start_bot and stop_bot.
    # JA: server_lifecycle モード時にサーバー起動・停止フックが start_bot / stop_bot を呼び出すことを検証する。
    start_bot_mock = AsyncMock(return_value=None)
    stop_bot_mock = AsyncMock(return_value=None)
    monkeypatch.setattr(svc, "start_bot", start_bot_mock)
    monkeypatch.setattr(svc, "stop_bot", stop_bot_mock)

    await svc.on_mc_server_started("srv-dc-svc")
    start_bot_mock.assert_awaited_once()
    await svc.on_mc_server_stopped("srv-dc-svc")
    stop_bot_mock.assert_awaited_once_with("srv-dc-svc")
