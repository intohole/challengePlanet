from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.reminder import ReminderPref


class ReminderPrefRepository:
    async def get_by_user_id(
        self, session: AsyncSession, user_id: str,
    ) -> ReminderPref | None:
        result = await session.execute(
            select(ReminderPref).where(ReminderPref.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def upsert(
        self, session: AsyncSession, user_id: str, remind_hour: int, enabled: bool,
    ) -> ReminderPref:
        pref = await self.get_by_user_id(session, user_id)
        if pref is None:
            pref = ReminderPref(user_id=user_id)
            session.add(pref)
        pref.remind_hour = remind_hour
        pref.enabled = enabled
        await session.flush()
        return pref
