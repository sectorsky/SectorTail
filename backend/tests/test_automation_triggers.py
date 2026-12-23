# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for event triggers, recent-event conditions, state changes, chains, and placeholder availability.
JA: イベントトリガー・直近イベント条件・状態の変化・連鎖・プレースホルダー可否の検証。
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import database as db_module
import pytest
import pytest_asyncio
from automation_helpers import MANUAL, group, leaf, make_profile, on_events
from core.security import get_current_user
from database import Base, get_db
from httpx import ASGITransport, AsyncClient
from main import app
from models import AutomationExecutionLog, MinecraftServer, Notification, User
from services import automation_service as service_module
from services.automation_engine import event_dispatcher
from services.automation_engine.loader import AutomationValidationError, context_availability, validate_definition
from services.automation_engine.log_event_bridge import scan_logs_and_record
from services.automation_engine.models import AutomationDefinition
from services.automation_engine.state_tracker import AutomationStateTracker
from services.automation_service import MAX_CHAIN_DEPTH, AutomationService
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

SRV = "srv-trigger"


class Harness:
    """
    EN: Automation service bound to a temporary database, with task execution replaced by a recorder.
    JA: 一時データベースに接続し、タスク実行を記録用の処理へ差し替えたオートメーションサービス。
    """

    def __init__(self, sessions: Any, service: AutomationService) -> None:
        self.sessions = sessions
        self.service = service
        self.runs: list[tuple[str, dict[str, Any]]] = []

    @property
    def tracker(self) -> AutomationStateTracker:
        return self.service.tracker

    async def add(self, *profiles: Any) -> None:
        async with self.sessions() as db:
            db.add_all(profiles)
            await db.commit()
        await self.service.reload_from_db()

    async def settle(self) -> None:
        while self.service.dispatcher._tasks:
            await asyncio.gather(*self.service.dispatcher._tasks)

    async def poll(self) -> list[str]:
        """
        EN: Poll once, wait for started runs, and return the automations that actually executed.
        JA: 1 回確認して起動した実行の完了を待ち、実際に実行されたオートメーションを返す。
        """
        before = len(self.runs)
        self.service.dispatcher.poll_events()
        await self.service.dispatcher.poll_states()
        await self.settle()
        return [run[0] for run in self.runs[before:]]

    async def rows(self, model: Any) -> list[Any]:
        async with self.sessions() as db:
            return list((await db.execute(select(model).order_by(model.id))).scalars().all())


@pytest_asyncio.fixture
async def harness(tmp_path: Path, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'triggers.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(db_module, "AsyncSessionLocal", sessions)
    h = Harness(sessions, AutomationService(AutomationStateTracker()))

    async def _record(db, profile, server_id, *, run_mode="normal", trigger_meta=None):
        h.runs.append((profile.id, dict(trigger_meta or {})))
        return {"status": "success", "results": [], "summary": "1/1"}

    monkeypatch.setattr(service_module, "run_profile_tasks", _record)
    async with sessions() as db:
        db.add(MinecraftServer(id=SRV, name=SRV, server_type="paper", port=25565, directory=str(tmp_path)))
        await db.commit()
    yield h
    await engine.dispose()


def _set_metrics(monkeypatch, **metrics: Any) -> None:
    def _runtime(server_id, *, read_only=False):
        return {"server_id": server_id or "", "server_status": "running", "metrics": dict(metrics), "online_players": []}

    monkeypatch.setattr(event_dispatcher, "build_runtime_state", _runtime)
    monkeypatch.setattr(service_module, "build_runtime_state", _runtime)


@pytest.mark.asyncio
async def test_any_registered_event_fires_and_filters_apply(harness):
    await harness.add(
        make_profile("either", on_events({"kind": "player.join"}, {"kind": "player.leave"}), server_id=SRV),
        make_profile(
            "only-alice",
            on_events({"kind": "player.join", "filter": {"operator": "one_of", "value": "alice, carol"}}),
            server_id=SRV,
        ),
    )
    harness.tracker.record_event(SRV, "player.join", meta={"player": "Bob"})
    harness.tracker.record_event(SRV, "player.leave", meta={"player": "Bob"})
    harness.tracker.record_event("other-server", "player.join", meta={"player": "Alice"})
    assert await harness.poll() == ["either", "either"]
    assert [meta["event_kind"] for _, meta in harness.runs] == ["player.join", "player.leave"]

    harness.tracker.record_event(SRV, "player.join", meta={"player": "ALICE"})
    assert sorted(await harness.poll()) == ["either", "only-alice"]


@pytest.mark.asyncio
async def test_events_before_saving_or_enabling_never_fire(harness):
    harness.tracker.record_event(SRV, "player.join", meta={"player": "Early"})
    profile = make_profile("late", on_events({"kind": "player.join"}), server_id=SRV)
    await harness.add(profile)
    assert await harness.poll() == []

    harness.tracker.record_event(SRV, "player.join", meta={"player": "Kept"})
    await harness.service.reload_from_db()  # An unrelated reload must not lose pending events
    assert await harness.poll() == ["late"]


@pytest.mark.asyncio
async def test_app_start_event_reaches_automations_loaded_after_start(harness):
    async with harness.sessions() as db:
        db.add(make_profile("on-boot", on_events({"kind": "system.app_started"})))
        await db.commit()
    harness.service.start()
    try:
        await harness.service.reload_from_db()
        await harness.poll()
        assert [run[0] for run in harness.runs] == ["on-boot"]
    finally:
        harness.service.stop()


@pytest.mark.asyncio
async def test_event_a_and_b_requires_both_within_the_window(harness):
    both = group(
        leaf("event", "player.join", within_seconds=60),
        leaf("event", "backup.completed", within_seconds=60),
    )
    trigger = on_events({"kind": "player.join"}, {"kind": "backup.completed"})
    await harness.add(make_profile("a-and-b", trigger, conditions=both, server_id=SRV))

    now = datetime.now(timezone.utc)
    harness.tracker.record_event(SRV, "player.join", at=now - timedelta(seconds=55), meta={"player": "Alice"})
    assert await harness.poll() == []
    harness.tracker.record_event(SRV, "backup.completed", at=now, meta={"backup_filename": "w.zip"})
    assert await harness.poll() == ["a-and-b"]
    # Context from the event that did not trigger the run is still available to placeholders
    assert harness.runs[-1][1]["player"] == "Alice"
    assert harness.runs[-1][1]["backup_filename"] == "w.zip"


@pytest.mark.asyncio
async def test_not_occurred_condition_and_minimum_count(harness):
    await harness.add(
        make_profile(
            "no-recent-backup",
            on_events({"kind": "player.last_left"}),
            conditions=group(leaf("event", "backup.completed", within_seconds=3600, negate=True)),
            server_id=SRV,
        ),
        make_profile(
            "crash-loop",
            on_events({"kind": "server_state.crashed"}),
            conditions=group(leaf("event", "server_state.crashed", within_seconds=600, occurrences=3)),
            server_id=SRV,
        ),
    )
    harness.tracker.record_event(SRV, "player.last_left")
    assert await harness.poll() == ["no-recent-backup"]
    harness.tracker.record_event(SRV, "backup.completed")
    harness.tracker.record_event(SRV, "player.last_left")
    assert await harness.poll() == []

    fired = []
    for _ in range(3):
        harness.tracker.record_event(SRV, "server_state.crashed")
        fired.append(await harness.poll())
    assert fired == [[], [], ["crash-loop"]]


@pytest.mark.asyncio
async def test_state_change_fires_once_and_repeats_only_on_request(harness, monkeypatch):
    condition = group(leaf("host", "cpu_percent", "ge", 90))
    await harness.add(
        make_profile("once", on_events({"kind": "state.changed", "condition": condition})),
        make_profile(
            "repeat", on_events({"kind": "state.changed", "condition": condition, "repeat_interval_seconds": 300})
        ),
    )
    _set_metrics(monkeypatch, host_cpu_percent=95)
    # Already satisfied at the first observation: only the repeating automation runs
    assert await harness.poll() == ["repeat"]
    _set_metrics(monkeypatch, host_cpu_percent=10)
    assert await harness.poll() == []
    _set_metrics(monkeypatch, host_cpu_percent=95)
    assert sorted(await harness.poll()) == ["once", "repeat"]
    assert await harness.poll() == []

    watch = harness.service.dispatcher._watch[("repeat", "e1")]
    watch.last_fired_at -= timedelta(seconds=301)
    assert await harness.poll() == ["repeat"]


@pytest.mark.asyncio
async def test_if_duration_is_tracked_between_schedule_runs(harness, monkeypatch):
    sustained = group(leaf("host", "cpu_percent", "ge", 90, duration_seconds=60))
    await harness.add(make_profile("sustained", MANUAL, conditions=sustained))
    _set_metrics(monkeypatch, host_cpu_percent=95)
    await harness.service.dispatcher.poll_states()
    assert (await harness.service.run_now("sustained"))["reason"] == "conditions_not_met"
    key = next(iter(harness.tracker._sustained_true))
    harness.tracker._sustained_true[key] -= timedelta(seconds=61)
    assert (await harness.service.run_now("sustained"))["status"] == "success"


@pytest.mark.asyncio
async def test_log_line_trigger_matches_only_new_lines(harness):
    spec = {"kind": "log.line", "filter": {"operator": "regex", "value": r"Overloaded: \d+ms"}}
    await harness.add(make_profile("log-text", on_events(spec), server_id=SRV))
    lines = ["[12:00:00] [Server thread/INFO]: Overloaded: 50ms", "[12:00:01] [Server thread/INFO]: fine"]
    scan_logs_and_record(SRV, lines, harness.tracker, total_lines=2)
    assert await harness.poll() == ["log-text"]
    assert "Overloaded: 50ms" in harness.runs[-1][1]["detail"]
    scan_logs_and_record(SRV, lines, harness.tracker, total_lines=2)
    assert await harness.poll() == []


@pytest.mark.asyncio
async def test_cooldown_active_period_and_disabled_automations(harness):
    past = "2000-01-01T00:00:00+00:00"
    await harness.add(
        make_profile("cooldown", on_events({"kind": "player.join", "cooldown_seconds": 600}), server_id=SRV),
        make_profile("expired", on_events({"kind": "player.join"}), execution={"end_at": past}, server_id=SRV),
        make_profile("disabled", on_events({"kind": "player.join"}), server_id=SRV, is_enabled=False),
    )
    for name in ("Alice", "Bob"):
        harness.tracker.record_event(SRV, "player.join", meta={"player": name})
    assert await harness.poll() == ["cooldown"]


@pytest.mark.asyncio
async def test_mutually_triggering_automations_stop_at_the_chain_limit(harness):
    def _after(target: str) -> dict[str, Any]:
        return on_events({"kind": "automation.succeeded", "filter": {"operator": "eq", "value": target}})

    await harness.add(make_profile("ping", _after("pong")), make_profile("pong", _after("ping")))
    await harness.service.run_now("ping")
    for _ in range(MAX_CHAIN_DEPTH + 5):
        await harness.poll()
    assert len(harness.runs) == MAX_CHAIN_DEPTH + 1
    last = (await harness.rows(AutomationExecutionLog))[-1]
    assert (last.status, last.summary) == ("skipped", "chain_depth_exceeded")


@pytest.mark.asyncio
async def test_unmet_condition_after_event_is_history_only(harness):
    await harness.add(
        make_profile(
            "guarded",
            on_events({"kind": "player.join"}),
            conditions=group(leaf("server_state", "maintenance_mode", value=True)),
            server_id=SRV,
        )
    )
    harness.tracker.record_event(SRV, "player.join", meta={"player": "Alice"})
    assert await harness.poll() == []
    assert [(r.status, r.summary) for r in await harness.rows(AutomationExecutionLog)] == [("skipped", "conditions_not_met")]
    assert await harness.rows(Notification) == []


def _definition(trigger: dict[str, Any], conditions: dict[str, Any] | None = None) -> AutomationDefinition:
    return AutomationDefinition.model_validate({"trigger": trigger, "conditions": conditions or group()})


@pytest.mark.parametrize(
    ("trigger", "conditions", "expected"),
    [
        (MANUAL, None, {"player": "none", "event": "none"}),
        (on_events({"kind": "player.join"}), None, {"player": "always", "event": "always", "backup": "none"}),
        (on_events({"kind": "player.join"}, {"kind": "server_state.crashed"}), None, {"player": "sometimes"}),
        (MANUAL, group(leaf("player", "specific_player", value="Alice")), {"player": "always"}),
        (MANUAL, group(leaf("player", "specific_player", value="Alice", negate=True)), {"player": "none"}),
        (MANUAL, group(leaf("event", "backup.completed"), leaf("player", "count"), op="or"), {"backup": "sometimes"}),
    ],
)
def test_placeholder_context_follows_trigger_and_conditions(trigger, conditions, expected):
    available = context_availability(_definition(trigger, conditions))
    assert {key: available[key] for key in expected} == expected


@pytest.mark.parametrize(
    ("trigger", "conditions", "key"),
    [
        (on_events({"kind": "player.join"}), None, "event_server_required"),
        (on_events({"kind": "host.net_anomaly"}), None, "unknown_event"),
        (on_events({"kind": "log.line", "target_server_id": SRV}), None, "event_filter_required"),
        (on_events({"kind": "state.changed"}), None, "state_condition_required"),
        (MANUAL, group(leaf("player", "count")), "condition_server_required"),
        (MANUAL, group(leaf("host", "cpu_percent", ">=", 90)), "unknown_operator"),
        (on_events({"kind": "external.webhook", "filter": {"operator": "==", "value": "ok"}}), None, "unknown_operator"),
        (MANUAL, group(leaf("host", "cpu_percent", "ge", 90, edge="rising")), "edge_only_in_trigger"),
        (MANUAL, group(leaf("time", "between", value="9", value2="18:00")), "time_range_invalid"),
        ({"type": "schedule", "kind": "cron", "cron": "bad"}, None, "cron_invalid"),
        ({"type": "schedule", "kind": "interval"}, None, "interval_invalid"),
    ],
)
def test_validation_rejects_definitions_that_cannot_work(trigger, conditions, key):
    with pytest.raises(AutomationValidationError, match=key):
        validate_definition(_definition(trigger, conditions))


@pytest.mark.asyncio
async def test_api_defaults_import_export_and_external_events(harness, monkeypatch):
    """
    EN: Verify notification defaults per trigger type, v2-only import, removed scheduler API, and one-shot external events.
    JA: 種別ごとの通知初期値・v2 限定の取り込み・旧 API の廃止・外部イベントの単発発火を検証する。
    """
    admin = User(id="adm", username="adm", role="admin", is_active=True, hashed_password="x")
    monkeypatch.setattr(AutomationStateTracker, "_instance", harness.tracker)
    monkeypatch.setattr(app.state, "automation", harness.service, raising=False)

    async def _db():
        async with harness.sessions() as session:
            yield session

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = lambda: admin
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hook = on_events({"kind": "external.webhook", "filter": {"operator": "eq", "value": "deploy"}})
            created = (await client.post("/api/automations", json={"name": "Hook", "trigger": hook})).json()
            assert created["notification_center_mode"] == "on_error"
            daily = (await client.post("/api/automations", json={"name": "Daily", "trigger": MANUAL})).json()
            assert daily["notification_center_mode"] == "always"
            bad_mode = {"name": "X", "trigger": MANUAL, "notification_center_mode": "sometimes"}
            assert (await client.post("/api/automations", json=bad_mode)).status_code == 422

            # Replacing the definition without a mode keeps the stored choice
            body = {"name": "Daily", "trigger": MANUAL, "notification_center_mode": "none"}
            assert (await client.patch(f"/api/automations/{daily['id']}", json=body)).status_code == 200
            body.pop("notification_center_mode")
            kept = (await client.patch(f"/api/automations/{daily['id']}", json=body)).json()
            assert kept["notification_center_mode"] == "none"

            for value in ("other", "deploy"):
                pushed = await client.post("/api/automations/events", json={"kind": "webhook", "value": value})
                assert pushed.status_code == 200
            assert await harness.poll() == [created["id"]]
            assert await harness.poll() == []
            assert (await client.post("/api/automations/events", json={"kind": "player.join"})).status_code == 400

            exported = (await client.get(f"/api/automations/{created['id']}/export")).json()
            assert exported["format_version"] == 2
            assert (await client.post("/api/automations/import", json=exported)).status_code == 200
            former = {"format_version": 1, "name": "Old", "trigger_type": "cron", "trigger_config": "{}", "tasks": "[]"}
            rejected = await client.post("/api/automations/import", json=former)
            assert rejected.status_code == 400
            assert rejected.json()["detail"] == "i18n:api.automation.import_version_unsupported"

            assert (await client.get("/api/scheduler/profiles")).status_code == 404
            preview = await client.post("/api/automations/preview", json={"trigger": hook, "server_id": None})
            assert preview.json()["context"]["detail"] == "always"
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)
