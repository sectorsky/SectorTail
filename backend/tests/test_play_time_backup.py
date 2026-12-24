# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests for the play-time condition and the "save after playing" automation built on it.
JA: 遊ばれた時間の条件と、それを使う「遊び終わったら保存」のオートメーションの検証。
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import database as db_module
import pytest
import pytest_asyncio
from automation_helpers import group, leaf, make_profile, on_events
from database import Base
from models import AutomationExecutionLog, AutomationProfile, MinecraftServer, ServerMetric
from services import automation_service as service_module
from services.automation_engine import condition_eval, event_dispatcher, state_tracker
from services.automation_engine.dry_run_simulator import simulate_profile_dry_run
from services.automation_engine.play_time import played_minutes
from services.automation_engine.state_tracker import AutomationStateTracker
from services.automation_service import AutomationService
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

SRV = "srv-play"
AUTOMATION = "after-play"
START = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)

# EN: Same definition as the "save after playing" template in the UI.
# JA: 画面の「遊び終わったら保存」テンプレートと同じ定義。
TRIGGER = on_events(
    {
        "kind": "state.changed",
        "condition": group(leaf("player", "count", "eq", 0, id="empty", duration_seconds=300)),
    },
    {
        "kind": "state.changed",
        "condition": group(
            leaf("server_state", "status", "one_of", "stopped,crashed", id="stopped", debounce_seconds=60)
        ),
    },
)
CONDITIONS = group(leaf("player", "played_minutes", "ge", 10))


class World:
    """
    EN: Simulated server whose clock, state, and players advance step by step through the real automation service.
    JA: 時刻・稼働状態・人数を少しずつ進めながら、実際のオートメーションサービスに通す模擬サーバー。
    """

    def __init__(self, sessions: Any, monkeypatch: Any) -> None:
        self.sessions = sessions
        self.now = START
        self.players: int | None = None
        self.outcome = "success"
        self.saved_at: list[datetime] = []
        self._patch = monkeypatch
        self.service = self.boot()

    def boot(self) -> AutomationService:
        """
        EN: Start SectorTail afresh: nothing held in memory survives, only the database does.
        JA: SectorTail を新しく起動する。メモリ上の情報は残らず、データベースだけが引き継がれる。
        """
        self.service = AutomationService(tracker=AutomationStateTracker())
        return self.service

    def runtime(self, server_id: Any, *, read_only: bool = False) -> dict[str, Any]:
        running = self.players is not None
        return {
            "server_id": server_id or "",
            "server_status": "running" if running else "stopped",
            "metrics": {"player_count": self.players} if running else {},
            "online_players": [],
            "dependencies": {},
        }

    async def run_tasks(self, *_args: Any, **_kwargs: Any) -> dict[str, Any]:
        self.saved_at.append(self.now)
        return {"status": self.outcome, "results": [], "summary": self.outcome}

    async def advance(self, *, minutes: float, players: int | None) -> int:
        """
        EN: Let time pass with a fixed number of players (None = stopped) and return how many saves started.
        JA: 参加人数を固定したまま時間を進め（None は停止中）、その間に始まった保存の回数を返す。
        """
        self.players = players
        before = len(self.saved_at)
        end = self.now + timedelta(minutes=minutes)
        while self.now < end:
            self.now += timedelta(seconds=10)
            if players is not None:
                async with self.sessions() as db:
                    db.add(ServerMetric(server_id=SRV, sampled_at=self.now, timestamp=self.now, player_count=players))
                    await db.commit()
            await self.service.dispatcher.poll_states()
            while self.service.dispatcher._tasks:
                await asyncio.gather(*self.service.dispatcher._tasks)
        return len(self.saved_at) - before


@pytest_asyncio.fixture
async def world(tmp_path: Path, monkeypatch):
    engine = create_async_engine(f"sqlite+aiosqlite:///{(tmp_path / 'play.db').as_posix()}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(db_module, "AsyncSessionLocal", sessions)
    async with sessions() as db:
        db.add(MinecraftServer(id=SRV, name="play", server_type="paper", directory=str(tmp_path / "srv")))
        await db.commit()
    simulated = World(sessions, monkeypatch)

    class Clock(datetime):
        @classmethod
        def now(cls, tz: Any = None) -> datetime:
            return simulated.now

    for module in (service_module, event_dispatcher, state_tracker, condition_eval):
        monkeypatch.setattr(module, "datetime", Clock)
    for module in (service_module, event_dispatcher):
        monkeypatch.setattr(module, "build_runtime_state", simulated.runtime)
    monkeypatch.setattr(service_module, "run_profile_tasks", simulated.run_tasks)
    async with sessions() as db:
        db.add(make_profile(AUTOMATION, TRIGGER, conditions=CONDITIONS, server_id=SRV, created_at=START))
        await db.commit()
    await simulated.service.reload_from_db()
    yield simulated
    await engine.dispose()


@pytest.mark.asyncio
async def test_a_short_reconnect_does_not_save(world):
    assert await world.advance(minutes=20, players=2) == 0
    assert await world.advance(minutes=1, players=0) == 0
    assert await world.advance(minutes=5, players=2) == 0
    assert await world.advance(minutes=6, players=0) == 1
    # EN: Staying empty or stopping afterwards has nothing new to save. JA: その後に無人のままでも停止しても、新しく保存する分はない。
    assert await world.advance(minutes=30, players=0) == 0
    assert await world.advance(minutes=5, players=None) == 0


@pytest.mark.asyncio
async def test_a_noon_test_does_not_use_up_the_evening_save(world):
    assert await world.advance(minutes=2, players=1) == 0
    assert await world.advance(minutes=10, players=None) == 0
    assert await world.advance(minutes=60, players=3) == 0
    assert await world.advance(minutes=2, players=None) == 1


@pytest.mark.asyncio
async def test_play_adds_up_over_several_short_sessions(world):
    for _ in range(2):
        assert await world.advance(minutes=4, players=1) == 0
        assert await world.advance(minutes=6, players=0) == 0
    assert await world.advance(minutes=4, players=1) == 0
    assert await world.advance(minutes=6, players=0) == 1


@pytest.mark.asyncio
async def test_powering_off_right_after_playing_is_made_up_at_the_next_start(world):
    assert await world.advance(minutes=30, players=2) == 0
    world.now += timedelta(hours=20)
    await world.boot().reload_from_db()
    assert await world.advance(minutes=0.5, players=None) == 0
    assert await world.advance(minutes=1, players=None) == 1
    await world.boot().reload_from_db()
    assert await world.advance(minutes=5, players=None) == 0


@pytest.mark.asyncio
async def test_a_failed_save_stays_due(world):
    world.outcome = "failed"
    assert await world.advance(minutes=15, players=1) == 0
    assert await world.advance(minutes=6, players=0) == 1
    world.outcome = "success"
    assert await world.advance(minutes=2, players=None) == 1
    assert await world.advance(minutes=1, players=1) == 0
    assert await world.advance(minutes=6, players=0) == 0


@pytest.mark.asyncio
async def test_play_time_as_a_trigger_is_kept_up_to_date(world, monkeypatch):
    monkeypatch.setattr(service_module, "_PLAY_TIME_CACHE_SECONDS", 0)
    trigger = on_events({"kind": "state.changed", "condition": group(leaf("player", "played_minutes", "ge", 3))})
    async with world.sessions() as db:
        await db.delete(await db.get(AutomationProfile, AUTOMATION))
        db.add(make_profile("three", trigger, server_id=SRV, created_at=START))
        await db.commit()
    await world.service.reload_from_db()
    assert await world.advance(minutes=2, players=1) == 0
    assert await world.advance(minutes=2, players=1) == 1


@pytest.mark.asyncio
async def test_played_minutes_counts_occupied_time_only(world):
    async with world.sessions() as db:
        for second, players in ((0, 0), (30, 1), (60, 2), (90, 0), (120, 1), (7200, 1), (7230, None)):
            at = START + timedelta(seconds=second)
            db.add(ServerMetric(server_id=SRV, sampled_at=at, timestamp=at, player_count=players))
        await db.commit()
        # EN: 30 + 30 + 30 seconds, plus one 10-second interval for the sample after a two-hour break.
        # JA: 30 + 30 + 30 秒と、2 時間の空白の後にある記録 1 回分（10 秒）。
        assert await played_minutes(db, SRV, None) == pytest.approx(100 / 60, abs=0.1)
        assert await played_minutes(db, SRV, START + timedelta(seconds=100)) == pytest.approx(20 / 60, abs=0.1)
        assert await played_minutes(db, "other", None) == 0


@pytest.mark.asyncio
async def test_dry_run_reports_the_observed_play_time(world):
    from schemas import AutomationDryRunRequest

    await world.advance(minutes=4, players=1)
    async with world.sessions() as db:
        profile = await db.get(AutomationProfile, AUTOMATION)
        report = await simulate_profile_dry_run(
            db, profile, AutomationDryRunRequest(), live_tracker=world.service.tracker, run_history_status={}
        )
        rows = (await db.execute(AutomationExecutionLog.__table__.select())).all()
    trace = report["condition_check"]["leaf_traces"][0]
    assert trace["kind"] == "played_minutes"
    assert trace["observed"] == pytest.approx(4, abs=0.2)
    assert trace["passed"] is False
    assert rows == []
