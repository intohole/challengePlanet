from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.database import Base
from app.models.challenge import Challenge
from app.models.mission import DailyMission
from app.services.mission_service import (
    complete_mission,
    mission_for_day,
    today_mission,
)
from app.services.streak_service import today_str


async def _make_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return engine, async_sessionmaker(engine, expire_on_commit=False)


def _quit_challenge(**kw) -> Challenge:
    base = dict(
        user_id="u1", title="戒烟", category="quit", task_type="counter", unit="根",
        direction="decrease", goal_type="soft", goal_rule="ladder", goal_mode="ceiling",
        ladder_start=10.0, ladder_goal=0.0, ladder_interval=1, ladder_step=1.0,
        duration_days=14, start_date="2026-12-01", end_date="2026-12-14",
        status="active", target_value=1.0, ai_plan="[]", share_token="t1",
        color="#ef4444", icon="🚭", scene_template="quit",
    )
    base.update(kw)
    return Challenge(**base)


def test_mission_rotates_by_day() -> None:
    ch = _quit_challenge()
    first = mission_for_day(ch, 1)
    assert first is not None and first["key"] == "deep_breath"
    second = mission_for_day(ch, 2)
    assert second is not None and second["key"] != first["key"]
    cycled = mission_for_day(ch, 7)
    assert cycled is not None and cycled["key"] == first["key"]


def test_mission_none_for_unknown_scene() -> None:
    assert mission_for_day(_quit_challenge(scene_template=""), 1) is None
    assert mission_for_day(_quit_challenge(scene_template="quit"), 0) is None


def test_mission_library_shape() -> None:
    from app.data.mission_library import MISSIONS

    assert {"quit", "english", "diet"} <= set(MISSIONS.keys())
    for scene, missions in MISSIONS.items():
        keys = [str(m["key"]) for m in missions]
        assert len(keys) == len(set(keys)), f"duplicate mission key in {scene}"
        for m in missions:
            assert set(m.keys()) == {"key", "title", "detail", "minutes"}
            assert 0 < int(m["minutes"]) <= 15


@pytest.mark.asyncio
async def test_complete_mission_awards_points_and_idempotent() -> None:
    engine, maker = await _make_session()
    async with maker() as session:
        ch = _quit_challenge()
        session.add(ch)
        await session.flush()
        first = await complete_mission(session, ch, 1)
        assert first is not None
        assert first["done"] is True and first["points_earned"] == 2
        again = await complete_mission(session, ch, 1)
        assert again is not None
        assert again["already"] is True and again["points_earned"] == 0
        rows = list((await session.execute(select(DailyMission))).scalars())
        assert len(rows) == 1
    await engine.dispose()


@pytest.mark.asyncio
async def test_today_mission_reflects_done() -> None:
    engine, maker = await _make_session()
    async with maker() as session:
        ch = _quit_challenge(start_date=today_str(), end_date="2027-01-01")
        session.add(ch)
        await session.flush()
        before = await today_mission(session, ch, 1)
        assert before is not None and before["done"] is False
        session.add(DailyMission(
            challenge_id=ch.id, user_id=ch.user_id,
            date=today_str(), mission_key=str(before["key"]),
            done_at=datetime.now(),
        ))
        await session.flush()
        after = await today_mission(session, ch, 1)
        assert after is not None and after["done"] is True
    await engine.dispose()
