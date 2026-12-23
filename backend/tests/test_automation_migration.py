# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for the one-time migration of v0.0.9 scheduler data into automations.
JA: v0.0.9 のスケジューラーデータをオートメーションへ移す 1 回限りの移行処理の検証。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio
from automation_helpers import group, leaf
from database import Base
from models import (
    AutomationConfirmation,
    AutomationExecutionLog,
    AutomationProfile,
    DelegationRule,
    MinecraftServer,
    Notification,
    Permission,
    Role,
    RolePermission,
    User,
)
from services import automation_migration as migration
from services.automation_engine.loader import load_definition
from sqlalchemy import event, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

SRV = "srv-old"

# EN: Table definitions copied from v0.0.9 so the test does not depend on current models.
# JA: 現行モデルに依存しないよう、v0.0.9 のテーブル定義をそのまま保持する。
FORMER_SCHEMA = (
    """CREATE TABLE scheduler_profiles (
        id VARCHAR NOT NULL PRIMARY KEY, server_id VARCHAR REFERENCES minecraft_servers (id),
        name VARCHAR(128) NOT NULL, trigger_type VARCHAR(32) NOT NULL, trigger_config TEXT NOT NULL,
        tasks TEXT NOT NULL, is_enabled BOOLEAN NOT NULL, last_run DATETIME, created_at DATETIME NOT NULL)""",
    """CREATE TABLE scheduler_confirmations (
        id VARCHAR NOT NULL PRIMARY KEY,
        profile_id VARCHAR NOT NULL REFERENCES scheduler_profiles (id) ON DELETE CASCADE,
        server_id VARCHAR REFERENCES minecraft_servers (id) ON DELETE CASCADE,
        status VARCHAR(24) DEFAULT 'pending' NOT NULL, run_context_json TEXT DEFAULT '{}' NOT NULL,
        requested_at DATETIME NOT NULL, expires_at DATETIME NOT NULL,
        decided_by VARCHAR(64) DEFAULT '' NOT NULL, decided_at DATETIME)""",
    """CREATE TABLE scheduler_execution_logs (
        id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
        profile_id VARCHAR REFERENCES scheduler_profiles (id) ON DELETE SET NULL,
        server_id VARCHAR REFERENCES minecraft_servers (id) ON DELETE SET NULL,
        profile_name VARCHAR(128) DEFAULT '' NOT NULL, trigger_type VARCHAR(32) DEFAULT 'cron' NOT NULL,
        run_mode VARCHAR(32) DEFAULT 'normal' NOT NULL, status VARCHAR(32) DEFAULT 'success' NOT NULL,
        started_at DATETIME NOT NULL, finished_at DATETIME, duration_ms INTEGER DEFAULT 0 NOT NULL,
        summary TEXT DEFAULT '' NOT NULL, task_results_json TEXT DEFAULT '[]' NOT NULL)""",
)


def _former(schedule: dict[str, Any], *children: dict[str, Any], op: str = "and", **execution: Any) -> str:
    return json.dumps(
        {"version": 2, "schedule": schedule, "conditions": group(*children, op=op), "execution": execution}
    )


def _convert(config: str, *, trigger_type: str = "composite", server_id: str | None = SRV, tasks: str = "[]"):
    return migration.convert_profile(trigger_type, config, tasks, server_id, True)


def _kinds(converted) -> list[str]:
    return [spec.kind for spec in converted.definition.trigger.events]


def _if(converted) -> list[tuple[str, str]]:
    return [(c.category, c.kind) for c in converted.definition.conditions.children]


CRON_4AM = {"kind": "cron", "cron": "0 4 * * *"}
MANUAL = {"kind": "manual"}
JOIN = leaf("player", "join", "occurred")
TPS_LOW = leaf("mc_perf", "tps", "lt", 15)


def test_time_schedules_keep_timing_and_conditions():
    plain = _convert(_former({**CRON_4AM, "timezone": "Asia/Tokyo", "delay_seconds": 5, "jitter_seconds": 7}))
    trigger = plain.definition.trigger
    assert (trigger.kind, trigger.cron, trigger.timezone, trigger.jitter_seconds) == ("cron", "0 4 * * *", "Asia/Tokyo", 7)
    assert plain.definition.execution.delay_seconds == 5

    interval = _convert(_former({"kind": "interval", "interval_seconds": 1800}, leaf("player", "online_count", "eq", 0)))
    assert interval.definition.trigger.interval_seconds == 1800
    assert _if(interval) == [("player", "count")]
    once = _convert(_former({"kind": "once", "run_at": "2027-01-01T00:00:00+00:00"}))
    assert once.definition.trigger.run_at == "2027-01-01T00:00:00+00:00"
    assert _convert(_former(MANUAL)).definition.trigger.kind == "manual"
    assert _convert(json.dumps({"cron": "0 5 * * *"}), trigger_type="cron").definition.trigger.cron == "0 5 * * *"


@pytest.mark.parametrize(
    ("schedule", "becomes_event"),
    [
        ({"kind": "interval", "interval_seconds": 15}, True),
        ({"kind": "interval", "interval_seconds": 60}, True),
        ({"kind": "interval", "interval_seconds": 300}, False),
        ({"kind": "cron", "cron": "* * * * *"}, True),
        (CRON_4AM, False),
    ],
)
def test_mixed_schedule_and_event_is_split_by_interval_length(schedule, becomes_event):
    converted = _convert(_former(schedule, JOIN))
    assert converted.problem == ""
    if becomes_event:
        assert _kinds(converted) == ["player.join"]
        assert _if(converted) == []
    else:
        assert converted.definition.trigger.type == "schedule"
        (recent,) = converted.definition.conditions.children
        assert (recent.category, recent.kind, recent.within_seconds) == ("event", "player.join", 60)


def test_condition_driven_profiles_become_state_changes_with_former_interval():
    converted = _convert(_former(MANUAL, TPS_LOW, leaf("host", "cpu_percent", "ge", 90, duration_seconds=300)))
    (spec,) = converted.definition.trigger.events
    assert (spec.kind, spec.repeat_interval_seconds) == ("state.changed", 60)
    assert [c.kind for c in spec.condition.children] == ["tps", "cpu_percent"]
    assert spec.condition.children[1].duration_seconds == 300
    slower = _convert(_former(MANUAL, TPS_LOW, period_seconds=900))
    assert slower.definition.trigger.events[0].repeat_interval_seconds == 900


def test_event_combinations_are_expressed_with_when_and_if():
    leave, crash = leaf("player", "leave", "occurred"), leaf("server_state", "crashed", "occurred")
    either = _convert(_former(MANUAL, JOIN, leave, op="or"))
    assert (_kinds(either), _if(either)) == (["player.join", "player.leave"], [])

    both = _convert(_former(MANUAL, JOIN, crash))
    assert _kinds(both) == ["player.join", "server_state.crashed"]
    assert _if(both) == [("event", "player.join"), ("event", "server_state.crashed")]

    guarded = _convert(_former(MANUAL, JOIN, TPS_LOW))
    assert (_kinds(guarded), _if(guarded)) == (["player.join"], [("mc_perf", "tps")])

    nested = _convert(_former(MANUAL, group(JOIN, leave, op="or"), TPS_LOW))
    assert _kinds(nested) == ["player.join", "player.leave"]
    assert nested.definition.conditions.children[0].op == "or"

    mixed = _convert(_former(MANUAL, JOIN, TPS_LOW, op="or"))
    assert _kinds(mixed) == ["player.join", "state.changed"]

    unless_backup = _convert(_former(MANUAL, JOIN, leaf("backup", "completed", within_seconds=600, negate=True)))
    (absent,) = unless_backup.definition.conditions.children
    assert (absent.kind, absent.negate, absent.within_seconds) == ("backup.completed", True, 600)


def test_specialized_leaves_map_to_event_filters():
    player = _convert(_former(MANUAL, leaf("player", "specific_player", "eq", "Alice")))
    (spec,) = player.definition.trigger.events
    assert (spec.kind, spec.filter.value) == ("player.join", "Alice")
    text_match = _convert(_former(MANUAL, leaf("log", "match_regex", "regex", "Over.*")))
    assert text_match.definition.trigger.events[0].filter.operator == "regex"
    hook = _convert(_former(MANUAL, leaf("external", "webhook", "eq", "deploy")))
    assert _kinds(hook) == ["external.webhook"]
    boot = _convert(_former(MANUAL, leaf("host", "host_started", "occurred")))
    assert _kinds(boot) == ["system.app_started"]
    cooled = _convert(_former(MANUAL, {**JOIN, "cooldown_seconds": 120}))
    assert cooled.definition.trigger.events[0].cooldown_seconds == 120


def test_only_when_flags_and_time_window_become_conditions():
    window = {**CRON_4AM, "time_window_start": "22:00", "time_window_end": "06:00", "timezone": "Asia/Tokyo"}
    converted = _convert(_former(window, only_when_empty=True, only_when_running=True, exclusive_group="g"))
    tree = converted.definition.conditions
    running, empty, hours = tree.children
    assert (running.kind, running.value) == ("status", "running")
    # The former flag also passed while the server was stopped, because no players counted as empty
    assert empty.op == "or" and [c.kind for c in empty.children] == ["count", "status"]
    assert (hours.value, hours.value2, hours.timezone) == ("22:00", "06:00", "Asia/Tokyo")
    assert converted.definition.execution.exclusive_group == "g"

    # Watched conditions include the guards, so leaving the window re-arms the trigger
    watched = _convert(_former({**MANUAL, "time_window_start": "09:00"}, TPS_LOW))
    assert [c.kind for c in watched.definition.trigger.events[0].condition.children] == ["between", "tps"]


def test_former_resource_profile_keeps_measuring_the_minecraft_process():
    config = json.dumps({"metric": "ram", "threshold": 4096, "target_server": SRV})
    converted = _convert(config, trigger_type="resource", server_id=None)
    (spec,) = converted.definition.trigger.events
    (condition,) = spec.condition.children
    assert (condition.category, condition.kind, condition.value) == ("mc_perf", "process_memory_mb", 4096)
    assert (condition.target_server_id, spec.repeat_interval_seconds) == (SRV, 300)


@pytest.mark.parametrize(
    "config",
    [
        _former(MANUAL, leaf("host", "idle", "ge", 5)),
        _former(MANUAL, leaf("host", "cpu_temp", "ge", 80)),
        _former(MANUAL, leaf("update", "server_update_detected", "occurred")),
        _former(MANUAL, leaf("dependency", "task_timeout", "eq", "x")),
        _former(MANUAL, group(JOIN, TPS_LOW, op="or"), leaf("host", "cpu_percent", "ge", 90)),
        "not json",
    ],
    ids=["obsolete", "no-metric", "no-producer", "never-true", "event-or-state-nested", "corrupt"],
)
def test_inexpressible_profiles_are_disabled_but_keep_their_tasks(config):
    tasks = json.dumps([{"type": "schedule_enable", "params": {"target_profile_id": "p"}}])
    converted = _convert(config, tasks=tasks)
    assert converted.problem and converted.is_enabled is False
    assert converted.definition.trigger.kind == "manual"
    assert converted.tasks == [{"task_type": "automation_enable", "params": {"target_profile_id": "p"}}]


@pytest_asyncio.fixture
async def former_db(tmp_path: Path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'v009.db'}")
    event.listen(engine.sync_engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        for statement in FORMER_SCHEMA:
            await conn.execute(text(statement))
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    now = "2026-12-01 00:00:00.000000"
    async with sessions() as db:
        db.add(MinecraftServer(id=SRV, name=SRV, server_type="paper", port=25565, directory=str(tmp_path)))
        db.add_all([User(id=u, username=u, hashed_password="x") for u in ("granter", "delegatee")])
        db.add_all([Role(id="ops", name="ops"), Permission(id="perm-w", key="server.scheduler.write")])
        await db.flush()
        db.add(RolePermission(role_id="ops", permission_id="perm-w"))
        db.add(
            DelegationRule(
                granter_id="granter",
                delegatee_id="delegatee",
                allowed_permission_keys='["server.read", "server.scheduler.write"]',
            )
        )
        db.add(
            Notification(
                id="n1",
                type="schedule_suppressed",
                title="i18n:scheduler.notif_suppressed_title?profile=A",
                message="i18n:scheduler.suppressed_reason_already_running",
            )
        )
        rows = {
            "p-cron": (SRV, _former(CRON_4AM), 1),
            "p-join": (SRV, _former({"kind": "interval", "interval_seconds": 15}, JOIN), 1),
            "p-global": (None, _former(MANUAL), 0),
            "p-obsolete": (SRV, _former(MANUAL, leaf("host", "logon")), 1),
        }
        for profile_id, (server_id, config, enabled) in rows.items():
            await db.execute(
                text(
                    "INSERT INTO scheduler_profiles VALUES (:id, :sid, :id, 'composite', :cfg, "
                    '\'[{"task_type": "command", "params": {"command": "say hi"}}]\', :on, :now, :now)'
                ),
                {"id": profile_id, "sid": server_id, "cfg": config, "on": enabled, "now": now},
            )
        await db.execute(
            text("INSERT INTO scheduler_confirmations (id, profile_id, requested_at, expires_at) VALUES ('c1', 'p-cron', :n, :n)"),
            {"n": now},
        )
        for profile_id in ("p-cron", "p-join", None):
            await db.execute(
                text("INSERT INTO scheduler_execution_logs (profile_id, profile_name, started_at) VALUES (:p, :name, :n)"),
                {"p": profile_id, "name": profile_id or "deleted", "n": now},
            )
        await db.commit()
    yield engine, sessions
    await engine.dispose()


async def _tables(engine) -> set[str]:
    async with engine.connect() as conn:
        rows = await conn.execute(text("SELECT name FROM sqlite_master WHERE type = 'table'"))
        return {row[0] for row in rows}


@pytest.mark.asyncio
async def test_migration_preserves_history_approvals_permissions_and_is_repeatable(former_db):
    engine, sessions = former_db
    for _ in range(2):  # The second start must be a no-op
        async with engine.begin() as conn:
            await migration.migrate_scheduler_tables(conn)

    assert not {name for name in await _tables(engine) if name.startswith("scheduler_")}
    async with sessions() as db:
        profiles = {p.id: p for p in (await db.execute(select(AutomationProfile))).scalars().all()}
        assert {p.notification_center_mode for p in profiles.values()} == {"always"}
        assert {pid: (p.trigger_type, p.is_enabled) for pid, p in profiles.items()} == {
            "p-cron": ("schedule", True),
            "p-join": ("event", True),
            "p-global": ("schedule", False),
            "p-obsolete": ("schedule", False),
        }
        for profile in profiles.values():
            load_definition(profile)
        assert profiles["p-cron"].last_run is not None

        logs = (await db.execute(select(AutomationExecutionLog).order_by(AutomationExecutionLog.id))).scalars().all()
        assert [(log.profile_id, log.trigger_type) for log in logs] == [
            ("p-cron", "schedule"),
            ("p-join", "event"),
            (None, "schedule"),
        ]
        assert (await db.execute(select(AutomationConfirmation.profile_id))).scalars().all() == ["p-cron"]

        permission = (await db.execute(select(Permission))).scalars().one()
        assert (permission.id, permission.key) == ("perm-w", "server.automation.write")
        rule = (await db.execute(select(DelegationRule))).scalars().one()
        assert json.loads(rule.allowed_permission_keys) == ["server.read", "server.automation.write"]
        notice = await db.get(Notification, "n1")
        assert notice.type == "automation_skipped"
        assert notice.title.startswith("i18n:automation.notif_suppressed_title")
        assert notice.message == "i18n:automation.suppressed_reason_already_running"


@pytest.mark.asyncio
async def test_failed_migration_rolls_back_completely(former_db, monkeypatch):
    engine, sessions = former_db

    async def _boom(conn):
        raise RuntimeError("disk full")

    monkeypatch.setattr(migration, "_rename_stored_references", _boom)
    with pytest.raises(RuntimeError):
        async with engine.begin() as conn:
            await migration.migrate_scheduler_tables(conn)
    async with sessions() as db:
        assert (await db.execute(text("SELECT COUNT(*) FROM scheduler_profiles"))).scalar_one() == 4
        assert (await db.execute(select(AutomationProfile))).scalars().all() == []


@pytest.mark.asyncio
async def test_existing_new_permission_absorbs_grants_of_the_former_key(former_db):
    """
    EN: After a code-only rollback the former version re-creates old keys; upgrading again must merge both.
    JA: コードのみのロールバックで旧キーが再作成された後の再更新では、両方のキーを統合する。
    """
    engine, sessions = former_db
    async with sessions() as db:
        db.add(Permission(id="perm-new", key="server.automation.write"))
        await db.commit()
    async with engine.begin() as conn:
        await migration.migrate_scheduler_tables(conn)
    async with sessions() as db:
        assert (await db.execute(select(Permission.id))).scalars().all() == ["perm-new"]
        assert (await db.execute(select(RolePermission.permission_id))).scalars().all() == ["perm-new"]
