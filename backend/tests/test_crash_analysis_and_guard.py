# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for crash cause classification, suspect ranking, crash-loop blocking, and recovery after crashes.
JA: クラッシュ原因の分類、候補の順位付け、クラッシュループの遮断、およびクラッシュ後の復旧のテスト。
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from database import Base
from models import AuditLog, MinecraftServer, Notification, ServerCrashRecord
from services import crash_guard_service as guard
from services.crash_analysis_service import (
    InstalledArtifact,
    analyze_lines,
    analyze_server_crash,
    collect_installed_artifacts,
    is_server_diagnostic_line,
)
from services.minecraft import MinecraftManager, MinecraftProcess
from services.minecraft_control import perform_server_restart, perform_server_start
from services.mod_parser import parse_mod_jar
from services.server_lifecycle_service import _auto_start_single_server
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

SERVER_ID = "srv-crash-guard"


def _make_jar(path: Path, entries: dict[str, str]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    return path


# ---------------------------------------------------------------------------
# EN: Cause classification
# JA: 原因の分類
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("line", "category", "params"),
    [
        (
            'Exception in thread "main" java.lang.UnsupportedClassVersionError: org/bukkit/craftbukkit/Main has been '
            "compiled by a more recent version of the Java Runtime (class file version 65.0), this version of the "
            "Java Runtime only recognizes class file versions up to 61.0",
            "java_version",
            {"required_java": 21, "current_java": 17},
        ),
        ("Unrecognized VM option 'UseFooGC'", "jvm_option", {"option": "UseFooGC"}),
        ("java.lang.OutOfMemoryError: Java heap space", "out_of_memory", {"pool": "heap"}),
        ("java.lang.OutOfMemoryError: Metaspace", "out_of_memory", {"pool": "metaspace"}),
        ("java.lang.OutOfMemoryError: unable to create native thread: possibly out of memory", "out_of_memory", {"pool": "threads"}),
        ("# There is insufficient memory for the Java Runtime Environment to continue.", "out_of_memory", {"pool": "host"}),
        ("[12:00:00 WARN]: **** FAILED TO BIND TO PORT!", "port_in_use", {}),
        (
            "[12:00:00] [Server Watchdog/FATAL]: A single server tick took 60.00 seconds (should be max 0.05)",
            "watchdog",
            {},
        ),
        ("# A fatal error has been detected by the Java Runtime Environment:", "jvm_fatal", {}),
        (
            "net.minecraft.world.level.storage.DirectoryLock$LockException: /srv/world/session.lock: already locked "
            "(possibly by other Minecraft instance?)",
            "world_locked",
            {},
        ),
        ("something unrelated", "unknown", {}),
    ],
)
def test_classifies_cause_from_console(line: str, category: str, params: dict):
    result = analyze_lines([line], trusted=False)
    assert result.category == category
    for key, value in params.items():
        assert result.params[key] == value
    assert result.restart_futile is (category in {"java_version", "jvm_option"})


def test_fabric_dependency_failure_names_requesting_mod():
    installed = [InstalledArtifact(file="lithium.jar", name="Lithium", version="0.15", ids=("lithium",))]
    result = analyze_lines(
        [
            "[12:00:00] [main/ERROR]: Incompatible mods found!",
            "net.fabricmc.loader.impl.FormattedException: Some of your mods are incompatible with the game or each other!",
            "\t - Mod 'Lithium' (lithium) 0.15 requires version 0.100 or later of mod 'Fabric API' (fabric-api), which is missing!",
        ],
        installed,
        trusted=False,
    )
    assert result.category == "mod_dependency"
    assert result.restart_futile
    assert [(item.name, item.file, item.confidence) for item in result.suspects] == [("Lithium", "lithium.jar", "high")]


# ---------------------------------------------------------------------------
# EN: Suspect ranking
# JA: 候補の順位付け
# ---------------------------------------------------------------------------


def test_innermost_neoforge_frame_outranks_outer_frames_and_ignores_mod_list():
    installed = [
        InstalledArtifact(file="alpha-1.0.jar", name="Alpha", ids=("alpha",)),
        InstalledArtifact(file="beta-2.0.jar", name="Beta", version="2.0", ids=("beta",)),
        InstalledArtifact(file="gamma-3.0.jar", name="Gamma", ids=("gamma",)),
        InstalledArtifact(file="listed.jar", name="Listed", ids=("listed",)),
    ]
    report = """---- Minecraft Crash Report ----
// Oops.

Time: 2026-12-24 12:00:00
Description: Exception in server tick loop

java.lang.IllegalStateException: outer
\tat TRANSFORMER/minecraft@1.21.1/net.minecraft.server.MinecraftServer.handler$bci000$gamma$onTick(MinecraftServer.java:9) ~[server.jar%23200!/:?] {re:mixin}
\tat TRANSFORMER/alpha@1.0/com.alpha.Tick.run(Tick.java:10) ~[alpha-1.0.jar%23201!/:1.0] {re:classloading}
\tat java.base/java.lang.Thread.run(Thread.java:1583) ~[?:?] {}
Caused by: java.lang.NullPointerException: from 203.0.113.9
\tat TRANSFORMER/minecraft@1.21.1/net.minecraft.world.Level.tick(Level.java:1) ~[server.jar%23200!/:?] {re:mixin}
\tat LAYER PLUGIN/neoforge@21.1/net.neoforged.Foo.bar(Foo.java:1) ~[neoforge.jar%23100!/:?] {}
\tat TRANSFORMER/beta@2.0/com.beta.Core.load(Core.java:20) ~[beta-2.0.jar%23202!/:2.0] {re:classloading}

A detailed walkthrough of the error, its code path and all known details is as follows:
---------------------------------------------------------------------------------------

-- System Details --
Details:
\tMod List:
\t\tlisted.jar |Listed |listed |1.0 |Manifest: NOSIGNATURE
\t\tMod File: /srv/mods/listed.jar
"""
    result = analyze_lines(report.splitlines(), installed, source_log_id="crash-reports/crash-x-server.txt")
    assert result.category == "mod_error"
    assert result.params["description"] == "Exception in server tick loop"
    assert result.params["exception"] == "java.lang.NullPointerException"
    assert [(item.name, item.confidence) for item in result.suspects] == [
        ("Beta", "high"),
        ("Alpha", "medium"),
        ("Gamma", "low"),
    ]
    assert "203.0.113.9" not in json.dumps(result.to_dict())


def test_forge_mod_loading_report_names_mod_file_and_id():
    installed = [InstalledArtifact(file="hud.jar", name="BoccHUD", ids=("bocchud",))]
    report = """---- Minecraft Crash Report ----
Description: Mod loading error has occurred

java.lang.Exception: Mod Loading has failed
\tat LAYER PLUGIN/fml@1/net.minecraftforge.Foo.bar(Foo.java:1) ~[fml.jar%23100!/:?] {}

A detailed walkthrough of the error, its code path and all known details is as follows:

-- MOD bocchud --
Details:
\tMod File: /srv/mods/hud.jar
\tFailure message: BoccHUD (bocchud) has failed to load correctly
"""
    result = analyze_lines(report.splitlines(), installed)
    assert [(item.name, item.file, item.confidence) for item in result.suspects] == [("BoccHUD", "hud.jar", "high")]


def test_unlabelled_frame_is_attributed_by_jar_contents(tmp_path: Path):
    jar = _make_jar(
        tmp_path / "plugins" / "Shop.jar",
        {"plugin.yml": "name: ShopPlugin\nversion: 1.4\nmain: com.shop.Main\n", "com/shop/Main.class": ""},
    )
    server = SimpleNamespace(server_type="paper", directory=str(tmp_path))
    installed = collect_installed_artifacts(server)
    assert [(item.name, item.ids) for item in installed] == [("ShopPlugin", ("ShopPlugin",))]
    result = analyze_lines(
        [
            "[12:00:00 ERROR]: Encountered an unexpected exception",
            "java.lang.NullPointerException: boom",
            "\tat com.shop.Main$1.run(Main.java:5) ~[?:?]",
            "\tat net.minecraft.server.MinecraftServer.tick(MinecraftServer.java:1) ~[paper.jar:?]",
        ],
        installed,
        trusted=False,
    )
    assert result.category == "mod_error"
    assert [(item.file, item.confidence) for item in result.suspects] == [("Shop.jar", "medium")]
    # EN: Deleting succeeds on Windows only when no archive handle is left open.
    # JA: アーカイブのハンドルが閉じられていなければ、Windows では削除に失敗する。
    jar.unlink()


def test_out_of_memory_does_not_blame_the_failing_frame():
    installed = [InstalledArtifact(file="alpha.jar", name="Alpha", ids=("alpha",))]
    result = analyze_lines(
        [
            "java.lang.OutOfMemoryError: Java heap space",
            "\tat TRANSFORMER/alpha@1.0/com.alpha.Cache.grow(Cache.java:1) ~[alpha.jar%23201!/:1.0] {}",
        ],
        installed,
    )
    assert result.category == "out_of_memory"
    assert result.suspects == []


def test_neoforge_metadata_exposes_all_mod_ids(tmp_path: Path):
    jar = _make_jar(
        tmp_path / "bundle.jar",
        {
            "META-INF/neoforge.mods.toml": (
                '[[mods]]\nmodId="first"\ndisplayName="First"\nversion="1.0"\n[[mods]]\nmodId="second"\n'
            )
        },
    )
    meta = parse_mod_jar(str(jar))
    assert (meta["name"], meta["version"], meta["ids"]) == ("First", "1.0", ["first", "second"])


def test_only_files_from_the_current_run_are_analyzed(tmp_path: Path):
    reports = tmp_path / "crash-reports"
    reports.mkdir()
    stale = reports / "crash-old-server.txt"
    stale.write_text("---- Minecraft Crash Report ----\nDescription: Watching Server\n", encoding="utf-8")
    now = time.time()
    os.utime(stale, (now - 600, now - 600))
    server = SimpleNamespace(server_type="vanilla", directory=str(tmp_path))

    console_only = analyze_server_crash(server, console_lines=["x"], since_timestamp=now - 60, exit_code=137)
    assert (console_only.category, console_only.source_log_id) == ("killed", "__memory_console__")

    (reports / "crash-new-server.txt").write_text(
        "---- Minecraft Crash Report ----\nDescription: Exception in server tick loop\n\n"
        "java.lang.OutOfMemoryError: Java heap space\n",
        encoding="utf-8",
    )
    fresh = analyze_server_crash(
        server, console_lines=["Unrecognized VM option 'X'"], since_timestamp=now - 60, exit_code=1
    )
    assert (fresh.category, fresh.source_log_id) == ("out_of_memory", "crash-reports/crash-new-server.txt")


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("[12:00:00] [Server thread/INFO]: <Steve> Segmentation fault", False),
        ("[12:00:00 INFO]: Steve issued server command: /msg Alex Segmentation fault", False),
        ("[24Dec2026 12:00:00.000] [Server thread/INFO] [minecraft/MinecraftServer]: [Steve] Segmentation fault", False),
        ("<Steve> Segmentation fault", False),
        ("\x1b[33m[12:00:00 INFO]: [Not Secure] <Steve> Segmentation fault", False),
        ("Segmentation fault (core dumped)", True),
        ("[12:00:00] [main/FATAL]: Failed to start the minecraft server", True),
        ('Exception in thread "main" java.lang.IllegalStateException', True),
    ],
)
def test_player_controlled_lines_are_not_diagnostics(line: str, expected: bool):
    assert is_server_diagnostic_line(line) is expected


# ---------------------------------------------------------------------------
# EN: Crash guard decisions
# JA: クラッシュガードの判断
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def guard_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """
    EN: Provide a session factory with one registered server; background code resolves the same database.
    JA: サーバー 1 件を登録したセッションファクトリを提供し、バックグラウンド処理にも同じ DB を参照させる。
    """
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'guard.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr("database.AsyncSessionLocal", factory)
    server_dir = tmp_path / "server"
    server_dir.mkdir()
    async with factory() as db:
        db.add(
            MinecraftServer(
                id=SERVER_ID,
                name="guarded",
                display_name="Guarded @everyone",
                server_type="vanilla",
                port=25999,
                directory=str(server_dir),
                eula_accepted=True,
                auto_restart_on_crash=True,
                max_crash_restarts=2,
            )
        )
        await db.commit()
    yield factory
    MinecraftManager.remove(SERVER_ID)
    await engine.dispose()


async def _server(factory) -> MinecraftServer:
    async with factory() as db:
        return await db.get(MinecraftServer, SERVER_ID)


async def _notifications(factory) -> list[Notification]:
    async with factory() as db:
        return list((await db.execute(select(Notification).order_by(Notification.created_at))).scalars().all())


async def _crash(lines: list[str] | None = None, exit_code: int = 1) -> guard.CrashOutcome:
    return await guard.register_crash(
        SERVER_ID, console_lines=lines or ["boom"], started_at=datetime.now(timezone.utc), exit_code=exit_code
    )


@pytest.mark.asyncio
async def test_guard_opens_after_too_many_crashes_in_window(guard_db):
    assert [(await _crash()).blocked for _ in range(3)] == [False, False, True]
    server = await _server(guard_db)
    assert (server.crash_guard_state, server.crash_guard_reason) == ("open", "window_limit")
    # EN: Only the first crash and the block itself produce notifications.
    # JA: 通知は最初のクラッシュと遮断時の 2 件だけになる。
    assert [json.loads(item.detail)["reason"] for item in await _notifications(guard_db)] == [
        "crash_detected",
        "window_limit",
    ]
    async with guard_db() as db:
        actions = (await db.execute(select(AuditLog.action))).scalars().all()
    assert actions == ["server_crash_guard_open"]


@pytest.mark.asyncio
async def test_crashes_outside_window_or_before_reset_are_not_counted(guard_db):
    async with guard_db() as db:
        old = datetime.now(timezone.utc) - timedelta(minutes=guard.CRASH_WINDOW_MINUTES + 1)
        db.add_all([ServerCrashRecord(server_id=SERVER_ID, occurred_at=old) for _ in range(5)])
        await db.commit()
    assert not (await _crash()).blocked
    assert not (await _crash()).blocked
    async with guard_db() as db:
        await guard.reset(db, await db.get(MinecraftServer, SERVER_ID), None)
    assert not (await _crash()).blocked


@pytest.mark.asyncio
async def test_unrecoverable_cause_blocks_on_first_crash(guard_db):
    outcome = await _crash(["Unrecognized VM option 'UseFooGC'"])
    assert (outcome.blocked, outcome.reason) == (True, "unrecoverable")
    detail = json.loads((await _notifications(guard_db))[0].detail)
    assert (detail["category"], detail["server_name"]) == ("jvm_option", "Guarded @everyone")


@pytest.mark.asyncio
async def test_manual_start_is_on_probation_until_stable(guard_db):
    await _crash(["Unrecognized VM option 'UseFooGC'"])
    async with guard_db() as db:
        server = await db.get(MinecraftServer, SERVER_ID)
        assert await guard.begin_manual_start(db, server) is True
        assert not await guard.is_blocked(db, SERVER_ID)
    assert (await _crash()).reason == "recurred"
    assert (await _server(guard_db)).crash_guard_state == "open"

    async with guard_db() as db:
        await guard.begin_manual_start(db, await db.get(MinecraftServer, SERVER_ID))
    await guard.mark_stable(SERVER_ID)
    assert (await _server(guard_db)).crash_guard_state == "closed"
    assert not (await _crash()).blocked


@pytest.mark.asyncio
async def test_stability_does_not_close_an_open_guard(guard_db):
    await _crash(["Unrecognized VM option 'UseFooGC'"])
    await guard.mark_stable(SERVER_ID)
    assert (await _server(guard_db)).crash_guard_state == "open"


@pytest.mark.asyncio
async def test_unattended_starts_are_skipped_while_open(guard_db, monkeypatch: pytest.MonkeyPatch):
    build = AsyncMock()
    monkeypatch.setattr("services.minecraft_control.build_process_for_server", build)
    monkeypatch.setattr("services.minecraft_control.validate_server_startable", lambda _server: None)
    await _crash(["Unrecognized VM option 'UseFooGC'"])
    async with guard_db() as db:
        for operation in (perform_server_start, perform_server_restart):
            result = await operation(db, SERVER_ID, unattended=True)
            assert (result.ok, result.skipped, result.message) == (True, True, "crash_guard_open")
        await _auto_start_single_server(db, await db.get(MinecraftServer, SERVER_ID))
    build.assert_not_awaited()
    assert "auto_start_skipped_crash_guard" in (await _notifications(guard_db))[-1].message
    assert await guard.blocks_unattended_start(SERVER_ID)


@pytest.mark.asyncio
async def test_failed_manual_launch_keeps_guard_open(guard_db, monkeypatch: pytest.MonkeyPatch):
    process = SimpleNamespace(status="stopped", start=AsyncMock(return_value=False))
    monkeypatch.setattr("services.minecraft_control.build_process_for_server", AsyncMock(return_value=process))
    monkeypatch.setattr("services.minecraft_control.validate_server_startable", lambda _server: None)
    monkeypatch.setattr("services.server_lifecycle_service.find_first_busy_port", lambda _ports: None)
    await _crash(["Unrecognized VM option 'UseFooGC'"])
    async with guard_db() as db:
        result = await perform_server_start(db, SERVER_ID)
    assert not result.ok
    process.start.assert_awaited_once()
    assert (await _server(guard_db)).crash_guard_state == "open"


@pytest.mark.asyncio
async def test_history_is_pruned_to_limit(guard_db):
    async with guard_db() as db:
        base = datetime.now(timezone.utc) - timedelta(days=1)
        db.add_all(
            [
                ServerCrashRecord(server_id=SERVER_ID, occurred_at=base + timedelta(seconds=index))
                for index in range(guard.CRASH_HISTORY_LIMIT + 5)
            ]
        )
        await db.commit()
    await _crash()
    async with guard_db() as db:
        rows = (await db.execute(select(ServerCrashRecord))).scalars().all()
        overview = await guard.get_overview(db, await db.get(MinecraftServer, SERVER_ID), 1)
    assert len(rows) == guard.CRASH_HISTORY_LIMIT
    assert overview["items"][0]["exit_code"] == 1


@pytest.mark.asyncio
async def test_discord_detail_neutralizes_untrusted_names(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        "services.discord_placeholder_service._load_app_locale_settings", AsyncMock(return_value=("UTC", "en_US"))
    )
    analysis = analyze_lines(
        ["Mod ID: 'x', Requested by: 'evil'", "Missing or unsupported mandatory dependencies:"],
        [InstalledArtifact(file="evil.jar", name="@everyone [x](http://e)", ids=("evil",))],
    )
    detail = await guard.build_discord_detail(guard.CrashOutcome(blocked=True, analysis=analysis), 1)
    assert "@everyone" not in detail
    assert "[x](" not in detail
    assert "crash." not in detail


@pytest.mark.asyncio
async def test_migration_adds_guard_columns_to_existing_database(tmp_path: Path):
    from database import _run_migrations

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'legacy.db'}")
    columns = ("crash_guard_state", "crash_guard_reason", "crash_guard_tripped_at", "crash_guard_reset_at")
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            for column in columns:
                await conn.execute(text(f"ALTER TABLE minecraft_servers DROP COLUMN {column}"))
            await _run_migrations(conn)
            await _run_migrations(conn)
            present = {row[1] for row in (await conn.execute(text("PRAGMA table_info(minecraft_servers)"))).fetchall()}
        assert set(columns) <= present
    finally:
        await engine.dispose()


# ---------------------------------------------------------------------------
# EN: Real child processes. Mocking start() would hide failures inside the restart path itself.
# JA: 実際の子プロセスを使うテスト。start() をモックすると、再起動経路そのものの不具合を検出できない。
# ---------------------------------------------------------------------------

_FAKE_SERVER = """
import pathlib, sys, time
with open("spawns.txt", "a", encoding="utf-8") as f:
    f.write("x\\n")
print(pathlib.Path("line.txt").read_text(encoding="utf-8"), flush=True)
time.sleep(float(sys.argv[2]))
sys.exit(int(sys.argv[1]))
"""


@pytest.fixture
def fake_server(guard_db, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """
    EN: Return a factory for a managed process that prints one line and exits with the given code.
    JA: 1 行出力して指定の終了コードで終わる管理対象プロセスのファクトリを返す。
    """
    work = tmp_path / "server"
    (work / "fake.py").write_text(_FAKE_SERVER, encoding="utf-8")
    monkeypatch.setattr("services.minecraft.get_instance_log_path", lambda _sid: tmp_path / "instance.log")
    discord = SimpleNamespace(notify_server_event=AsyncMock(), relay_mc_chat_to_discord=AsyncMock())
    monkeypatch.setattr("services.discord_service.get_discord_service", lambda: discord)

    def _create(line: str, code: int, *, lifetime: float = 0.0, delay: float = 0) -> MinecraftProcess:
        (work / "line.txt").write_text(line, encoding="utf-8")
        monkeypatch.setattr(
            "services.minecraft.build_launch_argv",
            lambda *_args, **_kwargs: [sys.executable, "fake.py", str(code), str(lifetime)],
        )
        proc = MinecraftProcess(SERVER_ID, str(work), "server.jar", "java", "1G", "1G", "")
        proc._get_crash_restart_policy = AsyncMock(return_value=(True, 2, delay))  # type: ignore[method-assign]
        MinecraftManager.set(SERVER_ID, proc)
        return proc

    _create.spawns = lambda: len((work / "spawns.txt").read_text(encoding="utf-8").split())  # type: ignore[attr-defined]
    _create.discord = discord  # type: ignore[attr-defined]
    return _create


async def _until(condition, timeout: float = 30.0) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "condition was not met in time"
        await asyncio.sleep(0.05)


@pytest.mark.asyncio
async def test_crashing_server_is_restarted_until_the_guard_opens(guard_db, fake_server):
    proc = fake_server("boot", 1)
    assert await proc.start()
    await _until(lambda: any("crash_guard_open" in line for line in proc.log_buffer))
    assert fake_server.spawns() == 3
    assert proc.status == "crashed"
    assert (await _server(guard_db)).crash_guard_state == "open"
    assert fake_server.discord.notify_server_event.call_count == 3


@pytest.mark.asyncio
async def test_chat_cannot_crash_the_server(guard_db, fake_server):
    proc = fake_server("[12:00:00] [Server thread/INFO]: <Steve> Segmentation fault", 0, lifetime=0.5)
    assert await proc.start()
    await _until(lambda: proc.status == "stopped")
    assert proc.last_exit_code == 0
    async with guard_db() as db:
        assert (await db.execute(select(ServerCrashRecord))).scalars().all() == []


@pytest.mark.asyncio
async def test_clean_exit_code_after_crash_report_is_a_crash(guard_db, fake_server):
    proc = fake_server(
        "[12:00:00] [Server thread/ERROR]: This crash report has been saved to: /srv/crash-reports/c.txt",
        0,
        lifetime=0.3,
        delay=60,
    )
    assert await proc.start()
    await _until(lambda: proc._auto_restart_task is not None)
    # EN: Exit code 0 proves the process was left alone to save its worlds instead of being killed.
    # JA: 終了コード 0 は、ワールド保存中のプロセスを強制終了していないことを示す。
    assert (proc.status, proc.last_exit_code) == ("crashed", 0)
    await proc.force_kill()


@pytest.mark.asyncio
async def test_watchdog_task_can_complete_its_own_stop(guard_db, fake_server):
    proc = fake_server("boot", 0, lifetime=30)
    assert await proc.start()
    proc._resource_watchdog_task = asyncio.create_task(proc.stop(timeout=0.2))
    assert await asyncio.wait_for(proc._resource_watchdog_task, timeout=15) is True
    assert proc.status == "stopped"


@pytest.mark.asyncio
async def test_launch_during_restart_delay_does_not_start_two_servers(guard_db, fake_server):
    proc = fake_server("boot", 1, delay=0.5)
    assert await proc.start()
    await _until(lambda: proc._auto_restart_task is not None)
    replacement = SimpleNamespace(status="running")
    MinecraftManager.set(SERVER_ID, replacement)  # type: ignore[arg-type]
    await proc._auto_restart_task
    assert fake_server.spawns() == 1


@pytest.mark.asyncio
async def test_reaction_to_a_crash_waits_for_the_guard_decision(guard_db, fake_server, monkeypatch: pytest.MonkeyPatch):
    original = guard._analyze

    async def _slow(*args):
        await asyncio.sleep(0.5)
        return await original(*args)

    monkeypatch.setattr(guard, "_analyze", _slow)
    proc = fake_server("Unrecognized VM option 'UseFooGC'", 1)
    assert await proc.start()
    await _until(lambda: proc.status == "crashed")
    async with guard_db() as db:
        result = await perform_server_start(db, SERVER_ID, unattended=True)
    assert result.message == "crash_guard_open"
    assert fake_server.spawns() == 1


# ---------------------------------------------------------------------------
# EN: HTTP API
# JA: HTTP API
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_crash_endpoints(async_client, db_session, tmp_path: Path):
    reports = tmp_path / "srv" / "crash-reports"
    reports.mkdir(parents=True)
    (reports / "crash-1-server.txt").write_text(
        "---- Minecraft Crash Report ----\nDescription: Watching Server\n", encoding="utf-8"
    )
    db_session.add(
        MinecraftServer(
            id="srv-api",
            name="api",
            directory=str(tmp_path / "srv"),
            crash_guard_state="open",
            crash_guard_reason="window_limit",
        )
    )
    db_session.add(ServerCrashRecord(server_id="srv-api", exit_code=1, category="watchdog"))
    await db_session.commit()

    overview = (await async_client.get("/api/servers/srv-api/crashes")).json()
    assert overview["guard"]["state"] == "open"
    assert overview["items"][0]["exit_code"] == 1
    assert (await async_client.get("/api/servers/srv-api")).json()["crash_guard_state"] == "open"

    analysis = await async_client.get(
        "/api/servers/srv-api/logs/analysis", params={"log_id": "crash-reports/crash-1-server.txt"}
    )
    assert analysis.json()["category"] == "watchdog"
    escape = await async_client.get("/api/servers/srv-api/logs/analysis", params={"log_id": "../secret.log"})
    assert escape.status_code == 400

    assert (await async_client.post("/api/servers/srv-api/crash-guard/reset")).status_code == 200
    assert (await async_client.get("/api/servers/srv-api/crashes")).json()["guard"]["state"] == "closed"
    assert (await async_client.get("/api/servers/unknown/crashes")).status_code == 404
