# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Unit and API integration tests for inspecting compressed historical system log ZIP archives.
JA: 管理者向け過去ログ ZIP アーカイブのエントリ一覧、インライン末尾表示、および単体ダウンロードの検証テスト群。
"""

from __future__ import annotations

import stat
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from core import config as _config_mod
from core.rate_limiter import limiter
from core.security import get_current_user, require_admin
from httpx import ASGITransport, AsyncClient
from main import app


def _make_symlink_zipinfo(arcname: str) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(arcname)
    info.create_system = 3  # Unix
    info.external_attr = (stat.S_IFLNK | 0o777) << 16
    return info


@pytest.mark.asyncio
async def test_archive_zip_entries_tail_raw_and_security(
    async_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    EN: Verify listing entries, tailing multiple log members, raw extraction, and Zip Slip/corrupt guards.
    JA: 複数ログ入りの月別 ZIP アーカイブに対する一覧・末尾取得・個別抽出と不正エントリ/破損 ZIP 拒否を検証する。
    """
    limiter.reset()
    log_dir = tmp_path / "sys_logs"
    archive_month = log_dir / "archive" / "2026-11"
    active_app = log_dir / "app"
    archive_month.mkdir(parents=True)
    active_app.mkdir(parents=True)

    today_log = active_app / "today.log"
    today_log.write_text("active log line\n", encoding="utf-8")

    zip_path = archive_month / "app_2026-11-15.zip"
    with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("api_2026-11-15.log", "line1\nline2\nline3\nline4\nline5\n")
        zf.writestr("api_2026-11-15.log.1", "rotated-a\nrotated-b\n")
        zf.writestr("../escape.log", "traversal-payload")
        zf.writestr("/abs/evil.log", "abs-payload")
        zf.writestr("payload.sh", "echo nope")
        zf.writestr(_make_symlink_zipinfo("symlink.log"), "/etc/passwd")

    corrupt_zip = archive_month / "corrupt_2026-11-01.zip"
    corrupt_zip.write_bytes(b"not-a-valid-zip")

    monkeypatch.setattr(_config_mod.settings, "LOG_DIR", str(log_dir))

    zip_rel = "archive/2026-11/app_2026-11-15.zip"

    entries_res = await async_client.get("/api/admin/logs/archive/entries", params={"filename": zip_rel})
    assert entries_res.status_code == 200
    entries_payload = entries_res.json()
    assert entries_payload["filename"] == zip_rel
    assert [e["name"] for e in entries_payload["entries"]] == [
        "api_2026-11-15.log",
        "api_2026-11-15.log.1",
    ]

    # EN: Auto-selects the first validated entry when `entry` query parameter is omitted.
    # JA: entry パラメータ省略時は検証済みの先頭ログエントリが自動選択され末尾行が返ることを確認する。
    tail_default = await async_client.get(
        "/api/admin/logs/archive/tail",
        params={"filename": zip_rel, "lines": 2},
    )
    assert tail_default.status_code == 200
    tail_json = tail_default.json()
    assert tail_json["entry"] == "api_2026-11-15.log"
    assert tail_json["lines"] == ["line4", "line5"]
    assert tail_json["line_count"] == 2
    assert len(tail_json["entries"]) == 2

    tail_rot = await async_client.get(
        "/api/admin/logs/archive/tail",
        params={"filename": zip_rel, "entry": "api_2026-11-15.log.1", "lines": 10},
    )
    assert tail_rot.status_code == 200
    assert tail_rot.json()["lines"] == ["rotated-a", "rotated-b"]

    raw_res = await async_client.get(
        "/api/admin/logs/archive/raw",
        params={"filename": zip_rel, "entry": "api_2026-11-15.log.1"},
    )
    assert raw_res.status_code == 200
    assert raw_res.headers["cache-control"] == "no-store"
    assert 'filename="api_2026-11-15.log.1"' in raw_res.headers["content-disposition"]
    assert raw_res.text == "rotated-a\nrotated-b\n"

    missing_res = await async_client.get(
        "/api/admin/logs/archive/tail",
        params={"filename": zip_rel, "entry": "missing.log"},
    )
    assert missing_res.status_code == 404

    symlink_req = await async_client.get(
        "/api/admin/logs/archive/tail",
        params={"filename": zip_rel, "entry": "symlink.log"},
    )
    assert symlink_req.status_code == 404

    corrupt_res = await async_client.get(
        "/api/admin/logs/archive/tail",
        params={"filename": "archive/2026-11/corrupt_2026-11-01.zip"},
    )
    assert corrupt_res.status_code == 400

    non_zip_res = await async_client.get(
        "/api/admin/logs/archive/entries",
        params={"filename": "app/today.log"},
    )
    assert non_zip_res.status_code == 400

    # EN: Keep legacy /tail strict behavior rejecting raw .zip paths directly.
    # JA: 既存の通常 /tail エンドポイントは .zip 直接指定を引き続き 400 で拒否する。
    legacy_tail_zip = await async_client.get(
        "/api/admin/logs/tail",
        params={"filename": zip_rel},
    )
    assert legacy_tail_zip.status_code == 400


@pytest.mark.asyncio
async def test_archive_endpoints_enforce_admin_auth(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """
    EN: Verify unauthenticated (401) and non-admin user (403) access rejection on archive endpoints.
    JA: アーカイブ閲覧/抽出エンドポイントで未認証 (401) および非管理者 (403) が拒否されることを検証する。
    """
    limiter.reset()
    log_dir = tmp_path / "auth_logs"
    month_dir = log_dir / "archive" / "2026-11"
    month_dir.mkdir(parents=True)
    with zipfile.ZipFile(month_dir / "app_2026-11-15.zip", mode="w") as zf:
        zf.writestr("api_2026-11-15.log", "hello\n")

    monkeypatch.setattr(_config_mod.settings, "LOG_DIR", str(log_dir))
    saved_overrides = dict(app.dependency_overrides)
    try:
        app.dependency_overrides.clear()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as anon_client:
            for endpoint, params in (
                ("/api/admin/logs/archive/entries", {"filename": "archive/2026-11/app_2026-11-15.zip"}),
                ("/api/admin/logs/archive/tail", {"filename": "archive/2026-11/app_2026-11-15.zip"}),
                (
                    "/api/admin/logs/archive/raw",
                    {"filename": "archive/2026-11/app_2026-11-15.zip", "entry": "api_2026-11-15.log"},
                ),
            ):
                res = await anon_client.get(endpoint, params=params)
                assert res.status_code == 401

        member = SimpleNamespace(id=2, username="member", role="user", is_active=True)
        app.dependency_overrides[get_current_user] = lambda: member
        app.dependency_overrides.pop(require_admin, None)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as user_client:
            res_entries = await user_client.get(
                "/api/admin/logs/archive/entries",
                params={"filename": "archive/2026-11/app_2026-11-15.zip"},
            )
            assert res_entries.status_code == 403
            res_tail = await user_client.get(
                "/api/admin/logs/archive/tail",
                params={"filename": "archive/2026-11/app_2026-11-15.zip"},
            )
            assert res_tail.status_code == 403
            res_raw = await user_client.get(
                "/api/admin/logs/archive/raw",
                params={"filename": "archive/2026-11/app_2026-11-15.zip", "entry": "api_2026-11-15.log"},
            )
            assert res_raw.status_code == 403
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(saved_overrides)
