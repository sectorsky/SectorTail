# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Regression tests for Bedrock official download links API, preview/manual URL upgrades,
    config preservation and binary rollback, cross-core build naming, and conflict checks.
JA: Bedrock 公式リンク API、プレビュー／手動 URL アップグレード、既存設定保護・バイナリロールバック、
    Geyser ビルド名維持、および稼働中／ダウンロード競合ガードを検証する回帰テスト。
"""

from __future__ import annotations

import io
import os
import platform
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import database as db_mod
import httpx
import pytest
from models import Base, MinecraftServer
from routers.servers import _server_to_dict
from services import server_download as sd
from services import server_download_jobs as sd_jobs
from services import server_upgrade as su
from services.minecraft import MinecraftManager
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


def _make_mock_client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def _make_bedrock_zip(dest: Path, *, exe_bytes: bytes = b"new-bedrock-bin") -> None:
    bin_name = "bedrock_server.exe" if platform.system().lower() == "windows" else "bedrock_server"
    with zipfile.ZipFile(dest, "w") as zf:
        zf.writestr(bin_name, exe_bytes)
        zf.writestr("server.properties", "server-name=Default\ngamemode=survival\ndifficulty=easy\n")
        zf.writestr("allowlist.json", "[]")
        zf.writestr("permissions.json", "[]")


@pytest.mark.asyncio
async def test_bedrock_official_api_primary_and_oss_fallback(caplog):
    """
    EN: Verify Mojang official download links API is queried first for stable/preview and falls back cleanly.
    JA: Mojang 公式リンク API が安定版／プレビュー版で優先参照され、障害時のみ Bedrock-OSS へフォールバックすることを検証する。
    """
    official_payload = {
        "result": {
            "links": [
                {
                    "downloadType": "serverBedrockLinux",
                    "downloadUrl": "https://www.minecraft.net/bedrockdedicatedserver/bin-linux/bedrock-server-1.26.71.1.zip",
                },
                {
                    "downloadType": "serverBedrockWindows",
                    "downloadUrl": "https://www.minecraft.net/bedrockdedicatedserver/bin-win/bedrock-server-1.26.71.1.zip",
                },
                {
                    "downloadType": "serverBedrockPreviewLinux",
                    "downloadUrl": "https://www.minecraft.net/bedrockdedicatedserver/bin-linux-preview/bedrock-server-1.27.0.22.zip",
                },
                {
                    "downloadType": "serverBedrockPreviewWindows",
                    "downloadUrl": "https://www.minecraft.net/bedrockdedicatedserver/bin-win-preview/bedrock-server-1.27.0.22.zip",
                },
            ]
        }
    }

    def official_handler(req: httpx.Request) -> httpx.Response:
        if str(req.url) == sd.MOJANG_BEDROCK_LINKS_URL:
            return httpx.Response(200, json=official_payload)
        return httpx.Response(404)

    async with _make_mock_client(official_handler) as client:
        stable_linux = await sd.fetch_bedrock_release_info(client, channel="stable", os_name="linux")
        preview_linux = await sd.fetch_bedrock_release_info(client, channel="preview", os_name="linux")
        preview_win = await sd.fetch_bedrock_release_info(client, channel="preview", os_name="windows")
        resolved_preview = await sd.resolve_download_url("bedrock", "", bedrock_channel="preview", client=client)

    assert stable_linux is not None and stable_linux["source"] == "mojang" and stable_linux["version"] == "1.26.71.1"
    assert preview_linux is not None and preview_linux["version"] == "1.27.0.22"
    assert preview_win is not None and "bin-win-preview" in preview_win["download_url"]
    assert "bedrock-server-1.27.0.22.zip" in resolved_preview

    # EN: Non-4-segment Java CalVer string logs a warning and falls back to the selected channel's latest release.
    # JA: Java 版年号形式などの非 4 セグメント文字列は警告ログを記録し、選択チャンネルの最新版へ安全にフォールバックする。
    caplog.clear()
    async with _make_mock_client(official_handler) as client:
        fallback_stable = await sd.resolve_download_url("bedrock", "26.4.1", bedrock_channel="stable", client=client)
        fallback_preview = await sd.resolve_download_url("bedrock", "26.4.1", bedrock_channel="preview", client=client)
        explicit_url = await sd.resolve_download_url("bedrock", "1.26.70.3", bedrock_channel="stable", client=client)
        with pytest.raises(sd.InvalidDownloadRequestError):
            await sd.resolve_download_url("bedrock", "", bedrock_manual_url="http://127.0.0.1/bds.zip", client=client)

    assert "bedrock-server-1.26.71.1.zip" in fallback_stable
    assert "bedrock-server-1.27.0.22.zip" in fallback_preview
    assert "bedrock-server-1.26.70.3.zip" in explicit_url
    assert any("non-4-segment" in rec.getMessage() for rec in caplog.records)

    # EN: Fallback to Bedrock-OSS when Mojang official API fails.
    # JA: Mojang 公式 API が 503 の場合に Bedrock-OSS へフォールバックすることを確認する。
    def fallback_handler(req: httpx.Request) -> httpx.Response:
        if str(req.url) == sd.MOJANG_BEDROCK_LINKS_URL:
            return httpx.Response(503)
        if str(req.url) == sd.BEDROCK_OSS_VERSIONS_URL:
            return httpx.Response(
                200,
                json={
                    "linux": {"stable": "1.26.70.3", "preview": "1.27.0.20"},
                    "windows": {"stable": "1.26.70.3", "preview": "1.27.0.20"},
                },
            )
        return httpx.Response(404)

    async with _make_mock_client(fallback_handler) as client:
        fb = await sd.fetch_bedrock_release_info(client, channel="stable", os_name="linux")
        fb_prev = await sd.fetch_bedrock_release_info(client, channel="preview", os_name="linux")
    assert fb is not None and fb["source"] == "bedrock_oss" and fb["version"] == "1.26.70.3"
    assert fb_prev is not None and fb_prev["source"] == "bedrock_oss" and "bin-linux-preview" in fb_prev["download_url"]


@pytest.mark.asyncio
async def test_bedrock_upgrade_preserves_configs_clears_stale_url_and_rolls_back(tmp_path: Path, monkeypatch):
    """
    EN: Verify Bedrock in-place upgrade backs up executable, preserves user configs, clears stale manual URL,
        syncs resolved version, and rolls back binary + configs when download fails.
    JA: Bedrock 更新時の実行バイナリ退避、ユーザー設定保護、古い手動 URL 除去、解決済み版数同期、
        および失敗時のバイナリ・設定ロールバックを検証する。
    """
    srv_dir = tmp_path / "bds"
    srv_dir.mkdir()
    bin_name = "bedrock_server.exe" if platform.system().lower() == "windows" else "bedrock_server"
    bin_path = srv_dir / bin_name
    bin_path.write_bytes(b"old-bds-binary")
    (srv_dir / "server.properties").write_text("server-name=Custom\ngamemode=creative\ndifficulty=hard\n", encoding="utf-8")
    (srv_dir / "allowlist.json").write_text('[{"name":"Alice"}]', encoding="utf-8")
    (srv_dir / "permissions.json").write_text('[{"permission":"operator","xuid":"123"}]', encoding="utf-8")

    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr(bin_name, b"new-bds-binary")
        zf.writestr("server.properties", "server-name=Default\ngamemode=survival\ndifficulty=easy\n")
        zf.writestr("allowlist.json", "[]")
        zf.writestr("permissions.json", "[]")
    zip_bytes = zip_buf.getvalue()

    async def _fake_stream(*, dest_path, urls, **_kwargs):
        Path(dest_path).write_bytes(zip_bytes)
        return urls[0], {}, len(zip_bytes)

    async def _fake_resolve(server_type, version="", **kwargs):
        assert server_type == "bedrock"
        assert kwargs.get("bedrock_manual_url") is None
        assert kwargs.get("bedrock_channel") == "preview"
        return "https://www.minecraft.net/bedrockdedicatedserver/bin-linux-preview/bedrock-server-1.27.0.22.zip"

    monkeypatch.setattr(sd, "stream_url_to_file_with_resilience", _fake_stream)
    monkeypatch.setattr(sd, "resolve_download_url", _fake_resolve)
    monkeypatch.setattr(sd, "is_termux", lambda: False)

    srv = SimpleNamespace(
        id="br-upg-1",
        name="bds1",
        display_name="BDS 1",
        server_type="bedrock",
        mc_version="1.26.70.1",
        port=19132,
        port_secondary=19133,
        jar_file="",
        launch_file=bin_name,
        jvm_args="bedrock_manual_url=https://example.com/old.zip",
        directory=str(srv_dir),
        status="stopped",
    )

    res = await su.upgrade_server_version(
        srv,
        target_version="",
        target_type="bedrock",
        bedrock_manual_url="",
        bedrock_channel="preview",
    )
    assert res["new_version"] == "1.27.0.22"
    assert srv.mc_version == "1.27.0.22"
    assert "bedrock_manual_url=" not in srv.jvm_args
    assert "bedrock_channel=preview" in srv.jvm_args
    assert bin_path.read_bytes() == b"new-bds-binary"
    assert (srv_dir / f"{bin_name}.bak").read_bytes() == b"old-bds-binary"
    assert "gamemode=creative" in (srv_dir / "server.properties").read_text(encoding="utf-8")
    assert "difficulty=hard" in (srv_dir / "server.properties").read_text(encoding="utf-8")
    assert "Alice" in (srv_dir / "allowlist.json").read_text(encoding="utf-8")
    assert "operator" in (srv_dir / "permissions.json").read_text(encoding="utf-8")

    # EN: HTTP failure during subsequent upgrade must roll back executable, configs, and surface HTTP status.
    # JA: 後続更新での HTTP 失敗時にバイナリ・設定・jvm_args を巻き戻し、HTTP ステータスを含むエラーを送出する。
    async def _fail_download(*_args, **_kwargs):
        req = httpx.Request("GET", "https://example.com/bds.zip")
        resp = httpx.Response(404, request=req)
        raise httpx.HTTPStatusError("Not Found", request=req, response=resp)

    monkeypatch.setattr(su, "_download_jar_for_server", _fail_download)
    with pytest.raises(RuntimeError, match="HTTP 404"):
        await su.upgrade_server_version(
            srv,
            target_version="1.27.0.25",
            target_type="bedrock",
            bedrock_channel="stable",
        )
    assert srv.mc_version == "1.27.0.22"
    assert srv.jvm_args == "bedrock_channel=preview"
    assert bin_path.read_bytes() == b"new-bds-binary"


@pytest.mark.asyncio
async def test_geyser_build_naming_and_upgrade_conflict_guards(tmp_path: Path, monkeypatch):
    """
    EN: Verify geyser_standalone keeps target_build in jar_file and upgrades reject live process or active download.
    JA: geyser_standalone の target_build ファイル名維持、および稼働中プロセス・DL 実行中との競合拒否を検証する。
    """
    srv_dir = tmp_path / "geyser"
    srv_dir.mkdir()
    srv = SimpleNamespace(
        id="gy-1",
        name="geyser1",
        server_type="geyser_standalone",
        mc_version="2.6.0",
        jar_file="Geyser-Standalone-2.6.0-100.jar",
        launch_file="Geyser-Standalone-2.6.0-100.jar",
        directory=str(srv_dir),
        status="stopped",
    )
    res = await su.upgrade_server_version(
        srv,
        target_version="2.6.1",
        target_type="geyser_standalone",
        target_build="105",
        download_now=False,
    )
    assert res["jar_file"] == "Geyser-Standalone-2.6.1-105.jar"
    assert srv.jar_file == "Geyser-Standalone-2.6.1-105.jar"

    # Active in-memory process blocks upgrade even if DB status says stopped.
    fake_proc = SimpleNamespace(status="running")
    MinecraftManager._processes["gy-1"] = fake_proc
    try:
        with pytest.raises(ValueError, match="Cannot upgrade server while running"):
            await su.upgrade_server_version(srv, target_version="2.6.2", download_now=False)
    finally:
        MinecraftManager._processes.pop("gy-1", None)

    # Active download blocks upgrade cleanly with i18n key.
    monkeypatch.setattr(sd_jobs, "is_server_download_running", lambda sid: sid == "gy-1")
    with pytest.raises(ValueError, match="error_download_in_progress"):
        await su.upgrade_server_version(srv, target_version="2.6.2", download_now=False)
    assert os.path.isdir(srv_dir)
    assert AsyncMock is not None


@pytest.mark.asyncio
async def test_bedrock_upgrade_normalizes_stale_java_version_and_create_persists_db_version(tmp_path: Path, monkeypatch):
    """
    EN: Verify Bedrock upgrades normalize non-4-segment targets, creation persists resolved mc_version to SQLite,
        and _server_to_dict falls back to valid 4-segment mc_version when .bedrock_version is missing.
    JA: Bedrock 更新での非 4 セグメント正規化、新規作成時の SQLite mc_version 永続化、
        および .bedrock_version 不在時の _server_to_dict フォールバックを検証する。
    """
    srv_dir = tmp_path / "bds_create"
    srv_dir.mkdir()
    bin_name = "bedrock_server.exe" if platform.system().lower() == "windows" else "bedrock_server"
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr(bin_name, b"bds-126711")
        zf.writestr("server.properties", "server-name=Default\ngamemode=survival\n")
    zip_bytes = zip_buf.getvalue()

    async def _fake_stream(*, dest_path, urls, **_kwargs):
        Path(dest_path).write_bytes(zip_bytes)
        return urls[0], {}, len(zip_bytes)

    async def _fake_resolve(server_type, version="", **kwargs):
        assert server_type == "bedrock"
        assert sd.normalize_bedrock_version(version) == ""
        return "https://www.minecraft.net/bedrockdedicatedserver/bin-linux/bedrock-server-1.26.71.1.zip"

    monkeypatch.setattr(sd, "stream_url_to_file_with_resilience", _fake_stream)
    monkeypatch.setattr(sd, "resolve_download_url", _fake_resolve)
    monkeypatch.setattr(sd, "is_termux", lambda: False)

    eng = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'bedrock_persist.db'}")
    session_factory = async_sessionmaker(eng, expire_on_commit=False)
    monkeypatch.setattr(db_mod, "AsyncSessionLocal", session_factory)
    try:
        async with eng.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            db_srv = MinecraftServer(
                id="br-db-1",
                name="bds-db",
                display_name="BDS DB",
                server_type="bedrock",
                mc_version="",
                port=19132,
                port_secondary=19133,
                jar_file="",
                launch_file=bin_name,
                directory=str(srv_dir),
                status="stopped",
            )
            session.add(db_srv)
            await session.commit()

        # EN: Simulate creation download where mc_version begins empty and must be written back to SQLite.
        # JA: mc_version が空文字の新規作成ダウンロード後に SQLite へ解決済み版数が書き戻されることを確認する。
        ok = await sd._download_jar_for_server(db_srv)
        assert ok is True
        assert (srv_dir / ".bedrock_version").read_text(encoding="utf-8").strip() == "1.26.71.1"
        async with session_factory() as session:
            reloaded = (await session.execute(select(MinecraftServer).where(MinecraftServer.id == "br-db-1"))).scalar_one()
            assert reloaded.mc_version == "1.26.71.1"

        # EN: Verify _server_to_dict falls back to valid 4-segment mc_version if .bedrock_version is missing.
        # JA: .bedrock_version ファイル欠損時でも正規 4 セグメントの mc_version を bedrock_version として返すことを確認する。
        (srv_dir / ".bedrock_version").unlink()
        dto = _server_to_dict(reloaded)
        assert dto["bedrock_version"] == "1.26.71.1"

        # EN: Verify upgrade_server_version normalizes stale Java CalVer target strings safely.
        # JA: アップグレード処理に Java 版年号形式文字列が渡っても安全に正規化されて最新版が導入されることを確認する。
        res = await su.upgrade_server_version(
            reloaded,
            target_version="26.4.1",
            target_type="bedrock",
            bedrock_channel="stable",
        )
        assert res["new_version"] == "1.26.71.1"
        assert reloaded.mc_version == "1.26.71.1"
    finally:
        await eng.dispose()
