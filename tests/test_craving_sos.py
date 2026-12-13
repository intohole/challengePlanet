from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.database import Base
from app.models.challenge import Challenge
from app.models.craving import CravingRecord
from app.services.craving_service import CravingService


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


@pytest.mark.asyncio
async def test_record_clamps_and_counts() -> None:
    engine, maker = await _make_session()
    async with maker() as session:
        ch = _quit_challenge()
        session.add(ch)
        await session.flush()
        service = CravingService()
        row = await service.record(session, ch, "stress", 9, True)
        assert row.intensity == 5
        assert row.trigger == "stress"
        bad = await service.record(session, ch, "unknown-trigger", 0, False)
        assert bad.trigger == "" and bad.intensity == 1 and bad.resisted is False
        assert await service.today_count(session, ch.id) == 2
        assert await service.resisted_count(session, ch.id) == 1
        rows = list((await session.execute(select(CravingRecord))).scalars())
        assert len(rows) == 2
    await engine.dispose()
