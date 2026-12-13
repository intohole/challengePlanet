from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.craving import CravingRecord
from app.services.streak_service import today_str

TRIGGERS = ("stress", "social", "drink", "meal", "bored", "habit")
_VALID_TRIGGERS = frozenset(TRIGGERS) | {""}


class CravingService:
    async def record(
        self, session: AsyncSession, challenge: object,
        trigger: str, intensity: int, resisted: bool,
    ) -> CravingRecord:
        safe_trigger = trigger if trigger in _VALID_TRIGGERS else ""
        raw_intensity = int(intensity) if intensity is not None else 3
        safe_intensity = max(1, min(5, raw_intensity))
        row = CravingRecord(
            challenge_id=int(challenge.id),
            user_id=str(challenge.user_id),
            date=today_str(),
            trigger=safe_trigger,
            intensity=safe_intensity,
            resisted=bool(resisted),
        )
        session.add(row)
        await session.flush()
        return row

    async def today_count(self, session: AsyncSession, challenge_id: int) -> int:
        result = await session.execute(
            select(func.count(CravingRecord.id)).where(
                CravingRecord.challenge_id == challenge_id,
                CravingRecord.date == today_str(),
            )
        )
        return int(result.scalar() or 0)

    async def resisted_count(self, session: AsyncSession, challenge_id: int) -> int:
        result = await session.execute(
            select(func.count(CravingRecord.id)).where(
                CravingRecord.challenge_id == challenge_id,
                CravingRecord.resisted.is_(True),
            )
        )
        return int(result.scalar() or 0)
