# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Integration tests for bidirectional Discord chat relay customization, server lifecycle event overrides,
    server API discord_config persistence, automation placeholder expansion, and Alert Discord Embed delivery.
JA: 双方向 Discord チャット中継カスタマイズ、サーバーイベント通知制御、サーバー API の discord_config 永続化、
    オートメーション動的プレースホルダー展開、およびアラート Discord Embed 配信の統合テスト。
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import database as db_mod
import httpx
import pytest
from core.crypto import encrypt_str
from core.security import create_access_token, decode_access_token, hash_password
from database import Base, get_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import AppSetting, DiscordCredentialSet, MinecraftServer, User
from schemas import ServerDiscordCustomizationConfig, ServerDiscordToMcConfig
from services import alert_notify, session_registry, webhook_guard
from services.automation_engine import task_handler_discord as thd
from services.automation_engine.task_handlers import TaskExecContext
from services.discord_service import (
    DiscordService,
    extract_mc_chat_message,
    format_discord_to_mc_command,
)
from services.minecraft import MinecraftManager
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


async def _make_test_db(tmp_path: Path, filename: str = "discord_phase2.db"):
    eng = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / filename}", echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sf = async_sessionmaker(eng, expire_on_commit=False)
    return eng, sf


def test_chat_line_ansi_stripping_bedrock_gamertag_and_discord_to_mc_customization():
    """
    EN: Verify ANSI/§ code stripping, Bedrock spaced Gamertag chat extraction,
        and custom Discord -> MC template formatting across Java and Bedrock modes.
    JA: ANSI/§ コード除去、Bedrock 空白入りゲーマータグ抽出、および Java/Bedrock 向け
        Discord → MC カスタムフォーマット・配色切替を検証する。
    """
    assert extract_mc_chat_message("\x1b[32m[12:00:00 INFO]\x1b[0m: §a<Steve>§r Hello!") == ("Steve", "Hello!")
    assert extract_mc_chat_message("[2026-12-21 12:00:00 INFO] <Cool Player One> Hey Bedrock!", server_type="bedrock") == (
        "Cool Player One",
        "Hey Bedrock!",
    )
    assert extract_mc_chat_message("[12:00:00 INFO]: <Alex> [Discord] echo") is None

    # Default Bedrock mode preserves say compatibility
    assert format_discord_to_mc_command("bedrock", "alice", "hello") == "say [Discord] alice: hello"

    # Custom Bedrock tellraw mode + single-pass injection protection
    custom_cfg = ServerDiscordToMcConfig(
        format_template="[{channel}/{role}] {display_name}: {message} {attachments}",
        color="gold",
        bedrock_mode="tellraw",
    )
    b_cmd = format_discord_to_mc_command(
        "bedrock",
        "alice_raw",
        "literal {role} here",
        display_name="Alice",
        role_name="Mod",
        channel_name="general",
        attachments_text="[Attachment: map.png]",
        config=custom_cfg,
    )
    assert b_cmd is not None and b_cmd.startswith("tellraw @a ")
    parsed_b = json.loads(b_cmd[len("tellraw @a ") :])
    assert parsed_b["rawtext"][0]["text"] == "§6[general/Mod] Alice: literal {role} here [Attachment: map.png]"

    j_cmd = format_discord_to_mc_command(
        "paper",
        "bob",
        "",
        display_name="Bob",
        channel_name="chat",
        attachments_text="[Attachment: screenshot.png]",
        config=ServerDiscordToMcConfig(format_template="#{channel} {display_name}: {message}", color="green"),
    )
    assert j_cmd is not None and j_cmd.startswith("tellraw @a ")
    parsed_j = json.loads(j_cmd[len("tellraw @a ") :])
    assert parsed_j["color"] == "green"
    assert "[Attachment: screenshot.png]" in parsed_j["text"]


@pytest.mark.asyncio
async def test_relay_modes_bot_fallback_and_server_event_overrides(tmp_path: Path, monkeypatch):
    """
    EN: Verify MC -> Discord plain, embed (with server icon), webhook_persona, Bot-only fallback to Embed,
        and per-event enable/custom template overrides with backup filename/size placeholders.
    JA: MC → Discord の plain/embed/webhook_persona（Bot のみ時の Embed フォールバック含む）および
        イベント別有効/無効・カスタムテンプレート（バックアップ情報展開）を検証する。
    """
    eng, sf = await _make_test_db(tmp_path, "relay_events.db")
    monkeypatch.setattr(db_mod, "AsyncSessionLocal", sf)
    srv_dir = tmp_path / "srv_relay"
    srv_dir.mkdir()
    (srv_dir / "server-icon.png").write_bytes(b"\x89PNG\r\n\x1a\nicon-bytes")

    captured_webhooks: list[dict] = []

    async def _fake_deliver_wh(url, payload, *, attachments=(), timeout=15.0, strip_webhook_fields=False, client=None, http_client_cls=None):
        captured_webhooks.append({"url": url, "payload": payload, "attachments": list(attachments)})
        return True, 204, "sent", {"status_code": 204}

    import services.discord_service as ds_mod

    monkeypatch.setattr(ds_mod, "deliver_via_webhook", _fake_deliver_wh)
    try:
        # 1. webhook_persona with webhook configured
        cfg_persona = ServerDiscordCustomizationConfig.model_validate(
            {
                "mc_to_discord": {"mode": "webhook_persona", "avatar_style": "3d", "template": {}},
                "events": {
                    "stop": {"enabled": False},
                    "backup": {
                        "enabled": True,
                        "allow_mentions": True,
                        "use_custom_template": True,
                        "template": {
                            "content": "Backup ready on {server_name}",
                            "embed_enabled": True,
                            "embed_title": "{backup_filename} ({backup_size})",
                            "embed_thumbnail_url": "{server_icon_url}",
                        },
                    },
                },
            }
        )
        async with sf() as session:
            session.add(
                MinecraftServer(
                    id="srv-rel-1",
                    name="rel1",
                    display_name="Relay World",
                    server_type="paper",
                    mc_version="1.21.11",
                    directory=str(srv_dir),
                    port=25565,
                    discord_webhook_url="https://discord.com/api/webhooks/1/abc",
                    discord_chat_relay_enabled=True,
                    discord_config_json=cfg_persona.model_dump_json(),
                )
            )
            session.add(
                MinecraftServer(
                    id="srv-bot-only",
                    name="botonly",
                    display_name="Bot Only",
                    server_type="bedrock",
                    mc_version="1.26.71.1",
                    directory=str(srv_dir),
                    port=19132,
                    discord_channel_id="123456789012345678",
                    discord_chat_relay_enabled=True,
                    discord_config_json=ServerDiscordCustomizationConfig.model_validate(
                        {"mc_to_discord": {"mode": "webhook_persona", "avatar_style": "2d"}}
                    ).model_dump_json(),
                )
            )
            await session.commit()

        svc = DiscordService()
        ok1 = await svc.relay_mc_chat_to_discord("srv-rel-1", "Steve", "Hi @everyone!")
        assert ok1 is True
        assert captured_webhooks[-1]["payload"]["username"] == "Steve"
        assert "/head/" in captured_webhooks[-1]["payload"]["avatar_url"]
        assert captured_webhooks[-1]["payload"]["allowed_mentions"] == {"parse": []}
        assert "@everyone" not in captured_webhooks[-1]["payload"]["content"]

        # 2. Bot-only server with webhook_persona falls back to Embed via Bot gateway
        bot_ch = MagicMock()
        bot_ch.send = AsyncMock()
        fake_bot = MagicMock()
        fake_bot.is_closed.return_value = False
        fake_bot.get_channel.return_value = bot_ch
        svc.bots["srv-bot-only"] = fake_bot

        ok2 = await svc.relay_mc_chat_to_discord("srv-bot-only", "Cool Gamer", "Hello from BDS")
        assert ok2 is True
        bot_ch.send.assert_awaited_once()

        # 3. Disabled 'stop' event emits nothing; custom 'backup' expands filename/size + server icon + allow_mentions
        before_count = len(captured_webhooks)
        await svc.notify_server_event("srv-rel-1", event="stop")
        assert len(captured_webhooks) == before_count

        await svc.notify_server_event(
            "srv-rel-1", event="backup", backup_filename="world-2026.zip", backup_size="250.5 MB"
        )
        assert len(captured_webhooks) == before_count + 1
        bk_call = captured_webhooks[-1]
        assert bk_call["payload"]["content"] == "Backup ready on Relay World"
        assert bk_call["payload"]["embeds"][0]["title"] == "world-2026.zip (250.5 MB)"
        assert bk_call["payload"]["embeds"][0]["thumbnail"]["url"] == "attachment://server-icon.png"
        assert bk_call["payload"]["allowed_mentions"] == {"parse": ["users", "roles"]}
        assert len(bk_call["attachments"]) == 1
        assert MinecraftManager.get("srv-rel-1") is None
    finally:
        await eng.dispose()


@pytest.mark.asyncio
async def test_server_api_discord_config_automation_and_alert_embed(tmp_path: Path, monkeypatch):
    """
    EN: Verify PUT/GET /api/servers persists discord_config, automation discord_send expands dynamic placeholders
        with multipart attachments, and Alert Discord sends severity-colored Embeds with Bot/Webhook fallback.
    JA: サーバー API での discord_config 保存/取得、オートメーション discord_send の動的変数展開＆multipart 送信、
        およびアラート Discord の重要度別 Embed 送信と Bot/Webhook フォールバックを検証する。
    """
    eng, sf = await _make_test_db(tmp_path, "full_p2.db")
    srv_dir = tmp_path / "srv_full"
    srv_dir.mkdir()
    (srv_dir / "server-icon.png").write_bytes(b"\x89PNG\r\n\x1a\nsrv-icon")

    async def _override_get_db():
        async with sf() as session:
            yield session

    monkeypatch.setattr(db_mod, "AsyncSessionLocal", sf)
    prev_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db

    try:
        async with sf() as session:
            admin = User(
                id="u-p2-adm",
                username="p2_admin",
                hashed_password=hash_password("AdminPass!123"),
                role="admin",
                is_active=True,
                must_change_password=False,
            )
            srv = MinecraftServer(
                id="srv-p2",
                name="p2-srv",
                display_name="Ops Survival",
                server_type="paper",
                mc_version="1.21.11",
                directory=str(srv_dir),
                port=25565,
            )
            bot_cred = DiscordCredentialSet(
                id="cred-bot-alert",
                name="Global Alert Bot",
                kind="bot",
                scope="global",
                secret_value=encrypt_str("fake-bot-tok-xyz"),
                default_channel_id="222333444555666777",
                is_enabled=True,
            )
            session.add_all([admin, srv, bot_cred])
            session.add(AppSetting(key="language", value="en_US"))
            tok = create_access_token({"sub": "p2_admin"})
            await session_registry.register_session(session, admin, decode_access_token(tok)["jti"])
            await session.commit()

        # 1. Server API PUT/GET discord_config
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            headers = {"Authorization": f"Bearer {tok}"}
            put_res = await client.patch(
                "/api/servers/srv-p2",
                headers=headers,
                json={
                    "discord_config": {
                        "mc_to_discord": {"mode": "embed", "avatar_style": "3d", "template": {}},
                        "discord_to_mc": {"format_template": "[DC] {display_name}: {message}", "color": "gold", "bedrock_mode": "tellraw"},
                        "events": {"crash": {"enabled": True, "allow_mentions": True, "use_custom_template": False, "template": {}}},
                    }
                },
            )
            assert put_res.status_code == 200
            dc_out = put_res.json()["discord_config"]
            assert dc_out["mc_to_discord"]["mode"] == "embed"
            assert dc_out["mc_to_discord"]["avatar_style"] == "3d"
            assert dc_out["discord_to_mc"]["color"] == "gold"

        # 2. Automation discord_send dynamic placeholder expansion + multipart icon
        captured_sched: dict = {}

        async def _fake_validate(_url: str, resolve_dns: bool = True):
            return True, "ok"

        monkeypatch.setattr(webhook_guard, "validate_webhook_url", _fake_validate)

        class _FakeClient:
            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def post(self, url, *, headers=None, json=None, data=None, files=None):
                captured_sched["url"] = url
                captured_sched["json"] = json
                captured_sched["data"] = data
                captured_sched["files"] = files
                return SimpleNamespace(status_code=204, text="")

        monkeypatch.setattr(thd.httpx, "AsyncClient", _FakeClient)
        async with sf() as session:
            ctx = TaskExecContext(
                db=session,
                profile=SimpleNamespace(id="p-1", name="Daily Ops", server_id="srv-p2"),
                notif_id="n-1",
                task={
                    "task_type": "discord_send",
                    "params": {
                        "mode": "webhook",
                        "webhook_url": "https://discord.com/api/webhooks/1/tok",
                        "content": "Backup {backup_filename} on {server_name}",
                        "embed_enabled": True,
                        "embed_title": "{player} trigger",
                        "embed_thumbnail_url": "{server_icon_url}",
                        "embed_author_name": "{player}",
                        "embed_author_icon_url": "{player_avatar_3d_url}",
                        "allow_mentions": True,
                    },
                },
                default_server="srv-p2",
                trigger_meta={"player": "Alex", "trigger_reason": "player_join"},
                shared_vars={"backup_filename": "nightly.zip", "backup_size": "1.2 GB"},
            )
            res = await thd._h_discord_send(ctx)
            assert res.ok is True
            payload_sent = json.loads(captured_sched["data"]["payload_json"])
            assert payload_sent["content"] == "Backup nightly.zip on Ops Survival"
            assert payload_sent["embeds"][0]["title"] == "Alex trigger"
            assert payload_sent["embeds"][0]["thumbnail"]["url"] == "attachment://server-icon.png"
            assert "/head/" in payload_sent["embeds"][0]["author"]["icon_url"]
            assert payload_sent["allowed_mentions"] == {"parse": ["users", "roles"]}
            assert "files[0]" in captured_sched["files"]

        # 3. Alert Discord falls back to global Bot credential and sends severity-colored Embed
        captured_alert: list[dict] = []

        async def _fake_bot_rest(token, channel_id, payload, *, attachments=(), timeout=15.0, client=None, http_client_cls=None):
            captured_alert.append({"token": token, "channel_id": channel_id, "payload": payload, "attachments": list(attachments)})
            return True, 200, "sent", {"status_code": 200}

        import services.discord_delivery_service as dds_mod

        monkeypatch.setattr(dds_mod, "deliver_via_bot_rest", _fake_bot_rest)
        avail = await alert_notify.available_channels()
        assert avail["discord"] is True

        st_alert = await alert_notify._send_discord(
            "CPU Critical",
            "CPU exceeded 90%",
            "srv-p2",
            alert_context={
                "kind": "fire",
                "severity": "critical",
                "metric": "mc_cpu_percent",
                "value": "94%",
                "threshold": "90%",
                "rule_name": "High CPU Rule",
            },
        )
        assert st_alert == "ok"
        assert captured_alert[0]["channel_id"] == "222333444555666777"
        assert captured_alert[0]["payload"]["embeds"][0]["color"] == 0xED4245
        assert captured_alert[0]["payload"]["embeds"][0]["thumbnail"]["url"] == "attachment://server-icon.png"
        assert len(captured_alert[0]["attachments"]) == 1

        st_test = await alert_notify.send_test_channel("discord", lang="en_US")
        assert st_test == "ok"
        assert len(captured_alert) == 2
        assert httpx is not None
    finally:
        if prev_override is not None:
            app.dependency_overrides[get_db] = prev_override
        else:
            app.dependency_overrides.pop(get_db, None)
        await eng.dispose()


def _lookup_nested_i18n(tree: dict, dotted_key: str) -> str | None:
    if dotted_key in tree and isinstance(tree[dotted_key], str):
        return tree[dotted_key]
    current = tree
    for part in dotted_key.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current if isinstance(current, str) else None


def test_automation_send_command_alias_and_catalog_i18n_parity():
    """
    EN: Verify send_command normalizes to command and every task, Discord placeholder, and built-in
        template i18n key resolves consistently across both en_US.json and ja_JP.json.
    JA: send_command の command 正規化と、タスク定義・Discord プレースホルダー・組み込みテンプレートの
        全 i18n キーが en_US.json / ja_JP.json 双方で解決できることを検証する。
    """
    from services.automation_engine.task_definitions import ALL_TASKS
    from services.automation_engine.task_normalize import normalize_task_list
    from services.discord_placeholder_service import DISCORD_PLACEHOLDER_CATALOG
    from services.discord_template_catalog import BUILTIN_DISCORD_TEMPLATES

    normalized = normalize_task_list([{"task_type": "send_command", "params": {"command": "save-all"}}])
    assert len(normalized) == 1
    assert normalized[0]["task_type"] == "command"
    assert normalized[0]["params"]["command"] == "save-all"

    repo_root = Path(__file__).resolve().parents[2]
    en_tree = json.loads((repo_root / "data" / "lang" / "en_US.json").read_text(encoding="utf-8"))
    ja_tree = json.loads((repo_root / "data" / "lang" / "ja_JP.json").read_text(encoding="utf-8"))

    task_map = {entry["task_type"]: entry for entry in ALL_TASKS}
    for task_type in ("notify", "webhook", "http_request", "command", "script", "discord_send"):
        assert task_map[task_type].get("tooltip_key"), f"Missing tooltip_key on {task_type}"
    backup_fields = {f["name"]: f for f in task_map["backup_run_profile"]["schema"]}
    assert backup_fields["profile_id"].get("tooltip_key")

    for entry in ALL_TASKS:
        tt = entry["task_type"]
        for kname in ("label_key", "description_key", "tooltip_key"):
            kv = entry.get(kname)
            if kv:
                assert _lookup_nested_i18n(en_tree, kv), f"en_US missing/empty {tt}.{kname}: {kv}"
                assert _lookup_nested_i18n(ja_tree, kv), f"ja_JP missing/empty {tt}.{kname}: {kv}"
        for field in entry.get("schema", []):
            fname = field["name"]
            for kname in ("label_key", "tooltip_key"):
                kv = field.get(kname)
                if kv:
                    assert _lookup_nested_i18n(en_tree, kv), f"en_US missing/empty {tt}.{fname}.{kname}: {kv}"
                    assert _lookup_nested_i18n(ja_tree, kv), f"ja_JP missing/empty {tt}.{fname}.{kname}: {kv}"
            ph_key = field.get("placeholder_key")
            if ph_key:
                assert _lookup_nested_i18n(en_tree, ph_key) is not None, f"en_US missing {tt}.{fname}.placeholder_key: {ph_key}"
                assert _lookup_nested_i18n(ja_tree, ph_key) is not None, f"ja_JP missing {tt}.{fname}.placeholder_key: {ph_key}"

    assert len(DISCORD_PLACEHOLDER_CATALOG) == 42
    for ph in DISCORD_PLACEHOLDER_CATALOG:
        for kname in ("label_key", "description_key"):
            kv = ph[kname]
            assert _lookup_nested_i18n(en_tree, kv), f"en_US missing/empty placeholder {ph['key']}.{kname}: {kv}"
            assert _lookup_nested_i18n(ja_tree, kv), f"ja_JP missing/empty placeholder {ph['key']}.{kname}: {kv}"

    assert len(BUILTIN_DISCORD_TEMPLATES) == 17
    for tpl in BUILTIN_DISCORD_TEMPLATES:
        for kname in ("label_key", "description_key"):
            kv = tpl[kname]
            assert _lookup_nested_i18n(en_tree, kv), f"en_US missing/empty template {tpl['id']}.{kname}: {kv}"
            assert _lookup_nested_i18n(ja_tree, kv), f"ja_JP missing/empty template {tpl['id']}.{kname}: {kv}"
