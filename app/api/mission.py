from fastapi import APIRouter, Depends, HTTPException
from nexus import get_current_user_id_required
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetime_utils import now_china
from app.db.database import get_db
from app.repositories.challenge_repository import ChallengeRepository
from app.services.challenge_present import parse_start_date
from app.services.mission_service import complete_mission

router = APIRouter(tags=["每日任务"])


def _day_number_of(challenge: object, now_dt: object) -> int:
    parsed = parse_start_date(str(challenge.start_date))
    if parsed is None:
        return 0
    if now_dt.date() < parsed.date():
        return 0
    return max(1, min((now_dt - parsed).days + 1, int(challenge.duration_days)))


@router.post("/{challenge_id}/mission/complete")
async def complete_daily_mission(
    challenge_id: int,
    user_id: str = Depends(get_current_user_id_required),
    session: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    challenge = await ChallengeRepository().get_by_id(session, challenge_id)
    if challenge is None or challenge.user_id != user_id:
        raise HTTPException(status_code=404, detail="挑战不存在")
    if str(challenge.status) != "active":
        raise HTTPException(status_code=409, detail="挑战不在进行中")
    day_number = _day_number_of(challenge, now_china())
    result = await complete_mission(session, challenge, day_number)
    if result is None:
        raise HTTPException(status_code=422, detail="该挑战没有每日任务")
    await session.commit()
    return result

