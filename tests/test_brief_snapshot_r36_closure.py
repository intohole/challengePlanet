from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.database import Base
from app.models.challenge import Challenge
from app.services.brief_service import build_brief_snapshot
from app.services.streak_service import shift_date, today_str


async def _make_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    return engine, maker


def _challenge(session, **kw) -> Challenge:
    fields: dict[str, object] = dict(
        user_id="u1", title="戒断挑战", category="quit", task_type="counter", unit="根",
        direction="decrease", goal_type="soft", goal_rule="ladder", goal_mode="ceiling",
        duration_days=66, status="resting",
        ladder_start=12.0, ladder_goal=3.0, ladder_interval=2, ladder_step=1.0,
        target_value=12.0, ai_plan="[]", share_token="tk", color="#ef4444", icon="🚭",
        start_date=shift_date(today_str(), -57), end_date=shift_date(today_str(), 7),
    )
    fields.update(kw)
    ch = Challenge(**fields)
    session.add(ch)
    return ch


@pytest.mark.asyncio
async def test_closure_present_with_stats_on_resting_challenge():
    engine, maker = await _make_session()
    async with maker() as session:
        ch = _challenge(session)
        await session.commit()
        from datetime import datetime as _dt
        from datetime import timezone

        from app.models.checkin import CheckIn

        for i in range(3):
            session.add(CheckIn(
                challenge_id=int(ch.id), user_id="u1", day_number=i + 1,
                status="completed", timestamp=_dt.now(timezone.utc).replace(tzinfo=None),
                date=shift_date(str(ch.start_date), i), value=5.0, unit="根",
            ))
        await session.commit()

        snap = await build_brief_snapshot(session, "u1")
        assert snap["has_active"] is False
        closure = snap["closure"]
        assert isinstance(closure, dict)
        assert closure["id"] == int(ch.id)
        assert closure["title"] == "戒断挑战"
        assert closure["icon"] == "🚭"
        assert closure["unit"] == "根"
        assert closure["end_date"] == shift_date(today_str(), 7)
        assert closure["total_checkins"] == 3
        assert closure["days_total"] == 66
        assert closure["remain_days"] == 7
        assert closure["start_date"] == shift_date(today_str(), -57)
    await engine.dispose()


@pytest.mark.asyncio
async def test_closure_absent_when_active_challenge_in_play():
    engine, maker = await _make_session()
    async with maker() as session:
        _challenge(session, status="resting")
        _challenge(session, title="活跃挑战", status="active", end_date=shift_date(today_str(), 30))
        await session.commit()
        snap = await build_brief_snapshot(session, "u1")
        assert snap["has_active"] is True
        assert snap["closure"] is None
    await engine.dispose()


@pytest.mark.asyncio
async def test_closure_absent_without_resting():
    engine, maker = await _make_session()
    async with maker() as session:
        snap = await build_brief_snapshot(session, "u1")
        assert snap["closure"] is None
    await engine.dispose()


@pytest.mark.asyncio
async def test_closure_excludes_shared():
    engine, maker = await _make_session()
    async with maker() as session:
        _challenge(session, is_shared=True)
        await session.commit()
        snap = await build_brief_snapshot(session, "u1")
        assert snap["closure"] is None
    await engine.dispose()


@pytest.mark.asyncio
async def test_closure_picks_latest_end_date_among_resting():
    engine, maker = await _make_session()
    async with maker() as session:
        _challenge(session, title="旧的", end_date=shift_date(today_str(), -5))
        newer = _challenge(session, title="新的", end_date=shift_date(today_str(), 7))
        await session.commit()
        snap = await build_brief_snapshot(session, "u1")
        assert snap["closure"]["id"] == int(newer.id)
    await engine.dispose()


@pytest.mark.asyncio
async def test_closure_covers_post_end_first_day():
    engine, maker = await _make_session()
    async with maker() as session:
        _challenge(session, end_date=shift_date(today_str(), -1))
        await session.commit()
        snap = await build_brief_snapshot(session, "u1")
        assert snap["closure"]["remain_days"] == -1
    await engine.dispose()
