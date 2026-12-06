# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit and API integration tests for Hangar, SpigotMC catalog adapters, provenance updates, and SSRF guards.
JA: Hangar・SpigotMC カタログアダプタ、導入由来更新確認、および SSRF ガードの単体・統合テスト。
"""

from __future__ import annotations

import base64

import httpx
import pytest
from models import MinecraftServer
from services import catalog_providers, mod_download_guard


class _FakeResponse:
    """
    EN: Minimal mock HTTP response supporting status codes and JSON payloads for catalog tests.
    JA: カタログテスト向けにステータスコードと JSON レスポンスを提供する軽量モック応答。
    """

    def __init__(self, payload: object, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code
        self.headers: dict[str, str] = {"X-Page-Count": "1"}

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("upstream error", request=httpx.Request("GET", "https://example.test"), response=None)

    def json(self) -> object:
        return self._payload


class _FakeCatalogClient:
    """
    EN: AsyncClient replacement routing Hangar and Spiget URLs to deterministic fixture payloads.
    JA: Hangar および Spiget のリクエストを決定的フィクスチャへ振り分けるモック非同期 HTTP クライアント。
    """

    async def __aenter__(self) -> _FakeCatalogClient:
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    async def get(self, url: str, params=None, headers=None) -> _FakeResponse:
        if url.endswith("/api/v1/projects"):
            return _FakeResponse(
                {
                    "pagination": {"count": 1},
                    "result": [
                        {
                            "name": "LuckPerms",
                            "namespace": {"owner": "Luck", "slug": "LuckPerms"},
                            "description": "Permissions plugin",
                            "stats": {"downloads": 500000},
                            "avatarUrl": "/avatar/lp.png",
                        }
                    ],
                }
            )
        if url.endswith("/api/v1/projects/LuckPerms/versions"):
            return _FakeResponse(
                {
                    "result": [
                        {
                            "id": 901,
                            "name": "5.4.145",
                            "stats": {"downloads": 12000},
                            "createdAt": "2026-01-10T00:00:00Z",
                            "downloads": {
                                "PAPER": {
                                    "downloadUrl": "https://hangarcdn.papermc.io/plugins/Luck/LuckPerms/versions/5.4.145/PAPER/LuckPerms.jar",
                                    "fileInfo": {"name": "LuckPerms-Bukkit-5.4.145.jar", "sizeBytes": 12345},
                                }
                            },
                            "pluginDependencies": {"PAPER": [{"name": "Vault", "required": True}]},
                            "platformDependencies": {"PAPER": ["1.21.1"]},
                        }
                    ]
                }
            )
        if url.endswith("/api/v1/projects/LuckPerms"):
            return _FakeResponse(
                {
                    "name": "LuckPerms",
                    "namespace": {"owner": "Luck", "slug": "LuckPerms"},
                    "description": "Permissions plugin",
                    "mainPageContent": "# LuckPerms",
                    "stats": {"downloads": 500000},
                    "avatarUrl": "/avatar/lp.png",
                }
            )
        if url.endswith("/api/v1/projects/Vault/versions"):
            return _FakeResponse(
                {
                    "result": [
                        {
                            "id": 222,
                            "name": "1.7.3",
                            "stats": {"downloads": 9000},
                            "downloads": {
                                "PAPER": {
                                    "downloadUrl": "https://hangarcdn.papermc.io/plugins/Vault/Vault/1.7.3/PAPER/Vault.jar",
                                    "fileInfo": {"name": "Vault-1.7.3.jar", "sizeBytes": 5432},
                                }
                            },
                            "pluginDependencies": {},
                            "platformDependencies": {"PAPER": ["1.21.1"]},
                        }
                    ]
                }
            )
        if url.endswith("/api/v1/projects/Vault"):
            return _FakeResponse(
                {
                    "name": "Vault",
                    "namespace": {"owner": "MilkBowl", "slug": "Vault"},
                    "description": "Economy API",
                    "stats": {"downloads": 9000},
                }
            )
        if "/v2/search/resources/" in url:
            return _FakeResponse(
                [
                    {
                        "id": 12345,
                        "name": "FreePlugin",
                        "tag": "Free direct plugin",
                        "author": {"id": 1, "name": "DevOne"},
                        "downloads": 4200,
                        "premium": False,
                        "external": False,
                        "file": {"type": ".jar"},
                        "testedVersions": ["1.21"],
                    },
                    {
                        "id": 67890,
                        "name": "PaidExtPlugin",
                        "tag": "Premium resource",
                        "author": {"id": 2, "name": "DevTwo"},
                        "downloads": 900,
                        "premium": True,
                        "external": True,
                        "file": {"type": "external", "externalUrl": "https://example.org/buy"},
                        "testedVersions": ["1.21"],
                    },
                ]
            )
        if url.endswith("/v2/resources/12345"):
            encoded = base64.b64encode(b"<p>Free details</p>").decode("ascii")
            return _FakeResponse(
                {
                    "id": 12345,
                    "name": "FreePlugin",
                    "tag": "Free direct plugin",
                    "description": encoded,
                    "author": {"id": 1, "name": "DevOne"},
                    "downloads": 4200,
                    "premium": False,
                    "external": False,
                    "file": {"type": ".jar"},
                    "testedVersions": ["1.21"],
                }
            )
        if url.endswith("/v2/resources/12345/versions"):
            return _FakeResponse([{"id": 555, "name": "2.1.0", "downloads": 400}])
        if url.endswith("/v2/resources/67890"):
            return _FakeResponse(
                {
                    "id": 67890,
                    "name": "PaidExtPlugin",
                    "tag": "Premium external resource",
                    "description": "",
                    "author": {"id": 2, "name": "DevTwo"},
                    "downloads": 900,
                    "premium": True,
                    "external": True,
                    "file": {"type": "external", "externalUrl": "https://example.org/buy"},
                    "testedVersions": ["1.21"],
                }
            )
        if url.endswith("/v2/resources/67890/versions"):
            return _FakeResponse([{"id": 777, "name": "3.0.0", "downloads": 100}])
        return _FakeResponse({}, status_code=404)


@pytest.mark.asyncio
async def test_hangar_search_details_deps_and_updates(
    async_client: httpx.AsyncClient, db_session, admin_user, admin_token, tmp_path, monkeypatch
):
    server_dir = tmp_path / "paper_srv"
    (server_dir / "plugins").mkdir(parents=True)
    server = MinecraftServer(
        id="hangar-srv",
        name="Paper Server",
        directory=str(server_dir),
        server_type="paper",
        mc_version="1.21.1",
    )
    db_session.add(server)
    await db_session.commit()

    monkeypatch.setattr(catalog_providers.httpx, "AsyncClient", lambda **kwargs: _FakeCatalogClient())
    headers = {"Authorization": f"Bearer {admin_token}"}

    # EN: Verify Hangar search normalizes results and avatar URL.
    # JA: Hangar 検索結果とアバター URL の正規化を検証する。
    s_resp = await async_client.get(
        "/api/servers/hangar-srv/mods/search",
        params={"query": "luckperms", "provider": "hangar"},
        headers=headers,
    )
    assert s_resp.status_code == 200
    s_data = s_resp.json()
    assert s_data["hits"][0]["id"] == "LuckPerms"
    assert s_data["hits"][0]["provider"] == "hangar"
    assert s_data["hits"][0]["icon_url"] == "https://hangar.papermc.io/avatar/lp.png"

    # EN: Verify Hangar detail retrieval and dependency resolution.
    # JA: Hangar 詳細取得および依存プラグイン解決を検証する。
    d_resp = await async_client.get(
        "/api/servers/hangar-srv/mods/search/hangar/LuckPerms",
        headers=headers,
    )
    assert d_resp.status_code == 200
    d_data = d_resp.json()
    assert d_data["versions"][0]["files"][0]["url"].startswith("https://hangarcdn.papermc.io/")

    dep_resp = await async_client.post(
        "/api/servers/hangar-srv/mods/resolve_dependencies",
        json={"provider": "hangar", "dependencies": d_data["versions"][0]["dependencies"]},
        headers=headers,
    )
    assert dep_resp.status_code == 200
    assert dep_resp.json()["resolved"][0]["project_id"] == "Vault"

    # EN: Record old Hangar provenance and verify catalog update detection flags the newer version.
    # JA: 旧バージョンの Hangar 由来メタデータを記録し、更新チェックで新バージョンが検出されることを確認する。
    monkeypatch.setattr(catalog_providers.settings, "DATA_DIR", str(tmp_path / "data"))
    (server_dir / "plugins" / "LuckPerms-Bukkit-5.4.0.jar").write_bytes(b"old-jar")
    catalog_providers.record_artifact_provenance(
        "hangar-srv",
        "LuckPerms-Bukkit-5.4.0.jar",
        provider="hangar",
        project_id="LuckPerms",
        version_id="800",
        version_number="5.4.0",
    )
    updates = await catalog_providers.check_catalog_updates(server, ["LuckPerms-Bukkit-5.4.0.jar"])
    assert updates["LuckPerms-Bukkit-5.4.0.jar"]["status"] == "update_available"
    assert updates["LuckPerms-Bukkit-5.4.0.jar"]["version"] == "5.4.145"


@pytest.mark.asyncio
async def test_spigotmc_free_and_paid_external_guards(
    async_client: httpx.AsyncClient, db_session, admin_user, admin_token, tmp_path, monkeypatch
):
    server_dir = tmp_path / "spigot_srv"
    (server_dir / "plugins").mkdir(parents=True)
    server = MinecraftServer(
        id="spigot-srv",
        name="Paper Spigot Test",
        directory=str(server_dir),
        server_type="paper",
        mc_version="1.21.1",
    )
    db_session.add(server)
    await db_session.commit()

    monkeypatch.setattr(catalog_providers.httpx, "AsyncClient", lambda **kwargs: _FakeCatalogClient())
    headers = {"Authorization": f"Bearer {admin_token}"}

    # EN: Confirm search distinguishes free Spigot-hosted plugins from premium/external plugins.
    # JA: 検索結果が無料 Spigot 直接配布と有料/外部配布プラグインを明確に区別することを確認する。
    s_resp = await async_client.get(
        "/api/servers/spigot-srv/mods/search",
        params={"query": "plugin", "provider": "spigotmc"},
        headers=headers,
    )
    assert s_resp.status_code == 200
    hits = {h["id"]: h for h in s_resp.json()["hits"]}
    assert hits["12345"]["external_only"] is False
    assert hits["67890"]["external_only"] is True
    assert hits["67890"]["premium"] is True

    # EN: Free plugin details yield Spiget CDN download URL, whereas paid external plugin yields None + official page.
    # JA: 無料リソース詳細では直接 DL URL が返り、有料外部リソースでは URL なしで公式リンクのみ返る。
    free_detail = (await async_client.get("/api/servers/spigot-srv/mods/search/spigotmc/12345", headers=headers)).json()
    assert free_detail["external_only"] is False
    assert free_detail["versions"][0]["files"][0]["url"] == "https://api.spiget.org/v2/resources/12345/versions/555/download"

    paid_detail = (await async_client.get("/api/servers/spigot-srv/mods/search/spigotmc/67890", headers=headers)).json()
    assert paid_detail["external_only"] is True
    assert paid_detail["website_url"] == "https://www.spigotmc.org/resources/67890/"
    assert paid_detail["versions"][0]["files"][0]["url"] is None

    # EN: Direct install attempts flagged external_only must be refused cleanly without touching external sites.
    # JA: external_only 指定の直接インストール要求は外部サイトへ接続せず HTTP 400 で拒否する。
    bad_install = await async_client.post(
        "/api/servers/spigot-srv/mods/install",
        json={
            "provider": "spigotmc",
            "external_only": True,
            "file_url": "https://www.spigotmc.org/resources/67890/",
            "filename": "PaidExtPlugin.jar",
        },
        headers=headers,
    )
    assert bad_install.status_code == 400
    assert bad_install.json()["detail"] == "i18n:api.mods.external_download_unsupported"


@pytest.mark.asyncio
async def test_catalog_cdn_ssrf_allowlist_and_blocks(monkeypatch):
    async def _public_ips(host: str) -> list[str]:
        return ["93.184.216.34"]

    async def _loopback_ips(host: str) -> list[str]:
        return ["127.0.0.1"]

    monkeypatch.setattr(mod_download_guard, "resolve_host_ips", _public_ips)

    assert mod_download_guard.is_trusted_mod_host("hangar.papermc.io") is True
    assert mod_download_guard.is_trusted_mod_host("hangarcdn.papermc.io") is True
    assert mod_download_guard.is_trusted_mod_host("api.spiget.org") is True
    assert mod_download_guard.is_trusted_mod_host("cdn.spiget.org") is True

    ok_url = await mod_download_guard.validate_mod_download_url(
        "https://hangarcdn.papermc.io/plugins/Luck/LuckPerms/LuckPerms.jar",
        resolve_dns=True,
    )
    assert ok_url.startswith("https://hangarcdn.papermc.io/")

    with pytest.raises(ValueError, match="invalid_download_url"):
        await mod_download_guard.validate_mod_download_url(
            "https://untrusted.example.com/plugin.jar",
            resolve_dns=True,
        )

    monkeypatch.setattr(mod_download_guard, "resolve_host_ips", _loopback_ips)
    with pytest.raises(ValueError, match="invalid_download_url"):
        await mod_download_guard.validate_mod_download_url(
            "https://api.spiget.org/v2/resources/12345/download",
            resolve_dns=True,
        )
