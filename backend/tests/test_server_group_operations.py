# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for starting, stopping, and restarting a server group: the order, failures, cancelling, continuing, and what
    happens when another operation, a backup, or a world reset has one of the servers.
JA: サーバーグループの起動・停止・再起動のテスト。順番、失敗、中止、続きからの起動、およびほかの操作・バックアップ・
    ワールドのリセットと重なったときの扱いを検証する。
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import database
import pytest
import pytest_asyncio
from core.dependencies import get_current_user
from main import app
from models import AuditLog, MinecraftServer, Notification, ServerGroup, User
from services import backup_state, lifecycle_guard, minecraft_control
from services import permission_service as perms
from services import server_group_runner as runner
from services.automation_engine.task_handlers import TaskExecContext, get_handler
from services.minecraft import MinecraftManager
from services.minecraft_control import ServerControlResult
from services.notification_service import covers_group
from services.world_reset.service import world_lock
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

URL = "/api/server-groups/g"


class World:
    """
    EN: Servers whose processes are simulated. `calls` records what was asked for, in order.
    JA: プロセスを模擬したサーバー群。`calls` に、行われた操作を順に記録する。
    """

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.fail_start: dict[str, str] = {}
        self.fail_stop: set[str] = set()
        self.silent: set[str] = set()
        self.crash: set[str] = set()
        self.unattended: list[bool] = []

    def put(self, server_id: str, status: str, *, age: float = 0.0) -> None:
        started = datetime.now(timezone.utc) - timedelta(seconds=age)
        MinecraftManager.set(
            server_id,
            SimpleNamespace(status=status, started_at=started),
        )

    @property
    def running(self) -> str:
        return "".join(sorted(k for k, p in MinecraftManager.all().items() if p.status == "running"))


async def _finish(group_id: str = "g") -> runner.GroupRun:
    run = runner.latest_run(group_id)
    await asyncio.wait_for(asyncio.shield(run.task), timeout=10)
    return run


async def _until(condition) -> None:
    for _ in range(400):
        if condition():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("condition was not reached")


def _states(run: runner.GroupRun) -> dict[str, tuple[str, str]]:
    return {server.id: (server.state, server.reason) for server in run.servers}


@pytest_asyncio.fixture
async def world(db_session, tmp_path, monkeypatch):
    db_session.add(User(id="u", username="op", hashed_password="x", role="admin", is_active=True))
    db_session.add(ServerGroup(id="g", name="Net", ready_timeout_seconds=600))
    await db_session.flush()
    for position, server_id in enumerate("abc"):
        db_session.add(
            MinecraftServer(id=server_id, name=server_id, server_type="paper", port=27000 + position, directory=str(tmp_path), group_id="g", group_position=position)
        )
    db_session.add(MinecraftServer(id="z", name="z", server_type="paper", port=27100, directory=str(tmp_path)))
    await db_session.commit()
    monkeypatch.setattr(database, "AsyncSessionLocal", async_sessionmaker(db_session.bind, expire_on_commit=False))
    app.dependency_overrides[get_current_user] = lambda: User(id="u", username="op", role="admin", is_active=True)

    state = World()
    monkeypatch.setattr(MinecraftManager, "_processes", {})
    monkeypatch.setattr(runner, "_runs", {})
    for module, name in ((runner, "_POLL_SECONDS"), (lifecycle_guard, "_POLL_SECONDS")):
        monkeypatch.setattr(module, name, 0.01)

    @minecraft_control._exclusive(lifecycle_guard.STARTING)
    async def start(_db, server_id, *, unattended=False, port_wait_seconds=0.0):
        state.unattended.append(unattended)
        if server_id in state.fail_start:
            message = state.fail_start[server_id]
            return ServerControlResult(ok=message == "crash_guard_open", skipped=message == "crash_guard_open", message=message)
        state.calls.append(f"+{server_id}")
        state.put(server_id, "crashed" if server_id in state.crash else "running")
        return ServerControlResult(ok=True, message="started")

    @minecraft_control._exclusive(lifecycle_guard.STOPPING)
    async def stop(_db, server_id):
        if server_id in state.fail_stop:
            return ServerControlResult(ok=False, message="stop_failed")
        state.calls.append(f"-{server_id}")
        state.put(server_id, "stopped")
        return ServerControlResult(ok=True, message="stopped")

    async def answers(server):
        return server.id not in state.silent

    monkeypatch.setattr(minecraft_control, "perform_server_start", start)
    monkeypatch.setattr(minecraft_control, "perform_server_stop", stop)
    monkeypatch.setattr(runner, "_answers", answers)
    yield state
    await runner.shutdown()
    app.dependency_overrides.pop(get_current_user, None)
    assert not lifecycle_guard._slots and not lifecycle_guard._holds


# ---------------------------------------------------------------------------
# EN: Order and failures
# JA: 順番と失敗
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_servers_start_one_after_another_once_the_previous_one_answers(async_client, db_session, world):
    world.silent = {"a"}
    response = await async_client.post(f"{URL}/start")
    assert (response.status_code, response.json()["run"]["status"]) == (202, "running")
    await _until(lambda: _states(runner.latest_run("g"))["a"][0] == "preparing")
    assert world.calls == ["+a"]
    world.silent = set()
    run = await _finish()
    assert (world.calls, run.status) == (["+a", "+b", "+c"], "success")
    assert world.unattended == [False] * 3
    actions = (await db_session.execute(select(AuditLog.action))).scalars().all()
    assert actions.count("server_start") == 3 and actions.count("server_group_start") == 1
    notice = (await db_session.execute(select(Notification))).scalar_one()
    assert (notice.type, notice.status, notice.message) == ("server_group", "success", "i18n:notifications.server_group_done")


@pytest.mark.asyncio
@pytest.mark.parametrize("reason", ["port_in_use", "crash_guard_open"])
async def test_a_failed_start_leaves_out_the_rest_and_can_be_continued(async_client, world, reason):
    world.fail_start = {"b": reason}
    await async_client.post(f"{URL}/start")
    run = await _finish()
    assert run.status == "failed"
    assert _states(run) == {"a": ("done", ""), "b": ("failed", reason), "c": ("not_run", "")}
    group = (await async_client.get("/api/server-groups")).json()[0]
    assert (group["run"]["can_resume"], world.running) == (True, "a")

    world.fail_start = {}
    assert (await async_client.post(f"{URL}/resume")).status_code == 202
    run = await _finish()
    assert (run.status, world.calls) == ("success", ["+a", "+b", "+c"])
    assert (await async_client.post(f"{URL}/resume")).status_code == 409


@pytest.mark.asyncio
async def test_a_server_that_never_answers_can_be_passed_over(async_client, db_session, world):
    (await db_session.get(ServerGroup, "g")).ready_timeout_seconds = 0
    await db_session.commit()
    world.put("a", "running", age=5)
    world.silent = {"a", "b"}
    await async_client.post(f"{URL}/start")
    run = await _finish()
    assert run.status == "success"
    assert [state for state, _ in _states(run).values()] == ["skipped", "done", "done"]


@pytest.mark.asyncio
async def test_no_answer_within_the_limit_counts_as_a_failure(async_client, db_session, world, monkeypatch):
    monkeypatch.setattr(runner, "GroupRun", _with_limit(runner.GroupRun, 0.05))
    world.silent = {"a"}
    await async_client.post(f"{URL}/start")
    assert _states(await _finish()) == {"a": ("failed", "not_ready"), "b": ("not_run", ""), "c": ("not_run", "")}
    assert world.running == "a"
    MinecraftManager.get("a").started_at -= timedelta(seconds=1)
    await async_client.post(f"{URL}/resume")
    assert (await _finish()).status == "success"
    assert world.calls == ["+a", "+b", "+c"]


def _with_limit(run_type, seconds):
    def build(**fields):
        return run_type(**{**fields, "ready_timeout_seconds": seconds})

    return build


@pytest.mark.asyncio
async def test_a_crash_while_loading_ends_the_start(async_client, world):
    world.crash = {"a"}
    await async_client.post(f"{URL}/start")
    assert _states(await _finish())["a"] == ("failed", "crashed")


@pytest.mark.asyncio
async def test_stopping_runs_backwards_and_goes_on_after_a_failure(async_client, world):
    for server_id in "abc":
        world.put(server_id, "running")
    world.fail_stop = {"b"}
    await async_client.post(f"{URL}/stop")
    run = await _finish()
    assert (world.calls, run.status, world.running) == (["-c", "-a"], "failed", "b")
    assert run.unfinished_ids == []


@pytest.mark.asyncio
async def test_restarting_touches_only_servers_that_were_running(async_client, world):
    world.put("a", "running")
    world.put("c", "running")
    await async_client.post(f"{URL}/restart")
    run = await _finish()
    assert (world.calls, run.status) == (["-c", "-a", "+a", "+c"], "success")
    assert set(_states(run)) == {"a", "c"}


@pytest.mark.asyncio
async def test_restarting_keeps_a_server_that_does_not_stop_and_starts_the_others(async_client, world):
    for server_id in "abc":
        world.put(server_id, "running")
    world.fail_stop = {"b"}
    await async_client.post(f"{URL}/restart")
    run = await _finish()
    assert (world.calls, world.running, run.status) == (["-c", "-a", "+a", "+c"], "abc", "failed")


@pytest.mark.asyncio
async def test_there_must_be_something_to_do(async_client, world):
    assert (await async_client.post(f"{URL}/stop")).status_code == 409
    assert (await async_client.post(f"{URL}/restart")).status_code == 409
    for server_id in "abc":
        world.put(server_id, "running")
    assert (await async_client.post(f"{URL}/start")).status_code == 409
    assert (await async_client.post(f"{URL}/cancel")).status_code == 409


@pytest.mark.asyncio
async def test_cancelling_keeps_what_was_started_and_continuing_starts_the_rest(async_client, world):
    world.silent = {"a"}
    await async_client.post(f"{URL}/start")
    await _until(lambda: _states(runner.latest_run("g"))["a"][0] == "preparing")
    answer = (await async_client.post(f"{URL}/cancel")).json()["run"]
    assert answer["cancelling"] or answer["status"] == "cancelled"
    run = await _finish()
    assert (run.status, world.running) == ("cancelled", "a")
    world.silent = set()
    await async_client.post(f"{URL}/resume")
    assert ((await _finish()).status, world.running) == ("success", "abc")


@pytest.mark.asyncio
async def test_readiness_is_asked_at_the_configured_address(tmp_path, monkeypatch):
    asked = []

    async def probe(server_type, port, *, host, timeout):
        asked.append((server_type, port, host))
        return object()

    monkeypatch.setattr(runner, "probe_server_protocol", probe)
    server = runner.GroupRunServer("a", "a", server_type="paper", port=27000, directory=str(tmp_path))
    assert await runner._answers(server)
    (tmp_path / "server.properties").write_text("server-ip=127.0.0.2\n", encoding="utf-8")
    assert await runner._answers(server)
    assert asked == [("paper", 27000, "127.0.0.1"), ("paper", 27000, "127.0.0.2")]


@pytest.mark.asyncio
async def test_a_server_that_hides_its_status_is_ready_once_it_accepts_connections(tmp_path):
    (tmp_path / "server.properties").write_text("enable-status=false\n", encoding="utf-8")
    listener = await asyncio.start_server(lambda _reader, writer: writer.close(), "127.0.0.1", 0)
    port = listener.sockets[0].getsockname()[1]
    server = runner.GroupRunServer("a", "a", server_type="paper", port=port, directory=str(tmp_path))
    async with listener:
        assert await runner._answers(server)
    assert not await runner._answers(server)


@pytest.mark.asyncio
async def test_a_bedrock_server_without_a_udp_port_is_ready_once_it_accepts_connections(tmp_path, monkeypatch):
    async def no_answer(*_args, **_options):
        return None

    monkeypatch.setattr(runner, "probe_server_protocol", no_answer)
    listener = await asyncio.start_server(lambda _reader, writer: writer.close(), "127.0.0.1", 0)
    port = listener.sockets[0].getsockname()[1]
    answers = {
        kind: runner.GroupRunServer(kind, kind, server_type=kind, port=port, directory=str(tmp_path))
        for kind in ("bedrock", "geyser_standalone", "paper")
    }
    async with listener:
        assert [kind for kind, server in answers.items() if await runner._answers(server)] == ["bedrock"]
    assert not await runner._answers(answers["bedrock"])


@pytest.mark.asyncio
async def test_a_companion_that_does_not_listen_is_ready_after_it_kept_running(monkeypatch):
    monkeypatch.setattr(MinecraftManager, "_processes", {})
    server = runner.GroupRunServer("x", "x", server_type="mc_xbox_broadcast")
    World().put("x", "running", age=1)
    assert not await runner._answers(server)
    World().put("x", "running", age=6)
    assert await runner._answers(server)


# ---------------------------------------------------------------------------
# EN: Overlapping operations
# JA: 重なった操作
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_other_operations_on_members_are_refused_while_the_group_works(async_client, world):
    world.silent = {"a"}
    await async_client.post(f"{URL}/start")
    await _until(lambda: _states(runner.latest_run("g"))["a"][0] == "preparing")
    busy = "i18n:api.server_groups.member_busy"
    for method, url, detail in (
        ("post", f"{URL}/start", "i18n:api.server_groups.already_running"),
        ("post", f"{URL}/stop", "i18n:api.server_groups.already_running"),
        ("post", "/api/servers/c/start", busy),
        ("post", "/api/servers/a/stop", busy),
        ("post", "/api/servers/a/restart", busy),
        ("delete", URL, busy),
    ):
        response = await getattr(async_client, method)(url)
        assert (response.status_code, response.json()["detail"]) == (409, detail), url
    edit = await async_client.put(URL, json={"name": "x", "server_ids": ["a"], "revision": 1})
    assert (edit.status_code, edit.json()["detail"]) == (409, busy)
    taken = await async_client.post("/api/server-groups", json={"name": "y", "server_ids": ["b"]})
    assert taken.status_code == 409
    world.silent = set()
    await _finish()
    assert (await async_client.put(URL, json={"name": "x", "server_ids": ["a"], "revision": 1})).status_code == 200


@pytest.mark.asyncio
async def test_a_forced_stop_ends_the_group_operation(async_client, world):
    world.silent = {"b"}
    await async_client.post(f"{URL}/start")
    await _until(lambda: _states(runner.latest_run("g"))["b"][0] == "preparing")
    lifecycle_guard.cancel("b")
    world.put("b", "stopped")
    run = await _finish()
    assert run.status == "failed"
    assert _states(run) == {"a": ("done", ""), "b": ("failed", "force_stopped"), "c": ("not_run", "")}


@pytest.mark.asyncio
async def test_an_automation_waits_for_the_group_and_skips_after_the_limit(async_client, db_session, world, monkeypatch):
    world.silent = {"a"}
    await async_client.post(f"{URL}/start")
    await _until(lambda: _states(runner.latest_run("g"))["a"][0] == "preparing")

    async def stop_by_automation():
        context = TaskExecContext(db=db_session, profile=None, notif_id="", task={"task_type": "server_stop", "server_id": "c"})
        return await get_handler("server_stop")(context)

    with monkeypatch.context() as patch:
        patch.setattr(lifecycle_guard, "WAIT_SECONDS", 0.05)
        skipped = await stop_by_automation()
    assert (skipped.ok, skipped.skipped, skipped.message) == (True, True, "lifecycle_busy")
    waiting = asyncio.create_task(stop_by_automation())
    await asyncio.sleep(0.05)
    assert not waiting.done()
    world.silent = set()
    assert (await _finish()).status == "success"
    assert ((await waiting).message, world.calls[-1]) == ("stopped", "-c")


@pytest.mark.asyncio
@pytest.mark.parametrize("lock_of", [backup_state.get_lock, world_lock])
async def test_the_group_waits_for_backups_and_world_resets(async_client, world, lock_of):
    async with lock_of("b"):
        await async_client.post(f"{URL}/start")
        await _until(lambda: _states(runner.latest_run("g"))["b"][0] == "busy")
        assert world.calls == ["+a"]
    assert ((await _finish()).status, world.calls) == ("success", ["+a", "+b", "+c"])


@pytest.mark.asyncio
async def test_a_backup_that_takes_too_long_fails_that_server(async_client, world, monkeypatch):
    monkeypatch.setattr(lifecycle_guard, "WAIT_SECONDS", 0.05)
    for server_id in "abc":
        world.put(server_id, "running")
    async with backup_state.get_lock("b"):
        await async_client.post(f"{URL}/stop")
        run = await _finish()
    assert _states(run)["b"] == ("failed", "busy")
    assert world.running == "b"


@pytest.mark.asyncio
async def test_the_group_waits_for_an_operation_that_was_there_first(async_client, world):
    slot = lifecycle_guard.claim("a", lifecycle_guard.STARTING)
    await async_client.post(f"{URL}/start")
    await asyncio.sleep(0.05)
    assert world.calls == []
    lifecycle_guard.release(slot)
    assert (await _finish()).status == "success"


@pytest.mark.asyncio
async def test_an_update_of_sectortail_ends_group_operations_first(async_client, world):
    world.silent = {"a"}
    await async_client.post(f"{URL}/start")
    await _until(lambda: _states(runner.latest_run("g"))["a"][0] == "preparing")
    await runner.cancel_all()
    assert (runner.latest_run("g").status, world.calls) == ("cancelled", ["+a"])


@pytest.mark.asyncio
async def test_reservations_pass_through_inside_and_are_ignored_for_an_update(world):
    async with lifecycle_guard.reserve("a", lifecycle_guard.RESTARTING):
        async with lifecycle_guard.reserve("a", lifecycle_guard.STOPPING):
            pass
        with pytest.raises(lifecycle_guard.LifecycleBusyError):
            lifecycle_guard.claim("a", lifecycle_guard.STARTING)

        async def elsewhere():
            result = await minecraft_control.perform_server_stop(None, "a")
            with lifecycle_guard.ignoring_others():
                return result, await minecraft_control.perform_server_stop(None, "a")

        token = lifecycle_guard._own_slots.set(())
        refused, forced = await elsewhere()
        lifecycle_guard._own_slots.reset(token)
    assert (refused.ok, refused.message, forced.ok) == (False, "lifecycle_busy", True)


# ---------------------------------------------------------------------------
# EN: Permissions and visibility
# JA: 権限と閲覧範囲
# ---------------------------------------------------------------------------


def _sign_in(monkeypatch, *, visible: str, usable: str):
    async def allowed(_db, _user):
        return set(visible)

    async def has(_db, _user, key, server_id):
        return server_id in (usable if key.startswith("server.lifecycle.") else visible)

    monkeypatch.setattr(perms, "allowed_server_ids", allowed)
    monkeypatch.setattr(perms, "user_has_server_permission", has)
    app.dependency_overrides[get_current_user] = lambda: User(id="h", username="helper", role="user", is_active=True)


@pytest.mark.asyncio
async def test_only_servers_the_user_may_control_are_operated(async_client, world, monkeypatch):
    _sign_in(monkeypatch, visible="ab", usable="b")
    assert (await async_client.post(f"{URL}/start")).status_code == 202
    await _finish()
    assert world.calls == ["+b"]
    _sign_in(monkeypatch, visible="ab", usable="")
    assert (await async_client.post(f"{URL}/start")).status_code == 403
    _sign_in(monkeypatch, visible="z", usable="abc")
    assert (await async_client.post(f"{URL}/start")).status_code == 404


@pytest.mark.asyncio
async def test_progress_names_no_hidden_server_and_only_authorized_people_cancel(async_client, world, monkeypatch):
    world.silent = {"a"}
    await async_client.post(f"{URL}/start")
    await _until(lambda: _states(runner.latest_run("g"))["a"][0] == "preparing")
    _sign_in(monkeypatch, visible="bc", usable="bc")
    run = (await async_client.get("/api/server-groups")).json()[0]["run"]
    assert ([server["id"] for server in run["servers"]], run["can_cancel"]) == (["b", "c"], False)
    assert (await async_client.post(f"{URL}/cancel")).status_code == 403
    _sign_in(monkeypatch, visible="abc", usable="abc")
    assert (await async_client.post(f"{URL}/cancel")).status_code == 200
    await _finish()


@pytest.mark.asyncio
@pytest.mark.parametrize("visible, count", [("abc", 1), ("ab", 0), ("", 0), ("abcz", 1)])
async def test_notifications_reach_only_people_who_see_every_member(async_client, db_session, world, monkeypatch, visible, count):
    await async_client.post(f"{URL}/start")
    await _finish()
    _sign_in(monkeypatch, visible=visible, usable="")
    monkeypatch.setattr(perms, "user_has_permission", AsyncMock(return_value=True))
    listed = await async_client.get("/api/notifications")
    assert (listed.status_code, len(listed.json())) == (200, count)
    notice = (await db_session.execute(select(Notification))).scalar_one()
    assert json.loads(notice.detail)["server_ids"] == ["a", "b", "c"]
    assert covers_group(notice, set(visible)) is bool(count)


@pytest.mark.asyncio
async def test_an_operation_cut_off_by_a_restart_is_closed(db_session, world):
    db_session.add(Notification(type="server_group", title="t", status="running"))
    db_session.add(Notification(type="backup", title="t", status="running"))
    await db_session.commit()
    await runner.close_interrupted_notifications()
    rows = (await db_session.execute(select(Notification.type, Notification.status))).all()
    assert sorted(map(tuple, rows)) == [("backup", "running"), ("server_group", "failed")]


@pytest.mark.asyncio
async def test_a_failure_is_told_with_its_reason(async_client, db_session, world):
    world.fail_start = {"b": "port_in_use"}
    await async_client.post(f"{URL}/start")
    await _finish()
    db_session.expire_all()
    message = (await db_session.execute(select(Notification.message))).scalar_one()
    assert message == "i18n:notifications.server_group_failed_because?servers=b&reason=i18n%3Aserver_groups.reason.port_in_use"


@pytest.mark.asyncio
async def test_servers_are_handled_even_when_nothing_can_be_recorded(async_client, world, monkeypatch):
    for server_id in "ab":
        world.put(server_id, "running")
    refuse = AsyncMock(side_effect=RuntimeError("database is locked"))
    monkeypatch.setattr(runner.NotificationService, "update", refuse)
    monkeypatch.setattr(runner.alert_events, "emit_event", refuse)
    await async_client.post(f"{URL}/restart")
    run = await _finish()
    assert (run.status, world.calls) == ("success", ["-b", "-a", "+a", "+b"])
    assert refuse.called


@pytest.mark.asyncio
async def test_a_backup_does_not_begin_in_the_middle_of_a_group_operation(async_client, world):
    world.silent = {"a"}
    await async_client.post(f"{URL}/start")
    await _until(lambda: world.running == "a")
    waiting = asyncio.create_task(lifecycle_guard.wait_until_free("a"))
    assert not await lifecycle_guard.wait_until_free("a", wait_seconds=0.05)
    assert not waiting.done()
    world.silent = set()
    await _finish()
    assert await asyncio.wait_for(waiting, timeout=2)


@pytest.mark.asyncio
async def test_an_operation_does_not_wait_for_itself(world):
    with lifecycle_guard.hold_group("ab"):
        async with lifecycle_guard.reserve("a", lifecycle_guard.STOPPING):
            assert await lifecycle_guard.wait_until_free("a", wait_seconds=0)
