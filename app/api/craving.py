from fastapi import APIRouter, Depends, HTTPException
from nexus import get_current_user_id_required
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.repositories.challenge_repository import ChallengeRepository
from app.services.craving_service import CravingService

router = APIRouter(tags=["烟瘾急救"])


class CravingCreateRequest(BaseModel):
    trigger: str = ""
    intensity: int = Field(default=3, ge=1, le=5)
    resisted: bool = True


@router.post("/{challenge_id}/craving")
async def record_craving(
    challenge_id: int,
    request: CravingCreateRequest,
    user_id: str = Depends(get_current_user_id_required),
    session: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    challenge = await ChallengeRepository().get_by_id(session, challenge_id)
    if challenge is None or challenge.user_id != user_id:
        raise HTTPException(status_code=404, detail="挑战不存在")
    row = await CravingService().record(
        session, challenge, request.trigger, request.intensity, request.resisted,
    )
    await session.commit()
    return {
        "id": row.id,
        "date": row.date,
        "today_count": await CravingService().today_count(session, challenge_id),
        "message": "记下了。这一次冲动已经被你安全度过" if row.resisted else "没关系，记下来就是进步",
    }


@router.get("/{challenge_id}/cravings/today")
async def cravings_today(
    challenge_id: int,
    user_id: str = Depends(get_current_user_id_required),
    session: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    challenge = await ChallengeRepository().get_by_id(session, challenge_id)
    if challenge is None or challenge.user_id != user_id:
        raise HTTPException(status_code=404, detail="挑战不存在")
    service = CravingService()
    return {
        "today_count": await service.today_count(session, challenge_id),
        "resisted_total": await service.resisted_count(session, challenge_id),
    }
