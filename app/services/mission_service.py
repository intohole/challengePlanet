from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.mission_library import missions_of
from app.models.mission import DailyMission
from app.models.points import PointsLedger
from app.repositories.points_repository import PointsRepository
from app.services.points_service import _EARN_REASONS, DAILY_EARN_CAP_PER_CHALLENGE
from app.services.streak_service import today_str, week_key_of

MISSION_POINTS = 2


def mission_for_day(challenge: object, day_number: int) -> dict[str, object] | None:
    missions = missions_of(str(getattr(challenge, "scene_template", "") or ""))
    if not missions or day_number < 1:
        return None
    return missions[(day_number - 1) % len(missions)]


async def _done_row(
    session: AsyncSession, challenge_id: int, date: str,
) -> DailyMission | None:
    result = await session.execute(
        select(DailyMission).where(
            DailyMission.challenge_id == challenge_id,
            DailyMission.date == date,
        )
    )
    return result.scalar_one_or_none()


async def today_mission(
    session: AsyncSession, challenge: object, day_number: int,
) -> dict[str, object] | None:
    mission = mission_for_day(challenge, day_number)
    if mission is None:
        return None
    row = await _done_row(session, int(challenge.id), today_str())
    done = bool(row and row.mission_key == str(mission["key"]))
    return {**mission, "done": done}


async def complete_mission(
    session: AsyncSession, challenge: object, day_number: int,
) -> dict[str, object] | None:
    mission = mission_for_day(challenge, day_number)
    if mission is None:
        return None
    date = today_str()
    row = await _done_row(session, int(challenge.id), date)
    if row is not None and row.mission_key == str(mission["key"]):
        return {**mission, "done": True, "points_earned": 0, "already": True}
    earned_today = await session.execute(
        select(func.coalesce(func.sum(PointsLedger.delta), 0)).where(
            PointsLedger.user_id == str(challenge.user_id),
            PointsLedger.ref_id == str(challenge.id),
            PointsLedger.delta > 0,
            PointsLedger.reason.in_(_EARN_REASONS),
            func.date(PointsLedger.created_at) == date,
        )
    )
    earned = 0
    if int(earned_today.scalar() or 0) < DAILY_EARN_CAP_PER_CHALLENGE:
        earned = MISSION_POINTS
        await PointsRepository().add_entry(session, {
            "user_id": str(challenge.user_id),
            "delta": earned,
            "reason": "mission",
            "ref_id": str(challenge.id),
            "week_key": week_key_of(),
        })
    if row is None:
        session.add(DailyMission(
            challenge_id=int(challenge.id), user_id=str(challenge.user_id),
            date=date, mission_key=str(mission["key"]),
        ))
    else:
        row.mission_key = str(mission["key"])
    await session.flush()
    return {**mission, "done": True, "points_earned": earned}
