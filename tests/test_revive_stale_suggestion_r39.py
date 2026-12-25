from __future__ import annotations

import json
from datetime import datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.database import Base
from app.models import adaptive as _adaptive_model  # noqa: F401
from app.models import reminder as _reminder_model  # noqa: F401
from app.models.adaptive import AdaptiveSuggestion
from app.models.challenge import Challenge
from app.services.adaptive_service import AdaptiveService
from app.services.challenge_service import ChallengeService
from app.services.streak_service import shift_date, today_str


async def _make_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    return engine, maker


def _resting_ladder(session, start_offset: int = -40) -> Challenge:
    ch = Challenge(
        user_id="2", title="戒断挑战", category="quit", task_type="counter", unit="根",
        direction="decrease", goal_type="soft", goal_rule="ladder", goal_mode="ceiling",
        duration_days=66, status="resting",
        ladder_start=12.0, ladder_goal=3.0, ladder_interval=2, ladder_step=1.0,
        target_value=12.0, ai_plan="[]", share_token="tstale", color="#ef4444", icon="🚭",
        start_date=shift_date(today_str(), start_offset),
        end_date=shift_date(today_str(), start_offset + 65),
    )
    session.add(ch)
    return ch


def _stale_restart_suggestion(session, ch: Challenge, target_day: int = 39) -> AdaptiveSuggestion:
    sug = AdaptiveSuggestion(
        challenge_id=int(ch.id), user_id=str(ch.user_id), kind="restart",
        reason="离开 30 天，阶梯按日历走到了每天 3 根——上次你守在 7 根。",
        task_json=json.dumps({"restart_cap": 7.0, "current_cap": 3.0, "gap_days": 30,
                              "unit": "根", "title": "戒断挑战"}, ensure_ascii=False),
        target_day=target_day, status="pending",
        created_at=datetime.now() - timedelta(days=30),
    )
    session.add(sug)
    return sug


@pytest.mark.asyncio
async def test_revive_expires_stale_adaptive_suggestions() -> None:
    engine, maker = await _make_session()
    async with maker() as session:
        ch = _resting_ladder(session)
        await session.commit()
        sug = _stale_restart_suggestion(session, ch)
        await session.commit()
        assert sug.status == "pending"

        result = await ChallengeService().revive_challenge(session, int(ch.id), "2")
        assert result is not None and result["revived"] is True

        refreshed = await session.get(AdaptiveSuggestion, int(sug.id))
        assert refreshed is None or refreshed.status != "pending", "revive 后旧旅程的 pending 建议必须失效"
        pending = await AdaptiveService().get_pending(session, int(ch.id), "2")
        assert pending is None


@pytest.mark.asyncio
async def test_peek_pending_flags_cross_episode_stale_suggestion() -> None:
    engine, maker = await _make_session()
    async with maker() as session:
        ch = _resting_ladder(session)
        await session.commit()
        await ChallengeService().revive_challenge(session, int(ch.id), "2")
        await session.commit()
        await session.refresh(ch)
        new_start = str(ch.start_date)
        ch.status = "active"
        await session.commit()

        stale = _stale_restart_suggestion(session, ch, target_day=39)
        await session.commit()
        stale.created_at = datetime.strptime(new_start, "%Y-%m-%d") - timedelta(days=20)
        await session.commit()

        svc = AdaptiveService()
        sug, expired = await svc.peek_pending(session, int(ch.id), "2")
        assert sug is not None
        assert expired is True, "跨 episode 的陈旧建议必须判为已过窗"
        assert await svc.get_pending(session, int(ch.id), "2") is None


@pytest.mark.asyncio
async def test_fresh_same_episode_suggestion_not_expired() -> None:
    engine, maker = await _make_session()
    async with maker() as session:
        ch = _resting_ladder(session)
        await session.commit()
        await ChallengeService().revive_challenge(session, int(ch.id), "2")
        await session.commit()
        await session.refresh(ch)
        ch.status = "active"
        await session.commit()

        fresh = _stale_restart_suggestion(session, ch, target_day=3)
        await session.commit()
        fresh.created_at = datetime.strptime(str(ch.start_date), "%Y-%m-%d")
        await session.commit()

        svc = AdaptiveService()
        sug, expired = await svc.peek_pending(session, int(ch.id), "2")
        assert sug is not None
        assert expired is False, "同 episode 内新建议不得误判陈旧"
