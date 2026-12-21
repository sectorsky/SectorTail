# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Regression test suite for Bedrock/Java player join detection, 2000-line ring buffer scanning,
    condition-driven triggers, Discord Bot REST API dispatch, credential test endpoints, and run-now controls.
JA: 統合版・Java 版プレイヤー参加検知、2000 行リングバッファ走査、条件駆動評価、Discord Bot REST API 送信、
    資格情報テスト送信 API、および今すぐ実行の条件バイパスを検証する回帰テストスイート。
"""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace

import database as db_module
import httpx
import pytest
from core.crypto import encrypt_str
from core.security import create_access_token, decode_access_token, hash_password
from database import Base, get_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import DiscordCredentialSet, MinecraftServer, SchedulerExecutionLog, SchedulerProfile, User
from services import discord_credentials as cred_svc
from services import session_registry
from services.metrics_probe import MetricsProbe, _capture_response
from services.minecraft import MinecraftProcess
from services.scheduler_engine import evaluate_conditions, reset_log_index, scan_logs_and_record
from services.scheduler_engine.legacy_resource_monitor import _check_manual_condition_profile
from services.scheduler_engine.models import ConditionGroup, ConditionLeaf
from services.scheduler_engine.runtime_resolver import _guess_player_count, build_runtime_state
from services.scheduler_engine.state_tracker import SchedulerStateTracker
from services.scheduler_engine.task_handler_discord import _h_discord_send
from services.scheduler_engine.task_handlers import TaskExecContext
from services.scheduler_engine.task_normalize import validate_task
from services.scheduler_service import SchedulerService
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


async def _make_test_db(tmp_path: Path):
    """
    EN: Create an isolated temporary SQLite async engine and session maker for regression tests.
    JA: 回帰テスト専用の独立した一時 SQLite 非同期エンジンとセッションファクトリを作成する。
    """
    db_path = tmp_path / "scheduler_fix_test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(engine, expire_on_commit=False)
    return engine, session_maker


def _patch_async_session_local(monkeypatch, session_maker):
    """
    EN: Redirect database.AsyncSessionLocal used inside background scheduler tasks to the test DB.
    JA: バックグラウンド処理が参照する database.AsyncSessionLocal をテスト用 DB へ差し替える。
    """
    monkeypatch.setattr(db_module, "AsyncSessionLocal", session_maker)


def test_bedrock_and_java_join_leave_and_anti_spoofing():
    """
    EN: Verify Bedrock connected/spawned deduplication + fallback, spaced Gamertags, Java edition headers,
        ANSI/color stripping, and rejection of chat/system line spoofs.
    JA: Bedrock の connected/spawned 重複抑止と補完・空白入りゲーマータグ、Java 各版の公式ヘッダ検証、
        ANSI/カラーコード除去、およびチャット偽装行の除外を検証する。
    """
    tracker = SchedulerStateTracker.instance()
    sid = "srv-join-parse"
    reset_log_index(sid)
    tracker.clear_tracked_online_players(sid)

    # Bedrock connected + spawned for the same spaced Gamertag must fire player.join only once
    lines = [
        "[2026-12-18 12:00:01:123 INFO] Player connected: Cool Player One, xuid: 2535412345678901",
        "[2026-12-18 12:00:02:456 INFO] Player Spawned: Cool Player One xuid: 2535412345678901, pfid: abc123",
    ]
    scan_logs_and_record(sid, lines, tracker, total_lines=2)
    assert tracker.event_count_within(sid, "player.join", 60) == 1
    assert "Cool Player One" in tracker.get_tracked_online_players(sid)

    # Second player with only Player Spawned (connected line missed) must still trigger fallback join
    lines.append("[2026-12-18 12:00:05:100 INFO] Player Spawned: BackupSpawnedUser xuid: 2535499999999999, pfid: def456")
    scan_logs_and_record(sid, lines, tracker, total_lines=3)
    assert tracker.event_count_within(sid, "player.join", 60) == 2

    # Bedrock disconnect triggers player.leave and removes tracked online status
    lines.append("[2026-12-18 12:00:10:000 INFO] Player disconnected: Cool Player One, xuid: 2535412345678901, pfid: abc123")
    scan_logs_and_record(sid, lines, tracker, total_lines=4)
    assert tracker.event_count_within(sid, "player.leave", 60) == 1
    assert "Cool Player One" not in tracker.get_tracked_online_players(sid)

    # Spoofed chat & [Server] announcements must NEVER trigger player.join or world.save_complete
    lines.extend(
        [
            "[12:01:00] [Server thread/INFO]: <Troll> FakePlayer joined the game",
            "[12:01:01 INFO]: <Grief> §aAnotherFake joined the game",
            "[12:01:02] [Server thread/INFO]: [Server] Steve joined the game",
            "[12:01:03] [Server thread/INFO]: <Troll> Saved the game",
        ]
    )
    scan_logs_and_record(sid, lines, tracker, total_lines=8)
    assert tracker.event_count_within(sid, "player.join", 60) == 2
    assert tracker.event_count_within(sid, "log.chat", 60) == 3
    assert tracker.event_count_within(sid, "world.save_complete", 60) == 0

    # Authentic Java Vanilla / Paper / Forge / Fabric / Geyser headers (with ANSI & § color codes)
    java_lines = [
        "\x1b[32m[12:02:00] [Server thread/INFO]: §eVanillaUser joined the game\x1b[0m",
        "[12:02:01 INFO]: .BedrockGeyserUser (formerly known as OldName) joined the game",
        "[18Dec2026 12:02:02.123] [Server thread/INFO] [net.minecraft.server.MinecraftServer/]: ForgeUser joined the game",
        "[12:02:05] [Server thread/INFO]: VanillaUser left the game",
    ]
    lines.extend(java_lines)
    scan_logs_and_record(sid, lines, tracker, total_lines=12)
    assert tracker.event_count_within(sid, "player.join", 60) == 5
    assert tracker.event_count_within(sid, "player.leave", 60) == 2
    tracked = tracker.get_tracked_online_players(sid)
    assert ".BedrockGeyserUser" in tracked
    assert "ForgeUser" in tracked
    assert "VanillaUser" not in tracked


@pytest.mark.asyncio
async def test_ring_buffer_rollover_after_2000_lines_for_scanner_and_metrics_probe():
    """
    EN: Verify log_event_bridge and metrics_probe._capture_response continue detecting events
        and list command responses after exceeding the 2000-line log_buffer capacity.
    JA: log_buffer が 2000 行上限に達して循環したあともログイベント検知および metrics_probe の
        list 応答取得が停止せずに動作し続けることを検証する。
    """
    proc = MinecraftProcess(
        server_id="srv-ring-2000",
        server_dir="/tmp",
        jar_file="",
        java_path="java",
        min_mem="1G",
        max_mem="1G",
        jvm_args="",
        server_type="bedrock",
    )
    proc.status = "running"

    tracker = SchedulerStateTracker.instance()
    reset_log_index("srv-ring-2000")
    tracker.clear_tracked_online_players("srv-ring-2000")

    for i in range(2005):
        await proc._broadcast(f"[2026-12-18 12:00:{i % 60:02d}:000 INFO] Tick line {i}")

    assert len(proc.log_buffer) == 2000
    assert proc._total_log_lines == 2005
    scan_logs_and_record("srv-ring-2000", proc.log_buffer, tracker, total_lines=proc._total_log_lines)
    assert tracker.event_count_within("srv-ring-2000", "player.join", 60) == 0

    # Append a Bedrock join past line 2000; log_buffer length stays 2000!
    await proc._broadcast("[2026-12-18 12:05:00:000 INFO] Player connected: Post2000User, xuid: 2535400000000001")
    assert len(proc.log_buffer) == 2000
    assert proc._total_log_lines == 2006
    scan_logs_and_record("srv-ring-2000", proc.log_buffer, tracker, total_lines=proc._total_log_lines)
    assert tracker.event_count_within("srv-ring-2000", "player.join", 60) == 1

    # Also test metrics_probe._capture_response when log_buffer is already full (2000 lines)
    async def _fake_send_cmd(cmd: str) -> bool:
        await proc._broadcast("There are 3/10 players online:")
        await proc._broadcast("Post2000User, Alice, Bob")
        return True

    proc.send_command = _fake_send_cmd  # type: ignore[method-assign]
    probe = MetricsProbe()
    res, err = await _capture_response(proc, "list", 1.0, probe._match_player)
    assert err is None
    assert res == (3, 10)
    assert _guess_player_count(proc.log_buffer) == 3

    # Verify reset on lifecycle reset clears scanner state properly
    proc._reset_lifecycle_flags()
    assert "Post2000User" not in tracker.get_tracked_online_players("srv-ring-2000")


@pytest.mark.asyncio
async def test_manual_condition_no_double_eval_consecutive_joins_and_specific_player(tmp_path, monkeypatch):
    """
    EN: Verify manual condition profiles skip re-evaluation on dispatch (preserving edge='rising'),
        consume events so rapid distinct joins refire immediately without repeating, and evaluate player.specific_player.
    JA: 条件駆動手動プロファイルで二重評価せず edge='rising' が動作すること、連番消費により同一イベント重複を防ぎつつ
        別プレイヤーの連続参加で即座に再発火すること、および player.specific_player の実評価を検証する。
    """
    engine, session_maker = await _make_test_db(tmp_path)
    _patch_async_session_local(monkeypatch, session_maker)

    sched = SchedulerService()
    sched.tracker = SchedulerStateTracker.instance()
    srv_id = "srv-edge-join"
    reset_log_index(srv_id)
    sched.tracker.clear_tracked_online_players(srv_id)

    try:
        async with session_maker() as s:
            srv = MinecraftServer(
                id=srv_id,
                name="EdgeJoin",
                server_type="bedrock",
                port=19132,
                directory=str(tmp_path / "srv"),
            )
            trig_edge = {
                "version": 2,
                "schedule": {"kind": "manual"},
                "conditions": {
                    "id": "g1",
                    "type": "group",
                    "op": "and",
                    "children": [
                        {
                            "id": "leaf-join",
                            "type": "leaf",
                            "category": "player",
                            "kind": "join",
                            "operator": "occurred",
                            "edge": "rising",
                            "target_server_id": srv_id,
                        }
                    ],
                },
                "execution": {},
                "targets": {"mode": "single", "server_ids": [srv_id]},
            }
            prof = SchedulerProfile(
                id="prof-edge-join",
                server_id=srv_id,
                name="Bedrock Join Edge Notify",
                trigger_type="composite",
                trigger_config=json.dumps(trig_edge),
                tasks=json.dumps([{"task_type": "wait", "params": {"mode": "relative", "relative_seconds": 0}}]),
                is_enabled=True,
            )
            s.add_all([srv, prof])
            await s.commit()

        # First poll establishes False baseline for edge="rising"
        await _check_manual_condition_profile(prof, sched.tracker, sched._execute_profile, all_servers=[srv])

        # Player 1 connects -> rising edge fires exactly once
        sched.tracker.record_player_join(srv_id, "Alice")
        sched.tracker.record_event(srv_id, "player.join", meta={"player": "Alice"})

        await _check_manual_condition_profile(prof, sched.tracker, sched._execute_profile, all_servers=[srv])
        for _ in range(40):
            await asyncio.sleep(0.05)
            async with session_maker() as s:
                logs_now = (
                    await s.execute(
                        select(SchedulerExecutionLog).where(SchedulerExecutionLog.profile_id == "prof-edge-join")
                    )
                ).scalars().all()
            if len(logs_now) >= 1 and "prof-edge-join" not in sched._running_tasks:
                break

        # Next poll with NO new join -> must NOT refire (consumed seq + rising edge returns False)
        await _check_manual_condition_profile(prof, sched.tracker, sched._execute_profile, all_servers=[srv])
        await asyncio.sleep(0.05)

        # Player 2 connects 1 second later (within 60s) -> edge went False->True again, fires promptly!
        sched.tracker.record_player_join(srv_id, "Bob")
        sched.tracker.record_event(srv_id, "player.join", meta={"player": "Bob"})
        await _check_manual_condition_profile(prof, sched.tracker, sched._execute_profile, all_servers=[srv])
        for _ in range(40):
            await asyncio.sleep(0.05)
            async with session_maker() as s:
                logs_now = (
                    await s.execute(
                        select(SchedulerExecutionLog).where(SchedulerExecutionLog.profile_id == "prof-edge-join")
                    )
                ).scalars().all()
            if len(logs_now) >= 2 and "prof-edge-join" not in sched._running_tasks:
                break

        async with session_maker() as s:
            exec_logs = (
                await s.execute(
                    select(SchedulerExecutionLog).where(SchedulerExecutionLog.profile_id == "prof-edge-join")
                )
            ).scalars().all()
        assert len(exec_logs) == 2
        assert all(row.status == "success" for row in exec_logs)

        # Verify player.specific_player evaluates tracked Bedrock/Java players (case-insensitive)
        fake_proc = SimpleNamespace(
            status="running",
            last_exit_code=0,
            log_buffer=[],
            server_dir="",
            get_resource_usage=lambda: {"cpu": 1.0, "memory_mb": 100.0},
        )
        monkeypatch.setattr("services.minecraft.MinecraftManager.get", lambda sid: fake_proc if sid == srv_id else None)
        rt = build_runtime_state(srv_id)
        leaf_alice = ConditionLeaf(id="sp1", category="player", kind="specific_player", operator="eq", value="alice")
        leaf_charlie = ConditionLeaf(id="sp2", category="player", kind="specific_player", operator="eq", value="Charlie")
        assert evaluate_conditions(ConditionGroup(op="and", children=[leaf_alice]), rt, sched.tracker) is True
        assert evaluate_conditions(ConditionGroup(op="and", children=[leaf_charlie]), rt, sched.tracker) is False
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_discord_bot_rest_api_channel_override_normalization_and_errors(tmp_path, monkeypatch):
    """
    EN: Verify _h_discord_send bot mode calls Discord REST API v10 directly, normalizes tokens,
        prefers task channel_id override over default_channel_id, classifies HTTP 401/403/404/429/timeout errors,
        and never exposes secrets.
    JA: Discord Bot 送信が REST API v10 を直接呼び出すこと、トークン正規化、タスク側チャンネル ID 上書き、
        HTTP 401/403/404/429/タイムアウトの構造化エラー分類、およびシークレット非露出を検証する。
    """
    from services.scheduler_engine import task_handler_discord as thd

    engine, session_maker = await _make_test_db(tmp_path)
    try:
        async with session_maker() as s:
            cred = DiscordCredentialSet(
                id="cred-bot-rest",
                name="RestBot",
                kind="bot",
                scope="global",
                secret_value=encrypt_str("  Bot my-raw-secret-token \n"),
                default_channel_id="111111111111111111",
                is_enabled=True,
            )
            s.add(cred)
            await s.commit()

            prof = SimpleNamespace(id="prof-bot", server_id=None, name="BotProf")
            captured: list[dict[str, object]] = []
            response_plan: list[object] = [
                SimpleNamespace(status_code=200, text='{"id":"999"}'),
                SimpleNamespace(status_code=200, text='{"id":"1000"}'),
                SimpleNamespace(status_code=401, text='{"code":0,"message":"401: Unauthorized"}'),
                SimpleNamespace(status_code=403, text='{"code":50001,"message":"Missing Access"}'),
                SimpleNamespace(status_code=403, text='{"code":50013,"message":"Missing Permissions"}'),
                SimpleNamespace(status_code=404, text='{"code":10003,"message":"Unknown Channel"}'),
                SimpleNamespace(status_code=429, text='{"message":"Rate limited","retry_after":1.5}'),
                httpx.ReadTimeout("timed out"),
            ]

            class _FakeClient:
                def __init__(self, *args, **kwargs):
                    pass

                async def __aenter__(self):
                    return self

                async def __aexit__(self, *args):
                    return False

                async def post(self, url, *, headers=None, json=None):
                    captured.append({"url": url, "headers": dict(headers or {}), "json": dict(json or {})})
                    nxt = response_plan.pop(0)
                    if isinstance(nxt, Exception):
                        raise nxt
                    return nxt

            monkeypatch.setattr(thd.httpx, "AsyncClient", _FakeClient)

            # 1) Blank task channel_id falls back to default_channel_id + sends timestamp embed
            ctx_fallback = TaskExecContext(
                db=s,
                profile=prof,
                notif_id="n1",
                task={
                    "task_type": "discord_send",
                    "params": {
                        "mode": "bot",
                        "bot_credential_id": "cred-bot-rest",
                        "content": "hello",
                        "embed_enabled": True,
                        "embed_title": "Notice",
                        "embed_timestamp": True,
                    },
                },
            )
            res_fb = await _h_discord_send(ctx_fallback)
            assert res_fb.ok is True
            assert res_fb.detail["token"] == "********"
            assert captured[0]["url"] == "https://discord.com/api/v10/channels/111111111111111111/messages"
            assert captured[0]["headers"]["Authorization"] == "Bot my-raw-secret-token"
            assert "timestamp" in captured[0]["json"]["embeds"][0]

            # 2) Explicit task channel_id overrides default_channel_id
            ctx_override = TaskExecContext(
                db=s,
                profile=prof,
                notif_id="n2",
                task={
                    "task_type": "discord_send",
                    "params": {
                        "mode": "bot",
                        "bot_credential_id": "cred-bot-rest",
                        "channel_id": "222222222222222222",
                        "content": "override",
                    },
                },
            )
            res_ov = await _h_discord_send(ctx_override)
            assert res_ov.ok is True
            assert captured[1]["url"] == "https://discord.com/api/v10/channels/222222222222222222/messages"

            # 3-8) HTTP error mapping and zero secret leakage
            expected_msgs = [
                ("discord_bot:discord_bot_unauthorized", 401),
                ("discord_bot:discord_bot_missing_access", 403),
                ("discord_bot:discord_bot_missing_permissions", 403),
                ("discord_bot:discord_bot_channel_not_found", 404),
                ("discord_bot:discord_bot_rate_limited", 429),
                ("discord_bot:discord_bot_timeout", None),
            ]
            for exp_msg, exp_status in expected_msgs:
                res_err = await _h_discord_send(ctx_override)
                assert res_err.ok is False
                assert res_err.message == exp_msg
                assert res_err.detail.get("status_code") == exp_status
                assert "my-raw-secret-token" not in json.dumps(res_err.detail)

        # Validation guards: empty payload & invalid Snowflake channel ID
        ok_empty, reason_empty = validate_task(
            {"task_type": "discord_send", "params": {"mode": "bot", "bot_credential_id": "cred-bot-rest"}}
        )
        assert ok_empty is False and reason_empty == "discord_payload_empty"

        ok_bad_ch, reason_bad_ch = validate_task(
            {
                "task_type": "discord_send",
                "params": {
                    "mode": "bot",
                    "bot_credential_id": "cred-bot-rest",
                    "channel_id": "abc-not-snowflake",
                    "content": "hi",
                },
            }
        )
        assert ok_bad_ch is False and reason_bad_ch == "discord_channel_id_invalid"
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_run_now_bypass_conditions_and_credential_test_endpoints(tmp_path, monkeypatch):
    """
    EN: Verify POST /api/scheduler/profiles/{id}/run-now respects bypass_conditions (persisting skipped logs when False
        and surfacing failure details when True) and verify credential test endpoints enforce RBAC, IDOR, and delivery.
    JA: run-now の bypass_conditions 制御（False 時のスキップ履歴記録・True 時の失敗詳細返却）および
        資格情報テスト送信エンドポイントの RBAC・IDOR・送信動作を検証する。
    """
    from services.scheduler_engine import task_handler_discord as thd

    engine, session_maker = await _make_test_db(tmp_path)
    _patch_async_session_local(monkeypatch, session_maker)
    sched = SchedulerService()
    sched.tracker = SchedulerStateTracker()

    async with session_maker() as s:
        admin = User(
            id="admin-rec-1",
            username="admin_rec",
            display_name="Admin",
            hashed_password=hash_password("Pass12345!"),
            role="admin",
            is_active=True,
        )
        cred_global = DiscordCredentialSet(
            id="cred-g-bot",
            name="GlobalTestBot",
            kind="bot",
            scope="global",
            secret_value=encrypt_str("global-secret-token"),
            default_channel_id="333333333333333333",
            is_enabled=True,
        )
        cred_disabled = DiscordCredentialSet(
            id="cred-g-disabled",
            name="DisabledBot",
            kind="bot",
            scope="global",
            secret_value=encrypt_str("disabled-secret"),
            default_channel_id="333333333333333333",
            is_enabled=False,
        )
        srv = MinecraftServer(
            id="srv-run-now",
            name="RunNowSrv",
            server_type="bedrock",
            port=19133,
            directory=str(tmp_path / "srv_rn"),
        )
        cred_srv = DiscordCredentialSet(
            id="cred-s-bot",
            name="SrvBot",
            kind="bot",
            scope="server",
            server_id="srv-run-now",
            secret_value=encrypt_str("srv-secret-token"),
            default_channel_id="",
            is_enabled=True,
        )
        trig = {
            "version": 2,
            "schedule": {"kind": "manual"},
            "conditions": {
                "id": "g",
                "type": "group",
                "op": "and",
                "children": [
                    {
                        "id": "c-join",
                        "type": "leaf",
                        "category": "player",
                        "kind": "join",
                        "operator": "occurred",
                        "target_server_id": "srv-run-now",
                    }
                ],
            },
            "execution": {},
            "targets": {"mode": "single", "server_ids": ["srv-run-now"]},
        }
        prof = SchedulerProfile(
            id="prof-run-now-cond",
            server_id="srv-run-now",
            name="CondBotProfile",
            trigger_type="composite",
            trigger_config=json.dumps(trig),
            tasks=json.dumps(
                [
                    {
                        "task_type": "discord_send",
                        "params": {
                            "mode": "bot",
                            "bot_credential_id": "cred-g-bot",
                            "content": "Player joined!",
                        },
                    }
                ]
            ),
            is_enabled=True,
        )
        s.add_all([admin, cred_global, cred_disabled, srv, cred_srv, prof])
        await s.flush()
        token = create_access_token({"sub": "admin_rec", "role": "admin"})
        await session_registry.register_session(s, admin, decode_access_token(token)["jti"], ip_address="127.0.0.1")
        await s.commit()

    # Ensure credential creation validates Snowflake channel ID
    with pytest.raises(ValueError, match="invalid_channel_id"):
        cred_svc.validate_channel_id("not-a-snowflake")

    @asynccontextmanager
    async def _dummy_lifespan(a):
        yield

    orig_lifespan = app.router.lifespan_context
    orig_sched = getattr(app.state, "scheduler", None)
    app.router.lifespan_context = _dummy_lifespan
    app.state.scheduler = sched

    async def _override_get_db():
        async with session_maker() as sess:
            yield sess

    monkeypatch.setattr(db_module, "get_db", _override_get_db)
    app.dependency_overrides[get_db] = _override_get_db
    headers = {"Authorization": f"Bearer {token}"}

    # Simulate HTTP 403 Missing Permissions during run-now, then HTTP 200 on credential test
    async def _mock_send_rest(token_in, ch_id, payload, timeout=15.0):
        if token_in == "global-secret-token" and ch_id == "333333333333333333":
            return False, "discord_bot_missing_permissions", {"status_code": 403, "discord_code": 50013}
        return True, "sent", {"status_code": 200, "channel_id": ch_id, "message_id": "777"}

    monkeypatch.setattr(thd, "_send_bot_rest", _mock_send_rest)

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # 1) bypass_conditions=False without prior player.join -> suppressed & recorded as skipped
            r_skip = await client.post(
                "/api/scheduler/profiles/prof-run-now-cond/run-now",
                headers=headers,
                json={"run_mode": "manual", "bypass_conditions": False},
            )
            assert r_skip.status_code == 200
            assert r_skip.json()["status"] == "suppressed"
            assert r_skip.json()["reason"] == "conditions_not_met"

            # 2) bypass_conditions=True runs task & returns real failure details instead of false success
            r_run = await client.post(
                "/api/scheduler/profiles/prof-run-now-cond/run-now",
                headers=headers,
                json={"run_mode": "manual", "bypass_conditions": True},
            )
            assert r_run.status_code == 200
            data_run = r_run.json()
            assert data_run["status"] == "failed"
            assert data_run["error_message"] == "discord_bot:discord_bot_missing_permissions"
            assert data_run["results"][0]["detail"]["status_code"] == 403

            # 3) Test global credential endpoint (returns Discord failure cleanly; disabled returns 400; invalid channel returns 400)
            r_test_g = await client.post("/api/discord/credentials/cred-g-bot/test", headers=headers, json={})
            assert r_test_g.status_code == 200
            assert r_test_g.json()["ok"] is False
            assert r_test_g.json()["message"] == "discord_bot_missing_permissions"

            r_test_dis = await client.post("/api/discord/credentials/cred-g-disabled/test", headers=headers, json={})
            assert r_test_dis.status_code == 400

            # 4) Server credential test with override Snowflake succeeds; scope mismatch on global->server rejected
            r_test_s = await client.post(
                "/api/servers/srv-run-now/discord/credentials/cred-s-bot/test",
                headers=headers,
                json={"channel_id": "444444444444444444"},
            )
            assert r_test_s.status_code == 200
            assert r_test_s.json()["ok"] is True

            r_test_idor = await client.post(
                "/api/servers/srv-run-now/discord/credentials/cred-g-bot/test",
                headers=headers,
                json={},
            )
            assert r_test_idor.status_code == 403

        async with session_maker() as s:
            logs = (
                await s.execute(
                    select(SchedulerExecutionLog)
                    .where(SchedulerExecutionLog.profile_id == "prof-run-now-cond")
                    .order_by(SchedulerExecutionLog.id.asc())
                )
            ).scalars().all()
            assert [row.status for row in logs] == ["skipped", "failed"]
            assert logs[0].summary == "conditions_not_met"
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.router.lifespan_context = orig_lifespan
        app.state.scheduler = orig_sched
        await engine.dispose()
