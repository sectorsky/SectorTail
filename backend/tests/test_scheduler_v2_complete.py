"""
EN: Comprehensive test suite for scheduler v2 execution controls, schedule windows, condition modifiers,
    confirmation approval/rejection/expiry lifecycle, telemetry cache, and event bridges.
JA: スケジューラ v2 の実行制御・時間帯ウィンドウ・条件修飾子・実行前承認フロー (承認/拒否/期限切れ)・
    ライブテレメトリキャッシュおよびイベント連携を網羅検証するテストスイート。
"""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import database as db_module
import pytest
from core.security import create_access_token, decode_access_token, hash_password
from database import Base, get_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import AuditLog, MinecraftServer, Notification, SchedulerConfirmation, SchedulerProfile, User
from services import session_registry
from services.metrics_service import _LATEST_METRICS, clear_latest_metrics, get_latest_metrics
from services.scheduler_engine import evaluate_conditions
from services.scheduler_engine.cron_utils import is_within_schedule_window, next_runs_for_schedule
from services.scheduler_engine.legacy_resource_monitor import _check_manual_condition_profile
from services.scheduler_engine.models import ConditionLeaf
from services.scheduler_engine.runtime_resolver import build_runtime_state
from services.scheduler_engine.server_status_bridge import emit_server_status_change
from services.scheduler_engine.state_tracker import SchedulerStateTracker
from services.scheduler_engine.task_handlers import TaskExecContext, run_task
from services.scheduler_service import SchedulerService
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


async def _make_test_db(tmp_path: Path):
    """
    EN: Create an isolated temporary SQLite async engine and session maker for scheduler tests.
    JA: スケジューラテスト専用の独立した一時 SQLite 非同期エンジンとセッションファクトリを作成する。
    """
    db_path = tmp_path / "scheduler_v2_test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(engine, expire_on_commit=False)
    return engine, session_maker


def _patch_async_session_local(monkeypatch, session_maker):
    """
    EN: Redirect database.AsyncSessionLocal used inside background scheduler methods to the test DB.
    JA: バックグラウンドのスケジューラ処理が参照する database.AsyncSessionLocal をテスト用 DB へ差し替える。
    """
    monkeypatch.setattr(db_module, "AsyncSessionLocal", session_maker)


def test_schedule_window_and_next_runs_bounds():
    """
    EN: Verify start_at, end_at, and overnight daily time_window enforcement in cron_utils.
    JA: cron_utils における start_at / end_at 境界および日跨ぎ許可時間帯ウィンドウの判定・次回計算を検証する。
    """
    schedule = {
        "kind": "cron",
        "cron": "0 * * * *",
        "timezone": "Asia/Tokyo",
        "start_at": "2026-06-01T10:00:00+09:00",
        "end_at": "2026-06-01T12:00:00+09:00",
    }
    base = datetime(2026, 6, 1, 0, 0, tzinfo=timezone.utc)  # 09:00 JST
    runs = next_runs_for_schedule(schedule, count=5, base=base)
    assert len(runs) == 3  # 10:00, 11:00, 12:00 JST

    ok_before, reason_before = is_within_schedule_window(
        schedule,
        now=datetime(2026, 6, 1, 0, 30, tzinfo=timezone.utc),  # 09:30 JST
    )
    assert ok_before is False
    assert reason_before == "before_start_at"

    ok_after, reason_after = is_within_schedule_window(
        schedule,
        now=datetime(2026, 6, 1, 3, 1, tzinfo=timezone.utc),  # 12:01 JST
    )
    assert ok_after is False
    assert reason_after == "after_end_at"

    overnight = {
        "kind": "cron",
        "cron": "0 * * * *",
        "timezone": "Asia/Tokyo",
        "time_window_start": "22:00",
        "time_window_end": "06:00",
    }
    # 23:30 JST = 14:30 UTC -> allowed; 03:00 JST = 18:00 UTC -> allowed; 12:00 JST = 03:00 UTC -> blocked
    assert is_within_schedule_window(overnight, now=datetime(2026, 6, 1, 14, 30, tzinfo=timezone.utc)) == (True, "")
    assert is_within_schedule_window(overnight, now=datetime(2026, 6, 1, 18, 0, tzinfo=timezone.utc)) == (True, "")
    assert is_within_schedule_window(overnight, now=datetime(2026, 6, 1, 3, 0, tzinfo=timezone.utc)) == (
        False,
        "outside_time_window",
    )


def test_condition_missing_metric_and_stopped_mc_perf_with_negate():
    """
    EN: Missing metrics, unsupported conditions, and stopped-server mc_perf conditions evaluate to False even when negated.
    JA: 欠測メトリクス・未対応条件・停止中サーバーの mc_perf 条件は negate=True 時でも False になることを検証する。
    """
    tracker = SchedulerStateTracker()
    reasons: list[str] = []

    missing_neg = ConditionLeaf(id="l1", category="host", kind="cpu_percent", operator="ge", value=80, negate=True)
    assert evaluate_conditions(missing_neg, {"server_id": "s1", "metrics": {}}, tracker, reasons) is False
    assert any("missing_metric:host.cpu_percent" in r for r in reasons)

    stopped_tps = ConditionLeaf(id="l2", category="mc_perf", kind="tps", operator="lt", value=18, negate=True)
    assert (
        evaluate_conditions(
            stopped_tps,
            {"server_id": "s1", "server_status": "stopped", "metrics": {"mc_tps": 10.0}},
            tracker,
            reasons,
        )
        is False
    )

    unsupported = ConditionLeaf(id="l3", category="custom_unknown", kind="x", operator="eq", value=1, negate=True)
    assert evaluate_conditions(unsupported, {"server_id": "s1", "metrics": {}}, tracker, reasons) is False


def test_condition_modifiers_debounce_edge_cooldown_and_failures():
    """
    EN: Verify rising/falling/recovered/changed/increased/decreased edges, debounce delay, per-leaf cooldown,
        continuous threshold duration on fluctuating values, and consecutive start failure counting.
    JA: エッジ判定 (rising/falling/recovered/changed/increased/decreased)・デバウンス・リーフ単位クールダウン・
        数値微変動下での連続成立秒数および連続起動失敗カウントを検証する。
    """
    tracker = SchedulerStateTracker()

    # Rising edge
    rising = ConditionLeaf(id="edge_rise", category="host", kind="cpu_percent", operator="ge", value=80, edge="rising")
    assert evaluate_conditions(rising, {"profile_id": "p1", "server_id": "s1", "metrics": {"host_cpu_percent": 50}}, tracker) is False
    assert evaluate_conditions(rising, {"profile_id": "p1", "server_id": "s1", "metrics": {"host_cpu_percent": 85}}, tracker) is True
    assert evaluate_conditions(rising, {"profile_id": "p1", "server_id": "s1", "metrics": {"host_cpu_percent": 90}}, tracker) is False

    # Recovered edge (True -> False)
    rec = ConditionLeaf(id="edge_rec", category="host", kind="cpu_percent", operator="ge", value=80, edge="recovered")
    assert evaluate_conditions(rec, {"profile_id": "p1", "server_id": "s1", "metrics": {"host_cpu_percent": 90}}, tracker) is False
    assert evaluate_conditions(rec, {"profile_id": "p1", "server_id": "s1", "metrics": {"host_cpu_percent": 40}}, tracker) is True

    # Increased edge on player count
    inc = ConditionLeaf(id="edge_inc", category="player", kind="count", operator="ge", value=1, edge="increased")
    assert evaluate_conditions(inc, {"profile_id": "p1", "server_id": "s1", "metrics": {"player_count": 2}}, tracker) is False
    assert evaluate_conditions(inc, {"profile_id": "p1", "server_id": "s1", "metrics": {"player_count": 4}}, tracker) is True
    assert evaluate_conditions(inc, {"profile_id": "p1", "server_id": "s1", "metrics": {"player_count": 3}}, tracker) is False

    # Per-leaf cooldown even with negate=True
    neg_cd = ConditionLeaf(
        id="neg_cd",
        category="host",
        kind="cpu_percent",
        operator="ge",
        value=80,
        negate=True,
        cooldown_seconds=60,
    )
    assert evaluate_conditions(neg_cd, {"profile_id": "p1", "server_id": "s1", "metrics": {"host_cpu_percent": 20}}, tracker) is True
    cd_reasons: list[str] = []
    assert (
        evaluate_conditions(
            neg_cd,
            {"profile_id": "p1", "server_id": "s1", "metrics": {"host_cpu_percent": 20}},
            tracker,
            cd_reasons,
        )
        is False
    )
    assert any("leaf_cooldown:" in r for r in cd_reasons)

    # Debounce delay requires sustained stability across interval
    deb = ConditionLeaf(id="deb1", category="host", kind="cpu_percent", operator="ge", value=80, debounce_seconds=30)
    assert evaluate_conditions(deb, {"profile_id": "p1", "server_id": "s1", "metrics": {"host_cpu_percent": 90}}, tracker) is False
    leaf_key = "p1:deb1"
    st = tracker.get_leaf_state("s1", leaf_key)
    assert st is not None
    st["pending_since"] = datetime.now(timezone.utc) - timedelta(seconds=35)
    tracker.set_leaf_state("s1", leaf_key, st)
    assert evaluate_conditions(deb, {"profile_id": "p1", "server_id": "s1", "metrics": {"host_cpu_percent": 92}}, tracker) is True

    # Duration_seconds preserves timer when metric fluctuates while staying >= threshold
    dur_leaf = ConditionLeaf(id="dur1", category="host", kind="cpu_percent", operator="ge", value=80, duration_seconds=20)
    assert evaluate_conditions(dur_leaf, {"profile_id": "p1", "server_id": "s1", "metrics": {"host_cpu_percent": 82}}, tracker) is False
    tracker._sustained_true[("s1", "p1:dur1:dur")] = datetime.now(timezone.utc) - timedelta(seconds=25)
    assert evaluate_conditions(dur_leaf, {"profile_id": "p1", "server_id": "s1", "metrics": {"host_cpu_percent": 87}}, tracker) is True

    # Consecutive start failures tracked via status transitions
    emit_server_status_change(tracker, "s1", "starting", "stopped")
    emit_server_status_change(tracker, "s1", "starting", "crashed")
    fail_leaf = ConditionLeaf(
        id="fail1",
        category="server_state",
        kind="consecutive_start_failed",
        operator="ge",
        value=2,
    )
    assert evaluate_conditions(fail_leaf, {"profile_id": "p1", "server_id": "s1", "metrics": {}}, tracker) is True
    emit_server_status_change(tracker, "s1", "starting", "running")
    assert evaluate_conditions(fail_leaf, {"profile_id": "p1", "server_id": "s1", "metrics": {}}, tracker) is False


@pytest.mark.asyncio
async def test_scheduler_exclusive_release_and_maintenance_mode(tmp_path, monkeypatch):
    """
    EN: Verify exclusive_group lock releases after task exceptions and only_when_maintenance gates execution.
    JA: exclusive_group ロックが例外発生時にも解放されること、および only_when_maintenance がメンテナンスフラグで制御されることを検証する。
    """
    engine, session_maker = await _make_test_db(tmp_path)
    _patch_async_session_local(monkeypatch, session_maker)
    sched = SchedulerService()
    sched.tracker = SchedulerStateTracker()

    async with session_maker() as session:
        srv = MinecraftServer(
            id="srv-maint",
            name="maint",
            display_name="Maint",
            server_type="vanilla",
            port=25565,
            directory=str(tmp_path / "srv"),
            maintenance_mode=False,
        )
        session.add(srv)

        trig_maint = {
            "version": 2,
            "schedule": {"kind": "cron", "cron": "0 3 * * *"},
            "conditions": {"id": "g", "type": "group", "op": "and", "children": []},
            "execution": {"only_when_maintenance": True, "exclusive_group": "grpA"},
            "targets": {"mode": "single", "server_ids": ["srv-maint"]},
        }
        prof = SchedulerProfile(
            id="prof-maint",
            server_id="srv-maint",
            name="maint-task",
            trigger_type="composite",
            trigger_config=json.dumps(trig_maint),
            tasks=json.dumps([{"type": "wait", "seconds": 0}]),
            is_enabled=True,
        )
        session.add(prof)
        await session.commit()

    ran_servers: list[str | None] = []

    async def _fake_run_tasks(db, profile, server_id, *, run_mode="normal"):
        ran_servers.append(server_id)
        if server_id == "boom":
            raise RuntimeError("boom")

    monkeypatch.setattr("services.scheduler_service.run_profile_tasks", _fake_run_tasks)

    # Blocked when maintenance_mode=False, and exclusive_group lock must be released cleanly.
    await sched._execute_profile("prof-maint", run_mode="manual")
    assert ran_servers == []
    assert sched.tracker._exclusive.get("grpA") is None

    # Enable maintenance_mode=True -> executes
    async with session_maker() as session:
        srv = await session.get(MinecraftServer, "srv-maint")
        srv.maintenance_mode = True
        await session.commit()

    await sched._execute_profile("prof-maint", run_mode="manual")
    assert ran_servers == ["srv-maint"]
    assert sched.tracker._exclusive.get("grpA") is None

    # Raise inside run_profile_tasks -> finally must still release exclusive_group lock.
    async def _failing_run_tasks(db, profile, server_id, *, run_mode="normal"):
        raise RuntimeError("task exploded")

    monkeypatch.setattr("services.scheduler_service.run_profile_tasks", _failing_run_tasks)
    res_err = await sched._execute_profile("prof-maint", run_mode="manual")
    assert res_err["status"] == "failed"
    assert sched.tracker._exclusive.get("grpA") is None

    await engine.dispose()


@pytest.mark.asyncio
async def test_scheduler_if_already_running_policies(tmp_path, monkeypatch):
    """
    EN: Verify skip, wait, and cancel_previous concurrency policies while a profile execution is in flight.
    JA: 実行中重複発生時の skip / wait / cancel_previous 同時実行制御ポリシーの挙動を検証する。
    """
    engine, session_maker = await _make_test_db(tmp_path)
    _patch_async_session_local(monkeypatch, session_maker)
    sched = SchedulerService()
    sched.tracker = SchedulerStateTracker()

    async with session_maker() as session:
        for policy in ("skip", "wait", "cancel_previous"):
            trig = {
                "version": 2,
                "schedule": {"kind": "manual"},
                "conditions": {"id": "g", "type": "group", "op": "and", "children": []},
                "execution": {"if_already_running": policy, "exclusive_group": f"g-{policy}"},
                "targets": {"mode": "global", "server_ids": []},
            }
            session.add(
                SchedulerProfile(
                    id=f"p-{policy}",
                    server_id=None,
                    name=f"Policy {policy}",
                    trigger_type="composite",
                    trigger_config=json.dumps(trig),
                    tasks=json.dumps([]),
                    is_enabled=True,
                )
            )
        await session.commit()

    entered = asyncio.Event()
    release = asyncio.Event()
    executions: list[str] = []

    async def _slow_tasks(db, profile, server_id, *, run_mode="normal"):
        executions.append(f"start:{profile.id}:{len(executions)}")
        entered.set()
        await release.wait()
        executions.append(f"end:{profile.id}")

    monkeypatch.setattr("services.scheduler_service.run_profile_tasks", _slow_tasks)

    # 1. skip policy
    t1 = asyncio.create_task(sched._execute_profile("p-skip", run_mode="manual"))
    await entered.wait()
    res2 = await sched._execute_profile("p-skip", run_mode="manual")
    assert res2 == {"status": "suppressed", "reason": "already_running"}
    release.set()
    await t1

    # 2. cancel_previous policy
    entered.clear()
    release.clear()
    t_old = asyncio.create_task(sched._execute_profile("p-cancel_previous", run_mode="manual"))
    await entered.wait()
    release.set()  # Allow new invocation to finish immediately after cancelling previous
    t_new = asyncio.create_task(sched._execute_profile("p-cancel_previous", run_mode="manual"))
    res_new = await t_new
    assert res_new["status"] == "success"
    with pytest.raises(asyncio.CancelledError):
        await t_old
    assert sched.tracker._exclusive.get("g-cancel_previous") is None

    # 3. wait policy executes second invocation sequentially
    entered.clear()
    release.clear()
    before_wait = len(executions)
    t_w1 = asyncio.create_task(sched._execute_profile("p-wait", run_mode="manual"))
    await entered.wait()
    t_w2 = asyncio.create_task(sched._execute_profile("p-wait", run_mode="manual"))
    await asyncio.sleep(0.05)
    release.set()
    await asyncio.gather(t_w1, t_w2)
    wait_events = [e for e in executions[before_wait:] if "p-wait" in e]
    assert wait_events.count("end:p-wait") == 2

    await engine.dispose()


@pytest.mark.asyncio
async def test_scheduler_confirmation_lifecycle_and_api(tmp_path, monkeypatch):
    """
    EN: Verify end-to-end require_confirmation creation, API listing, approve execution, reject, and TTL expiry.
    JA: require_confirmation による承認レコード・通知作成、一覧API、承認時実行、拒否時中止、期限切れ処理を統合検証する。
    """
    engine, session_maker = await _make_test_db(tmp_path)
    _patch_async_session_local(monkeypatch, session_maker)
    sched = SchedulerService()
    sched.tracker = SchedulerStateTracker()

    async with session_maker() as session:
        admin = User(
            id="admin-1",
            username="admin",
            display_name="Admin",
            hashed_password=hash_password("AdminPass123!"),
            role="admin",
            is_active=True,
        )
        srv = MinecraftServer(
            id="srv-conf",
            name="conf-srv",
            display_name="Conf Server",
            server_type="paper",
            port=25570,
            directory=str(tmp_path / "srv"),
        )
        trig = {
            "version": 2,
            "schedule": {"kind": "manual"},
            "conditions": {"id": "g", "type": "group", "op": "and", "children": []},
            "execution": {"require_confirmation": True},
            "targets": {"mode": "single", "server_ids": ["srv-conf"]},
        }
        prof = SchedulerProfile(
            id="prof-conf",
            server_id="srv-conf",
            name="Confirm Profile",
            trigger_type="composite",
            trigger_config=json.dumps(trig),
            tasks=json.dumps([{"type": "wait", "seconds": 0}]),
            is_enabled=True,
        )
        session.add_all([admin, srv, prof])
        await session.flush()
        token = create_access_token({"sub": "admin", "role": "admin"})
        jti = decode_access_token(token)["jti"]
        await session_registry.register_session(session, admin, jti, ip_address="127.0.0.1")
        await session.commit()

    ran_modes: list[str] = []

    async def _track_run(db, profile, server_id, *, run_mode="normal"):
        ran_modes.append(run_mode)

    monkeypatch.setattr("services.scheduler_service.run_profile_tasks", _track_run)

    @asynccontextmanager
    async def _dummy_lifespan(a):
        yield

    orig_lifespan = app.router.lifespan_context
    app.router.lifespan_context = _dummy_lifespan
    app.state.scheduler = sched

    async def _override_get_db():
        async with session_maker() as s:
            yield s

    monkeypatch.setattr(db_module, "get_db", _override_get_db)
    app.dependency_overrides[get_db] = _override_get_db
    headers = {"Authorization": f"Bearer {token}"}

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # Test safe dry-run bypasses confirmation
            res_safe = await client.post(
                "/api/scheduler/profiles/prof-conf/run-now",
                headers=headers,
                json={"run_mode": "test_safe"},
            )
            assert res_safe.status_code == 200
            assert ran_modes == ["test_safe"]

            # Invalid and removed legacy test_real run_mode values must be rejected with 422
            for rejected_mode in ("invalid_mode", "test_real"):
                res_bad = await client.post(
                    "/api/scheduler/profiles/prof-conf/run-now",
                    headers=headers,
                    json={"run_mode": rejected_mode},
                )
                assert res_bad.status_code == 422

            # Manual run creates pending confirmation
            res_req = await client.post(
                "/api/scheduler/profiles/prof-conf/run-now",
                headers=headers,
                json={"run_mode": "manual"},
            )
            assert res_req.status_code == 200
            data_req = res_req.json()
            assert data_req["status"] == "awaiting_confirmation"
            conf_id = data_req["confirmation_id"]

            # List pending confirmations
            res_list = await client.get("/api/scheduler/confirmations?status=pending", headers=headers)
            assert res_list.status_code == 200
            items = res_list.json()
            assert len(items) == 1
            assert items[0]["id"] == conf_id
            assert items[0]["profile_name"] == "Confirm Profile"

            # Verify notification created with confirmation_id
            async with session_maker() as s:
                notifs = (await s.execute(select(Notification).where(Notification.type == "schedule_confirmation"))).scalars().all()
                assert len(notifs) == 1
                assert json.loads(notifs[0].detail)["confirmation_id"] == conf_id

            # Approve executes tasks
            res_app = await client.post(f"/api/scheduler/confirmations/{conf_id}/approve", headers=headers)
            assert res_app.status_code == 200
            assert res_app.json()["status"] == "approved"
            await asyncio.sleep(0.1)
            assert ran_modes == ["test_safe", "manual"]

            # Duplicate approve returns 409
            res_dup = await client.post(f"/api/scheduler/confirmations/{conf_id}/approve", headers=headers)
            assert res_dup.status_code == 409

            # Second request -> reject
            res_req2 = await client.post(
                "/api/scheduler/profiles/prof-conf/run-now",
                headers=headers,
                json={"run_mode": "manual"},
            )
            conf_id2 = res_req2.json()["confirmation_id"]
            res_rej = await client.post(f"/api/scheduler/confirmations/{conf_id2}/reject", headers=headers)
            assert res_rej.status_code == 200
            assert res_rej.json()["status"] == "rejected"
            await asyncio.sleep(0.05)
            assert ran_modes == ["test_safe", "manual"]  # Not re-executed

            # Expired confirmation transitions cleanly
            async with session_maker() as s:
                expired_conf = SchedulerConfirmation(
                    id="conf-exp-1",
                    profile_id="prof-conf",
                    server_id="srv-conf",
                    status="pending",
                    run_context_json='{"run_mode":"manual"}',
                    requested_at=datetime.now(timezone.utc) - timedelta(hours=2),
                    expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
                )
                s.add(expired_conf)
                await s.commit()

            res_exp = await client.post("/api/scheduler/confirmations/conf-exp-1/approve", headers=headers)
            assert res_exp.status_code == 409
    finally:
        app.dependency_overrides.clear()
        app.router.lifespan_context = orig_lifespan
        await engine.dispose()


@pytest.mark.asyncio
async def test_test_safe_dry_run_skips_side_effect_tasks(db_session):
    """
    EN: Verify test_safe run_mode skips side-effect and DB-writing tasks (including command and notify).
    JA: test_safe 実行モード時に副作用および DB 書き込みを伴うタスク（command / notify 等）が安全にスキップされることを検証する。
    """
    ctx = TaskExecContext(
        db=db_session,
        profile=None,
        notif_id="n1",
        task={"task_type": "command", "params": {"command": "stop"}},
        default_server=None,
        run_mode="test_safe",
    )
    res = await run_task(ctx)
    assert res.skipped is True
    assert res.detail["run_mode"] == "test_safe"

    ctx_notify = TaskExecContext(
        db=db_session,
        profile=None,
        notif_id="n2",
        task={"task_type": "notify", "params": {"title": "Dry", "body": "Body", "category": "info"}},
        default_server=None,
        run_mode="test_safe",
    )
    res_notify = await run_task(ctx_notify)
    assert res_notify.skipped is True
    assert res_notify.detail["run_mode"] == "test_safe"
    notif_rows = (await db_session.execute(select(Notification))).scalars().all()
    assert notif_rows == []


@pytest.mark.asyncio
async def test_legacy_resource_monitor_multi_target_and_dependencies(tmp_path):
    """
    EN: Verify legacy_resource_monitor evaluates manual composite profiles against tag targets and dependency snapshots.
    JA: legacy_resource_monitor がタグ対象解決・時間帯チェック・依存タスクステータスを含めて条件評価することを検証する。
    """
    tracker = SchedulerStateTracker()
    srv1 = MinecraftServer(
        id="srv-m1",
        name="m1",
        display_name="M1",
        server_type="paper",
        port=25580,
        status="running",
        directory=str(tmp_path),
    )
    trig = {
        "version": 2,
        "schedule": {"kind": "manual", "timezone": "UTC"},
        "conditions": {
            "id": "g",
            "type": "group",
            "op": "and",
            "children": [
                {"id": "dep1", "type": "leaf", "category": "dependency", "kind": "task_succeeded", "operator": "eq", "value": "upstream-prof"}
            ],
        },
        "execution": {},
        "targets": {"mode": "all"},
    }
    prof = SchedulerProfile(
        id="prof-mon",
        server_id=None,
        name="Mon",
        trigger_type="composite",
        trigger_config=json.dumps(trig),
        tasks="[]",
        is_enabled=True,
    )

    fired_ids: list[str] = []

    async def _fake_exec(pid: str):
        fired_ids.append(pid)

    await _check_manual_condition_profile(
        prof,
        tracker,
        _fake_exec,
        all_servers=[srv1],
        deps_snapshot={"upstream-prof": {"status": "success"}},
    )
    await asyncio.sleep(0.05)
    assert fired_ids == ["prof-mon"]


def test_metrics_cache_runtime_resolver_telemetry(monkeypatch):
    """
    EN: Verify build_runtime_state reflects _LATEST_METRICS only when server process is running, not fabricated defaults.
    JA: build_runtime_state が稼働中の最新実測キャッシュのみを参照し、停止・未計測時は None を返すことを検証する。
    """
    from types import SimpleNamespace

    srv_id = "srv-telemetry-1"
    clear_latest_metrics(srv_id)
    rt_stopped = build_runtime_state(srv_id)
    assert rt_stopped["metrics"].get("mc_tps") is None
    assert rt_stopped["metrics"].get("mc_mspt") is None

    _LATEST_METRICS[srv_id] = {"mc_tps": 19.5, "mc_mspt": 22.0, "mc_entity_count": 42}
    cached = get_latest_metrics(srv_id)
    assert cached["mc_tps"] == 19.5

    fake_proc = SimpleNamespace(
        status="running",
        player_names=[],
        cpu_percent=12.0,
        memory_mb=512.0,
        last_exit_code=0,
        log_buffer=[],
        get_resource_usage=lambda: {"cpu": 12.0, "memory_mb": 512.0},
    )
    monkeypatch.setattr("services.minecraft.MinecraftManager.get", lambda sid: fake_proc if sid == srv_id else None)
    rt_running = build_runtime_state(srv_id)
    assert rt_running["metrics"]["mc_tps"] == 19.5
    assert rt_running["metrics"]["mc_mspt"] == 22.0
    assert rt_running["metrics"]["mc_entity_count"] == 42

    clear_latest_metrics(srv_id)


@pytest.mark.asyncio
async def test_dry_run_simulator_virtual_state_script_and_zero_side_effects(tmp_path, monkeypatch):
    """
    EN: Verify the standalone dry-run API chains virtual server power state, advances wait clock in zero real time,
        intercepts OS reboot scripts, evaluates injected mock events, and leaves DB/tracker/cache completely untouched.
    JA: 独立ドライラン API が仮想サーバー起動状態遷移・仮想時計進行・OS 再起動スクリプト抑止・仮想イベント注入を行い、
        DB・トラッカー・キャッシュ等へ一切の副作用を与えないことを検証する。
    """
    import subprocess
    import time

    from services.scheduler_engine import runtime_resolver

    engine, session_maker = await _make_test_db(tmp_path)
    _patch_async_session_local(monkeypatch, session_maker)

    sched = SchedulerService()
    sched.tracker = SchedulerStateTracker()

    # Keep live server stopped while simulating virtual running overrides, and guard against real subprocess spawning
    monkeypatch.setattr("services.minecraft.MinecraftManager.get", lambda sid: None)

    def _forbid_subprocess(*args, **kwargs):
        raise AssertionError("Dry-run simulation must never spawn OS subprocesses")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", _forbid_subprocess)
    monkeypatch.setattr(asyncio, "create_subprocess_shell", _forbid_subprocess)
    monkeypatch.setattr(subprocess, "Popen", _forbid_subprocess)
    monkeypatch.setattr(subprocess, "run", _forbid_subprocess)

    # Seed sentinel cache value to ensure read_only telemetry resolution does not mutate module state
    runtime_resolver._LAST_PLAYER_COUNT["srv-sim"] = 99

    async with session_maker() as session:
        admin = User(
            id="admin-sim",
            username="admin_sim",
            display_name="Admin Sim",
            hashed_password=hash_password("AdminPass123!"),
            role="admin",
            is_active=True,
        )
        srv = MinecraftServer(
            id="srv-sim",
            name="sim-srv",
            display_name="Sim Server",
            server_type="paper",
            port=25571,
            directory=str(tmp_path / "sim_srv"),
            maintenance_mode=False,
        )
        trig = {
            "version": 2,
            "schedule": {
                "kind": "cron",
                "cron": "0 * * * *",
                "timezone": "UTC",
                "start_at": "2026-06-01T10:00:00+00:00",
                "end_at": "2026-06-01T12:00:00+00:00",
            },
            "conditions": {
                "id": "g",
                "type": "group",
                "op": "and",
                "children": [
                    {"id": "c1", "type": "leaf", "category": "mc_perf", "kind": "tps", "operator": "lt", "value": 15.0},
                    {
                        "id": "c2",
                        "type": "leaf",
                        "category": "server_state",
                        "kind": "crashed",
                        "operator": "eq",
                        "value": True,
                        "within_seconds": 600,
                    },
                ],
            },
            "execution": {"only_when_maintenance": True, "require_confirmation": True},
            "targets": {"mode": "single", "server_ids": ["srv-sim"]},
        }
        tasks = [
            {"type": "command", "params": {"command": "say stopping"}},
            {"type": "server_stop"},
            {"type": "command", "params": {"command": "say after_stop"}},
            {"type": "wait", "params": {"mode": "relative", "seconds": 300}},
            {"type": "script", "params": {"script": "sudo reboot"}},
            {"type": "server_start"},
            {"type": "notify", "params": {"title": "Sim Notice", "body": "Simulated complete", "category": "info"}},
        ]
        prof = SchedulerProfile(
            id="prof-sim",
            server_id="srv-sim",
            name="Sim Pipeline",
            trigger_type="composite",
            trigger_config=json.dumps(trig),
            tasks=json.dumps(tasks),
            is_enabled=True,
            last_run=None,
        )
        session.add_all([admin, srv, prof])
        await session.flush()
        token = create_access_token({"sub": "admin_sim", "role": "admin"})
        jti = decode_access_token(token)["jti"]
        await session_registry.register_session(session, admin, jti, ip_address="127.0.0.1")
        await session.commit()

    @asynccontextmanager
    async def _dummy_lifespan(a):
        yield

    orig_lifespan = app.router.lifespan_context
    orig_sched = getattr(app.state, "scheduler", None)
    app.router.lifespan_context = _dummy_lifespan
    app.state.scheduler = sched

    async def _override_get_db():
        async with session_maker() as s:
            yield s

    monkeypatch.setattr(db_module, "get_db", _override_get_db)
    app.dependency_overrides[get_db] = _override_get_db
    headers = {"Authorization": f"Bearer {token}"}

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            t0 = time.monotonic()
            res = await client.post(
                "/api/scheduler/profiles/prof-sim/dry-run",
                headers=headers,
                json={
                    "bypass_conditions": False,
                    "mock_server_status": "running",
                    "mock_player_count": 3,
                    "mock_tps": 12.5,
                    "mock_maintenance_mode": True,
                    "simulated_now": "2026-06-01T11:00:00+00:00",
                    "mock_events": [
                        "server_state.crashed",
                        "host.host_started",
                        "update.server_update_detected",
                    ],
                },
            )
            elapsed = time.monotonic() - t0
            assert elapsed < 3.0  # wait=300s must advance virtual clock without real sleeping
            assert res.status_code == 200
            data = res.json()
            assert data["ok"] is True
            assert data["dry_run"] is True
            assert data["side_effects_guaranteed_zero"] is True
            assert data["schedule_check"]["within_window"] is True
            assert data["global_control_check"]["passed"] is True
            assert len(data["server_traces"]) == 1

            trace = data["server_traces"][0]
            assert trace["initial_server_status"] == "running"
            assert trace["final_virtual_server_status"] == "running"
            assert trace["condition_check"]["passed"] is True
            assert trace["guard_check"]["passed"] is True
            assert trace["would_execute"] is True
            assert trace["os_power_state"] == "rebooting_simulated"
            assert trace["os_reboot_count"] == 1

            steps = trace["task_steps"]
            assert len(steps) == 7
            # 1) command succeeds while virtually running
            assert steps[0]["status"] == "simulated"
            assert steps[0]["ok"] is True
            # 2) server_stop flips virtual state running -> stopped
            assert steps[1]["status_before"] == "running"
            assert steps[1]["status_after"] == "stopped"
            # 3) command skips cleanly while virtually stopped
            assert steps[2]["skipped"] is True
            assert steps[2]["message"] == "server_not_running_simulated"
            # 4) wait advances virtual clock by +300s instantaneously
            assert steps[3]["preview"]["computed_seconds"] == 300
            assert steps[3]["preview"]["zero_real_delay"] is True
            t_before = datetime.fromisoformat(steps[3]["clock_before"])
            t_after = datetime.fromisoformat(steps[3]["clock_after"])
            assert int((t_after - t_before).total_seconds()) == 300
            # 5) script reboot is intercepted without invoking subprocess
            assert steps[4]["os_power_simulated"] == "os_reboot"
            assert steps[4]["preview"]["subprocess_blocked"] is True
            assert steps[4]["status_after"] == "stopped"
            # 6) server_start restores virtual state to running
            assert steps[5]["status_after"] == "running"
            # 7) notify stays in preview with zero DB Notification inserts
            assert steps[6]["message"] == "simulated_notify_no_db_write"

        async with session_maker() as check_session:
            prof_after = await check_session.get(SchedulerProfile, "prof-sim")
            assert prof_after is not None and prof_after.last_run is None
            notif_rows = (await check_session.execute(select(Notification))).scalars().all()
            assert notif_rows == []
            audit_rows = (
                await check_session.execute(select(AuditLog).where(AuditLog.action == "scheduler.profile.dry_run"))
            ).scalars().all()
            assert len(audit_rows) == 1
            assert audit_rows[0].target == "Sim Pipeline"
            assert "prof-sim" in audit_rows[0].detail

        # Verify production scheduler tracker, run status cache, and telemetry caches remain unpolluted
        assert len(sched.tracker._events) == 0
        assert len(sched.tracker._run_history) == 0
        assert len(sched.tracker._external_events) == 0
        assert len(sched.tracker._leaf_states) == 0
        assert len(sched._run_history_status) == 0
        assert runtime_resolver._LAST_PLAYER_COUNT.get("srv-sim") == 99
    finally:
        runtime_resolver._LAST_PLAYER_COUNT.pop("srv-sim", None)
        app.dependency_overrides.pop(get_db, None)
        app.router.lifespan_context = orig_lifespan
        app.state.scheduler = orig_sched
        await engine.dispose()


@pytest.mark.asyncio
async def test_dry_run_simulator_bypass_conditions_and_permissions(tmp_path, monkeypatch):
    """
    EN: Verify bypass_conditions=True simulates task pipelines despite unmet schedules/conditions,
        and verify RBAC rejects users lacking scheduler read permission (403) while intercepting shutdown scripts.
    JA: bypass_conditions=True 時にウィンドウ外・条件不成立でも仮想タスクステップがシミュレーションされ、
        権限不足ユーザーへ 403 が返却されることと shutdown スクリプト抑止を検証する。
    """
    engine, session_maker = await _make_test_db(tmp_path)
    _patch_async_session_local(monkeypatch, session_maker)

    sched = SchedulerService()
    sched.tracker = SchedulerStateTracker()

    async with session_maker() as session:
        admin = User(
            id="admin-bp",
            username="admin_bp",
            display_name="Admin BP",
            hashed_password=hash_password("AdminPass123!"),
            role="admin",
            is_active=True,
        )
        viewer = User(
            id="user-bp",
            username="viewer_bp",
            display_name="Viewer BP",
            hashed_password=hash_password("UserPass123!"),
            role="user",
            is_active=True,
        )
        srv = MinecraftServer(
            id="srv-bp",
            name="bp-srv",
            display_name="BP Server",
            server_type="paper",
            port=25572,
            directory=str(tmp_path / "bp_srv"),
        )
        trig = {
            "version": 2,
            "schedule": {
                "kind": "cron",
                "cron": "0 * * * *",
                "timezone": "UTC",
                "start_at": "2099-01-01T00:00:00+00:00",
                "end_at": "2099-01-02T00:00:00+00:00",
            },
            "conditions": {
                "id": "g",
                "type": "group",
                "op": "and",
                "children": [
                    {"id": "c1", "type": "leaf", "category": "mc_perf", "kind": "tps", "operator": "lt", "value": 5.0},
                ],
            },
            "execution": {"only_when_maintenance": True},
            "targets": {"mode": "single", "server_ids": ["srv-bp"]},
        }
        prof = SchedulerProfile(
            id="prof-bp",
            server_id="srv-bp",
            name="Bypass Profile",
            trigger_type="composite",
            trigger_config=json.dumps(trig),
            tasks=json.dumps([{"type": "script", "params": {"script": "shutdown -h now"}}]),
            is_enabled=False,
        )
        session.add_all([admin, viewer, srv, prof])
        await session.flush()

        admin_tok = create_access_token({"sub": "admin_bp", "role": "admin"})
        viewer_tok = create_access_token({"sub": "viewer_bp", "role": "user"})
        await session_registry.register_session(session, admin, decode_access_token(admin_tok)["jti"], ip_address="127.0.0.1")
        await session_registry.register_session(session, viewer, decode_access_token(viewer_tok)["jti"], ip_address="127.0.0.1")
        await session.commit()

    @asynccontextmanager
    async def _dummy_lifespan(a):
        yield

    orig_lifespan = app.router.lifespan_context
    orig_sched = getattr(app.state, "scheduler", None)
    app.router.lifespan_context = _dummy_lifespan
    app.state.scheduler = sched

    async def _override_get_db():
        async with session_maker() as s:
            yield s

    monkeypatch.setattr(db_module, "get_db", _override_get_db)
    app.dependency_overrides[get_db] = _override_get_db

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            # Standard role without server.scheduler.read must be denied
            res_403 = await client.post(
                "/api/scheduler/profiles/prof-bp/dry-run",
                headers={"Authorization": f"Bearer {viewer_tok}"},
                json={},
            )
            assert res_403.status_code == 403

            # Non-bypass run fails schedule window and stops task pipeline cleanly
            res_blocked = await client.post(
                "/api/scheduler/profiles/prof-bp/dry-run",
                headers={"Authorization": f"Bearer {admin_tok}"},
                json={"bypass_conditions": False, "mock_server_status": "stopped"},
            )
            assert res_blocked.status_code == 200
            blocked_data = res_blocked.json()
            assert blocked_data["schedule_check"]["within_window"] is False
            assert blocked_data["server_traces"][0]["would_execute"] is False
            assert blocked_data["server_traces"][0]["task_steps"][0]["status"] == "blocked_by_conditions"

            # Bypass run forces task pipeline simulation and intercepts OS shutdown
            res_bypass = await client.post(
                "/api/scheduler/profiles/prof-bp/dry-run",
                headers={"Authorization": f"Bearer {admin_tok}"},
                json={"bypass_conditions": True, "mock_server_status": "running", "mock_tps": 20.0},
            )
            assert res_bypass.status_code == 200
            bp_data = res_bypass.json()
            trace = bp_data["server_traces"][0]
            assert trace["condition_check"]["passed"] is False
            assert trace["guard_check"]["passed"] is False
            assert trace["would_execute"] is True
            assert trace["os_power_state"] == "shutdown_simulated"
            assert trace["task_steps"][0]["os_power_simulated"] == "os_shutdown"
            assert trace["task_steps"][0]["status_after"] == "stopped"
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.router.lifespan_context = orig_lifespan
        app.state.scheduler = orig_sched
        await engine.dispose()
