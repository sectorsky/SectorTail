# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit and API integration tests for tunnel binaries, SHA-256 checks, ReauthDep, secret masking, and diagnostics.
JA: トンネルバイナリ導入・SHA-256 検証・再認証強制・シークレットマスク・環境診断に関する単体・統合テスト。
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest
from core.security import create_access_token
from httpx import AsyncClient
from models import MinecraftServer
from services import port_mapping_manager, tunnel_binary_service, tunnel_manager, update_archive, upnp_service
from services.mfa_service import REAUTH_SCOPE


def test_update_whitelist_protects_tunnel_directory():
    assert update_archive.is_protected_rel_path("data/tunnels/bin/playit") is True
    assert update_archive.is_protected_rel_path("data/tunnels/runtime/tunnel-1-frpc.toml") is True


@pytest.mark.asyncio
async def test_binary_sha256_verification_rejects_mismatch_and_installs_valid(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(tunnel_binary_service.settings, "DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(
        tunnel_binary_service,
        "detect_platform_info",
        lambda: {"os": "linux", "arch": "amd64", "is_termux": False, "is_container": False},
    )

    good_bytes = b"#!/bin/sh\necho playit\n"
    good_sha = hashlib.sha256(good_bytes).hexdigest()
    bad_sha = "0" * 64

    def _mock_client_factory(digest_hex: str):
        class _Resp:
            def __init__(self, data: object):
                self._data = data

            def raise_for_status(self) -> None:
                return None

            def json(self) -> object:
                return self._data

        class _Client:
            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return None

            async def get(self, url: str, headers=None):
                return _Resp(
                    {
                        "assets": [
                            {
                                "name": "playit-linux-amd64",
                                "browser_download_url": "https://github.com/playit-cloud/playit-agent/releases/download/v1.0/playit-linux-amd64",
                                "digest": f"sha256:{digest_hex}",
                            }
                        ]
                    }
                )

        return _Client()

    async def _fake_validate(url: str, *, resolve_dns: bool = True) -> str:
        return url

    async def _fake_stream(url: str, dest: Path, *, max_bytes: int, client_factory=None) -> int:
        dest.write_bytes(good_bytes)
        return len(good_bytes)

    monkeypatch.setattr(tunnel_binary_service, "validate_mod_download_url", _fake_validate)
    monkeypatch.setattr(tunnel_binary_service, "stream_mod_download", _fake_stream)

    with pytest.raises(ValueError, match="binary_checksum_mismatch"):
        await tunnel_binary_service.install_provider_binary(
            "playit",
            client_factory=lambda **kw: _mock_client_factory(bad_sha),
        )
    assert not (tmp_path / "data" / "tunnels" / "bin" / "playit").exists()

    res = await tunnel_binary_service.install_provider_binary(
        "playit",
        client_factory=lambda **kw: _mock_client_factory(good_sha),
    )
    assert res["installed"] is True
    assert res["source"] == "managed"
    assert Path(res["path"]).is_file()


@pytest.mark.asyncio
async def test_tunnel_api_reauth_secret_masking_and_injection_guard(
    async_client: AsyncClient, db_session, admin_user, admin_token, tmp_path: Path, monkeypatch
):
    monkeypatch.setattr(tunnel_binary_service.settings, "DATA_DIR", str(tmp_path / "data"))
    srv = MinecraftServer(
        id="tun-srv-1",
        name="Tunnel Java",
        directory=str(tmp_path / "srv"),
        server_type="vanilla",
        mc_version="1.21.1",
        port=25565,
    )
    db_session.add(srv)
    await db_session.commit()

    auth_headers = {"Authorization": f"Bearer {admin_token}"}
    reauth_tok = create_access_token({"sub": admin_user.username, "role": "admin", "scope": REAUTH_SCOPE})
    reauth_headers = {**auth_headers, "X-Reauth-Token": reauth_tok}

    # EN: Privileged network mutations without X-Reauth-Token must fail with HTTP 403.
    # JA: X-Reauth-Token なしの特権ネットワーク変更操作が HTTP 403 で拒否されることを確認する。
    no_reauth = await async_client.put(
        "/api/network/settings",
        json={"panel_upnp_enabled": False, "lease_seconds": 3600},
        headers=auth_headers,
    )
    assert no_reauth.status_code == 403
    assert "reauth_required" in no_reauth.json()["detail"]

    # EN: Reject newline/control injection inside tunnel config fields.
    # JA: トンネル設定項目への改行・制御文字インジェクションを HTTP 400 で拒否する。
    bad_tun = await async_client.post(
        "/api/network/tunnels",
        json={
            "name": "BadFRP",
            "provider": "frpc",
            "target_type": "server",
            "server_id": "tun-srv-1",
            "protocol": "tcp",
            "local_port": 25565,
            "config": {"server_addr": "frp.example.com\nadmin = true", "server_port": 7000, "remote_port": 25565},
        },
        headers=reauth_headers,
    )
    assert bad_tun.status_code == 400

    # EN: Create valid FRP tunnel with secret token and verify GET response masks raw secret.
    # JA: 正常な FRP トンネル作成時にシークレットが暗号化され、一覧レスポンスでは生値が出力されないことを確認する。
    created = await async_client.post(
        "/api/network/tunnels",
        json={
            "name": "MyFRP",
            "provider": "frpc",
            "target_type": "server",
            "server_id": "tun-srv-1",
            "protocol": "tcp",
            "local_port": 25565,
            "config": {
                "server_addr": "frp.example.com",
                "server_port": 7000,
                "remote_port": 25565,
                "auth_token": "super-secret-frp-token",
            },
        },
        headers=reauth_headers,
    )
    assert created.status_code == 201
    ep = created.json()
    assert ep["has_secret"] is True
    assert "auth_token" not in ep["config_summary"]
    assert "super-secret-frp-token" not in created.text

    listed = await async_client.get("/api/network/tunnels", headers=auth_headers)
    assert listed.status_code == 200
    assert "super-secret-frp-token" not in listed.text

    # EN: Verify launch spec writes 0600 transient TOML on POSIX and deletes it cleanly on cleanup.
    # JA: 実行時一時 TOML ファイルが権限 0600 で生成され、停止時クリーンアップで削除されることを確認する。
    row = (await db_session.execute(tunnel_manager.select(tunnel_manager.TunnelEndpoint))).scalar_one()
    argv, pub = tunnel_manager._build_launch_spec(row, tunnel_manager.decrypt_tunnel_config(row.config_encrypted), "/usr/bin/frpc")
    assert pub == "frp.example.com:25565"
    toml_file = Path(argv[2])
    assert toml_file.is_file()
    if os.name != "nt":
        assert (toml_file.stat().st_mode & 0o777) == 0o600
    tunnel_manager._cleanup_runtime_files(str(row.id))
    assert not toml_file.exists()


@pytest.mark.asyncio
async def test_diagnostics_docker_bridge_and_termux_guidance(monkeypatch):
    monkeypatch.setattr(port_mapping_manager, "is_container_environment", lambda: True)
    monkeypatch.setattr(port_mapping_manager, "is_termux", lambda: True)

    async def _no_gw(*, timeout: float = 1.4, client_factory=None):
        return None

    async def _no_natpmp(_ip: str, timeout: float = 1.0):
        raise OSError("timeout")

    monkeypatch.setattr(upnp_service, "discover_upnp_gateway", _no_gw)
    monkeypatch.setattr(upnp_service, "detect_default_gateway_ip", lambda: "172.17.0.1")
    monkeypatch.setattr(upnp_service, "detect_local_lan_ip", lambda _gw=None: "172.17.0.2")
    monkeypatch.setattr(upnp_service, "natpmp_get_external_ip", _no_natpmp)

    diag = await port_mapping_manager.run_gateway_diagnostics()
    assert diag["is_container"] is True
    assert diag["docker_bridge_suspected"] is True
    assert diag["is_termux"] is True
    assert "network.diag.guidance_docker_bridge" in diag["guidance_keys"]
    assert "network.diag.guidance_termux" in diag["guidance_keys"]

    monkeypatch.setattr(
        tunnel_binary_service,
        "detect_platform_info",
        lambda: {"os": "linux", "arch": "arm64", "is_termux": True, "is_container": False},
    )
    cf = tunnel_binary_service.detect_binary("cloudflared")
    assert cf["platform_note"] == "network.tunnels.note_termux_pkg"
