# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for automations of a server group: who may use them, what they may contain, how they stay apart from the
    automations of single servers and of SectorTail, and what happens when servers join, leave, or the group goes away.
JA: サーバーグループのオートメーションのテスト。使える人、設定できる内容、個別・全体のオートメーションと混ざらないこと、
    およびサーバーの追加・離脱やグループの削除のときの扱いを検証する。
"""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import database
import pytest
import pytest_asyncio
from core.dependencies import get_current_user
from main import app
from models import (
    AutomationConfirmation,
    AutomationExecutionLog,
    AutomationProfile,
    MinecraftServer,
    Notification,
    ServerGroup,
    User,
)
from services import minecraft_control
from services import permission_service as perms
from services import server_group_runner as runner
from services.automation_engine.condition_eval import evaluate_conditions, group_count
from services.automation_engine.models import ConditionGroup
from services.automation_engine.state_tracker import AutomationStateTracker
from services.automation_service import AutomationService
from services.minecraft import MinecraftManager
from services.minecraft_control import ServerControlResult
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

URL = "/api/automations"
READ, WRITE, EXECUTE = (f"server.automation.{action}" for action in ("read", "write", "execute"))
START = "server.lifecycle.start"


def _body(*tasks, trigger=None, children=(), **extra):
    return {
        "name": "rule",
        "trigger": trigger or {"type": "schedule", "kind": "manual"},
        "conditions": {"type": "group", "op": "and", "children": list(children)},
        "tasks": [{"task_type": task} if isinstance(task, str) else task for task in tasks],
        **extra,
    }


def _leaf(category, kind, value, **extra):
    return {"type": "leaf", "category": category, "kind": kind, "operator": "le", "value": value, **extra}


@pytest_asyncio.fixture
async def world(db_session, tmp_path, monkeypatch):
    db_session.add(User(id="u", username="op", hashed_password="x", role="admin", is_active=True))
    db_session.add_all([ServerGroup(id="g", name="Net"), ServerGroup(id="h", name="Other")])
    await db_session.flush()
    for position, (server_id, group_id) in enumerate((("a", "g"), ("b", "g"), ("c", "h"), ("d", None))):
        db_session.add(
            MinecraftServer(id=server_id, name=server_id, server_type="paper", port=27000 + position, directory=str(tmp_path), group_id=group_id, group_position=position)
        )
    await db_session.commit()
    monkeypatch.setattr(database, "AsyncSessionLocal", async_sessionmaker(db_session.bind, expire_on_commit=False))
    monkeypatch.setattr(MinecraftManager, "_processes", {})
    monkeypatch.setattr(runner, "_runs", {})
    monkeypatch.setattr(runner, "_POLL_SECONDS", 0.01)
    app.dependency_overrides[get_current_user] = lambda: User(id="u", username="op", role="admin", is_active=True)
    service = AutomationService(AutomationStateTracker())
    monkeypatch.setattr(app.state, "automation", service, raising=False)
    state = SimpleNamespace(calls=[], refuse={}, service=service)

    async def start(_db, server_id, *, unattended=False, port_wait_seconds=0.0):
        assert unattended
        if server_id in state.refuse:
            return ServerControlResult(ok=False, message=state.refuse[server_id])
        state.calls.append(f"+{server_id}")
        MinecraftManager.set(server_id, SimpleNamespace(status="running", started_at=None))
        return ServerControlResult(ok=True, message="started")

    async def stop(_db, server_id):
        state.calls.append(f"-{server_id}")
        MinecraftManager.set(server_id, SimpleNamespace(status="stopped", started_at=None))
        return ServerControlResult(ok=True, message="stopped")

    async def answers(_server):
        return True

    monkeypatch.setattr(minecraft_control, "perform_server_start", start)
    monkeypatch.setattr(minecraft_control, "perform_server_stop", stop)
    monkeypatch.setattr(runner, "_answers", answers)
    yield state
    await runner.shutdown()
    app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture
def sign_in(monkeypatch):
    """
    EN: Sign in as someone who holds each permission on the listed servers, e.g. {"server.read": "ab"}.
    JA: 権限ごとに、指定したサーバーに対してだけ権限を持つ利用者としてログインする。
    """

    def switch(**granted: str):
        rights = {key.replace("__", "."): set(ids) for key, ids in granted.items()}

        async def allowed(_db, _user, key="server.read"):
            return rights.get(key, set())

        async def has(_db, _user, key, server_id):
            return server_id in rights.get(key, set())

        async def has_global(_db, _user, key):
            return key == "menu.automation.read"

        monkeypatch.setattr(perms, "allowed_server_ids", allowed)
        monkeypatch.setattr(perms, "user_has_server_permission", has)
        monkeypatch.setattr(perms, "user_has_permission", has_global)
        app.dependency_overrides[get_current_user] = lambda: User(id="p", username="helper", role="user", is_active=True)

    return switch


async def _create(client, body, group="g"):
    response = await client.post(URL, params={"group_id": group} if group else {}, json=body)
    assert response.status_code == 200, response.text
    return response.json()


async def _run(client, state, automation_id, **options):
    response = await client.post(f"{URL}/{automation_id}/run-now", json=options)
    assert response.status_code == 200, response.text
    await asyncio.gather(*state.service._background_tasks)
    return response.json()


# ---------------------------------------------------------------------------
# EN: Kept apart from the others
# JA: ほかのオートメーションと混ざらないこと
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_lists_history_and_approvals_do_not_mix(async_client, db_session, world):
    ours = await _create(async_client, _body("group_start", execution={"require_confirmation": True}))
    everyone = await _create(async_client, _body("wait"), group=None)
    single = (await async_client.post(URL, params={"server_id": "a"}, json=_body("server_start"))).json()

    async def ids(**params):
        return [row["id"] for row in (await async_client.get(URL, params=params)).json()]

    assert (await ids(), await ids(server_id="a"), await ids(group_id="g"), await ids(group_id="h")) == (
        [everyone["id"]], [single["id"]], [ours["id"]], []
    )
    assert (ours["group_id"], ours["server_id"]) == ("g", None)
    assert (await async_client.get(URL, params={"group_id": "g", "server_id": "a"})).status_code == 400
    assert (await async_client.get(URL, params={"group_id": "nope"})).status_code == 404

    await _run(async_client, world, ours["id"])
    pending = f"{URL}/confirmations"
    assert (await async_client.get(pending)).json() == []
    waiting = (await async_client.get(pending, params={"group_id": "g"})).json()
    assert [row["profile_id"] for row in waiting] == [ours["id"]]
    assert (await async_client.post(f"{pending}/{waiting[0]['id']}/approve")).status_code == 200
    for _ in range(200):
        history = (await async_client.get(f"{URL}/executions", params={"group_id": "g"})).json()
        if history:
            break
        await asyncio.sleep(0.02)
    assert [(row["status"], row["group_id"], row["server_id"]) for row in history] == [("success", "g", None)]
    assert world.calls == ["+a", "+b"]
    assert (await async_client.get(f"{URL}/executions")).json() == []


@pytest.mark.asyncio
async def test_copies_and_imports_stay_in_the_group(async_client, world):
    ours = await _create(async_client, _body("group_stop"))
    copy = (await async_client.post(f"{URL}/{ours['id']}/duplicate")).json()
    assert (copy["group_id"], copy["is_enabled"]) == ("g", False)
    exported = (await async_client.get(f"{URL}/{ours['id']}/export")).json()
    assert "group_id" not in exported
    imported = await async_client.post(f"{URL}/import", params={"group_id": "h"}, json=exported)
    assert imported.json()["group_id"] == "h"
    assert (await async_client.post(f"{URL}/import", json=exported)).json()["detail"] == "i18n:api.automation.group_task_only"


# ---------------------------------------------------------------------------
# EN: Contents
# JA: 設定できる内容
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("task", ["server_start", "server_stop", "world_reset", "script", "clone_server", "automation_enable"])
async def test_actions_that_do_not_belong_in_a_group_are_refused(async_client, world, task):
    response = await async_client.post(URL, params={"group_id": "g"}, json=_body(task))
    assert (response.status_code, response.json()["detail"]) == (403, "i18n:api.automation.group_task_forbidden")


@pytest.mark.asyncio
async def test_only_members_can_be_named(async_client, world):
    command = {"task_type": "command", "params": {"command": "say hi"}}
    inside = _body(
        {**command, "server_id": "b"},
        "group_restart",
        trigger={"type": "event", "events": [{"id": "e", "kind": "player.last_left", "target_server_id": "a"}]},
        children=[_leaf("server_group", "player_count", 0), _leaf("player", "count", 0, target_server_id="b")],
    )
    await _create(async_client, inside)
    outside = [
        _body({**command, "server_id": "d"}),
        _body("group_stop", children=[_leaf("player", "count", 0, target_server_id="c")]),
        _body("group_stop", trigger={"type": "event", "events": [{"id": "e", "kind": "player.join", "target_server_id": "d"}]}),
    ]
    for body in outside:
        assert "outside_group" in (await async_client.post(URL, params={"group_id": "g"}, json=body)).json()["detail"]
    anywhere = _body("group_stop", trigger={"type": "event", "events": [{"id": "e", "kind": "external.webhook"}]})
    assert (await async_client.post(URL, params={"group_id": "g"}, json=anywhere)).status_code == 400
    tagged = _body("group_stop", execution={"include_tags": ["x"]})
    assert (await async_client.post(URL, params={"group_id": "g"}, json=tagged)).status_code == 400


@pytest.mark.asyncio
@pytest.mark.parametrize("params", [{}, {"server_id": "a"}])
async def test_group_actions_and_conditions_need_a_group(async_client, world, params):
    for body in (_body("group_start"), _body("wait", children=[_leaf("server_group", "running_count", 1)])):
        assert (await async_client.post(URL, params=params, json=body)).status_code == 400


# ---------------------------------------------------------------------------
# EN: Permissions
# JA: 権限
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "rights, read, write, run",
    [
        ({}, 403, 403, 403),
        ({READ: "a"}, 403, 403, 403),
        ({READ: "ab"}, 200, 403, 403),
        ({READ: "ab", WRITE: "a", START: "ab", EXECUTE: "ab"}, 200, 403, 403),
        ({READ: "ab", WRITE: "ab"}, 200, 403, 403),
        ({READ: "ab", WRITE: "ab", START: "a", EXECUTE: "ab"}, 200, 403, 403),
        ({READ: "ab", WRITE: "ab", START: "ab"}, 200, 200, 403),
        ({READ: "ab", WRITE: "ab", START: "ab", EXECUTE: "ab"}, 200, 200, 200),
    ],
)
async def test_every_member_needs_the_permission(async_client, world, sign_in, rights, read, write, run):
    rule = await _create(async_client, _body("group_start", is_enabled=False))
    sign_in(**{key.replace(".", "__"): ids for key, ids in rights.items()})
    group, one = {"group_id": "g"}, f"{URL}/{rule['id']}"
    assert (await async_client.get(URL, params=group)).status_code == read
    assert (await async_client.get(f"{one}/export")).status_code == read
    assert (await async_client.get(f"{one}/executions")).status_code == read
    assert (await async_client.post(f"{one}/dry-run", json={})).status_code == read
    assert (await async_client.post(URL, params=group, json=_body("group_start"))).status_code == write
    assert (await async_client.patch(one, json=_body("group_start", is_enabled=False))).status_code == write
    assert (await async_client.patch(f"{one}/toggle")).status_code == write
    assert (await async_client.post(f"{one}/run-now", json={})).status_code == run
    await asyncio.gather(*world.service._background_tasks)


@pytest.mark.asyncio
async def test_member_commands_need_the_right_on_that_member(async_client, world, sign_in):
    command = {"task_type": "command", "server_id": "b", "params": {"command": "say hi"}}
    sign_in(server__automation__read="ab", server__automation__write="ab", server__console__write="a")
    assert (await async_client.post(URL, params={"group_id": "g"}, json=_body(command))).status_code == 403
    sign_in(server__automation__read="ab", server__automation__write="ab", server__console__write="b")
    assert (await async_client.post(URL, params={"group_id": "g"}, json=_body(command))).status_code == 200


@pytest.mark.asyncio
async def test_adding_a_server_takes_the_rights_of_the_automations(async_client, world, sign_in):
    rule = await _create(async_client, _body("group_start"))
    body = {"name": "Net", "server_ids": ["a", "b", "d"], "revision": 1}
    everything = {"server__update": "abd", "server__read": "abd", "server__automation__read": "abd"}
    for rights, status in (
        ({}, 403),
        ({"server__automation__write": "abd"}, 403),
        ({"server__automation__write": "ab", "server__lifecycle__start": "abd"}, 403),
        ({"server__automation__write": "abd", "server__lifecycle__start": "abd"}, 200),
    ):
        sign_in(**everything, **rights)
        assert (await async_client.put("/api/server-groups/g", json=body)).status_code == status
    assert rule["group_id"] == "g"


# ---------------------------------------------------------------------------
# EN: Changing groups
# JA: グループの変更
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("leave", ["edit", "move", "delete"])
async def test_rules_naming_a_server_that_left_are_turned_off(async_client, db_session, world, leave, monkeypatch):
    command = {"task_type": "command", "server_id": "b", "params": {"command": "say hi"}}
    named = await _create(async_client, _body(command, "group_stop"))
    general = await _create(async_client, _body("group_stop"))
    if leave == "edit":
        response = await async_client.put("/api/server-groups/g", json={"name": "Net", "server_ids": ["a"], "revision": 1})
    elif leave == "move":
        response = await async_client.put("/api/server-groups/h", json={"name": "Other", "server_ids": ["c", "b"], "revision": 1})
    else:
        from core.security import require_reauth

        app.dependency_overrides[require_reauth] = lambda: None
        response = await async_client.delete("/api/servers/b")
        app.dependency_overrides.pop(require_reauth, None)
    assert response.status_code == 200, response.text
    rows = {row["id"]: row["is_enabled"] for row in (await async_client.get(URL, params={"group_id": "g"})).json()}
    assert rows == {named["id"]: False, general["id"]: True}
    titles = (await db_session.execute(select(Notification.title))).scalars().all()
    assert sum("notif_group_disabled_title" in title for title in titles) == 1
    # EN: It cannot simply be turned on again while it still names that server.
    # JA: そのサーバーを指定したままでは、オンに戻せない。
    assert (await async_client.patch(f"{URL}/{named['id']}/toggle")).status_code == 403


@pytest.mark.asyncio
async def test_deleting_a_group_takes_its_rules_only_after_agreeing_to_their_number(async_client, db_session, world):
    rule = await _create(async_client, _body("group_start"))
    await _run(async_client, world, rule["id"])
    group = next(row for row in (await async_client.get("/api/server-groups")).json() if row["id"] == "g")
    assert group["automations"] == {"total": 1, "enabled": 1, "can_edit": True}
    assert (await async_client.delete("/api/server-groups/g")).status_code == 409
    assert (await async_client.delete("/api/server-groups/g", params={"automations": 1})).status_code == 204
    assert (await db_session.execute(select(AutomationProfile))).scalars().all() == []
    assert (await db_session.execute(select(AutomationConfirmation))).scalars().all() == []
    assert len((await db_session.execute(select(MinecraftServer))).scalars().all()) == 4
    log = (await db_session.execute(select(AutomationExecutionLog))).scalar_one()
    assert (log.group_id, log.profile_id, log.profile_name) == ("g", None, "rule")
    assert [row["profile_name"] for row in (await async_client.get(f"{URL}/executions")).json()] == ["rule"]


@pytest.mark.asyncio
async def test_a_group_with_rules_cannot_be_emptied_by_moving_its_servers(async_client, world):
    await _create(async_client, _body("group_start"), group="h")
    body = {"name": "Net", "server_ids": ["a", "b", "c"], "revision": 1}
    response = await async_client.put("/api/server-groups/g", json=body)
    assert (response.status_code, response.json()["detail"]) == (409, "i18n:api.server_groups.would_drop_automations")


@pytest.mark.asyncio
async def test_rules_of_a_group_are_deleted_only_with_the_right_to_change_them(async_client, world, sign_in):
    await _create(async_client, _body("group_start"))
    sign_in(server__update="ab", server__read="ab")
    assert (await async_client.delete("/api/server-groups/g", params={"automations": 1})).status_code == 403


# ---------------------------------------------------------------------------
# EN: Running
# JA: 実行
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_whole_group_is_restarted_in_order_and_a_retry_continues(async_client, db_session, world, monkeypatch):
    for server_id in "ab":
        MinecraftManager.set(server_id, SimpleNamespace(status="running", started_at=None))
    rule = await _create(async_client, _body({"task_type": "group_restart", "retry_count": 1, "retry_interval_seconds": 0}))
    world.refuse = {"b": "port_in_use"}
    original = runner.begin

    def begin(*args, **kwargs):
        if runner.latest_run("g") is not None:
            world.refuse = {}
        return original(*args, **kwargs)

    monkeypatch.setattr(runner, "begin", begin)
    await _run(async_client, world, rule["id"])
    assert world.calls == ["-b", "-a", "+a", "+b"]
    log = (await db_session.execute(select(AutomationExecutionLog))).scalar_one()
    assert (log.status, log.group_id) == ("success", "g")


@pytest.mark.asyncio
async def test_a_rule_gives_way_to_an_operation_that_is_already_running(async_client, db_session, world):
    rule = await _create(async_client, _body("group_stop"))
    gate = asyncio.Event()
    busy = runner.GroupRun("g", "Net", "start", [], [], 600)
    busy.task = asyncio.create_task(gate.wait())
    runner._runs["g"] = busy
    await _run(async_client, world, rule["id"])
    gate.set()
    await busy.task
    busy.status = "success"
    log = (await db_session.execute(select(AutomationExecutionLog))).scalar_one()
    assert json.loads(log.task_results_json)[0]["message"] == "group_already_running"
    assert world.calls == []


@pytest.mark.asyncio
async def test_a_rule_never_touches_a_server_that_left_in_the_meantime(async_client, db_session, world):
    command = {"task_type": "command", "server_id": "b", "params": {"command": "say hi"}}
    rule = await _create(async_client, _body(command, "group_start"))
    (await db_session.get(MinecraftServer, "b")).group_id = None
    await db_session.commit()
    await _run(async_client, world, rule["id"])
    log = (await db_session.execute(select(AutomationExecutionLog))).scalar_one()
    assert (log.status, log.summary, world.calls) == ("skipped", "group_changed", [])


def _runtime(**servers):
    """
    EN: Runtime of a group; each server is (type, status, players), where None means that the number is not known.
    JA: グループの状態。各サーバーを（種別, 状態, 参加人数）で表し、人数が分からない場合は None とする。
    """
    return {
        "group_members": {key: value[0] for key, value in servers.items()},
        "_server_runtimes": {
            key: {"server_status": status, "metrics": {"player_count": players or 0, "player_count_measured": players is not None}}
            for key, (_, status, players) in servers.items()
        },
    }


@pytest.mark.parametrize(
    "servers, players, running",
    [
        ({"x": ("paper", "running", 2), "y": ("fabric", "running", 1)}, 3, 2),
        ({"x": ("paper", "running", 2), "y": ("velocity", "running", 2)}, 2, 2),
        ({"x": ("paper", "running", 0), "y": ("paper", "stopped", None)}, 0, 1),
        ({"x": ("paper", "running", 0), "y": ("paper", "running", None)}, None, 2),
        ({"x": ("paper", "running", 1), "y": ("mc_xbox_broadcast", "running", None)}, 1, 2),
        ({"y": ("velocity", "running", 4)}, 4, 1),
        ({"x": ("paper", "stopped", None)}, 0, 0),
    ],
)
def test_the_group_is_counted_as_a_whole(servers, players, running):
    runtime = _runtime(**servers)
    assert (group_count("player_count", runtime), group_count("running_count", runtime)) == (players, running)


@pytest.mark.parametrize("negate", [False, True])
def test_an_unknown_number_of_players_never_meets_the_condition(negate):
    runtime = _runtime(x=("paper", "running", None))
    tree = ConditionGroup.model_validate({"children": [_leaf("server_group", "player_count", 0, negate=negate)]})
    reasons: list[str] = []
    assert not evaluate_conditions(tree, runtime, AutomationStateTracker(), reasons)
    assert reasons == ["missing_metric:server_group.player_count"]


@pytest.mark.asyncio
async def test_a_dry_run_covers_the_whole_group_without_touching_it(async_client, world):
    body = _body("group_start", "group_start", "group_stop", children=[_leaf("server_group", "player_count", 0)])
    rule = await _create(async_client, body)
    result = (await async_client.post(f"{URL}/{rule['id']}/dry-run", json={"mock_player_count": 0})).json()
    steps = [(step["message"], step["preview"].get("servers")) for step in result["task_steps"]]
    assert result["condition_check"]["passed"] is True
    assert steps == [("simulated_group_start", ["a", "b"]), ("group_nothing_to_start", []), ("simulated_group_stop", ["b", "a"])]
    refused = (await async_client.post(f"{URL}/{rule['id']}/dry-run", json={"mock_player_count": 3})).json()
    assert (refused["condition_check"]["passed"], refused["condition_check"]["leaf_traces"][0]["observed"]) == (False, 3)
    draft = {**body, "group_id": "g"}
    assert (await async_client.post(f"{URL}/dry-run/draft", json=draft)).status_code == 200
    assert world.calls == []


@pytest.mark.asyncio
async def test_results_are_told_only_to_people_who_see_every_member(async_client, db_session, world, sign_in):
    rule = await _create(async_client, _body("group_start", {"task_type": "notify", "params": {"title": "t", "body": "b"}}))
    await _run(async_client, world, rule["id"])
    kinds = (await db_session.execute(select(Notification.type, Notification.detail))).all()
    assert len(kinds) == 3
    assert all(json.loads(detail)["server_ids"] == ["a", "b"] for _, detail in kinds)


@pytest.mark.asyncio
async def test_the_home_page_lists_group_rules_only_for_permitted_people(async_client, db_session, world, sign_in):
    from services.dashboard_widget_builders import build_backup_schedule_widget

    await _create(async_client, _body("group_start", trigger={"type": "schedule", "kind": "cron", "cron": "0 3 * * *"}))
    user = User(id="p", username="helper", role="user", is_active=True)
    for granted, names in (("a", []), ("ab", ["Net"])):
        sign_in(server__automation__read=granted)
        built = await build_backup_schedule_widget(db_session, user, [], {"a"}, is_admin=False)
        assert [row["group_name"] for row in built["upcoming_schedules"]] == names
