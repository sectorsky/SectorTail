# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for server software metadata resolution, version parsing, and download URL builders.
JA: サーバーソフトウェアメタデータ解決、バージョン解析、およびダウンロードURL生成のテスト。
"""

from __future__ import annotations

import asyncio
import platform
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Optional

import httpx
import pytest
from core.security import get_current_user
from main import app
from models import MinecraftServer
from schemas import ServerOut
from services import server_download as sd
from services.import_engine import minecraft_detect
from services.java_manager import get_required_java
from services.launch_command import build_launch_preview


def _mock_client(handler: Callable[[httpx.Request], httpx.Response]) -> httpx.AsyncClient:
    """
    EN: Helper generating AsyncClient backed by MockTransport without external network traffic.
    JA: 外部通信を行わないMockTransportベースのAsyncClientを生成するヘルパー。
    """
    return httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        headers=dict(sd.DEFAULT_API_HEADERS),
        follow_redirects=True,
    )


def _asgi_request(
    method: str,
    path: str,
    *,
    params: Optional[dict[str, Any]] = None,
    json_body: Any = None,
) -> httpx.Response:
    async def _call() -> httpx.Response:
        transport = httpx.ASGITransport(app=app, client=("198.51.100.25", 54321))
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.request(method, path, params=params, json=json_body)

    return asyncio.run(_call())


@pytest.fixture()
def auth_override():
    """
    EN: Fixture injecting authenticated user dependencies and clearing on completion.
    JA: 認証済みユーザー依存を注入しテスト終了時にクリアするフィクスチャ。
    """
    fake_user = SimpleNamespace(
        id="user-test-1",
        username="tester",
        role="admin",
        is_active=True,
    )
    app.dependency_overrides[get_current_user] = lambda: fake_user
    try:
        yield fake_user
    finally:
        app.dependency_overrides.clear()


# ──────────────────────────────────────────────────────────────────────
# 1. カテゴリ定義・11種類の server_type・vanilla 後方互換テスト
# ──────────────────────────────────────────────────────────────────────
def test_categories_and_allowed_server_types_mapping():
    assert sd.SERVER_CATEGORIES == ("official", "mod", "plugin", "proxy", "crossplay", "hybrid")
    assert sd.ALLOWED_SERVER_TYPES == {
        "vanilla",
        "bedrock",
        "forge",
        "neoforge",
        "fabric",
        "paper",
        "purpur",
        "folia",
        "velocity",
        "bungeecord",
        "youer",
        "waterdogpe",
        "geyser_standalone",
        "bedrock_connect",
        "mc_xbox_broadcast",
        "viaproxy",
    }
    assert len(sd.ALLOWED_SERVER_TYPES) == 16

    expected_map = {
        "vanilla": "official",
        "bedrock": "official",
        "forge": "mod",
        "neoforge": "mod",
        "fabric": "mod",
        "paper": "plugin",
        "purpur": "plugin",
        "folia": "plugin",
        "velocity": "proxy",
        "bungeecord": "proxy",
        "waterdogpe": "proxy",
        "viaproxy": "proxy",
        "geyser_standalone": "crossplay",
        "bedrock_connect": "crossplay",
        "mc_xbox_broadcast": "crossplay",
        "youer": "hybrid",
    }
    assert sd.SERVER_CATEGORY_MAP == expected_map
    for stype, cat in expected_map.items():
        assert sd.get_server_category(stype) == cat
        assert sd.get_server_category(stype.upper()) == cat

    # DB 上の既存 server_type 値 'vanilla' が維持され、ラベルのみ 'Java Vanilla' であること
    assert sd.SERVER_TYPE_LABELS["vanilla"] == "Java Vanilla"
    col_default = MinecraftServer.__table__.c.server_type.default.arg
    assert col_default == "vanilla"


def test_server_out_schema_populates_category():
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    for stype, expected_cat in sd.SERVER_CATEGORY_MAP.items():
        out = ServerOut(
            id="srv-1",
            name="srv",
            display_name="Srv",
            server_type=stype,
            mc_version="1.21.4",
            java_version="21",
            port=25565,
            max_memory="2G",
            min_memory="1G",
            jvm_args="",
            jar_file="server.jar",
            status="stopped",
            auto_restart=False,
            eula_accepted=True,
            motd="Test",
            discord_channel_id="",
            dynmap_url="",
            created_at=now,
        )
        assert out.category == expected_cat


# ──────────────────────────────────────────────────────────────────────
# 2. 新規追加 5 サーバーアプリケーションのバージョン・ビルド一覧取得テスト
# ──────────────────────────────────────────────────────────────────────
def test_fetch_purpur_versions_and_builds_reversed():
    seen_ua: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen_ua.append(req.headers.get("user-agent", ""))
        if str(req.url) == "https://api.purpurmc.org/v2/purpur":
            return httpx.Response(
                200,
                json={"project": "purpur", "versions": ["1.14.1", "1.20.4", "1.21.4"]},
            )
        if str(req.url) == "https://api.purpurmc.org/v2/purpur/1.21.4":
            return httpx.Response(
                200,
                json={
                    "project": "purpur",
                    "version": "1.21.4",
                    "builds": {"latest": "2416", "all": ["2414", "2415", "2416"]},
                },
            )
        return httpx.Response(404)

    async def _run():
        async with _mock_client(handler) as client:
            versions = await sd.fetch_purpur_versions(client=client)
            builds = await sd.fetch_purpur_builds("1.21.4", client=client)
            return versions, builds

    versions, builds = asyncio.run(_run())
    assert versions == ["1.21.4", "1.20.4", "1.14.1"]
    assert builds == {"builds": ["2416", "2415", "2414"], "latest": "2416"}
    assert all("SectorTail/1.0" in ua for ua in seen_ua)


def test_fetch_folia_versions_and_builds():
    def handler(req: httpx.Request) -> httpx.Response:
        if str(req.url) == "https://fill.papermc.io/v3/projects/folia":
            return httpx.Response(
                200,
                json={
                    "project": {"id": "folia"},
                    "versions": {"1.21": ["1.21.4"], "1.20": ["1.20.6"], "1.19": ["1.19.4"]},
                },
            )
        if str(req.url) == "https://fill.papermc.io/v3/projects/folia/versions/1.21.4/builds":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": 10,
                        "channel": "STABLE",
                        "downloads": {
                            "server:default": {
                                "name": "folia-1.21.4-10.jar",
                                "url": "https://fill-data.papermc.io/v1/objects/10/folia-1.21.4-10.jar",
                            }
                        },
                    },
                    {
                        "id": 11,
                        "channel": "ALPHA",
                        "downloads": {
                            "server:default": {
                                "name": "folia-1.21.4-11.jar",
                                "url": "https://fill-data.papermc.io/v1/objects/11/folia-1.21.4-11.jar",
                            }
                        },
                    },
                ],
            )
        return httpx.Response(404)

    async def _run():
        async with _mock_client(handler) as client:
            versions = await sd.fetch_folia_versions(client=client)
            builds = await sd.fetch_folia_builds("1.21.4", client=client)
            return versions, builds

    versions, builds = asyncio.run(_run())
    assert versions == ["1.21.4", "1.20.6", "1.19.4"]
    # channel == "STABLE" が優先される
    assert builds["latest"] == 10
    assert [b["build"] for b in builds["builds"]] == [11, 10]


def test_fetch_velocity_versions_and_builds():
    def handler(req: httpx.Request) -> httpx.Response:
        if str(req.url) == "https://fill.papermc.io/v3/projects/velocity":
            return httpx.Response(
                200,
                json={
                    "project": {"id": "velocity"},
                    "versions": {"3.0.0": ["3.4.0-SNAPSHOT", "3.3.0-SNAPSHOT", "3.1.2-SNAPSHOT"]},
                },
            )
        if str(req.url) == "https://fill.papermc.io/v3/projects/velocity/versions/3.4.0-SNAPSHOT/builds":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": 457,
                        "channel": "STABLE",
                        "downloads": {
                            "server:default": {
                                "name": "velocity-3.4.0-SNAPSHOT-457.jar",
                                "url": "https://fill-data.papermc.io/v1/objects/457/velocity-3.4.0-SNAPSHOT-457.jar",
                            }
                        },
                    },
                    {
                        "id": 458,
                        "channel": "STABLE",
                        "downloads": {
                            "server:default": {
                                "name": "velocity-3.4.0-SNAPSHOT-458.jar",
                                "url": "https://fill-data.papermc.io/v1/objects/458/velocity-3.4.0-SNAPSHOT-458.jar",
                            }
                        },
                    },
                ],
            )
        return httpx.Response(404)

    async def _run():
        async with _mock_client(handler) as client:
            versions = await sd.fetch_velocity_versions(client=client)
            builds = await sd.fetch_velocity_builds("3.4.0-SNAPSHOT", client=client)
            return versions, builds

    versions, builds = asyncio.run(_run())
    assert versions == ["3.4.0-SNAPSHOT", "3.3.0-SNAPSHOT", "3.1.2-SNAPSHOT"]
    assert builds["latest"] == 458
    assert [b["build"] for b in builds["builds"]] == [458, 457]


def test_fetch_bungeecord_versions_success_and_fallback():
    requested_hosts: list[str] = []

    def ok_handler(req: httpx.Request) -> httpx.Response:
        requested_hosts.append(req.url.host or "")
        assert "ci.md-5.net" not in str(req.url)
        if req.url.path == "/jenkins/job/BungeeCord/api/json":
            return httpx.Response(
                200,
                json={
                    "builds": [
                        {"number": 2106, "result": "SUCCESS"},
                        {"number": 2105, "result": "FAILURE"},
                        {"number": 2104, "result": "SUCCESS"},
                        {"number": 2103, "result": None},
                    ]
                },
            )
        return httpx.Response(404)

    def fail_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="Jenkins temporarily unavailable")

    async def _run():
        async with _mock_client(ok_handler) as c_ok:
            ok_list = await sd.fetch_bungeecord_versions(client=c_ok)
        async with _mock_client(fail_handler) as c_fail:
            fb_list = await sd.fetch_bungeecord_versions(client=c_fail)
        return ok_list, fb_list

    ok_list, fb_list = asyncio.run(_run())
    assert requested_hosts == ["hub.spigotmc.org"]
    assert ok_list == ["latest", "2106", "2104"]
    assert fb_list == ["latest"]


@pytest.mark.parametrize(
    ("primary_status", "primary_body", "expected"),
    [
        (200, ["1.20.1", "1.21.4", "1.21.1"], ["1.21.4", "1.21.1", "1.20.1"]),
        (
            200,
            [{"name": "1.20.1"}, {"version": "1.21.1"}, {"minecraft_version": "1.21.4"}],
            ["1.21.4", "1.21.1", "1.20.1"],
        ),
        (200, {"versions": ["1.20.1", "1.21.1", "1.21.4"]}, ["1.21.4", "1.21.1", "1.20.1"]),
        (200, [], []),
    ],
)
def test_fetch_youer_versions_formats(primary_status: int, primary_body: Any, expected: list[str]):
    def handler(req: httpx.Request) -> httpx.Response:
        if str(req.url) == "https://api.mohistmc.com/project/youer/versions":
            if primary_status != 200:
                return httpx.Response(primary_status, text="error")
            return httpx.Response(200, json=primary_body)
        return httpx.Response(404)

    async def _run():
        async with _mock_client(handler) as client:
            return await sd.fetch_youer_versions(client=client)

    versions = asyncio.run(_run())
    assert versions == expected


def test_fetch_youer_versions_error_raises():
    def handler(req: httpx.Request) -> httpx.Response:
        if str(req.url) == "https://api.mohistmc.com/project/youer/versions":
            return httpx.Response(500, text="Internal Server Error")
        return httpx.Response(404)

    async def _run():
        async with _mock_client(handler) as client:
            return await sd.fetch_youer_versions(client=client)

    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(_run())


def test_fetch_youer_builds():
    def handler(req: httpx.Request) -> httpx.Response:
        if str(req.url) == "https://api.mohistmc.com/project/youer/1.21.1/builds":
            return httpx.Response(200, json=[{"id": 88}, {"number": 89}, {"build": 90}])
        return httpx.Response(404)

    async def _run():
        async with _mock_client(handler) as client:
            return await sd.fetch_youer_builds("1.21.1", client=client)

    builds = asyncio.run(_run())
    assert builds == ["90", "89", "88"]


# ──────────────────────────────────────────────────────────────────────
# 3. 全 11 種サーバーアプリケーションの resolve_download_url テスト
# ──────────────────────────────────────────────────────────────────────
def test_resolve_download_url_all_11_server_types():
    is_win = platform.system().lower() == "windows"
    expected_bedrock_bin = "bin-win" if is_win else "bin-linux"

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        # 1) Vanilla (Mojang)
        if url == sd.MOJANG_MANIFEST_URL:
            return httpx.Response(
                200,
                json={
                    "latest": {"release": "1.21.4"},
                    "versions": [
                        {
                            "id": "1.21.4",
                            "type": "release",
                            "url": "https://piston-meta.mojang.com/v1/packages/abc123/1.21.4.json",
                        }
                    ],
                },
            )
        if url == "https://piston-meta.mojang.com/v1/packages/abc123/1.21.4.json":
            return httpx.Response(
                200,
                json={
                    "id": "1.21.4",
                    "downloads": {"server": {"url": "https://piston-data.mojang.com/v1/objects/server1214/server.jar"}},
                },
            )

        # 2) Paper (Fill v3)
        if url == "https://fill.papermc.io/v3/projects/paper/versions/1.21.4/builds":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": 222,
                        "channel": "STABLE",
                        "downloads": {
                            "server:default": {
                                "name": "paper-1.21.4-222.jar",
                                "url": "https://fill-data.papermc.io/v1/objects/xyz/paper-1.21.4-222.jar",
                            }
                        },
                    }
                ],
            )
        if url == "https://fill.papermc.io/v3/projects/paper/versions/1.21.4":
            return httpx.Response(200, json={"builds": [221, 222]})
        if url == "https://fill.papermc.io/v3/projects/paper/versions/1.21.4/builds/222":
            return httpx.Response(
                200,
                json={
                    "id": 222,
                    "downloads": {
                        "server:default": {
                            "name": "paper-1.21.4-222.jar",
                            "url": "https://fill-data.papermc.io/v1/objects/xyz/paper-1.21.4-222.jar",
                        }
                    },
                },
            )

        # 3) Purpur
        if url == "https://api.purpurmc.org/v2/purpur/1.21.4":
            return httpx.Response(200, json={"builds": {"latest": "2416", "all": ["2415", "2416"]}})

        # 4) Folia (Fill v3)
        if url == "https://fill.papermc.io/v3/projects/folia/versions/1.21.4/builds":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": 14,
                        "channel": "STABLE",
                        "downloads": {
                            "server:default": {
                                "name": "folia-1.21.4-14.jar",
                                "url": "https://fill-data.papermc.io/v1/objects/folia14/folia-1.21.4-14.jar",
                            }
                        },
                    },
                    {
                        "id": 15,
                        "channel": "ALPHA",
                        "downloads": {
                            "server:default": {
                                "name": "folia-1.21.4-15.jar",
                                "url": "https://fill-data.papermc.io/v1/objects/folia15/folia-1.21.4-15.jar",
                            }
                        },
                    },
                ],
            )

        # 5) Velocity (Fill v3)
        if url == "https://fill.papermc.io/v3/projects/velocity/versions/3.4.0-SNAPSHOT/builds":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": 457,
                        "channel": "STABLE",
                        "downloads": {
                            "server:default": {
                                "name": "velocity-3.4.0-SNAPSHOT-457.jar",
                                "url": "https://fill-data.papermc.io/v1/objects/vel457/velocity-3.4.0-SNAPSHOT-457.jar",
                            }
                        },
                    },
                    {
                        "id": 458,
                        "channel": "STABLE",
                        "downloads": {
                            "server:default": {
                                "name": "velocity-3.4.0-SNAPSHOT-458.jar",
                                "url": "https://fill-data.papermc.io/v1/objects/vel458/velocity-3.4.0-SNAPSHOT-458.jar",
                            }
                        },
                    },
                ],
            )

        # 6) BungeeCord
        if url == "https://hub.spigotmc.org/jenkins/job/BungeeCord/lastSuccessfulBuild/api/json":
            return httpx.Response(
                200,
                json={
                    "number": 2106,
                    "artifacts": [
                        {
                            "fileName": "BungeeCord.jar",
                            "relativePath": "bootstrap/target/BungeeCord.jar",
                        }
                    ],
                },
            )
        if url == "https://hub.spigotmc.org/jenkins/job/BungeeCord/2105/api/json":
            return httpx.Response(
                200,
                json={
                    "number": 2105,
                    "artifacts": [
                        {
                            "fileName": "BungeeCord.jar",
                            "relativePath": "bootstrap/target/BungeeCord.jar",
                        }
                    ],
                },
            )

        # 7) Youer: 最新ビルド直リンク解決では事前 API リクエストを行わないためハンドラー定義不要

        # 8) Forge metadata
        if url == "https://files.minecraftforge.net/net/minecraftforge/forge/maven-metadata.json":
            return httpx.Response(200, json={"1.21.4": ["1.21.4-54.0.1", "1.21.4-54.1.0"]})
        if url == "https://files.minecraftforge.net/net/minecraftforge/forge/promotions_slim.json":
            return httpx.Response(
                200,
                json={"promos": {"1.21.4-recommended": "54.1.0", "1.21.4-latest": "54.1.0"}},
            )

        # 9) NeoForge metadata
        if url == sd.NEOFORGE_METADATA_XML_URL:
            return httpx.Response(
                200,
                text=(
                    "<metadata><versioning><versions>"
                    "<version>21.4.120</version>"
                    "<version>21.4.123-beta</version>"
                    "<version>21.4.122</version>"
                    "</versions></versioning></metadata>"
                ),
            )

        # 10) Fabric metadata
        if url == "https://meta.fabricmc.net/v2/versions/loader/1.21.4":
            return httpx.Response(
                200,
                json=[{"loader": {"version": "0.16.10", "stable": True}}],
            )
        if url == "https://meta.fabricmc.net/v2/versions/installer":
            return httpx.Response(
                200,
                json=[{"version": "1.0.1", "stable": True}],
            )

        # 11) Bedrock metadata
        if url == "https://raw.githubusercontent.com/Bedrock-OSS/BDS-Versions/main/versions.json":
            return httpx.Response(
                200,
                json={
                    "linux": {"stable": "1.21.62.01"},
                    "windows": {"stable": "1.21.62.01"},
                },
            )

        return httpx.Response(404)

    async def _run() -> dict[str, str]:
        async with _mock_client(handler) as c:
            return {
                "vanilla": await sd.resolve_download_url("vanilla", "1.21.4", client=c),
                "paper": await sd.resolve_download_url("paper", "1.21.4", client=c),
                "purpur": await sd.resolve_download_url("purpur", "1.21.4", client=c),
                "folia": await sd.resolve_download_url("folia", "1.21.4", client=c),
                "velocity": await sd.resolve_download_url("velocity", "3.4.0-SNAPSHOT", client=c),
                "bungeecord_latest": await sd.resolve_download_url("bungeecord", "latest", client=c),
                "bungeecord_hash": await sd.resolve_download_url("bungeecord", "#2105", client=c),
                "youer": await sd.resolve_download_url("youer", "1.21.1", client=c),
                "youer_explicit": await sd.resolve_download_url("youer", "1.21.1", build="88", client=c),
                "forge_auto": await sd.resolve_download_url("forge", "1.21.4", client=c),
                "forge_explicit": await sd.resolve_download_url("forge", "1.21.4", forge_version="54.0.9", client=c),
                "neoforge_mc": await sd.resolve_download_url("neoforge", "1.21.4", client=c),
                "neoforge_explicit": await sd.resolve_download_url(
                    "neoforge", "1.21.4", neoforge_version="21.4.125", client=c
                ),
                "fabric_auto": await sd.resolve_download_url("fabric", "1.21.4", client=c),
                "bedrock_auto": await sd.resolve_download_url("bedrock", "latest", client=c),
            }

    resolved = asyncio.run(_run())
    assert resolved["vanilla"] == "https://piston-data.mojang.com/v1/objects/server1214/server.jar"
    assert resolved["paper"] == "https://fill-data.papermc.io/v1/objects/xyz/paper-1.21.4-222.jar"
    assert resolved["purpur"] == "https://api.purpurmc.org/v2/purpur/1.21.4/2416/download"
    assert resolved["folia"] == "https://fill-data.papermc.io/v1/objects/folia14/folia-1.21.4-14.jar"
    assert resolved["velocity"] == "https://fill-data.papermc.io/v1/objects/vel458/velocity-3.4.0-SNAPSHOT-458.jar"
    assert resolved["bungeecord_latest"] == (
        "https://hub.spigotmc.org/jenkins/job/BungeeCord/2106/artifact/bootstrap/target/BungeeCord.jar"
    )
    assert resolved["bungeecord_hash"] == (
        "https://hub.spigotmc.org/jenkins/job/BungeeCord/2105/artifact/bootstrap/target/BungeeCord.jar"
    )
    assert resolved["youer"] == "https://api.mohistmc.com/project/youer/1.21.1/builds/latest/download"
    assert resolved["youer_explicit"] == "https://api.mohistmc.com/project/youer/1.21.1/builds/88/download"
    assert resolved["forge_auto"] == (
        "https://maven.minecraftforge.net/net/minecraftforge/forge/1.21.4-54.1.0/forge-1.21.4-54.1.0-installer.jar"
    )
    assert resolved["forge_explicit"] == (
        "https://maven.minecraftforge.net/net/minecraftforge/forge/1.21.4-54.0.9/forge-1.21.4-54.0.9-installer.jar"
    )
    assert resolved["neoforge_mc"] == (
        "https://maven.neoforged.net/releases/net/neoforged/neoforge/21.4.122/neoforge-21.4.122-installer.jar"
    )
    assert resolved["neoforge_explicit"] == (
        "https://maven.neoforged.net/releases/net/neoforged/neoforge/21.4.125/neoforge-21.4.125-installer.jar"
    )
    assert resolved["fabric_auto"] == ("https://meta.fabricmc.net/v2/versions/loader/1.21.4/0.16.10/1.0.1/server/jar")
    assert resolved["bedrock_auto"] == (
        f"https://www.minecraft.net/bedrockdedicatedserver/{expected_bedrock_bin}/bedrock-server-1.21.62.01.zip"
    )


def test_resolve_download_url_fallbacks_for_purpur_bungeecord_paper_youer():
    """
    EN: Verify direct fallback URLs on upstream metadata provider temporary errors.
    JA: 上流メタデータエラー時に仕様通りのフォールバックURLへ切り替わることを検証する。
    """

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        # Paper Fill v3 が落ちていても PaperMC API v2 にフォールバックする
        if url.startswith("https://fill.papermc.io/"):
            return httpx.Response(503)
        if url == "https://api.papermc.io/v2/projects/paper/versions/1.21.4/builds":
            return httpx.Response(
                200,
                json={
                    "builds": [
                        {
                            "build": 222,
                            "channel": "default",
                            "downloads": {"application": {"name": "paper-1.21.4-222.jar"}},
                        }
                    ]
                },
            )
        # Purpur ビルド確認が 502 の場合は /latest/download
        if url == "https://api.purpurmc.org/v2/purpur/1.21.4":
            return httpx.Response(502)
        # BungeeCord Jenkins JSON が 503 の場合は lastSuccessfulBuild 直リンク
        if url.startswith("https://hub.spigotmc.org/jenkins/job/BungeeCord/"):
            return httpx.Response(503)
        return httpx.Response(404)

    async def _run():
        async with _mock_client(handler) as c:
            return (
                await sd.resolve_download_url("paper", "1.21.4", client=c),
                await sd.resolve_download_url("purpur", "1.21.4", client=c),
                await sd.resolve_download_url("bungeecord", "latest", client=c),
                await sd.resolve_download_url("youer", "1.21.1", client=c),
            )

    paper_u, purpur_u, bc_u, youer_u = asyncio.run(_run())
    assert paper_u == (
        "https://api.papermc.io/v2/projects/paper/versions/1.21.4/builds/222/downloads/paper-1.21.4-222.jar"
    )
    assert purpur_u == "https://api.purpurmc.org/v2/purpur/1.21.4/latest/download"
    assert bc_u == (
        "https://hub.spigotmc.org/jenkins/job/BungeeCord/lastSuccessfulBuild/artifact/bootstrap/target/BungeeCord.jar"
    )
    assert youer_u == "https://api.mohistmc.com/project/youer/1.21.1/builds/latest/download"


# ──────────────────────────────────────────────────────────────────────
# 4. 実ダウンロード処理との URL 完全一致および HTTP 302 リダイレクト追従テスト
# ──────────────────────────────────────────────────────────────────────
def test_download_jar_reuses_resolve_download_url_and_follows_redirects(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    jar_payload = b"PK\x03\x04FAKE_YOUER_SERVER_JAR_BINARY_CONTENT"
    seen_urls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        seen_urls.append(url)
        if url == "https://api.mohistmc.com/project/youer/1.21.1/builds/latest/download":
            # MohistMC Youer 配布 API 特有の 302 リダイレクトを再現
            return httpx.Response(
                302,
                headers={"Location": "https://cdn.mohistmc.com/youer/1.21.1/youer-1.21.1-latest.jar"},
            )
        if url == "https://cdn.mohistmc.com/youer/1.21.1/youer-1.21.1-latest.jar":
            return httpx.Response(
                200,
                content=jar_payload,
                headers={"Content-Length": str(len(jar_payload))},
            )
        return httpx.Response(404)

    async def fake_emit_notif(**_kwargs: Any) -> str:
        return "notif-test-1"

    monkeypatch.setattr(sd, "_emit_server_setup_notification", fake_emit_notif)

    real_async_client = httpx.AsyncClient

    def patched_async_client(*_args: Any, **kwargs: Any) -> httpx.AsyncClient:
        return real_async_client(
            transport=httpx.MockTransport(handler),
            follow_redirects=kwargs.get("follow_redirects", True),
            headers=kwargs.get("headers"),
            timeout=kwargs.get("timeout", 30),
        )

    monkeypatch.setattr(sd.httpx, "AsyncClient", patched_async_client)

    srv_dir = tmp_path / "youer-srv"
    srv = MinecraftServer(
        id="srv-youer-1",
        name="youer-srv",
        display_name="Youer Test",
        server_type="youer",
        mc_version="1.21.1",
        jar_file="youer-1.21.1.jar",
        directory=str(srv_dir),
    )

    async def _run():
        preview_url = await sd.resolve_download_url("youer", "1.21.1")
        ok = await sd._download_jar_for_server(srv)
        return preview_url, ok

    preview_url, ok = asyncio.run(_run())
    assert ok is True
    assert preview_url == "https://api.mohistmc.com/project/youer/1.21.1/builds/latest/download"
    assert preview_url in seen_urls
    # 実ダウンロード処理が要求した最初の URL がプレビュー URL と完全一致すること
    assert seen_urls[0] == preview_url
    # 廃止されたレガシー URL mohistmc.com/api/v2 へのアクセスが一切発生していないこと
    assert not any("mohistmc.com/api/v2" in u for u in seen_urls)
    saved_jar = srv_dir / "youer-1.21.1.jar"
    assert saved_jar.is_file()
    assert saved_jar.read_bytes() == jar_payload


def test_youer_preview_and_download_url_identical_and_no_legacy_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    EN: Verify that Youer server preview and download URLs match without legacy fallback.
    JA: YouerサーバーのプレビューURLと実ダウンロードURLが一致することを検証する。
    """
    jar_content = b"PK\x03\x04FAKE_YOUER_JAR"
    requested_urls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        requested_urls.append(url)
        if url == "https://api.mohistmc.com/project/youer/26.2/builds/latest/download":
            return httpx.Response(200, content=jar_content, headers={"Content-Length": str(len(jar_content))})
        if url == "https://api.mohistmc.com/project/youer/26.2/builds/45/download":
            return httpx.Response(200, content=jar_content, headers={"Content-Length": str(len(jar_content))})
        return httpx.Response(404)

    monkeypatch.setattr(sd, "_emit_server_setup_notification", lambda **_kw: asyncio.sleep(0, result="notif-id"))

    real_async_client = httpx.AsyncClient

    def patched_async_client(*_args: Any, **kwargs: Any) -> httpx.AsyncClient:
        return real_async_client(
            transport=httpx.MockTransport(handler),
            follow_redirects=kwargs.get("follow_redirects", True),
            headers=kwargs.get("headers"),
            timeout=kwargs.get("timeout", 30),
        )

    monkeypatch.setattr(sd.httpx, "AsyncClient", patched_async_client)

    # 1. 最新ビルド (未指定)
    async def _test_latest():
        preview = await sd.resolve_download_url("youer", "26.2")
        srv_dir = tmp_path / "youer-latest"
        srv = MinecraftServer(
            id="srv-youer-latest",
            name="youer-latest",
            display_name="Youer Latest",
            server_type="youer",
            mc_version="26.2",
            jar_file="youer-26.2.jar",
            directory=str(srv_dir),
        )
        ok = await sd._download_jar_for_server(srv)
        return preview, ok

    preview_latest, ok_latest = asyncio.run(_test_latest())
    assert preview_latest == "https://api.mohistmc.com/project/youer/26.2/builds/latest/download"
    assert ok_latest is True
    assert preview_latest in requested_urls
    assert requested_urls[0] == preview_latest

    # 2. 明示ビルド指定
    requested_urls.clear()

    async def _test_explicit():
        preview = await sd.resolve_download_url("youer", "26.2", build="45")
        srv_dir = tmp_path / "youer-build45"
        srv = MinecraftServer(
            id="srv-youer-45",
            name="youer-45",
            display_name="Youer 45",
            server_type="youer",
            mc_version="26.2",
            jar_file="youer-26.2-45.jar",
            directory=str(srv_dir),
        )
        ok = await sd._download_jar_for_server(srv)
        return preview, ok

    preview_exp, ok_exp = asyncio.run(_test_explicit())
    assert preview_exp == "https://api.mohistmc.com/project/youer/26.2/builds/45/download"
    assert ok_exp is True
    assert preview_exp in requested_urls
    assert requested_urls[0] == preview_exp

    # 廃止されたレガシー API が一度も呼ばれていないことの検証
    assert not any("mohistmc.com/api/v2" in u for u in requested_urls)


# ──────────────────────────────────────────────────────────────────────
# 5. セキュリティ検証 (パストラバーサル & SSRF 防御)
# ──────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("stype", "ver", "extra"),
    [
        ("purpur", "../etc/passwd", {}),
        ("folia", "1.21.4/../../admin", {}),
        ("velocity", "..", {}),
        ("bungeecord", "2106/../evil", {}),
        ("bungeecord", "not-a-build-number", {}),
        ("youer", "1.21.1?foo=bar", {}),
        ("forge", "1.21.4", {"forge_version": "../../evil"}),
        ("neoforge", "1.21.4", {"neoforge_version": "../21.4.1"}),
        ("bedrock", "latest", {"bedrock_manual_url": "http://127.0.0.1:8080/secret.zip"}),
        ("bedrock", "latest", {"bedrock_manual_url": "http://169.254.169.254/latest/meta-data"}),
        ("bedrock", "latest", {"bedrock_manual_url": "http://localhost/bedrock.zip"}),
        ("bedrock", "latest", {"bedrock_manual_url": "file:///etc/passwd"}),
        ("unknown_type", "1.21.4", {}),
    ],
)
def test_resolve_download_url_blocks_traversal_and_ssrf(stype: str, ver: str, extra: dict[str, Any]):
    with pytest.raises(sd.InvalidDownloadRequestError):
        asyncio.run(sd.resolve_download_url(stype, ver, **extra))


def test_jenkins_unsafe_relative_path_is_sanitized():
    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "number": 2106,
                "artifacts": [
                    {
                        "fileName": "BungeeCord.jar",
                        "relativePath": "../../outside/evil.jar",
                    }
                ],
            },
        )

    async def _run() -> str:
        async with _mock_client(handler) as c:
            return await sd.resolve_download_url("bungeecord", "2106", client=c)

    url = asyncio.run(_run())
    assert url == "https://hub.spigotmc.org/jenkins/job/BungeeCord/2106/artifact/bootstrap/target/BungeeCord.jar"


# ──────────────────────────────────────────────────────────────────────
# 6. FastAPI ルーターエンドポイント & 周辺サービス整合性テスト
# ──────────────────────────────────────────────────────────────────────
def test_server_types_catalog_endpoint(auth_override):
    resp = _asgi_request("GET", "/api/servers/server-types")
    assert resp.status_code == 200
    body = resp.json()
    assert body["categories"] == ["official", "mod", "plugin", "proxy", "crossplay", "hybrid"]
    assert body["by_category"]["plugin"] == ["paper", "purpur", "folia"]
    assert body["by_category"]["proxy"] == [
        "velocity",
        "bungeecord",
        "waterdogpe",
        "viaproxy",
    ]
    assert body["by_category"]["crossplay"] == [
        "geyser_standalone",
        "bedrock_connect",
        "mc_xbox_broadcast",
    ]
    assert body["by_category"]["hybrid"] == ["youer"]
    vanilla_item = next(t for t in body["types"] if t["server_type"] == "vanilla")
    assert vanilla_item == {
        "server_type": "vanilla",
        "category": "official",
        "label": "Java Vanilla",
    }


def test_new_version_endpoints_and_download_preview_endpoints(
    auth_override,
    monkeypatch: pytest.MonkeyPatch,
):
    async def fake_purpur_versions():
        return ["1.21.4", "1.21.3"]

    async def fake_folia_versions():
        return ["1.21.4", "1.20.6"]

    async def fake_velocity_versions():
        return ["3.4.0-SNAPSHOT", "3.3.0-SNAPSHOT"]

    async def fake_bungeecord_versions():
        return ["latest", "2106", "2105"]

    async def fake_youer_versions():
        return ["1.21.4", "1.21.1"]

    async def fake_youer_builds(ver: str, **_kw: Any):
        return ["89", "88"]

    async def fake_geyser_versions():
        return ["2.4.2", "2.4.1"]

    async def fake_geyser_builds(ver: str, **_kw: Any):
        return {"builds": ["600", "599"], "latest": "600"}

    async def fake_bedrock_connect_versions():
        return ["1.0", "0.9"]

    async def fake_mc_xbox_broadcast_versions():
        return ["1.5.0", "1.4.0"]

    async def fake_waterdogpe_versions():
        return ["2.0.2", "2.0.1"]

    async def fake_viaproxy_versions():
        return ["3.3.0", "3.2.0"]

    async def fake_resolve(
        server_type: str,
        version: str = "",
        **_kwargs: Any,
    ) -> str:
        if server_type not in sd.ALLOWED_SERVER_TYPES:
            raise sd.InvalidDownloadRequestError(f"Unsupported: {server_type}")
        if version == "9.99.99":
            raise sd.VersionNotFoundError("Version 9.99.99 not found")
        sample_urls = {
            "vanilla": "https://piston-data.mojang.com/v1/objects/abc/server.jar",
            "paper": f"https://api.papermc.io/v2/projects/paper/versions/{version}/builds/222/downloads/paper-{version}-222.jar",
            "purpur": f"https://api.purpurmc.org/v2/purpur/{version}/2416/download",
            "folia": f"https://api.papermc.io/v2/projects/folia/versions/{version}/builds/14/downloads/folia-{version}-14.jar",
            "forge": f"https://maven.minecraftforge.net/net/minecraftforge/forge/{version}-54.1.0/forge-{version}-54.1.0-installer.jar",
            "neoforge": "https://maven.neoforged.net/releases/net/neoforged/neoforge/21.4.122/neoforge-21.4.122-installer.jar",
            "fabric": f"https://meta.fabricmc.net/v2/versions/loader/{version}/0.16.10/1.0.1/server/jar",
            "velocity": f"https://api.papermc.io/v2/projects/velocity/versions/{version}/builds/458/downloads/velocity-{version}-458.jar",
            "bungeecord": "https://hub.spigotmc.org/jenkins/job/BungeeCord/2106/artifact/bootstrap/target/BungeeCord.jar",
            "youer": f"https://api.mohistmc.com/project/youer/{version}/builds/88/download",
            "bedrock": "https://www.minecraft.net/bedrockdedicatedserver/bin-linux/bedrock-server-1.21.62.01.zip",
            "waterdogpe": "https://github.com/WaterdogPE/WaterdogPE/releases/download/1.0/Waterdog.jar",
            "geyser_standalone": "https://download.geysermc.org/v2/projects/geyser/versions/2.4.2/builds/600/downloads/standalone",
            "bedrock_connect": "https://github.com/Pugmatt/BedrockConnect/releases/download/1.0/BedrockConnect-1.0.jar",
            "mc_xbox_broadcast": "https://github.com/rtm516/MCXboxBroadcast/releases/download/1.0/MCXboxBroadcastStandalone.jar",
            "viaproxy": "https://github.com/ViaVersion/ViaProxy/releases/download/3.3.0/ViaProxy-3.3.0.jar",
        }
        return sample_urls[server_type]

    import routers.servers as servers_router

    monkeypatch.setattr(servers_router, "fetch_purpur_versions", fake_purpur_versions)
    monkeypatch.setattr(servers_router, "fetch_folia_versions", fake_folia_versions)
    monkeypatch.setattr(servers_router, "fetch_velocity_versions", fake_velocity_versions)
    monkeypatch.setattr(servers_router, "fetch_bungeecord_versions", fake_bungeecord_versions)
    monkeypatch.setattr(servers_router, "fetch_youer_versions", fake_youer_versions)
    monkeypatch.setattr(servers_router, "fetch_youer_builds", fake_youer_builds)
    monkeypatch.setattr(servers_router, "fetch_geyser_versions", fake_geyser_versions)
    monkeypatch.setattr(servers_router, "fetch_geyser_builds", fake_geyser_builds)
    monkeypatch.setattr(servers_router, "fetch_bedrock_connect_versions", fake_bedrock_connect_versions)
    monkeypatch.setattr(servers_router, "fetch_mc_xbox_broadcast_versions", fake_mc_xbox_broadcast_versions)
    monkeypatch.setattr(servers_router, "fetch_waterdogpe_versions", fake_waterdogpe_versions)
    monkeypatch.setattr(servers_router, "fetch_viaproxy_versions", fake_viaproxy_versions)
    monkeypatch.setattr(servers_router, "resolve_download_url", fake_resolve)

    assert _asgi_request("GET", "/api/servers/purpur-versions").json()["versions"] == ["1.21.4", "1.21.3"]
    assert _asgi_request("GET", "/api/servers/folia-versions").json()["versions"] == ["1.21.4", "1.20.6"]
    assert _asgi_request("GET", "/api/servers/velocity-versions").json()["versions"] == [
        "3.4.0-SNAPSHOT",
        "3.3.0-SNAPSHOT",
    ]
    bc_json = _asgi_request("GET", "/api/servers/bungeecord-versions").json()
    assert bc_json == {"versions": ["latest", "2106", "2105"], "latest": "2106"}
    assert _asgi_request("GET", "/api/servers/youer-versions").json()["versions"] == ["1.21.4", "1.21.1"]
    assert _asgi_request("GET", "/api/servers/youer-builds", params={"version": "1.21.1"}).json() == {
        "builds": ["89", "88"],
        "latest": "89",
    }
    assert _asgi_request("GET", "/api/servers/geyser-versions").json()["versions"] == ["2.4.2", "2.4.1"]
    assert _asgi_request("GET", "/api/servers/geyser-builds", params={"version": "2.4.2"}).json()["builds"] == [
        "600",
        "599",
    ]
    assert _asgi_request("GET", "/api/servers/bedrock-connect-versions").json()["versions"] == ["1.0", "0.9"]
    assert _asgi_request("GET", "/api/servers/mc-xbox-broadcast-versions").json()["versions"] == ["1.5.0", "1.4.0"]
    assert _asgi_request("GET", "/api/servers/waterdogpe-versions").json()["versions"] == ["2.0.2", "2.0.1"]
    assert _asgi_request("GET", "/api/servers/viaproxy-versions").json()["versions"] == ["3.3.0", "3.2.0"]

    # 全 11 種類の GET & POST /api/servers/download-preview 応答確認
    for stype in sd.ALLOWED_SERVER_TYPES:
        ver = "3.4.0-SNAPSHOT" if stype == "velocity" else ("latest" if stype == "bungeecord" else "1.21.4")
        r_get = _asgi_request(
            "GET",
            "/api/servers/download-preview",
            params={"server_type": stype, "version": ver},
        )
        assert r_get.status_code == 200, f"GET preview failed for {stype}: {r_get.text}"
        data_get = r_get.json()
        assert data_get["server_type"] == stype
        assert data_get["category"] == sd.SERVER_CATEGORY_MAP[stype]
        assert data_get["download_url"].startswith("https://")
        assert data_get["filename"]

        r_post = _asgi_request(
            "POST",
            "/api/servers/download-preview",
            json_body={"server_type": stype, "version": ver},
        )
        assert r_post.status_code == 200
        assert r_post.json()["download_url"] == data_get["download_url"]

    # 異常系ステータスコード確認
    assert (
        _asgi_request(
            "GET",
            "/api/servers/download-preview",
            params={"server_type": "invalid_type", "version": "1.21.4"},
        ).status_code
        == 400
    )
    assert (
        _asgi_request(
            "GET",
            "/api/servers/download-preview",
            params={"server_type": "purpur", "version": "9.99.99"},
        ).status_code
        == 404
    )


def test_proxy_launch_args_java_version_and_import_detection(tmp_path: Path):
    # Velocity / BungeeCord は JOptSimple 制約のため --nogui を付与しない
    for proxy_type, jar_name in (("velocity", "velocity-3.4.0-SNAPSHOT.jar"), ("bungeecord", "BungeeCord.jar")):
        preview = build_launch_preview(
            server_type=proxy_type,
            launch_file=jar_name,
            min_mem="512M",
            max_mem="1G",
            jvm_args="",
        )
        assert "--nogui" not in preview["argv"]
        assert get_required_java("", server_type=proxy_type) == 21

    # 通常 Java サーバー (vanilla / purpur / folia / youer) は従来通り --nogui が付く
    for std_type in ("vanilla", "paper", "purpur", "folia", "youer"):
        preview = build_launch_preview(
            server_type=std_type,
            launch_file="server.jar",
            min_mem="1G",
            max_mem="2G",
            jvm_args="",
        )
        assert "--nogui" in preview["argv"]

    # インポート検出で新規 5 種 JAR 名が自動識別されること
    expected_jars = {
        "purpur": "purpur-1.21.4.jar",
        "folia": "folia-1.21.4-14.jar",
        "velocity": "velocity-3.4.0-SNAPSHOT-458.jar",
        "bungeecord": "BungeeCord.jar",
        "youer": "youer-1.21.1-88.jar",
    }
    for idx, (expected_type, jar_name) in enumerate(expected_jars.items()):
        d = tmp_path / f"detect-{idx}"
        d.mkdir()
        (d / jar_name).write_bytes(b"PK\x03\x04")
        res = minecraft_detect.detect_server(d)
        assert res.server_type == expected_type


def test_papermc_fill_v3_folia_and_velocity_spec():
    """PaperMC Fill v3 API 仕様 (Folia / Velocity / Paper) のテスト"""

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        # Folia: versions が dict 形式
        if url == "https://fill.papermc.io/v3/projects/folia":
            return httpx.Response(
                200,
                json={
                    "project": {"id": "folia"},
                    "versions": {
                        "1.21": ["1.21.4", "1.21.3"],
                        "1.20": ["1.20.6"],
                    },
                },
            )
        # Folia builds: トップレベルが list 形式
        if url == "https://fill.papermc.io/v3/projects/folia/versions/1.21.4/builds":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": 5,
                        "channel": "ALPHA",
                        "downloads": {
                            "server:default": {
                                "name": "folia-1.21.4-5.jar",
                                "url": "https://fill-data.papermc.io/v1/objects/f5/folia-1.21.4-5.jar",
                            }
                        },
                    },
                    {
                        "id": 4,
                        "channel": "STABLE",
                        "downloads": {
                            "server:default": {
                                "name": "folia-1.21.4-4.jar",
                                "url": "https://fill-data.papermc.io/v1/objects/f4/folia-1.21.4-4.jar",
                            }
                        },
                    },
                ],
            )
        # 存在しないバージョンの builds: 404
        if url == "https://fill.papermc.io/v3/projects/folia/versions/26.3/builds":
            return httpx.Response(404)

        # Velocity: versions が list の場合もハンドリングできること
        if url == "https://fill.papermc.io/v3/projects/velocity":
            return httpx.Response(
                200,
                json={
                    "project": {"id": "velocity"},
                    "versions": ["3.4.0-SNAPSHOT", "3.3.0-SNAPSHOT"],
                },
            )
        # Velocity builds: application キーへのフォールバック
        if url == "https://fill.papermc.io/v3/projects/velocity/versions/3.4.0-SNAPSHOT/builds":
            return httpx.Response(
                200,
                json=[
                    {
                        "build": 500,
                        "channel": "STABLE",
                        "downloads": {
                            "application": {
                                "name": "velocity-3.4.0-SNAPSHOT-500.jar",
                                "url": "https://fill-data.papermc.io/v1/objects/v500/velocity-3.4.0-SNAPSHOT-500.jar",
                            }
                        },
                    }
                ],
            )
        return httpx.Response(404)

    async def _run():
        async with _mock_client(handler) as client:
            # 1. Folia versions & builds
            folia_vers = await sd.fetch_folia_versions(client=client)
            folia_builds = await sd.fetch_folia_builds("1.21.4", client=client)
            folia_missing = await sd.fetch_folia_builds("26.3", client=client)
            folia_url = await sd.resolve_download_url("folia", "1.21.4", client=client)

            # 2. Velocity versions & builds
            vel_vers = await sd.fetch_velocity_versions(client=client)
            vel_builds = await sd.fetch_velocity_builds("3.4.0-SNAPSHOT", client=client)
            vel_url = await sd.resolve_download_url("velocity", "3.4.0-SNAPSHOT", client=client)

            return folia_vers, folia_builds, folia_missing, folia_url, vel_vers, vel_builds, vel_url

    f_vers, f_builds, f_missing, f_url, v_vers, v_builds, v_url = asyncio.run(_run())

    # Folia 検証
    assert f_vers == ["1.21.4", "1.21.3", "1.20.6"]
    # STABLE チャンネル優先
    assert f_builds["latest"] == 4
    # 存在しないバージョンは空リストで未処理例外にならない
    assert f_missing == {"builds": [], "latest": None}
    assert f_url == "https://fill-data.papermc.io/v1/objects/f4/folia-1.21.4-4.jar"

    # Velocity 検証
    assert v_vers == ["3.4.0-SNAPSHOT", "3.3.0-SNAPSHOT"]
    assert v_builds["latest"] == 500
    assert v_url == "https://fill-data.papermc.io/v1/objects/v500/velocity-3.4.0-SNAPSHOT-500.jar"


def test_extract_embedded_build_from_jar_ignores_keywords_and_non_numeric():
    # "server", "latest", "release", "installer" はビルド番号として抽出されないこと
    assert sd._extract_embedded_build_from_jar("youer", "26.2", "youer-26.2-server.jar") is None
    assert sd._extract_embedded_build_from_jar("youer", "26.2", "youer-26.2-latest.jar") is None
    assert sd._extract_embedded_build_from_jar("youer", "26.2", "youer-26.2-release.jar") is None
    assert sd._extract_embedded_build_from_jar("youer", "26.2", "youer-26.2-installer.jar") is None
    assert sd._extract_embedded_build_from_jar("youer", "26.2", "youer-26.2-custom.jar") is None
    # Youer の数値ビルド番号は正しく抽出されること
    assert sd._extract_embedded_build_from_jar("youer", "26.2", "youer-26.2-88.jar") == "88"
    assert sd._extract_embedded_build_from_jar("youer", "26.2", "youer-26.2.jar") is None

    # 他のサーバー種別でも予約語がビルド番号として抽出されないこと
    assert sd._extract_embedded_build_from_jar("paper", "1.21.4", "paper-1.21.4-server.jar") is None
    assert sd._extract_embedded_build_from_jar("purpur", "1.21.4", "purpur-1.21.4-server.jar") is None
    assert sd._extract_embedded_build_from_jar("folia", "1.21.4", "folia-1.21.4-server.jar") is None


def test_resolve_youer_url_ignores_server_and_non_numeric_build():
    async def _run():
        url_server = await sd.resolve_download_url("youer", "26.2", build="server")
        url_custom = await sd.resolve_download_url("youer", "26.2", build="custom")
        url_numeric = await sd.resolve_download_url("youer", "26.2", build="88")
        url_none = await sd.resolve_download_url("youer", "26.2")
        return url_server, url_custom, url_numeric, url_none

    u_srv, u_cust, u_num, u_none = asyncio.run(_run())
    assert u_srv == "https://api.mohistmc.com/project/youer/26.2/builds/latest/download"
    assert u_cust == "https://api.mohistmc.com/project/youer/26.2/builds/latest/download"
    assert u_none == "https://api.mohistmc.com/project/youer/26.2/builds/latest/download"
    assert u_num == "https://api.mohistmc.com/project/youer/26.2/builds/88/download"


@pytest.mark.anyio
async def test_proxy_and_aux_server_downloads():
    """
    EN: Verify download URL resolution for Geyser Standalone, BedrockConnect, MCXboxBroadcast, WaterdogPE, and ViaProxy.
    JA: Geyser Standalone, BedrockConnect, MCXboxBroadcast, WaterdogPE, ViaProxy のダウンロード URL 解決を検証する。
    """

    # 1. Geyser Standalone
    def _geyser_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/projects/geyser"):
            return httpx.Response(200, json={"versions": ["2.2.0", "2.2.1"]})
        if "/versions/2.2.1" in url:
            return httpx.Response(200, json={"builds": [100, 101]})
        return httpx.Response(404)

    client_geyser = _mock_client(_geyser_handler)
    g_url = await sd.resolve_download_url("geyser_standalone", "2.2.1", build="101", client=client_geyser)
    assert g_url == "https://download.geysermc.org/v2/projects/geyser/versions/2.2.1/builds/101/downloads/standalone"

    # 2. GitHub Releases ベース (BedrockConnect, MCXboxBroadcast, WaterdogPE, ViaProxy)
    def _github_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "Pugmatt/BedrockConnect" in url:
            return httpx.Response(
                200,
                json=[
                    {
                        "tag_name": "1.72.1",
                        "assets": [
                            {
                                "name": "BedrockConnect-1.0-SNAPSHOT.jar",
                                "browser_download_url": "https://github.com/Pugmatt/BedrockConnect/releases/download/1.72.1/BedrockConnect-1.0-SNAPSHOT.jar",
                            }
                        ],
                    }
                ],
            )
        if "rtm516/MCXboxBroadcast" in url:
            return httpx.Response(
                200,
                json=[
                    {
                        "tag_name": "162",
                        "assets": [
                            {
                                "name": "MCXboxBroadcastExtension.jar",
                                "browser_download_url": "https://example.com/ext.jar",
                            },
                            {
                                "name": "MCXboxBroadcastStandalone.jar",
                                "browser_download_url": "https://github.com/rtm516/MCXboxBroadcast/releases/download/162/MCXboxBroadcastStandalone.jar",
                            },
                        ],
                    }
                ],
            )
        if "WaterdogPE/WaterdogPE" in url:
            return httpx.Response(
                200,
                json=[
                    {
                        "tag_name": "v2.0.3",
                        "assets": [
                            {
                                "name": "Waterdog.jar",
                                "browser_download_url": "https://github.com/WaterdogPE/WaterdogPE/releases/download/v2.0.3/Waterdog.jar",
                            }
                        ],
                    }
                ],
            )
        if "ViaVersion/ViaProxy" in url:
            return httpx.Response(
                200,
                json=[
                    {
                        "tag_name": "v3.4.14",
                        "assets": [
                            {
                                "name": "ViaProxy-3.4.14+java8.jar",
                                "browser_download_url": "https://example.com/java8.jar",
                            },
                            {
                                "name": "ViaProxy-3.4.14.jar",
                                "browser_download_url": "https://github.com/ViaVersion/ViaProxy/releases/download/v3.4.14/ViaProxy-3.4.14.jar",
                            },
                        ],
                    }
                ],
            )
        return httpx.Response(404)

    client_gh = _mock_client(_github_handler)

    bc_url = await sd.resolve_download_url("bedrock_connect", "1.72.1", client=client_gh)
    assert (
        bc_url == "https://github.com/Pugmatt/BedrockConnect/releases/download/1.72.1/BedrockConnect-1.0-SNAPSHOT.jar"
    )

    mcb_url = await sd.resolve_download_url("mc_xbox_broadcast", "162", client=client_gh)
    assert mcb_url == "https://github.com/rtm516/MCXboxBroadcast/releases/download/162/MCXboxBroadcastStandalone.jar"

    wd_url = await sd.resolve_download_url("waterdogpe", "v2.0.3", client=client_gh)
    assert wd_url == "https://github.com/WaterdogPE/WaterdogPE/releases/download/v2.0.3/Waterdog.jar"

    vp_url = await sd.resolve_download_url("viaproxy", "v3.4.14", client=client_gh)
    assert vp_url == "https://github.com/ViaVersion/ViaProxy/releases/download/v3.4.14/ViaProxy-3.4.14.jar"
