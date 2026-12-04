from __future__ import annotations

import asyncio
import os
import random
import tempfile
from types import SimpleNamespace

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401 register all tables
from app.core.datetime_utils import now_china
from app.db.database import Base, _run_versioned_backfills
from app.repositories.challenge_repository import ChallengeRepository
from app.repositories.checkin_repository import CheckInRepository
from app.repositories.points_repository import PointsRepository
from app.schemas.challenge import ChallengeConfirmRequest
from app.schemas.checkin import DateActionRequest
from app.schemas.diet import WeightRecordRequest
from app.services.archive_service import user_summary
from app.services.challenge_service import ChallengeService
from app.services.checkin_service import CheckInService
from app.services.graduation_service import GraduationPushService
from app.services.guidance_service import GuidanceService
from app.services.mercy_service import (
    ACTION_MEND,
    FREE_MEND_PER_MONTH,
    MEND_COST,
    MercyService,
)
from app.services.points_service import PointsService
from app.services.rescue_service import rescue_text
from app.services.streak_service import shift_date, today_str, week_key_of


@pytest.fixture()
def session_factory():
    def _make():
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        engine = create_async_engine("sqlite+aiosqlite:///" + path)
        Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        return engine, Session

    return _make


def _run(coro):
    return asyncio.run(coro)


def _ladder_kwargs(status: str = "active", days_ago: int = 25, duration: int = 40) -> dict[str, object]:
    start = shift_date(today_str(), -days_ago)
    return {
        "user_id": "u2", "title": "戒烟挑战", "category": "quit",
        "duration_days": duration, "start_date": start,
        "end_date": shift_date(start, duration - 1), "status": status,
        "task_type": "counter", "target_value": 20.0, "unit": "根",
        "direction": "decrease", "goal_type": "hard", "goal_rule": "ladder",
        "ladder_start": 20.0, "ladder_goal": 10.0,
        "ladder_interval": 2, "ladder_step": 1.0,
    }


def _counter_kwargs(status: str = "active") -> dict[str, object]:
    start = shift_date(today_str(), -5)
    return {
        "user_id": "u2", "title": "喝水挑战", "category": "health",
        "duration_days": 30, "start_date": start,
        "end_date": shift_date(start, 29), "status": status,
        "task_type": "counter", "target_value": 8.0, "unit": "杯",
        "direction": "increase", "goal_type": "hard", "goal_rule": "fixed",
    }


def _mk_checkin(challenge_id: int, date: str, value: float = 1.0, status: str = "completed",
                timestamp: object | None = None) -> dict[str, object]:
    return {
        "challenge_id": challenge_id, "user_id": "u2", "day_number": 1,
        "status": status, "timestamp": timestamp or now_china(), "date": date,
        "value": value, "unit": "杯", "target_value": 8.0,
        "goal_type": "hard", "direction": "increase", "completion_pct": 100.0,
    }


async def _reget(Session, challenge_id: int):
    async with Session() as s:
        ch = await ChallengeRepository().get_by_id(s, challenge_id)
        return str(ch.status)


# ---------- 族D：迁移幂等（P1-1） ----------

def test_backfill_flips_legacy_once_and_spares_mended(session_factory) -> None:
    engine, _Session = session_factory()

    async def main() -> None:
        async with engine.begin() as conn:
            await conn.execute(text(
                "CREATE TABLE checkins (id INTEGER PRIMARY KEY, value REAL DEFAULT 0.0,"
                " completion_pct REAL DEFAULT 0.0, status VARCHAR(16) DEFAULT '')"
            ))
            for value, pct, status in ((0.0, 100.0, "completed"), (0.0, 100.0, "mended"), (0.0, 60.0, "completed")):
                await conn.execute(text(
                    "INSERT INTO checkins (value, completion_pct, status) VALUES (:v, :p, :s)"
                ), {"v": value, "p": pct, "s": status})
            await _run_versioned_backfills(conn)
            rows = (await conn.execute(text(
                "SELECT value, completion_pct, status FROM checkins ORDER BY id"
            ))).fetchall()
            assert rows[0][0] == 1.0
            assert rows[1][0] == 0.0
            assert rows[2][0] == 0.0
            version = (await conn.execute(text("PRAGMA user_version"))).scalar()
            assert int(version) >= 1
            await conn.execute(text(
                "INSERT INTO checkins (value, completion_pct, status) VALUES (0.0, 100.0, 'mended')"
            ))
            await _run_versioned_backfills(conn)
            rows = (await conn.execute(text(
                "SELECT value FROM checkins WHERE status = 'mended'"
            ))).fetchall()
            assert all(r[0] == 0.0 for r in rows)
        await engine.dispose()

    _run(main())


# ---------- 族E：毕业在场守卫（P1-2） ----------

def test_close_finished_zero_record_lands_completed(session_factory) -> None:
    engine, Session = session_factory()

    async def main() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with Session() as s:
            ch = await ChallengeRepository().create(s, _ladder_kwargs(days_ago=40, duration=30))
            await ChallengeService().close_finished(s)
        status = await _reget(Session, int(ch.id))
        assert status == "completed"
        await engine.dispose()

    _run(main())


def test_close_finished_with_record_graduates(session_factory) -> None:
    engine, Session = session_factory()

    async def main() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with Session() as s:
            kw = _ladder_kwargs(days_ago=40, duration=30)
            ch = await ChallengeRepository().create(s, kw)
            cap_day = shift_date(kw["start_date"], 5)
            await CheckInRepository().create(s, _mk_checkin(
                int(ch.id), cap_day, value=15.0, status="completed",
                timestamp=__import__("datetime").datetime.strptime(f"{cap_day} 09:00", "%Y-%m-%d %H:%M"),
            ))
            await ChallengeService().close_finished(s)
        status = await _reget(Session, int(ch.id))
        assert status == "graduated"
        await engine.dispose()

    _run(main())


def test_graduation_push_zero_record_skips_celebration(session_factory) -> None:
    engine, Session = session_factory()

    async def main() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with Session() as s:
            ch = await ChallengeRepository().create(s, _ladder_kwargs())
            items, marks = await GraduationPushService().scan_challenge(s, ch)
            assert items == []
            assert marks == []
        await engine.dispose()

    _run(main())


# ---------- P1-3：share 修复 ----------

def test_generate_share_token_returns_share_data(session_factory) -> None:
    engine, Session = session_factory()

    async def main() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with Session() as s:
            ch = await ChallengeRepository().create(s, _counter_kwargs())
            data = await GuidanceService().generate_share_token(s, int(ch.id), "u2")
            assert data is not None
            assert data["share_token"]
        await engine.dispose()

    _run(main())


# ---------- 族B：删除回冲（P1-5） ----------

def test_delete_checkin_refunds_awarded_points(session_factory) -> None:
    engine, Session = session_factory()

    async def main() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with Session() as s:
            ch = await ChallengeRepository().create(s, _counter_kwargs())
            repo = CheckInRepository()
            ck = await repo.create(s, _mk_checkin(int(ch.id), today_str(), value=8.0))
            pts = PointsService(rng=random.Random(3))
            base, chest = await pts.award_checkin(
                s, "u2", int(ch.id), 3, completion_pct=100.0, checkin_id=int(ck.id),
            )
            assert base > 0
            balance_before = await pts.get_balance(s, "u2")
            await CheckInService().delete_checkin(s, int(ck.id), "u2")
            balance_after = await pts.get_balance(s, "u2")
            assert balance_after == balance_before - base - chest
        await engine.dispose()

    _run(main())


def test_delete_mended_checkin_refunds_cost_and_quota(session_factory) -> None:
    engine, Session = session_factory()

    async def main() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with Session() as s:
            kw = _counter_kwargs()
            ch = await ChallengeRepository().create(s, kw)
            pts = PointsService(rng=random.Random(3))
            repo = PointsRepository()
            await repo.add_entry(s, {
                "user_id": "u2", "delta": 200, "reason": "seed",
                "ref_id": "", "week_key": week_key_of(),
            })
            from app.repositories.points_repository import StreakActionRepository
            actions = StreakActionRepository()
            for offset in (1, 2):
                await actions.create(s, {
                    "challenge_id": int(ch.id), "user_id": "u2",
                    "action": ACTION_MEND, "action_date": shift_date(today_str(), -offset),
                    "cost": 0,
                })
            used_before = await actions.count_user_actions_in_month(
                s, "u2", ACTION_MEND, today_str()[:7],
            )
            assert used_before >= FREE_MEND_PER_MONTH
            target = shift_date(today_str(), -5)
            res = await MercyService(points=pts).mend(s, int(ch.id), "u2", target)
            assert res["cost"] == MEND_COST
            balance_after_mend = await pts.get_balance(s, "u2")
            mended = (await s.execute(
                __import__("sqlalchemy").select(
                    __import__("app.models.checkin", fromlist=["CheckIn"]).CheckIn,
                ).where(
                    __import__("app.models.checkin", fromlist=["CheckIn"]).CheckIn.challenge_id == int(ch.id),
                    __import__("app.models.checkin", fromlist=["CheckIn"]).CheckIn.status == "mended",
                )
            )).scalar_one()
            await CheckInService().delete_checkin(s, int(mended.id), "u2")
            balance_after_delete = await pts.get_balance(s, "u2")
            assert balance_after_delete == balance_after_mend + MEND_COST
            used_after = await actions.count_user_actions_in_month(
                s, "u2", ACTION_MEND, today_str()[:7],
            )
            assert used_after == used_before
        await engine.dispose()

    _run(main())


# ---------- 族A：status 守卫 + 日期校验 ----------

def test_write_paths_reject_non_active(session_factory) -> None:
    engine, Session = session_factory()

    async def main() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with Session() as s:
            ch = await ChallengeRepository().create(s, _ladder_kwargs(status="resting"))
            with pytest.raises(ValueError):
                await CheckInService().do_checkin(s, int(ch.id), "u2", value=1.0)
            with pytest.raises(ValueError):
                await MercyService().mend(s, int(ch.id), "u2", shift_date(today_str(), -2))
            with pytest.raises(ValueError):
                await MercyService().freeze(s, int(ch.id), "u2", today_str())
            with pytest.raises(ValueError):
                await MercyService().repair(s, int(ch.id), "u2")
        await engine.dispose()

    _run(main())


def test_date_schemas_reject_malformed() -> None:
    with pytest.raises(ValidationError):
        DateActionRequest(date="2026-12-0a")
    assert DateActionRequest(date="2026-12-05").date == "2026-12-05"
    with pytest.raises(ValidationError):
        ChallengeConfirmRequest(title="t", start_date="明天")
    assert ChallengeConfirmRequest(title="t", start_date="").start_date == ""
    with pytest.raises(ValidationError):
        WeightRecordRequest(weight_kg=70.0, date="2026/12/01")
    assert WeightRecordRequest(weight_kg=70.0, date="2026-12-01").date == "2026-12-01"


# ---------- 族C：口径统一 ----------

def test_patch_today_reflection_lands_on_latest(session_factory) -> None:
    engine, Session = session_factory()

    async def main() -> None:
        from datetime import datetime

        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with Session() as s:
            ch = await ChallengeRepository().create(s, _counter_kwargs())
            repo = CheckInRepository()
            today = today_str()
            await repo.create(s, _mk_checkin(
                int(ch.id), today, value=2.0,
                timestamp=datetime.strptime(f"{today} 09:00", "%Y-%m-%d %H:%M"),
            ))
            await repo.create(s, _mk_checkin(
                int(ch.id), today, value=3.0,
                timestamp=datetime.strptime(f"{today} 18:00", "%Y-%m-%d %H:%M"),
            ))
            await CheckInService().update_today_reflection(s, int(ch.id), "u2", "good", "保持节奏")
            rows = await repo.list_by_date(s, int(ch.id), today)
            by_value = {float(r.value): r for r in rows}
            assert str(by_value[3.0].reflection) == "保持节奏"
            assert str(by_value[2.0].reflection) == ""
        await engine.dispose()

    _run(main())


def test_user_summary_active_counts_only_active(session_factory) -> None:
    engine, Session = session_factory()

    async def main() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with Session() as s:
            repo = ChallengeRepository()
            await repo.create(s, _counter_kwargs(status="active"))
            await repo.create(s, _ladder_kwargs(status="resting"))
            await repo.create(s, _ladder_kwargs(status="graduated"))
            summary = await user_summary(s, "u2")
            assert int(summary["active_count"]) == 1
        await engine.dispose()

    _run(main())


def test_rescue_text_does_not_call_missed_days_completed() -> None:
    ch = SimpleNamespace(title="戒烟", category="quit")
    body = rescue_text(ch, 3)[1]
    assert "完成过的 3 天" not in body
    assert "断了 3 天" in body
