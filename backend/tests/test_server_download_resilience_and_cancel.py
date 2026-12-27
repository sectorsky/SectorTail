# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Regression tests covering download notification throttling, stall/total timeouts, IPv4 transport fallback,
    Bedrock corrupt archive handling, active/orphaned download cancellation, RBAC, and startup orphan recovery.
JA: サーバーダウンロード通知のスロットル制御、無進捗・全体タイムアウト、IPv4 トランスポートフォールバック、
    Bedrock ZIP 破損時の失敗遷移、稼働中/孤立ダウンロードのキャンセル、RBAC、および起動時孤立通知修復を検証する回帰テスト。
"""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any

import database as _db_mod
import httpx
import pytest
from core.config import settings
from core.security import get_current_user, require_reauth
from httpx import AsyncClient
from main import app
from models import (
    AuditLog,
    MinecraftServer,
    Notification,
    Permission,
    Role,
    RolePermission,
    RoleServerScope,
    User,
    UserRole,
)
from services import server_download as sd
from services import server_download_jobs as sd_jobs
from services import server_removal
from services.task_manager import TaskManager
from sqlalchemy import create_engine, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


def _bind_test_session(monkeypatch: pytest.MonkeyPatch, db_session: AsyncSession) -> async_sessionmaker[AsyncSession]:
    """
    EN: Point database.AsyncSessionLocal at the isolated test database engine for background notification helpers.
    JA: バックグラウンド通知更新ヘルパーがテスト用 SQLite エンジンを参照するよう AsyncSessionLocal を差し替える。
    """
    factory = async_sessionmaker(db_session.bind, expire_on_commit=False)
    monkeypatch.setattr(_db_mod, "AsyncSessionLocal", factory)
    return factory


@pytest.fixture(autouse=True)
def _reset_download_jobs_and_tasks():
    """
    EN: Isolate in-memory download job handles and TaskManager entries between test cases.
    JA: 各テストケース前後でインメモリのダウンロードジョブおよび TaskManager 状態を初期化する。
    """
    sd_jobs._ACTIVE_JOBS.clear()
    TaskManager._tasks.clear()
    yield
    sd_jobs._ACTIVE_JOBS.clear()
    TaskManager._tasks.clear()


@pytest.mark.asyncio
async def test_throttled_setup_notifier_limits_chunk_updates_and_emits_transitions() -> None:
    """
    EN: Verify ThrottledSetupNotifier coalesces rapid chunk progress updates while emitting phase/terminal transitions.
    JA: ThrottledSetupNotifier が連続チャンク更新を抑止しつつフェーズ変化および完了状態を即時通知することを検証する。
    """
    calls: list[dict[str, Any]] = []

    async def _fake_emit(**kwargs: Any) -> str:
        calls.append(kwargs)
        return "notif-throttle-1"

    srv = MinecraftServer(id="srv-th", name="th-srv", display_name="TH Server", directory="/tmp/th")
    notifier = sd_jobs.ThrottledSetupNotifier(emit_fn=_fake_emit, server=srv, server_type="bedrock")

    await notifier.notify(
        1,
        "servers.server_setup_downloading",
        server="TH Server",
        type="bedrock",
        version="1.26.70.3",
        sub_progress=1,
        sub_label_key="tasks.phase_downloading",
    )
    assert len(calls) == 1

    # EN: Same-second intermediate updates should be suppressed until time/delta thresholds or phase change occur.
    # JA: 同一秒内の細かい中間進捗はスロットル閾値・フェーズ切替・100% 到達まで抑制される。
    for pct in range(2, 50):
        await notifier.notify(
            pct,
            "servers.server_setup_downloading",
            server="TH Server",
            type="bedrock",
            version="1.26.70.3",
            sub_progress=pct,
            sub_label_key="tasks.phase_downloading",
        )
    assert len(calls) == 1

    # EN: Switching sub_label_key flushes immediately regardless of elapsed interval.
    # JA: サブステージ遷移時は経過秒数に関わらず即座に通知更新が発行される。
    await notifier.notify(
        82,
        "servers.server_setup_extracting",
        server="TH Server",
        type="bedrock",
        version="1.26.70.3",
        sub_progress=0,
        sub_label_key="tasks.phase_extracting",
    )
    assert len(calls) == 2

    # EN: Terminal states always flush immediately.
    # JA: 終了ステータスはスロットル対象外として必ず通知更新される。
    await notifier.notify(
        100,
        "servers.server_setup_completed",
        status="success",
        server="TH Server",
        type="bedrock",
        version="1.26.70.3",
        clear_sub=True,
    )
    assert len(calls) == 3
    assert calls[-1]["status"] == "success"


@pytest.mark.asyncio
async def test_download_stall_timeout_and_total_timeout_cleanup(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    EN: Verify stall timeout and total timeout settle notifications as failed with retry metadata and delete .part files.
    JA: 無通信タイムアウトおよび全体制限時間超過時に failed + retry_endpoint へ遷移し一時ファイルが掃除されることを検証する。
    """
    _bind_test_session(monkeypatch, db_session)

    class _StallingStream:
        def __init__(self, payload: bytes = b"partial-data", hang: bool = True) -> None:
            self.status_code = 200
            self.is_redirect = False
            self.headers = httpx.Headers({"Content-Length": "1048576"})
            self.url = httpx.URL("https://example.invalid/bedrock-server.zip")
            self._payload = payload
            self._hang = hang

        def raise_for_status(self) -> None:
            return None

        async def aiter_bytes(self, _chunk_size: int = 65536):
            yield self._payload
            if self._hang:
                await asyncio.sleep(5)

    class _MockAsyncClient:
        def __init__(self, **_kwargs: Any) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args: Any) -> None:
            return None

        def stream(self, _method: str, _url: str, **_kwargs: Any):
            outer_stream = _StallingStream()

            class _Ctx:
                async def __aenter__(self):
                    return outer_stream

                async def __aexit__(self, *_args: Any) -> None:
                    return None

            return _Ctx()

    monkeypatch.setattr(sd.httpx, "AsyncClient", _MockAsyncClient)
    monkeypatch.setattr(settings, "SERVER_DOWNLOAD_CONNECT_TIMEOUT_SECONDS", 1)
    monkeypatch.setattr(settings, "SERVER_DOWNLOAD_STALL_TIMEOUT_SECONDS", 1)
    monkeypatch.setattr(settings, "SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS", 30)

    # EN: Speed up asyncio.wait_for timeout inside stream_url_to_file_with_resilience via tiny stall setting override.
    # JA: 無通信タイムアウト待機時間を短縮するため設定値およびループ待機を最小化する。
    orig_wait_for = asyncio.wait_for

    async def _fast_wait_for(aw: Any, timeout: float | None = None):
        return await orig_wait_for(aw, timeout=min(timeout, 0.05) if timeout else timeout)

    monkeypatch.setattr(sd_jobs.asyncio, "wait_for", _fast_wait_for)

    srv_dir = tmp_path / "stall_srv"
    srv = MinecraftServer(
        id="srv-stall-1",
        name="stall-srv",
        display_name="Stall Server",
        directory=str(srv_dir),
        server_type="paper",
        mc_version="1.21.4",
        jar_file="paper-1.21.4-1.jar",
    )
    db_session.add(srv)
    await db_session.commit()

    async def _fake_resolve(*_args: Any, **_kwargs: Any) -> str:
        return "https://fill-data.papermc.io/v1/test/paper-1.21.4-1.jar"

    monkeypatch.setattr(sd, "resolve_download_url", _fake_resolve)

    ok = await sd._download_jar_for_server(srv)
    assert ok is False
    assert not list(srv_dir.glob("*.part"))

    notif_res = await db_session.execute(select(Notification).where(Notification.server_id == "srv-stall-1"))
    notif = notif_res.scalar_one()
    assert notif.status == "failed"
    assert "server_setup_timeout_stall" in notif.message
    detail = json.loads(notif.detail or "{}")
    assert detail.get("retry_endpoint") == "/servers/srv-stall-1/download-jar"

    # EN: Now verify expired total deadline transitions cleanly to server_setup_timeout_total.
    # JA: 続けて全体タイムアウト超過時に server_setup_timeout_total へ遷移することを検証する。
    monkeypatch.setattr(settings, "SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS", 1)
    srv_dir_2 = tmp_path / "total_srv"
    srv_2 = MinecraftServer(
        id="srv-total-1",
        name="total-srv",
        display_name="Total Timeout Server",
        directory=str(srv_dir_2),
        server_type="paper",
        mc_version="1.21.4",
        jar_file="paper-1.21.4-1.jar",
    )
    db_session.add(srv_2)
    await db_session.commit()

    real_monotonic = time.monotonic
    calls = {"n": 0}

    def _advancing_monotonic() -> float:
        calls["n"] += 1
        return real_monotonic() + (10.0 if calls["n"] > 1 else 0.0)

    monkeypatch.setattr(sd.time, "monotonic", _advancing_monotonic)
    monkeypatch.setattr(sd_jobs.time, "monotonic", _advancing_monotonic)

    ok2 = await sd._download_jar_for_server(srv_2)
    assert ok2 is False
    assert not list(srv_dir_2.glob("*.part"))
    notif_res_2 = await db_session.execute(select(Notification).where(Notification.server_id == "srv-total-1"))
    notif_2 = notif_res_2.scalar_one()
    assert notif_2.status == "failed"
    assert "server_setup_timeout_total" in notif_2.message


@pytest.mark.asyncio
async def test_transport_profile_fallback_retries_ipv4_http1(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    EN: Verify stream_url_to_file_with_resilience automatically retries via IPv4 HTTP/1.1 after transport failures.
    JA: 初期プロファイルのトランスポート失敗後に IPv4 HTTP/1.1 フォールバックプロファイルで自動再試行・成功することを検証する。
    """
    attempts: list[str] = []
    payload = b"PK\x03\x04FALLBACK_SUCCESS_BINARY"

    class _FailingClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args: Any) -> None:
            return None

        def stream(self, _method: str, _url: str, **_kwargs: Any):
            raise httpx.ConnectTimeout("simulated ipv6 h2 hang")

    class _SuccessClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args: Any) -> None:
            return None

        def stream(self, _method: str, url: str, **_kwargs: Any):
            class _Resp:
                status_code = 200
                is_redirect = False
                headers = httpx.Headers({"Content-Length": str(len(payload))})

                def __init__(self) -> None:
                    self.url = httpx.URL(url)

                def raise_for_status(self) -> None:
                    return None

                async def aiter_bytes(self, _chunk_size: int = 65536):
                    yield payload

            class _Ctx:
                async def __aenter__(self):
                    return _Resp()

                async def __aexit__(self, *_args: Any) -> None:
                    return None

            return _Ctx()

    def _fake_profiles(*_args: Any, **_kwargs: Any):
        return [
            ("http2", lambda: (attempts.append("http2") or _FailingClient())),
            ("ipv4-http2", lambda: (attempts.append("ipv4-http2") or _FailingClient())),
            ("ipv4-http1", lambda: (attempts.append("ipv4-http1") or _SuccessClient())),
        ]

    monkeypatch.setattr(sd_jobs, "_build_stream_clients", _fake_profiles)

    dest_file = tmp_path / "fallback.jar"
    final_url, _hdrs, size = await sd_jobs.stream_url_to_file_with_resilience(
        urls=["https://example.invalid/server.jar"],
        dest_path=str(dest_file),
        server_id="srv-fb-1",
        headers={"User-Agent": "test"},
        validate_url_fn=lambda u: u,
        validate_redirect_fn=sd._check_redirect_safety,
        client_cls=httpx.AsyncClient,
    )
    assert attempts == ["http2", "ipv4-http2", "ipv4-http1"]
    assert final_url == "https://example.invalid/server.jar"
    assert size == len(payload)
    assert dest_file.read_bytes() == payload
    assert not (tmp_path / "fallback.jar.part").exists()


@pytest.mark.asyncio
async def test_bedrock_bad_zip_settles_failed_and_cleans_temp_file(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    EN: Verify a corrupt Bedrock archive transitions notifications and tasks to failed while removing temp ZIP files.
    JA: 破損した Bedrock ZIP を取得した場合でも通知・タスクが failed へ遷移し一時 ZIP が削除されることを検証する。
    """
    _bind_test_session(monkeypatch, db_session)
    monkeypatch.setattr(sd, "is_termux", lambda: False)
    monkeypatch.setattr(sd.platform, "system", lambda: "Linux")

    bad_payload = b"NOT_A_VALID_ZIP_PAYLOAD"
    real_async_client = httpx.AsyncClient

    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=bad_payload, headers={"Content-Length": str(len(bad_payload))})

    def patched_client(*_args: Any, **kwargs: Any) -> httpx.AsyncClient:
        return real_async_client(
            transport=httpx.MockTransport(handler),
            follow_redirects=kwargs.get("follow_redirects", True),
            headers=kwargs.get("headers"),
            timeout=kwargs.get("timeout", 30),
        )

    monkeypatch.setattr(sd.httpx, "AsyncClient", patched_client)

    async def _fake_resolve(*_args: Any, **_kwargs: Any) -> str:
        return "https://www.minecraft.net/bedrockdedicatedserver/bin-linux/bedrock-server-1.26.70.3.zip"

    monkeypatch.setattr(sd, "resolve_download_url", _fake_resolve)

    srv_dir = tmp_path / "bad_bedrock"
    srv = MinecraftServer(
        id="srv-badzip-1",
        name="bad-bedrock",
        display_name="Bad Bedrock",
        directory=str(srv_dir),
        server_type="bedrock",
        mc_version="1.26.70.3",
        jar_file="bedrock_server",
    )
    db_session.add(srv)
    await db_session.commit()

    temp_files_created: list[Path] = []
    real_mkstemp = sd.tempfile.mkstemp

    def _spy_mkstemp(**kwargs: Any):
        fd, path = real_mkstemp(**kwargs)
        temp_files_created.append(Path(path))
        return fd, path

    monkeypatch.setattr(sd.tempfile, "mkstemp", _spy_mkstemp)

    ok = await sd._download_jar_for_server(srv)
    assert ok is False
    assert temp_files_created
    assert all(not p.exists() for p in temp_files_created)
    assert all(t.status == "error" for t in TaskManager.list_all() if t.server_id == "srv-badzip-1")

    notif_res = await db_session.execute(select(Notification).where(Notification.server_id == "srv-badzip-1"))
    notif = notif_res.scalar_one()
    assert notif.status == "failed"
    detail = json.loads(notif.detail or "{}")
    assert detail.get("retry_endpoint") == "/servers/srv-badzip-1/download-jar"


@pytest.mark.asyncio
async def test_active_download_cancel_endpoint_cleans_temp_and_preserves_server(
    async_client: AsyncClient,
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    EN: Verify cancelling a running download terminates subprocesses, cleans temp files, records audit, and keeps server.
    JA: 実行中ダウンロードのキャンセル時にサブプロセス停止・一時ファイル削除・監査記録・サーバーレコード保持が行われることを検証する。
    """
    _bind_test_session(monkeypatch, db_session)
    srv_dir = tmp_path / "cancel_active_srv"
    srv_dir.mkdir(parents=True)
    srv = MinecraftServer(
        id="srv-cancel-active",
        name="cancel-srv",
        display_name="Cancel Server",
        directory=str(srv_dir),
        server_type="bedrock",
        mc_version="1.26.70.3",
        jar_file="bedrock_server",
    )
    db_session.add(srv)
    notif = Notification(
        id="notif-cancel-active",
        type="server",
        status="running",
        progress=12,
        title="i18n:servers.server_setup_notif_title?server=Cancel+Server",
        message="i18n:servers.server_setup_downloading",
        detail=json.dumps({"sub_progress": 12, "sub_label_key": "tasks.phase_downloading"}),
        server_id="srv-cancel-active",
    )
    db_session.add(notif)
    await db_session.commit()

    part_file = srv_dir / "bedrock.zip.part"
    part_file.write_bytes(b"half-downloaded")

    terminated = {"called": False}

    class _DummyProcess:
        returncode = None

        def terminate(self) -> None:
            terminated["called"] = True
            self.returncode = -15

        def kill(self) -> None:
            self.returncode = -9

        async def wait(self) -> int:
            return self.returncode or -15

    task = TaskManager.create(
        label="Cancel Server",
        task_type="download",
        server_id="srv-cancel-active",
        detail="i18n:servers.server_setup_preparing",
    )

    started = asyncio.Event()

    async def _long_download() -> bool:
        sd_jobs.ensure_active_job("srv-cancel-active", task.id)
        sd_jobs.register_job_notification("srv-cancel-active", "notif-cancel-active")
        sd_jobs.register_temp_path("srv-cancel-active", str(part_file))
        sd_jobs.register_subprocess("srv-cancel-active", _DummyProcess())  # type: ignore[arg-type]
        started.set()
        try:
            await asyncio.sleep(30)
            return True
        except asyncio.CancelledError:
            return False

    sd_jobs.spawn_server_download_job(_long_download, server_id="srv-cancel-active", task_id=task.id)
    await started.wait()

    resp = await async_client.post(
        "/api/servers/srv-cancel-active/download/cancel",
        json={"notification_id": "notif-cancel-active"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["cancelled_active_job"] is True
    assert body["reconciled_notifications"] >= 1
    assert terminated["called"] is True
    assert not part_file.exists()
    assert srv_dir.is_dir()

    from routers.servers import _server_to_dict

    db_srv = (await db_session.execute(select(MinecraftServer).where(MinecraftServer.id == "srv-cancel-active"))).scalar_one_or_none()
    assert db_srv is not None
    assert _server_to_dict(db_srv)["jar_ready"] is False

    await db_session.refresh(notif)
    assert notif.status == "cancelled"
    detail_obj = json.loads(notif.detail or "{}")
    assert detail_obj.get("retry_endpoint") == "/servers/srv-cancel-active/download-jar"
    assert TaskManager.get(task.id).status == "cancelled"

    audit_row = (
        await db_session.execute(select(AuditLog).where(AuditLog.action == "server_download_cancel"))
    ).scalar_one_or_none()
    assert audit_row is not None
    assert audit_row.server_id == "srv-cancel-active"


@pytest.mark.asyncio
async def test_cancel_endpoint_immediately_reconciles_orphaned_running_notification(
    async_client: AsyncClient,
    db_session: AsyncSession,
    tmp_path: Path,
) -> None:
    """
    EN: Verify cancel endpoint does not 404 when no active job exists in memory and settles stuck DB notifications immediately.
    JA: インメモリジョブが不在でもキャンセル API が 404 にせず残存 running 通知を即座に cancelled へ修復することを検証する。
    """
    srv_dir = tmp_path / "orphan_cancel_srv"
    srv_dir.mkdir(parents=True)
    srv = MinecraftServer(
        id="srv-orphan-cancel",
        name="orphan-cancel",
        display_name="Orphan Cancel",
        directory=str(srv_dir),
        server_type="bedrock",
        mc_version="1.26.70.3",
        jar_file="bedrock_server",
    )
    notif = Notification(
        id="notif-orphan-stuck",
        type="server",
        status="running",
        progress=35,
        title="i18n:servers.server_setup_notif_title?server=Orphan+Cancel",
        message="i18n:servers.server_setup_downloading",
        detail=json.dumps({"sub_progress": 35, "sub_label_key": "tasks.phase_downloading"}),
        server_id="srv-orphan-cancel",
    )
    db_session.add_all([srv, notif])
    await db_session.commit()

    resp = await async_client.post(
        "/api/servers/srv-orphan-cancel/download/cancel",
        json={"notification_id": "notif-orphan-stuck"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["cancelled_active_job"] is False
    assert body["reconciled_notifications"] == 1

    await db_session.refresh(notif)
    assert notif.status == "cancelled"
    detail = json.loads(notif.detail or "{}")
    assert "sub_progress" not in detail
    assert detail.get("retry_endpoint") == "/servers/srv-orphan-cancel/download-jar"


@pytest.mark.asyncio
async def test_reconcile_orphaned_job_notifications_on_startup(tmp_path: Path) -> None:
    """
    EN: Verify _reconcile_orphaned_job_notifications repairs stuck server/backup/restore rows on startup.
    JA: 起動時修復 _reconcile_orphaned_job_notifications が取り残された server/backup/restore 通知を failed へ修復することを検証する。
    """
    from sqlalchemy.ext.asyncio import create_async_engine

    db_path = tmp_path / "startup_orphan.db"
    sync_engine = create_engine(f"sqlite:///{db_path}")
    _db_mod.Base.metadata.create_all(sync_engine)
    sync_engine.dispose()

    async_engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    factory = async_sessionmaker(async_engine, expire_on_commit=False)
    try:
        async with factory() as s:
            s.add_all(
                [
                    Notification(
                        id="srv-stuck",
                        type="server",
                        status="running",
                        progress=40,
                        title="Setup",
                        message="downloading",
                        detail=json.dumps({"sub_progress": 40, "sub_label_key": "tasks.phase_downloading"}),
                        server_id="srv-r1",
                    ),
                    Notification(
                        id="bk-stuck",
                        type="backup",
                        status="cancelling",
                        progress=50,
                        title="Backup",
                        message="backing up",
                        detail=json.dumps({"sub_progress": 50}),
                        server_id="srv-r1",
                    ),
                    Notification(
                        id="rs-stuck",
                        type="restore",
                        status="running",
                        progress=20,
                        title="Restore",
                        message="restoring",
                        detail="{}",
                        server_id="srv-r1",
                    ),
                    Notification(
                        id="srv-ok",
                        type="server",
                        status="success",
                        progress=100,
                        title="Done",
                        message="ok",
                        detail="{}",
                        server_id="srv-r1",
                    ),
                ]
            )
            await s.commit()

        async with async_engine.begin() as conn:
            await _db_mod._reconcile_orphaned_job_notifications(conn)

        async with factory() as s:
            rows = {r.id: r for r in (await s.execute(select(Notification))).scalars().all()}
            for stuck_id in ("srv-stuck", "bk-stuck", "rs-stuck"):
                assert rows[stuck_id].status == "failed"
                assert rows[stuck_id].message == "i18n:notifications.interrupted_by_restart"
                assert rows[stuck_id].completed_at is not None
                d = json.loads(rows[stuck_id].detail or "{}")
                assert "sub_progress" not in d
            srv_d = json.loads(rows["srv-stuck"].detail or "{}")
            assert srv_d.get("retry_endpoint") == "/servers/srv-r1/download-jar"
            assert rows["srv-ok"].status == "success"
    finally:
        await async_engine.dispose()


@pytest.mark.asyncio
async def test_duplicate_download_jar_returns_409_and_delete_cancels_active_download(
    async_client: AsyncClient,
    db_session: AsyncSession,
    admin_user: User,
    tmp_path: Path,
) -> None:
    """
    EN: Verify concurrent download-jar requests return 409 and server deletion cancels active downloads before removal.
    JA: 実行中の重複 download-jar が 409 を返し、サーバー削除時はアクティブダウンロードを先にキャンセルして削除することを検証する。
    """
    srv_dir = tmp_path / "conflict_del_srv"
    srv_dir.mkdir(parents=True)
    srv = MinecraftServer(
        id="srv-conflict-del",
        name="conflict-del",
        display_name="Conflict Del",
        directory=str(srv_dir),
        server_type="paper",
        mc_version="1.21.4",
        jar_file="paper.jar",
    )
    db_session.add(srv)
    await db_session.commit()

    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def _slow_job() -> bool:
        sd_jobs.ensure_active_job("srv-conflict-del", "task-conflict-1")
        started.set()
        try:
            await asyncio.sleep(30)
            return True
        except asyncio.CancelledError:
            cancelled.set()
            return False

    TaskManager.create(label="Conflict Del", task_type="download", server_id="srv-conflict-del", detail="init")
    sd_jobs.spawn_server_download_job(_slow_job, server_id="srv-conflict-del", task_id="task-conflict-1")
    await started.wait()

    dup_resp = await async_client.post("/api/servers/srv-conflict-del/download-jar")
    assert dup_resp.status_code == 409
    assert dup_resp.json()["detail"] == "i18n:api.servers.download_already_running"

    app.dependency_overrides[require_reauth] = lambda: admin_user
    try:
        del_resp = await async_client.delete("/api/servers/srv-conflict-del?delete_files=true")
        assert del_resp.status_code == 200
        assert cancelled.is_set()
        assert not sd_jobs.is_server_download_running("srv-conflict-del")
    finally:
        app.dependency_overrides.pop(require_reauth, None)


@pytest.mark.asyncio
async def test_cancel_endpoint_rbac(
    async_client: AsyncClient,
    db_session: AsyncSession,
    admin_user: User,
    tmp_path: Path,
) -> None:
    """
    EN: Verify download cancel endpoint enforces admin, server.update, or in-scope server.create permissions.
    JA: ダウンロードキャンセル API が admin、server.update、またはスコープ内 server.create 権限を厳格に要求することを検証する。
    """
    srv_dir_1 = tmp_path / "rbac_srv_1"
    srv_dir_2 = tmp_path / "rbac_srv_2"
    srv_dir_1.mkdir()
    srv_dir_2.mkdir()
    srv1 = MinecraftServer(
        id="srv-rbac-1",
        name="rbac-1",
        display_name="RBAC 1",
        directory=str(srv_dir_1),
        server_type="paper",
        mc_version="1.21.4",
        jar_file="paper.jar",
    )
    srv2 = MinecraftServer(
        id="srv-rbac-2",
        name="rbac-2",
        display_name="RBAC 2",
        directory=str(srv_dir_2),
        server_type="paper",
        mc_version="1.21.4",
        jar_file="paper.jar",
    )
    plain_user = User(username="plain_cancel_u", hashed_password="x", role="user", is_active=True)
    create_user = User(username="create_cancel_u", hashed_password="x", role="user", is_active=True)
    perm_create = Permission(key="server.create", description="create")
    role_scoped = Role(name="ScopedCreator", description="scoped create")
    db_session.add_all([srv1, srv2, plain_user, create_user, perm_create, role_scoped])
    await db_session.flush()
    db_session.add_all(
        [
            RolePermission(role_id=role_scoped.id, permission_id=perm_create.id),
            RoleServerScope(role_id=role_scoped.id, server_id="srv-rbac-1"),
            UserRole(user_id=create_user.id, role_id=role_scoped.id),
        ]
    )
    await db_session.commit()

    try:
        app.dependency_overrides[get_current_user] = lambda: plain_user
        r_forbidden = await async_client.post("/api/servers/srv-rbac-1/download/cancel")
        assert r_forbidden.status_code == 403
        assert r_forbidden.json()["detail"] == "i18n:auth.forbidden"

        app.dependency_overrides[get_current_user] = lambda: create_user
        r_out_of_scope = await async_client.post("/api/servers/srv-rbac-2/download/cancel")
        assert r_out_of_scope.status_code == 403

        r_in_scope = await async_client.post("/api/servers/srv-rbac-1/download/cancel")
        assert r_in_scope.status_code == 200
    finally:
        app.dependency_overrides[get_current_user] = lambda: admin_user


@pytest.mark.asyncio
async def test_download_jar_retry_when_idle_cleans_part_files_and_supersedes_notifications(
    async_client: AsyncClient,
    db_session: AsyncSession,
    admin_user: User,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    EN: Verify idle download-jar retry succeeds without task_types TypeError, removes stale .part files,
        and marks prior failed server notifications as superseded and read for the actor.
    JA: 非稼働時の download-jar 再試行が 500 エラーを起こさず開始し、残存 .part ファイル削除と
        過去の失敗通知に対する再試行済みマーク・既読化を行うことを検証する。
    """
    from models import NotificationRead

    srv_dir = tmp_path / "bedrock_idle_retry"
    srv_dir.mkdir(parents=True)
    stale_part = srv_dir / "bedrock-server-1.26.70.3.zip.part"
    keep_file = srv_dir / "server.properties"
    stale_part.write_bytes(b"partial-data")
    keep_file.write_text("level-name=Bedrock level\n", encoding="utf-8")

    srv = MinecraftServer(
        id="srv-idle-retry",
        name="bedrock-idle-retry",
        display_name="Bedrock Idle Retry",
        directory=str(srv_dir),
        server_type="bedrock",
        mc_version="",
        jar_file="",
        launch_file="",
    )
    failed_notif = Notification(
        id="notif-idle-fail",
        server_id="srv-idle-retry",
        type="server",
        status="failed",
        progress=0,
        title="i18n:servers.server_setup_notif_title?server=Bedrock",
        message="i18n:notifications.interrupted_by_restart",
        detail=json.dumps({"retry_endpoint": "/servers/srv-idle-retry/download-jar"}),
    )
    db_session.add_all([srv, failed_notif])
    await db_session.commit()

    dl_started = asyncio.Event()

    async def _fake_download(target_srv: MinecraftServer, task_id: str = "") -> bool:
        assert target_srv.id == "srv-idle-retry"
        assert task_id
        dl_started.set()
        return True

    monkeypatch.setattr("routers.servers._download_jar_for_server", _fake_download)

    resp = await async_client.post("/api/servers/srv-idle-retry/download-jar")
    assert resp.status_code == 200
    assert resp.json()["message"] == "i18n:api.servers.download_started"

    await asyncio.wait_for(dl_started.wait(), timeout=2.0)
    await asyncio.sleep(0.05)

    assert not stale_part.exists()
    assert keep_file.exists()

    refreshed = (
        await db_session.execute(select(Notification).where(Notification.id == "notif-idle-fail"))
    ).scalar_one()
    detail_obj = json.loads(refreshed.detail or "{}")
    assert detail_obj.get("superseded_by_retry") is True

    read_row = (
        await db_session.execute(
            select(NotificationRead).where(
                NotificationRead.notification_id == "notif-idle-fail",
                NotificationRead.user_id == admin_user.id,
            )
        )
    ).scalar_one_or_none()
    assert read_row is not None
    TaskManager.purge_server_tasks("srv-idle-retry")


@pytest.mark.asyncio
async def test_delete_incomplete_server_when_idle_and_with_fk_constraints(
    async_client: AsyncClient,
    db_session: AsyncSession,
    admin_user: User,
    tmp_path: Path,
) -> None:
    """
    EN: Verify deleting an idle incomplete Bedrock server succeeds under PRAGMA foreign_keys=ON even when rows
        exist across all dependent tables, and removes both files and in-memory TaskManager records.
    JA: 非稼働状態の未完成 Bedrock サーバーに対し、PRAGMA foreign_keys=ON かつ全依存テーブルにレコードが
        存在する状態でも HTTP 200 で完全削除できることを検証する。
    """
    from models import (
        AlertIncident,
        AlertIncidentEntry,
        AlertRule,
        AutomationConfirmation,
        AutomationExecutionLog,
        AutomationProfile,
        Backup,
        BackupProfile,
        DiscordCredentialSet,
        ImportSession,
        NotificationRead,
        Permission,
        ScheduledTask,
        ServerMetric,
        ServerMetricEvent,
        ServerTag,
        UserPermissionGrant,
    )
    from sqlalchemy import text

    await db_session.execute(text("PRAGMA foreign_keys=ON"))

    srv_dir = tmp_path / "bedrock_idle_delete"
    srv_dir.mkdir(parents=True)
    (srv_dir / "incomplete.part").write_bytes(b"abc")

    srv = MinecraftServer(
        id="srv-idle-del",
        name="bedrock-idle-del",
        display_name="Bedrock Idle Del",
        directory=str(srv_dir),
        server_type="bedrock",
        mc_version="",
        jar_file="",
        launch_file="",
        status="stopped",
    )
    perm = Permission(key="server.view_del_test", description="test")
    bk_prof = BackupProfile(id="bp-del-1", server_id="srv-idle-del", name="Daily")
    sched_prof = AutomationProfile(id="sp-del-1", server_id="srv-idle-del", name="Restart")
    alert_rule = AlertRule(id="ar-del-1", server_id="srv-idle-del", name="High CPU", metric="cpu")
    notif = Notification(
        id="notif-del-1",
        server_id="srv-idle-del",
        type="server",
        status="failed",
        title="Setup failed",
        message="Timed out",
    )
    db_session.add_all([srv, perm, bk_prof, sched_prof, alert_rule, notif])
    await db_session.flush()

    alert_inc = AlertIncident(
        id="ai-del-1",
        rule_id=alert_rule.id,
        server_id="srv-idle-del",
        metric="cpu",
        severity="warning",
        status="open",
    )
    db_session.add_all(
        [
            alert_inc,
            AlertIncidentEntry(incident_id="ai-del-1", entry_type="comment", body="test"),
            Backup(id="bk-del-1", server_id="srv-idle-del", profile_id=bk_prof.id, name="b1", path="/tmp/b1.zip"),
            AutomationConfirmation(
                id="sc-del-1",
                profile_id=sched_prof.id,
                server_id="srv-idle-del",
                status="pending",
                expires_at=sd_jobs.datetime.now(sd_jobs.timezone.utc),
            ),
            AutomationExecutionLog(profile_id=sched_prof.id, server_id="srv-idle-del", profile_name="Restart"),
            ScheduledTask(id="st-del-1", server_id="srv-idle-del", name="Stop", task_type="stop", cron_expression="0 * * * *"),
            NotificationRead(notification_id=notif.id, user_id=admin_user.id),
            ServerTag(server_id="srv-idle-del", name="broken"),
            DiscordCredentialSet(name="hook-del", scope="server", server_id="srv-idle-del", secret_value="x"),
            ServerMetric(server_id="srv-idle-del", cpu_percent=1.0),
            ServerMetricEvent(server_id="srv-idle-del", event_type="crash", label="err"),
            UserPermissionGrant(user_id=admin_user.id, permission_id=perm.id, server_id="srv-idle-del"),
            AuditLog(user_id=admin_user.id, action="server_create", target="bedrock-idle-del", server_id="srv-idle-del"),
            ImportSession(user_id=admin_user.id, import_type="archive", server_id="srv-idle-del"),
        ]
    )
    await db_session.commit()

    stale_task = TaskManager.create(label="Idle Del", task_type="backup", server_id="srv-idle-del", detail="done")
    TaskManager.error(stale_task.id, "failed")

    app.dependency_overrides[require_reauth] = lambda: admin_user
    try:
        del_resp = await async_client.delete("/api/servers/srv-idle-del?delete_files=true")
        assert del_resp.status_code == 200
        assert del_resp.json()["message"] == "i18n:api.servers.deleted_removing_files"
        await server_removal.wait_for_all()
        assert not srv_dir.exists()
        assert TaskManager.get(stale_task.id) is None
        remaining = (
            await db_session.execute(select(MinecraftServer).where(MinecraftServer.id == "srv-idle-del"))
        ).scalar_one_or_none()
        assert remaining is None
    finally:
        app.dependency_overrides.pop(require_reauth, None)
