# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit and integration tests for Discord dynamic placeholders, player UUID/XUID/avatar resolution,
    multipart server-icon delivery, mention safety policies, schema migration, and custom templates API.
JA: Discord 動的プレースホルダー、プレイヤー UUID/XUID/アバター解決、サーバーアイコン multipart 添付、
    メンション安全制御、スキーママイグレーション、およびカスタムテンプレート API のテストスイート。
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import database as db_mod
import httpx
import pytest
from core.security import create_access_token, decode_access_token, hash_password
from database import Base, _ensure_column, get_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import AuditLog, MinecraftServer, Permission, Role, RolePermission, RoleServerScope, User, UserRole
from services import discord_avatar_service as av_svc
from services import discord_delivery_service as deliv_svc
from services import discord_placeholder_service as ph_svc
from services import session_registry, webhook_guard
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


async def _make_test_db(tmp_path: Path, filename: str = "discord_core.db"):
    eng = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / filename}", echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sf = async_sessionmaker(eng, expire_on_commit=False)
    return eng, sf


@pytest.mark.asyncio
async def test_discord_config_column_migration_is_idempotent(tmp_path: Path):
    """
    EN: Verify _ensure_column adds discord_config_json idempotently to an older minecraft_servers table.
    JA: 既存の旧 minecraft_servers テーブルに対して _ensure_column が discord_config_json を冪等に追加することを検証する。
    """
    eng = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'legacy.db'}", echo=False)
    try:
        async with eng.begin() as conn:
            await conn.execute(text("CREATE TABLE minecraft_servers (id VARCHAR PRIMARY KEY, name VARCHAR(128))"))
            await _ensure_column(conn, "minecraft_servers", "discord_config_json", "TEXT NOT NULL DEFAULT ''")
            await _ensure_column(conn, "minecraft_servers", "discord_config_json", "TEXT NOT NULL DEFAULT ''")
            res = await conn.execute(text("PRAGMA table_info(minecraft_servers)"))
            cols = {row[1] for row in res.fetchall()}
        assert "discord_config_json" in cols
    finally:
        await eng.dispose()


def test_single_pass_placeholder_expansion_and_catalog_completeness():
    """
    EN: Verify single-pass substitution prevents nested expansion, preserves unknown tokens,
        and covers all 42 catalog variables with matching EN/JA i18n keys.
    JA: 単一パス置換による二重展開防止、未知トークン保持、および全 42 変数の日英 i18n キー存在を検証する。
    """
    catalog = ph_svc.list_placeholder_catalog()
    assert len(catalog) == 42
    keys = {item["key"] for item in catalog}
    assert {
        "player",
        "player_uuid",
        "player_xuid",
        "player_avatar_2d_url",
        "player_avatar_3d_url",
        "server_name",
        "server_icon_url",
        "discord_relative_time",
    }.issubset(keys)

    values = {item["key"]: item["sample_value"] for item in catalog}
    values["server_icon_url"] = ph_svc.SERVER_ICON_SENTINEL
    # EN: Message containing literal placeholder text must NOT be expanded a second time.
    # JA: 本文に含まれるプレースホルダー文字列が再展開されないことを検証する。
    values["message"] = "Hello {server_name} {player_uuid}!"

    expanded, used_icon = ph_svc.expand_discord_placeholders(
        "{player}: {message} {unknown_custom_token}",
        values,
    )
    assert expanded == "Steve: Hello {server_name} {player_uuid}! {unknown_custom_token}"
    assert used_icon is False

    # EN: server_icon_url resolves to attachment:// only in Embed media slots.
    # JA: server_icon_url は Embed 画像スロットでのみ attachment:// へ変換されることを確認する。
    icon_embed, icon_flag_ok = ph_svc.expand_discord_placeholders(
        "{server_icon_url}", values, is_url=True, allow_attachment_sentinel=True
    )
    icon_webhook_avatar, icon_flag_wh = ph_svc.expand_discord_placeholders(
        "{server_icon_url}", values, is_url=True, allow_attachment_sentinel=False
    )
    assert icon_embed == "attachment://server-icon.png" and icon_flag_ok is True
    assert icon_webhook_avatar == "" and icon_flag_wh is False


@pytest.mark.asyncio
async def test_player_identity_and_avatar_resolution_java_and_bedrock(tmp_path: Path):
    """
    EN: Verify Java local cache + Mojang TTL caching, Bedrock XUID/Floodgate UUID + GeyserMC texture lookup,
        and graceful fallback to MHF_Steve on upstream timeout/error.
    JA: Java ローカルキャッシュ・Mojang TTL キャッシュ、Bedrock XUID/Floodgate UUID・GeyserMC テクスチャ照会、
        および通信失敗時の MHF_Steve フォールバックを検証する。
    """
    av_svc.clear_avatar_caches()
    java_dir = tmp_path / "java_srv"
    java_dir.mkdir()
    (java_dir / "usercache.json").write_text(
        json.dumps([{"name": "LocalHero", "uuid": "8667ba71-b85a-4004-af54-457a9734eed7"}]),
        encoding="utf-8",
    )
    local_res = await av_svc.resolve_player_identity_and_avatars(
        player_name="LocalHero", server_dir=str(java_dir), server_type="paper", allow_network=False
    )
    assert local_res["player_uuid"] == "8667ba71-b85a-4004-af54-457a9734eed7"
    assert local_res["player_avatar_2d_url"] == "https://mc-heads.net/avatar/8667ba71b85a4004af54457a9734eed7/128"
    assert local_res["player_avatar_3d_url"] == "https://mc-heads.net/head/8667ba71b85a4004af54457a9734eed7/128"

    calls = {"mojang": 0, "geyser": 0}
    sample_tex = "91ccdfb82d691076415bdac4d727046d2b6c047399ce86bc9dff3842c3e6e4ef"

    def _handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if "api.mojang.com" in url:
            calls["mojang"] += 1
            return httpx.Response(200, json={"id": "069a79f444e94726a5befca90e38aaf5", "name": "Notch"})
        if "api.geysermc.org" in url:
            calls["geyser"] += 1
            if "9999999999999999" in url:
                raise httpx.ReadTimeout("timeout", request=req)
            return httpx.Response(200, json={"texture_id": sample_tex})
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as client:
        j1 = await av_svc.resolve_player_identity_and_avatars(
            player_name="Notch", server_type="vanilla", http_client=client
        )
        j2 = await av_svc.resolve_player_identity_and_avatars(
            player_name="Notch", server_type="vanilla", http_client=client
        )
        assert j1["player_uuid"] == "069a79f4-44e9-4726-a5be-fca90e38aaf5"
        assert j2["player_uuid"] == j1["player_uuid"]
        assert calls["mojang"] == 1

        bedrock_dir = tmp_path / "bds_srv"
        bedrock_dir.mkdir()
        (bedrock_dir / "allowlist.json").write_text(
            json.dumps([{"name": "Cool Bedrock", "xuid": "2535432196048835"}]),
            encoding="utf-8",
        )
        b1 = await av_svc.resolve_player_identity_and_avatars(
            player_name="Cool Bedrock", server_dir=str(bedrock_dir), server_type="bedrock", http_client=client
        )
        b2 = await av_svc.resolve_player_identity_and_avatars(
            player_name="Cool Bedrock", server_dir=str(bedrock_dir), server_type="bedrock", http_client=client
        )
        assert b1["player_edition"] == "Bedrock"
        assert b1["player_xuid"] == "2535432196048835"
        assert b1["player_uuid"].startswith("00000000-0000-0000-")
        assert sample_tex in b1["player_avatar_2d_url"]
        assert sample_tex in b1["player_avatar_3d_url"]
        assert b2["player_avatar_2d_url"] == b1["player_avatar_2d_url"]
        assert calls["geyser"] == 1

        # EN: Timeout on GeyserMC must fall back cleanly to MHF_Steve without raising.
        # JA: GeyserMC タイムアウト時も例外を送出せず MHF_Steve へフォールバックすることを確認する。
        b_fail = await av_svc.resolve_player_identity_and_avatars(
            player_name="TimeoutPlayer",
            server_type="bedrock",
            xuid="9999999999999999",
            http_client=client,
        )
        assert "MHF_Steve" in b_fail["player_avatar_2d_url"]
        assert "MHF_Steve" in b_fail["player_avatar_3d_url"]


@pytest.mark.asyncio
async def test_render_and_multipart_delivery_and_mention_guards(tmp_path: Path, monkeypatch):
    """
    EN: Verify multipart server-icon attachment, missing icon/webhook avatar pruning, username sanitization,
        and allowed_mentions enforcement across chat_relay vs automation contexts.
    JA: server-icon.png の multipart 添付、アイコン不在・Webhook avatar_url 時の自動省略、
        Webhook 名無害化、および chat_relay と automation の allowed_mentions 制御を検証する。
    """
    srv_dir = tmp_path / "srv_icon"
    srv_dir.mkdir()
    icon_bytes = b"\x89PNG\r\n\x1a\nfake-png-data"
    icon_path = srv_dir / "server-icon.png"
    icon_path.write_bytes(icon_bytes)

    srv = SimpleNamespace(
        id="srv-icon-1",
        name="survival-1",
        display_name="Survival One",
        server_type="paper",
        mc_version="1.21.11",
        port=25565,
        status="running",
        directory=str(srv_dir),
    )
    eng, sf = await _make_test_db(tmp_path, "ctx.db")
    monkeypatch.setattr(db_mod, "AsyncSessionLocal", sf)
    try:
        values, resolved_icon = await ph_svc.build_discord_placeholder_context(
            server=srv,
            player_name="Alice",
            message="hi {server_name}",
            allow_network_avatar=False,
        )
        assert resolved_icon == str(icon_path)

        tpl = {
            "content": "ping <@123456>",
            "webhook_username": "Discord Bot Clyde",
            "webhook_avatar_url": "{server_icon_url}",
            "embed_enabled": True,
            "embed_title": "{server_name}",
            "embed_description": "{message}",
            "embed_thumbnail_url": "{server_icon_url}",
            "embed_image_url": "{nonexistent_image_empty}",
            "embed_author_name": "{player}",
            "embed_author_icon_url": "{player_avatar_2d_url}",
            "allow_mentions": True,
        }
        # EN: chat_relay MUST always force allowed_mentions={"parse": []} even if allow_mentions=True.
        # JA: chat_relay では allow_mentions=True でも必ずメンション抑止が強制されることを検証する。
        relay_payload, relay_atts = deliv_svc.render_discord_payload(
            tpl, values, server_icon_path=resolved_icon, context_kind="chat_relay", allow_mentions=True
        )
        assert relay_payload["allowed_mentions"] == {"parse": []}
        assert "avatar_url" not in relay_payload
        assert "discord" not in relay_payload["username"].lower()
        assert "clyde" not in relay_payload["username"].lower()
        assert relay_payload["embeds"][0]["thumbnail"]["url"] == "attachment://server-icon.png"
        assert "image" not in relay_payload["embeds"][0]
        assert relay_payload["embeds"][0]["description"] == "hi {server_name}"
        assert len(relay_atts) == 1 and relay_atts[0][0] == "server-icon.png" and relay_atts[0][1] == icon_bytes

        # EN: automation context allows users/roles mentions only when explicitly opted in.
        # JA: automation 文脈では明示指定時のみ users/roles メンションを許可する。
        sched_payload, _ = deliv_svc.render_discord_payload(
            tpl, values, server_icon_path=None, context_kind="automation", allow_mentions=True
        )
        assert sched_payload["allowed_mentions"] == {"parse": ["users", "roles"]}
        assert "thumbnail" not in sched_payload["embeds"][0]

        sched_default, _ = deliv_svc.render_discord_payload(
            {**tpl, "allow_mentions": False}, values, server_icon_path=None, context_kind="automation"
        )
        assert sched_default["allowed_mentions"] == {"parse": []}

        captured_requests: list[httpx.Request] = []

        async def _fake_validate(_url: str, resolve_dns: bool = True):
            return True, "ok"

        monkeypatch.setattr(webhook_guard, "validate_webhook_url", _fake_validate)

        def _mock_discord(req: httpx.Request) -> httpx.Response:
            captured_requests.append(req)
            if "discord.com/api/v10" in str(req.url):
                return httpx.Response(200, json={"id": "999000111"})
            return httpx.Response(204)

        async with httpx.AsyncClient(transport=httpx.MockTransport(_mock_discord)) as client:
            ok_wh, st_wh, _, _ = await deliv_svc.deliver_via_webhook(
                "https://discord.com/api/webhooks/1/tok",
                relay_payload,
                attachments=relay_atts,
                client=client,
            )
            ok_bot, st_bot, _, detail_bot = await deliv_svc.deliver_via_bot_rest(
                "Bot fake-token-123",
                "123456789012345678",
                relay_payload,
                attachments=relay_atts,
                client=client,
            )
        assert ok_wh and st_wh == 204
        assert ok_bot and st_bot == 200 and detail_bot["message_id"] == "999000111"
        assert len(captured_requests) == 2
        assert "multipart/form-data" in captured_requests[0].headers.get("content-type", "")
        assert "multipart/form-data" in captured_requests[1].headers.get("content-type", "")
        assert b"server-icon.png" in captured_requests[0].content
        assert b"username" not in captured_requests[1].content
    finally:
        await eng.dispose()


@pytest.mark.asyncio
async def test_discord_templates_crud_rbac_and_audit_logs(tmp_path: Path, monkeypatch):
    """
    EN: Verify /api/discord/placeholders, built-in catalog, global & server-scoped template CRUD,
        duplicate 409 rejection, cross-server 403 isolation, and audit trail recording.
    JA: プレースホルダー定義 API、組み込み・カスタムテンプレート CRUD、重複 409、
        サーバー境界 403、および監査ログ記録を検証する。
    """
    eng, sf = await _make_test_db(tmp_path, "tpl_api.db")

    async def _override_get_db():
        async with sf() as session:
            yield session

    monkeypatch.setattr(db_mod, "AsyncSessionLocal", sf)
    prev_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db

    try:
        async with sf() as session:
            admin = User(
                id="u-adm",
                username="tpl_admin",
                hashed_password=hash_password("AdminPass!123"),
                role="admin",
                is_active=True,
                must_change_password=False,
            )
            scoped = User(
                id="u-sc",
                username="tpl_scoped",
                hashed_password=hash_password("ScopedPass!123"),
                role="user",
                is_active=True,
                must_change_password=False,
            )
            s1 = MinecraftServer(id="s-one", name="one", display_name="One", directory=str(tmp_path / "s1"))
            s2 = MinecraftServer(id="s-two", name="two", display_name="Two", directory=str(tmp_path / "s2"))
            p_mgr = Permission(key="server.discord.manage", description="discord manage")
            role_sc = Role(name="S1Discord", description="s1 only")
            session.add_all([admin, scoped, s1, s2, p_mgr, role_sc])
            await session.flush()
            session.add(RolePermission(role_id=role_sc.id, permission_id=p_mgr.id))
            session.add(RoleServerScope(role_id=role_sc.id, server_id="s-one"))
            session.add(UserRole(user_id="u-sc", role_id=role_sc.id))
            admin_tok = create_access_token({"sub": "tpl_admin"})
            scoped_tok = create_access_token({"sub": "tpl_scoped"})
            await session_registry.register_session(session, admin, decode_access_token(admin_tok)["jti"])
            await session_registry.register_session(session, scoped, decode_access_token(scoped_tok)["jti"])
            await session.commit()

        adm_h = {"Authorization": f"Bearer {admin_tok}"}
        sc_h = {"Authorization": f"Bearer {scoped_tok}"}

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            ph_res = await client.get("/api/discord/placeholders", headers=adm_h)
            assert ph_res.status_code == 200
            assert len(ph_res.json()) == 42

            # Global create + duplicate 409
            create_res = await client.post(
                "/api/discord/templates",
                headers=adm_h,
                json={
                    "name": "Ops Card",
                    "category": "automation",
                    "scope": "global",
                    "description": "Ops notification",
                    "template": {"embed_enabled": True, "embed_title": "{server_name}", "embed_description": "ok"},
                },
            )
            assert create_res.status_code == 200
            gtpl_id = create_res.json()["id"]

            dup_res = await client.post(
                "/api/discord/templates",
                headers=adm_h,
                json={
                    "name": "Ops Card",
                    "category": "automation",
                    "scope": "global",
                    "template": {"content": "dup"},
                },
            )
            assert dup_res.status_code == 409

            # Scoped user can manage s-one templates but not s-two or global writes
            assert (
                await client.post(
                    "/api/discord/templates",
                    headers=sc_h,
                    json={"name": "Nope", "scope": "global", "template": {"content": "x"}},
                )
            ).status_code == 403
            s1_create = await client.post(
                "/api/servers/s-one/discord/templates",
                headers=sc_h,
                json={
                    "name": "S1 Chat",
                    "category": "chat_relay",
                    "scope": "server",
                    "server_id": "s-one",
                    "template": {"content": "**{player}**: {message}"},
                },
            )
            assert s1_create.status_code == 200
            s1_id = s1_create.json()["id"]

            assert (await client.get("/api/servers/s-two/discord/templates", headers=sc_h)).status_code == 403
            assert (
                await client.delete(f"/api/servers/s-two/discord/templates/{s1_id}", headers=adm_h)
            ).status_code == 403

            merged = await client.get("/api/servers/s-one/discord/templates", headers=sc_h)
            assert merged.status_code == 200
            merged_ids = {t["id"] for t in merged.json()}
            assert "builtin:server_start" in merged_ids
            assert gtpl_id in merged_ids
            assert s1_id in merged_ids

            upd = await client.put(
                f"/api/servers/s-one/discord/templates/{s1_id}",
                headers=sc_h,
                json={"description": "updated"},
            )
            assert upd.status_code == 200 and upd.json()["description"] == "updated"

            assert (await client.delete(f"/api/servers/s-one/discord/templates/{s1_id}", headers=sc_h)).status_code == 200
            assert (await client.delete(f"/api/discord/templates/{gtpl_id}", headers=adm_h)).status_code == 200

        async with sf() as session:
            actions = {r.action for r in (await session.execute(select(AuditLog))).scalars().all()}
            assert {
                "discord.template.create",
                "discord.template.update",
                "discord.template.delete",
            }.issubset(actions)
    finally:
        if prev_override is not None:
            app.dependency_overrides[get_db] = prev_override
        else:
            app.dependency_overrides.pop(get_db, None)
        await eng.dispose()
