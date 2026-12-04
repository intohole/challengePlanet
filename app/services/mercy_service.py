from __future__ import annotations

import json
from datetime import datetime, timedelta

from nexus.logging import get_logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.challenge import Challenge
from app.repositories.challenge_repository import ChallengeRepository
from app.repositories.checkin_repository import CheckInRepository
from app.repositories.points_repository import ChallengeMetaRepository, StreakActionRepository
from app.services.ai_service import AIService
from app.services.goal_rule_service import daily_target, is_cap_mode
from app.services.points_service import PointsService
from app.services.return_service import bonus_mends_of
from app.services.shield_service import ACTION_SHIELD, ShieldService
from app.services.streak_service import (
    calc_streak,
    day_number_of,
    list_missed_dates,
    month_prefix_of,
    shift_date,
    streak_before,
    today_str,
    week_dates_of,
)

logger = get_logger("challengePlanet.mercy")


async def _consume_bonus_mend(session: AsyncSession, challenge_id: int) -> None:
    from nexus import loads_or

    repo = ChallengeMetaRepository()
    meta = await repo.get(session, challenge_id)
    extra: dict[str, object] = {}
    if meta is not None:
        loaded = loads_or(str(meta.extra or "{}"), {})
        if isinstance(loaded, dict):
            extra = dict(loaded)
    extra["bonus_mends"] = max(0, int(extra.get("bonus_mends", 0) or 0) - 1)
    await repo.upsert(session, challenge_id, {"extra": json.dumps(extra, ensure_ascii=False)})

FREE_MEND_PER_MONTH = 2
MEND_COST = 50
FREE_FREEZE_PER_WEEK = 1
FREEZE_COST = 20
REPAIR_LIMIT_PER_MONTH = 1
ACTION_MEND = "mend"
ACTION_FREEZE = "freeze"
ACTION_REPAIR = "repair"


async def load_recorded_dates(session: AsyncSession, challenge_id: int) -> set[str]:
    """真实记录日+冻结/修复/护盾动作日（不含 mercy 补齐——缺席/回归判定口径）。"""
    checkins = await CheckInRepository().get_by_challenge(session, challenge_id)
    actions = await StreakActionRepository().get_by_challenge(session, challenge_id)
    action_dates = {
        a.action_date for a in actions
        if a.action in (ACTION_FREEZE, ACTION_REPAIR, ACTION_SHIELD)
    }
    return action_dates | {c.date for c in checkins}


async def load_valid_dates(session: AsyncSession, challenge_id: int) -> set[str]:
    checkins = await CheckInRepository().get_by_challenge(session, challenge_id)
    actions = await StreakActionRepository().get_by_challenge(session, challenge_id)
    challenge = await ChallengeRepository().get_by_id(session, challenge_id)
    action_dates = {
        a.action_date for a in actions
        if a.action in (ACTION_FREEZE, ACTION_REPAIR, ACTION_SHIELD)
    }
    dates = set(action_dates) | {c.date for c in checkins}
    if challenge is not None and is_cap_mode(challenge):
        dates = _cap_valid_dates(challenge, checkins, dates, action_dates)
    return dates


def _cap_valid_dates(challenge: object, checkins: list, base_dates: set[str], action_dates: set[str]) -> set[str]:
    start = str(getattr(challenge, "start_date", "") or "")
    end = str(getattr(challenge, "end_date", "") or "")
    today = today_str()
    if not start:
        return base_dates
    totals: dict[str, float] = {}
    for c in checkins:
        totals[c.date] = totals.get(c.date, 0.0) + c.value
    exceeded: set[str] = set()
    for d, total in totals.items():
        if d in action_dates:
            continue
        if total > daily_target(challenge, day_number_of(start, d)):
            exceeded.add(d)
            base_dates.discard(d)
    base_dates.discard(today)
    end_date = min(end, shift_date(today, -1)) if end else shift_date(today, -1)
    cursor = datetime.strptime(start, "%Y-%m-%d")
    last = datetime.strptime(end_date, "%Y-%m-%d")
    while cursor <= last:
        day = cursor.strftime("%Y-%m-%d")
        if day not in base_dates and day not in exceeded:
            base_dates.add(day)
        cursor += timedelta(days=1)
    return base_dates


class MercyService:
    def __init__(self, points: PointsService | None = None) -> None:
        self._challenge_repo = ChallengeRepository()
        self._checkin_repo = CheckInRepository()
        self._action_repo = StreakActionRepository()
        self._points = points or PointsService()
        self._ai = AIService()
        self._shields = ShieldService()

    async def _get_owned_challenge(
        self, session: AsyncSession, challenge_id: int, user_id: str
    ) -> Challenge:
        challenge = await self._challenge_repo.get_by_id(session, challenge_id)
        if challenge is None or challenge.user_id != user_id:
            raise ValueError("挑战不存在")
        return challenge

    @staticmethod
    def _assert_active(challenge: object) -> None:
        if str(getattr(challenge, "status", "active") or "active") != "active":
            raise ValueError("挑战不在进行中，复活后才能继续")

    async def _valid_dates(self, session: AsyncSession, challenge_id: int) -> set[str]:
        return await load_valid_dates(session, challenge_id)

    async def mend(
        self, session: AsyncSession, challenge_id: int, user_id: str, target_date: str
    ) -> dict[str, object]:
        challenge = await self._get_owned_challenge(session, challenge_id, user_id)
        self._assert_active(challenge)
        today = today_str()
        if target_date >= today:
            raise ValueError("只能补签过去的日期")
        if target_date < challenge.start_date or target_date > challenge.end_date:
            raise ValueError("只能补签挑战期间内的日期")
        existing = await self._checkin_repo.get_by_date(session, challenge_id, target_date)
        if existing is not None:
            raise ValueError("该日期已有打卡记录")
        valid = await self._valid_dates(session, challenge_id)
        if target_date in valid:
            raise ValueError("该日期已计入有效天数，无需补签")

        month_prefix = month_prefix_of()
        used = await self._action_repo.count_user_actions_in_month(
            session, user_id, ACTION_MEND, month_prefix
        )
        bonus = await bonus_mends_of(session, challenge_id)
        free_used_up = used >= FREE_MEND_PER_MONTH + bonus
        bonus_used_up = not free_used_up and used >= FREE_MEND_PER_MONTH

        day_number = day_number_of(challenge.start_date, target_date)
        created = await self._checkin_repo.create(session, {
            "challenge_id": challenge_id,
            "user_id": user_id,
            "day_number": day_number,
            "status": "mended",
            "timestamp": datetime.strptime(f"{target_date} 12:00", "%Y-%m-%d %H:%M"),
            "date": target_date,
            "value": 0.0,
            "unit": str(getattr(challenge, "unit", "") or ""),
            "target_value": daily_target(challenge, day_number),
            "goal_type": str(getattr(challenge, "goal_type", "hard") or "hard"),
            "direction": str(getattr(challenge, "direction", "increase") or "increase"),
            "completion_pct": 100.0,
            "mood": "",
            "reflection": "",
            "ai_feedback": "",
        })
        cost = 0
        if free_used_up:
            ok = await self._points.spend(
                session, user_id, MEND_COST, ACTION_MEND, str(challenge_id),
                checkin_id=int(created.id),
            )
            if not ok:
                raise ValueError(f"免费补签卡已用完，积分不足{MEND_COST}分")
            cost = MEND_COST
        elif bonus_used_up:
            await _consume_bonus_mend(session, challenge_id)

        await self._action_repo.create(session, {
            "challenge_id": challenge_id,
            "user_id": user_id,
            "action": ACTION_MEND,
            "action_date": target_date,
            "cost": cost,
        })
        valid.add(target_date)
        return {"date": target_date, "cost": cost, "streak": calc_streak(valid, today)}

    async def freeze(
        self, session: AsyncSession, challenge_id: int, user_id: str, target_date: str
    ) -> dict[str, object]:
        challenge = await self._get_owned_challenge(session, challenge_id, user_id)
        self._assert_active(challenge)
        today = today_str()
        try:
            datetime.strptime(target_date, "%Y-%m-%d")
        except ValueError as e:
            raise ValueError("日期格式应为 YYYY-MM-DD") from e
        if target_date < today:
            raise ValueError("只能冻结今天或未来的日期")
        if target_date < challenge.start_date or target_date > challenge.end_date:
            raise ValueError("只能冻结挑战期间内的日期")
        existing = await self._action_repo.get_by_date(
            session, challenge_id, ACTION_FREEZE, target_date
        )
        if existing is not None:
            valid = await self._valid_dates(session, challenge_id)
            return {"date": target_date, "cost": 0, "streak": calc_streak(valid, today)}

        week_dates = week_dates_of()
        used = await self._action_repo.count_user_actions_in_dates(
            session, user_id, ACTION_FREEZE, week_dates
        )
        cost = 0
        if used >= FREE_FREEZE_PER_WEEK:
            ok = await self._points.spend(session, user_id, FREEZE_COST, ACTION_FREEZE, str(challenge_id))
            if not ok:
                raise ValueError(f"免费冻结卡已用完，积分不足{FREEZE_COST}分")
            cost = FREEZE_COST

        await self._action_repo.create(session, {
            "challenge_id": challenge_id,
            "user_id": user_id,
            "action": ACTION_FREEZE,
            "action_date": target_date,
            "cost": cost,
        })
        valid = await self._valid_dates(session, challenge_id)
        return {"date": target_date, "cost": cost, "streak": calc_streak(valid, today)}

    async def repair(
        self, session: AsyncSession, challenge_id: int, user_id: str
    ) -> dict[str, object]:
        challenge = await self._get_owned_challenge(session, challenge_id, user_id)
        self._assert_active(challenge)
        today = today_str()
        yesterday = shift_date(today, -1)
        valid = await self._valid_dates(session, challenge_id)
        if yesterday in valid:
            raise ValueError("昨天没有断签，无需修复")
        if yesterday < challenge.start_date or yesterday > challenge.end_date:
            raise ValueError("断签日期不在挑战期间内")
        if streak_before(valid, yesterday) <= 0:
            raise ValueError("断签时间过长，无法修复，请用补签卡逐日补齐")

        month_prefix = month_prefix_of()
        used = await self._action_repo.count_challenge_actions_in_month(
            session, challenge_id, ACTION_REPAIR, month_prefix
        )
        if used >= REPAIR_LIMIT_PER_MONTH:
            raise ValueError("本月修复机会已用完")

        try:
            message = await self._ai.generate_repair_message(challenge.title, 1)
        except Exception as e:
            logger.warning("repair message fallback: %s", e)
            message = "断签一天不代表失败，只是生活打了个岔。今天完成一个小行动，把节奏接回来。"
        await self._action_repo.create(session, {
            "challenge_id": challenge_id,
            "user_id": user_id,
            "action": ACTION_REPAIR,
            "action_date": yesterday,
            "cost": 0,
        })
        valid.add(yesterday)
        return {"ok": True, "message": message, "streak": calc_streak(valid, today)}

    async def settle_shield_on_return(
        self, session: AsyncSession, challenge: object, user_id: str
    ) -> int:
        challenge_id = int(getattr(challenge, "id"))
        valid = await self._valid_dates(session, challenge_id)
        yesterday = shift_date(today_str(), -1)
        shields = await self._shields.get_shields(session, challenge_id)
        if (
            yesterday not in valid
            and challenge.start_date <= yesterday <= challenge.end_date
            and streak_before(valid, yesterday) > 0
            and shields > 0
        ):
            if await self._shields.consume_for_date(session, challenge_id, user_id, yesterday):
                shields -= 1
        return shields

    async def get_mercy_status(
        self, session: AsyncSession, challenge_id: int, user_id: str
    ) -> dict[str, object]:
        challenge = await self._get_owned_challenge(session, challenge_id, user_id)
        today = today_str()
        month_prefix = month_prefix_of()
        mend_used = await self._action_repo.count_user_actions_in_month(
            session, user_id, ACTION_MEND, month_prefix
        )
        freeze_used = await self._action_repo.count_user_actions_in_dates(
            session, user_id, ACTION_FREEZE, week_dates_of()
        )
        repair_used = await self._action_repo.count_challenge_actions_in_month(
            session, challenge_id, ACTION_REPAIR, month_prefix
        )
        valid = await self._valid_dates(session, challenge_id)
        yesterday = shift_date(today, -1)
        shields = await self._shields.get_shields(session, challenge_id)
        repair_available = (
            yesterday not in valid
            and challenge.start_date <= yesterday <= challenge.end_date
            and streak_before(valid, yesterday) > 0
            and repair_used < REPAIR_LIMIT_PER_MONTH
        )
        missed = list_missed_dates(challenge.start_date, challenge.end_date, valid, today)
        return {
            "mend_left_this_month": max(0, FREE_MEND_PER_MONTH - mend_used),
            "freeze_left_this_week": max(0, FREE_FREEZE_PER_WEEK - freeze_used),
            "repair_available": repair_available,
            "missed_dates": missed,
            "streak": calc_streak(valid, today),
            "shields": shields,
            "shield_activated": False,
        }
