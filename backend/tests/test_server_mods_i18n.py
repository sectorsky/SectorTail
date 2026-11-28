# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Regression tests for localized mod management errors, task progress labels/details, and language key symmetry.
JA: Mod管理のローカライズ済みエラー、タスク進捗ラベル/詳細、および言語キー対称性を検証する回帰テスト。
"""

import io
import json
import os
import pathlib
import re
import urllib.parse
import zipfile
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from models import MinecraftServer
from services.modpack_worker import run_modpack_install
from services.task_manager import TaskManager
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def _create_test_server(db_session, tmp_path, server_id: str = "test-mod-i18n", server_type: str = "fabric"):
    """
    EN: Create and persist a test MinecraftServer record backed by a temporary directory.
    JA: 一時ディレクトリを紐付けたテスト用 MinecraftServer レコードを DB に作成・保存する。
    """
    server_dir = tmp_path / server_id
    (server_dir / "mods").mkdir(parents=True, exist_ok=True)
    server = MinecraftServer(
        id=server_id,
        name="Mod i18n Test Server",
        directory=str(server_dir),
        server_type=server_type,
        mc_version="1.20.4",
    )
    db_session.add(server)
    await db_session.commit()
    return server, server_dir


def test_mod_lang_keys_and_i18n_params_match():
    """
    EN: Verify every i18n key and query parameter used by mod endpoints and UI exists symmetrically in both language files.
    JA: Mod管理のバックエンド・フロントエンドが参照する全 i18n キーとパラメータが日英両方の言語ファイルに対称存在することを検証する。
    """
    root = pathlib.Path(__file__).resolve().parents[2]
    ja = json.loads((root / "data" / "lang" / "ja_JP.json").read_text(encoding="utf-8"))
    en = json.loads((root / "data" / "lang" / "en_US.json").read_text(encoding="utf-8"))

    def flatten(node, prefix=""):
        out = {}
        for k, v in node.items():
            full = f"{prefix}.{k}" if prefix else k
            if isinstance(v, dict):
                out.update(flatten(v, full))
            else:
                out[full] = v
        return out

    ja_flat = flatten(ja)
    en_flat = flatten(en)
    assert set(ja_flat) == set(en_flat)

    ph_re = re.compile(r"\{([a-zA-Z0-9_]+)\}")
    for key in sorted(ja_flat):
        if key.startswith(("mods.", "api.mods.", "api.files.", "tasks.")):
            assert set(ph_re.findall(str(ja_flat[key]))) == set(ph_re.findall(str(en_flat[key]))), (
                f"Placeholder mismatch in {key}"
            )

    backend_sources = [
        root / "backend" / "routers" / "server_mods.py",
        root / "backend" / "routers" / "server_mods_search.py",
        root / "backend" / "routers" / "server_mods_updates.py",
        root / "backend" / "services" / "modpack_worker.py",
    ]
    i18n_re = re.compile(r'i18n:([a-zA-Z0-9_.]+)(?:\?([^\s"\'`]+))?')
    for src in backend_sources:
        text = src.read_text(encoding="utf-8")
        for match in i18n_re.finditer(text):
            key = match.group(1)
            query = match.group(2)
            assert key in ja_flat, f"Missing ja_JP key {key} referenced in {src.name}"
            assert key in en_flat, f"Missing en_US key {key} referenced in {src.name}"
            if query:
                param_names = set(urllib.parse.parse_qs(query.split("{")[0], keep_blank_values=True).keys())
                # EN: Also extract explicit parameter names before '=' segments for f-string templates.
                # JA: f-string テンプレート中の '=' 直前にあるパラメータ名も抽出して照合する。
                explicit_params = set(re.findall(r"(?:^|&)([a-zA-Z0-9_]+)=", query))
                all_params = param_names | explicit_params
                expected_placeholders = set(ph_re.findall(str(ja_flat[key])))
                assert expected_placeholders <= all_params, (
                    f"Query params {all_params} in {src.name} missing placeholders {expected_placeholders} for {key}"
                )

    for status in ("enabled", "disabled", "old"):
        assert f"api.mods.status_{status}" in ja_flat
        assert f"api.mods.status_{status}" in en_flat


@pytest.mark.asyncio
async def test_mod_file_missing_returns_i18n_not_found(async_client, db_session, tmp_path):
    """
    EN: Verify missing mod enable, disable, and delete requests return i18n:api.files.not_found.
    JA: 存在しないModの有効化・無効化・削除リクエストが i18n:api.files.not_found を返すことを検証する。
    """
    server, _ = await _create_test_server(db_session, tmp_path, server_id="mod-missing-test")

    res_enable = await async_client.post(
        f"/api/servers/{server.id}/mods/enable",
        json={"filename": "absent.jar.disabled"},
    )
    assert res_enable.status_code == 404
    assert res_enable.json()["detail"] == "i18n:api.files.not_found"

    res_disable = await async_client.post(
        f"/api/servers/{server.id}/mods/disable",
        json={"filename": "absent.jar"},
    )
    assert res_disable.status_code == 404
    assert res_disable.json()["detail"] == "i18n:api.files.not_found"

    res_delete = await async_client.delete(
        f"/api/servers/{server.id}/mods",
        params={"filename": "absent.jar"},
    )
    assert res_delete.status_code == 404
    assert res_delete.json()["detail"] == "i18n:api.files.not_found"


@pytest.mark.asyncio
async def test_mod_search_and_details_localized_errors(async_client, db_session, tmp_path):
    """
    EN: Verify unknown provider and upstream HTTP failures return localized 400/502 error keys.
    JA: 未知のプロバイダおよび外部API通信障害時にローカライズ済みの400/502エラーキーが返ることを検証する。
    """
    server, _ = await _create_test_server(db_session, tmp_path, server_id="mod-search-err")

    res_search_provider = await async_client.get(
        f"/api/servers/{server.id}/mods/search",
        params={"provider": "unknown_hub", "query": "sodium"},
    )
    assert res_search_provider.status_code == 400
    assert res_search_provider.json()["detail"] == "i18n:api.mods.unknown_provider"

    res_details_provider = await async_client.get(
        f"/api/servers/{server.id}/mods/search/unknown_hub/sodium",
    )
    assert res_details_provider.status_code == 400
    assert res_details_provider.json()["detail"] == "i18n:api.mods.unknown_provider"

    mock_client = MagicMock()
    mock_client.get = AsyncMock(side_effect=httpx.ConnectError("network down"))
    mock_cm = MagicMock()
    mock_cm.__aenter__ = AsyncMock(return_value=mock_client)
    mock_cm.__aexit__ = AsyncMock(return_value=None)

    with patch("routers.server_mods_search.httpx.AsyncClient", return_value=mock_cm):
        res_search_upstream = await async_client.get(
            f"/api/servers/{server.id}/mods/search",
            params={"provider": "modrinth", "query": "sodium"},
        )
        assert res_search_upstream.status_code == 502
        assert res_search_upstream.json()["detail"] == "i18n:api.mods.upstream_error"

        res_details_upstream = await async_client.get(
            f"/api/servers/{server.id}/mods/search/modrinth/sodium",
        )
        assert res_details_upstream.status_code == 502
        assert res_details_upstream.json()["detail"] == "i18n:api.mods.upstream_error"


@pytest.mark.asyncio
async def test_install_mod_creates_localized_task_and_progress(async_client, db_session, tmp_path, monkeypatch):
    """
    EN: Verify install_mod returns encoded download_started key and _download_and_install_mod emits i18n progress/error keys.
    JA: install_mod がエンコード済みの開始メッセージを返し、ダウンロード処理が i18n 進捗・エラーキーを記録することを検証する。
    """
    from routers.server_mods_search import _download_and_install_mod

    monkeypatch.setattr("services.webhook_guard.resolve_host_ips", lambda _h: ["104.21.0.1"])
    server, server_dir = await _create_test_server(db_session, tmp_path, server_id="mod-install-i18n")
    TaskManager._tasks.clear()

    with patch("routers.server_mods_search._download_and_install_mod", new=AsyncMock()) as mocked_bg:
        res = await async_client.post(
            f"/api/servers/{server.id}/mods/install",
            json={
                "file_url": "https://cdn.modrinth.com/data/test/versions/1.0/sodium%20v1.jar",
                "filename": "sodium v1.jar",
                "provider": "modrinth",
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert body["message"] == "i18n:api.mods.download_started?key=sodium%20v1.jar"
        assert isinstance(body["task_id"], str) and body["task_id"]
        mocked_bg.assert_called_once()

    tasks = TaskManager.list_all()
    assert len(tasks) == 1
    assert tasks[0].id == body["task_id"]
    assert tasks[0].label == "i18n:api.mods.task_install_label?name=sodium%20v1.jar"
    assert tasks[0].detail == "i18n:api.mods.task_connecting"

    res_tasks = await async_client.get("/api/tasks")
    assert res_tasks.status_code == 200
    task_dto = res_tasks.json()["tasks"][0]
    assert task_dto["id"] == body["task_id"]
    assert task_dto["label"] == "i18n:api.mods.task_install_label?name=sodium%20v1.jar"
    assert task_dto["detail"] == "i18n:api.mods.task_connecting"

    # EN: Test _download_and_install_mod with Content-Length known vs unknown, and failure cleanup.
    # JA: Content-Length 有無ごとのダウンロード進捗キーと、失敗時の一時ファイル削除・エラーキー記録を検証する。
    final_path = server_dir / "mods" / "ok-mod.jar"
    task_ok = TaskManager.create(
        label="i18n:api.mods.task_install_label?name=ok-mod.jar",
        task_type="install",
        server_id=server.id,
    )

    async def _aiter_bytes(_chunk_size):
        yield b"hello-mod"

    stream_resp = MagicMock()
    stream_resp.headers = {"content-length": "9"}
    stream_resp.raise_for_status = MagicMock()
    stream_resp.aiter_bytes = _aiter_bytes

    stream_cm = MagicMock()
    stream_cm.__aenter__ = AsyncMock(return_value=stream_resp)
    stream_cm.__aexit__ = AsyncMock(return_value=None)

    client_ok = MagicMock()
    client_ok.stream = MagicMock(return_value=stream_cm)
    client_cm = MagicMock()
    client_cm.__aenter__ = AsyncMock(return_value=client_ok)
    client_cm.__aexit__ = AsyncMock(return_value=None)

    pct_details = []
    orig_update = TaskManager.update

    def _capture_pct(tid, prog, detail=""):
        if tid == task_ok.id and detail:
            pct_details.append(detail)
        orig_update(tid, prog, detail)

    with (
        patch("routers.server_mods_search.httpx.AsyncClient", return_value=client_cm),
        patch.object(TaskManager, "update", side_effect=_capture_pct),
    ):
        await _download_and_install_mod("https://cdn.modrinth.com/ok.jar", final_path, task_ok.id)

    assert final_path.read_bytes() == b"hello-mod"
    assert "i18n:api.mods.task_connecting" in pct_details
    assert "i18n:api.mods.task_downloading_pct?progress=100" in pct_details
    assert task_ok.status == "done"
    assert task_ok.detail == "i18n:api.mods.task_download_complete"

    # EN: Verify MB progress path when content-length is omitted and ensure /api/tasks preserves query parameters.
    # JA: Content-Length 未指定時の MB 進捗キーと /api/tasks でのクエリパラメータ保持を検証する。
    final_mb_path = server_dir / "mods" / "mb-mod.jar"
    task_mb = TaskManager.create(
        label="i18n:api.mods.task_install_label?name=mb-mod.jar",
        task_type="install",
        server_id=server.id,
    )
    stream_resp.headers = {}

    observed_details = []

    def _capture_mb(tid, prog, detail=""):
        if tid == task_mb.id and detail:
            observed_details.append(detail)
        orig_update(tid, prog, detail)

    with (
        patch("routers.server_mods_search.httpx.AsyncClient", return_value=client_cm),
        patch.object(TaskManager, "update", side_effect=_capture_mb),
    ):
        await _download_and_install_mod("https://cdn.modrinth.com/mb.jar", final_mb_path, task_mb.id)

    assert "i18n:api.mods.task_connecting" in observed_details
    assert any(d.startswith("i18n:api.mods.task_downloading_mb?mb=") for d in observed_details)

    # EN: Simulate mid-stream failure and verify localized failure detail and .part cleanup.
    # JA: ストリーム途中の失敗時にローカライズ済み失敗詳細と .part 削除が行われることを検証する。
    fail_path = server_dir / "mods" / "fail-mod.jar"
    task_fail = TaskManager.create(
        label="i18n:api.mods.task_install_label?name=fail-mod.jar",
        task_type="install",
        server_id=server.id,
    )
    client_fail = MagicMock()
    client_fail.stream = MagicMock(side_effect=RuntimeError("boom error"))
    client_fail_cm = MagicMock()
    client_fail_cm.__aenter__ = AsyncMock(return_value=client_fail)
    client_fail_cm.__aexit__ = AsyncMock(return_value=None)

    with patch("routers.server_mods_search.httpx.AsyncClient", return_value=client_fail_cm):
        await _download_and_install_mod("https://cdn.modrinth.com/fail.jar", fail_path, task_fail.id)

    assert task_fail.status == "error"
    assert task_fail.detail == "i18n:api.mods.task_download_failed?reason=boom%20error"
    assert not os.path.exists(str(fail_path) + ".part")

    res_tasks_after = await async_client.get("/api/tasks")
    fail_task_dto = next(t for t in res_tasks_after.json()["tasks"] if t["id"] == task_fail.id)
    assert fail_task_dto["detail"] == "i18n:api.mods.task_download_failed?reason=boom%20error"


@pytest.mark.asyncio
async def test_mod_updates_rollback_bulk_and_modpack_i18n(async_client, db_session, tmp_path, monkeypatch):
    """
    EN: Verify localized errors and task labels across update_install, rollback, bulk_action, and install_modpack.
    JA: update_install、rollback、bulk_action、および install_modpack がすべてローカライズ済みキーを返すことを検証する。
    """
    monkeypatch.setattr("services.webhook_guard.resolve_host_ips", lambda _h: ["104.21.0.1"])
    server, server_dir = await _create_test_server(db_session, tmp_path, server_id="mod-updates-i18n")
    TaskManager._tasks.clear()

    res_missing = await async_client.post(
        f"/api/servers/{server.id}/mods/update_install",
        json={"current_filename": "old.jar"},
    )
    assert res_missing.status_code == 400
    assert res_missing.json()["detail"] == "i18n:api.mods.missing_parameters"

    # EN: Create a dummy jar and simulate failed download to test update rollback error message.
    # JA: ダミーJARを作成し、ダウンロード失敗時のロールバックエラーメッセージを検証する。
    (server_dir / "mods" / "modA.jar").write_bytes(b"v1")
    mock_client = MagicMock()
    mock_client.stream = MagicMock(side_effect=httpx.ConnectError("upstream down"))
    mock_cm = MagicMock()
    mock_cm.__aenter__ = AsyncMock(return_value=mock_client)
    mock_cm.__aexit__ = AsyncMock(return_value=None)

    with patch("routers.server_mods_updates.httpx.AsyncClient", return_value=mock_cm):
        res_update_fail = await async_client.post(
            f"/api/servers/{server.id}/mods/update_install",
            json={
                "old_filename": "modA.jar",
                "file_url": "https://cdn.modrinth.com/modA-v2.jar",
                "new_filename": "modA-v2.jar",
            },
        )
    assert res_update_fail.status_code == 500
    assert res_update_fail.json()["detail"] == "i18n:api.mods.update_failed_rollback"
    assert (server_dir / "mods" / "modA.jar").exists()

    res_bad_old = await async_client.post(
        f"/api/servers/{server.id}/mods/rollback",
        json={"old_filename": "modA.jar"},
    )
    assert res_bad_old.status_code == 400
    assert res_bad_old.json()["detail"] == "i18n:api.mods.invalid_old_filename"

    res_no_backup = await async_client.post(
        f"/api/servers/{server.id}/mods/rollback",
        json={"old_filename": "missing.jar.old"},
    )
    assert res_no_backup.status_code == 404
    assert res_no_backup.json()["detail"] == "i18n:api.mods.backup_not_found"

    res_bad_bulk = await async_client.post(
        f"/api/servers/{server.id}/mods/bulk_action",
        json={"filenames": [], "action": "enable"},
    )
    assert res_bad_bulk.status_code == 400
    assert res_bad_bulk.json()["detail"] == "i18n:api.mods.invalid_bulk_params"

    with patch("services.modpack_worker.run_modpack_install", new=AsyncMock()) as mocked_pack:
        res_pack = await async_client.post(
            f"/api/servers/{server.id}/mods/install_modpack",
            json={"file_url": "https://cdn.modrinth.com/data/test/sky.mrpack", "provider": "modrinth"},
        )
    assert res_pack.status_code == 200
    assert res_pack.json()["message"] == "i18n:api.mods.modpack_started"
    mocked_pack.assert_called_once()
    pack_tasks = TaskManager.list_all()
    assert pack_tasks[0].label == "i18n:api.mods.task_modpack_label?provider=modrinth"


@pytest.mark.asyncio
async def test_modpack_worker_empty_index_and_missing_index_i18n(db_session, tmp_path, monkeypatch):
    """
    EN: Verify modpack_worker handles missing mrpack index and zero-file indexes with i18n statuses and no division by zero.
    JA: modpack_worker がインデックス欠落やファイル数0のモッドパックをゼロ除算せず i18n ステータスで処理することを検証する。
    """
    monkeypatch.setattr("services.webhook_guard.resolve_host_ips", lambda _h: ["104.21.0.1"])
    TaskManager._tasks.clear()
    server, _ = await _create_test_server(db_session, tmp_path, server_id="pack-worker-i18n")
    test_session_maker = async_sessionmaker(db_session.bind, class_=AsyncSession, expire_on_commit=False)

    def _build_zip_bytes(entries: dict[str, bytes]) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            for name, data in entries.items():
                zf.writestr(name, data)
        return buf.getvalue()

    def _mock_client_for_bytes(payload: bytes):
        async def _aiter_bytes(_chunk_size=None):
            yield payload

        resp = MagicMock()
        resp.status_code = 200
        resp.headers = {}
        resp.raise_for_status = MagicMock()
        resp.aiter_bytes = _aiter_bytes
        stream_cm = MagicMock()
        stream_cm.__aenter__ = AsyncMock(return_value=resp)
        stream_cm.__aexit__ = AsyncMock(return_value=None)
        client = MagicMock()
        client.stream = MagicMock(return_value=stream_cm)
        cm = MagicMock()
        cm.__aenter__ = AsyncMock(return_value=client)
        cm.__aexit__ = AsyncMock(return_value=None)
        return cm

    # EN: Stream download failure -> modpack_failed?reason=... error status.
    # JA: ストリームダウンロード失敗時に modpack_failed?reason=... が記録されることを検証。
    fail_client = MagicMock()
    fail_client.stream = MagicMock(side_effect=RuntimeError("archive error"))
    fail_cm = MagicMock()
    fail_cm.__aenter__ = AsyncMock(return_value=fail_client)
    fail_cm.__aexit__ = AsyncMock(return_value=None)
    t_fail = TaskManager.create(
        label="i18n:api.mods.task_modpack_label?provider=modrinth",
        task_type="modpack",
        server_id=server.id,
    )
    with (
        patch("services.modpack_worker.AsyncSessionLocal", test_session_maker),
        patch("services.modpack_worker.httpx.AsyncClient", return_value=fail_cm),
    ):
        await run_modpack_install(
            t_fail.id,
            server.id,
            "https://cdn.modrinth.com/data/test/fail.mrpack",
            "modrinth",
            "admin",
        )
    assert t_fail.status == "error"
    assert t_fail.detail == "i18n:api.mods.modpack_failed?reason=archive%20error"

    # EN: Missing modrinth.index.json -> modpack_missing_index error status.
    # JA: modrinth.index.json 欠落時に modpack_missing_index エラーになることを検証。
    t_missing = TaskManager.create(
        label="i18n:api.mods.task_modpack_label?provider=modrinth",
        task_type="modpack",
        server_id=server.id,
    )
    with (
        patch("services.modpack_worker.AsyncSessionLocal", test_session_maker),
        patch("services.modpack_worker.httpx.AsyncClient", return_value=_mock_client_for_bytes(_build_zip_bytes({}))),
    ):
        await run_modpack_install(
            t_missing.id,
            server.id,
            "https://cdn.modrinth.com/data/test/bad.mrpack",
            "modrinth",
            "admin",
        )
    assert t_missing.status == "error"
    assert t_missing.detail == "i18n:api.mods.modpack_missing_index"

    # EN: Valid mrpack with zero files -> modpack_complete with zero-division guard.
    # JA: files が空の mrpack でもゼロ除算せず modpack_complete で完了することを検証。
    empty_index = json.dumps({"files": []}).encode("utf-8")
    t_empty = TaskManager.create(
        label="i18n:api.mods.task_modpack_label?provider=modrinth",
        task_type="modpack",
        server_id=server.id,
    )
    with (
        patch("services.modpack_worker.AsyncSessionLocal", test_session_maker),
        patch(
            "services.modpack_worker.httpx.AsyncClient",
            return_value=_mock_client_for_bytes(_build_zip_bytes({"modrinth.index.json": empty_index})),
        ),
        patch("services.alert_events.emit_event", new=AsyncMock()),
    ):
        await run_modpack_install(
            t_empty.id,
            server.id,
            "https://cdn.modrinth.com/data/test/empty.mrpack",
            "modrinth",
            "admin",
        )
    assert t_empty.status == "done"
    assert t_empty.detail == "i18n:api.mods.modpack_complete"
