from __future__ import annotations

from dataclasses import dataclass

from nexus.audience import sendable_users
from nexus.logging import get_logger
from nexus.notify import get_notify_client, is_sent
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetime_utils import now_china
from app.db.database import async_session
from app.models.challenge import Challenge
from app.models.checkin import CheckIn
from app.models.reminder import ReminderPref
from app.repositories.checkin_repository import CheckInRepository
from app.services.absence_service import collect_absence_items, mark_absence_sent
from app.services.companion_service import assess_risk, companion_text
from app.services.goal_rule_service import is_cap_mode
from app.services.graduation_service import journey_push_window_open
from app.services.mercy_service import load_valid_dates
from app.services.rescue_service import (
    RESCUE_FIRST_NOTIFY_DAY,
    collect_rescue_items,
    mark_rescue_sent,
)
from app.services.streak_service import calc_streak, today_str

logger = get_logger("challengePlanet.reminder")

DEFAULT_REMIND_HOUR = 20
MAX_SENDS_PER_USER_PER_DAY = 3
# 缺席挑战让位 rescue 引擎（首发门槛/隔日/周二五节奏+REVIVE/SUNSET gate）。阈值口径
# 必须与 rescue 的 missed_days 同钟：rescue 从昨天起算漏记天数（缺席天数=missed+1），
# 故「最后打卡 ≥RESCUE_FIRST_NOTIFY_DAY+1 天前」⟺ rescue missed_days ≥3 首发到期——
# 阈值差一天就会造出「normal 不发、rescue 未到期」的一天真空。生产实锤 lxz 断 25 天
# 期间 normal 逐字复读 6 次（「节奏有些波动」与同日 rescue「断了 25 天」语义矛盾），
# 平台 repeat_storm 只能隔天拦一半，复读源头必须在应用侧根治。
NORMAL_HANDOFF_AFTER_DAYS = RESCUE_FIRST_NOTIFY_DAY + 1


@dataclass
class GatedSends:
    grouped: dict[str, list[Challenge]]
    absence_by_user: dict[str, list[dict[str, object]]]
    rescue_by_user: dict[str, list[dict[str, object]]]


@dataclass
class RenderedLanes:
    rescue_entries: list[dict[str, object]]
    absence_entries: list[dict[str, object]]
    normal_payloads: list[dict[str, object]]


def _reminder_content(risk: dict[str, object], total: int = 1) -> str:
    level = str(risk.get("level", "low"))
    head = f"你有 {total} 个挑战今天还没打卡，" if total > 1 else "今天还没打卡，"
    if level == "high":
        return f"{head}我注意到你最近节奏有些波动，这最容易松懈。{companion_text(risk)}"
    if level == "medium":
        return f"{head}记得留点时间完成它们。{companion_text(risk)}"
    return f"{head}别让连击断在这里！{companion_text(risk)}"


def _absence_days(last_date: str | None, today: str) -> int:
    from datetime import date as _date

    if not last_date:
        return 0
    try:
        return (_date.fromisoformat(today) - _date.fromisoformat(last_date)).days
    except ValueError:
        return 0


async def _get_unchecked_challenges(session: AsyncSession) -> list[Challenge]:
    today = today_str()
    result = await session.execute(
        select(Challenge).where(Challenge.status == "active")
    )
    all_active: list[Challenge] = list(result.scalars().all())
    unchecked: list[Challenge] = []
    for challenge in all_active:
        start = str(getattr(challenge, "start_date", "") or "")
        end = str(getattr(challenge, "end_date", "") or "")
        if (start and start > today) or (end and end < today):
            continue
        if is_cap_mode(challenge):
            continue
        checkin_result = await session.execute(
            select(CheckIn).where(
                CheckIn.challenge_id == challenge.id,
                CheckIn.date == today,
            ).limit(1)
        )
        if checkin_result.scalar_one_or_none() is None:
            unchecked.append(challenge)
    return unchecked


async def _load_prefs(session: AsyncSession) -> dict[str, ReminderPref]:
    result = await session.execute(select(ReminderPref))
    return {pref.user_id: pref for pref in result.scalars().all()}


def _prefers_now(pref: ReminderPref | None, current_hour: int) -> bool:
    if pref is not None and not pref.enabled:
        return False
    hour = pref.remind_hour if pref is not None else DEFAULT_REMIND_HOUR
    return int(hour) == current_hour


def _recall_allowed(pref: ReminderPref | None, current_hour: int) -> bool:
    # 召回触达（absence/rescue）挂 humane 窗口而非偏好小时：gate 决策每小时跑，
    # 发送只认偏好小时的旧形态让「决策先到、发送等窗」——生产实锤毕业 REVIVE
    # 11-03 21:00 决策被拖到次日 20:00 才送达（迟到 23h）。召回自带三层节流
    # （absence 2 天冷却/rescue cadence/REVIVE 7 天窗），豁免偏好不致骚扰；
    # 用户主动关闭提醒仍尊重。窗口复用 journey 推送纪律（r24 C1，对齐平台静默窗）。
    if pref is not None and not pref.enabled:
        return False
    return journey_push_window_open(current_hour)


async def _collect_reminder_data(
    session: AsyncSession,
) -> tuple[list[Challenge], list[dict[str, object]], list[dict[str, object]]]:
    unchecked = await _get_unchecked_challenges(session)
    active_result = await session.execute(
        select(Challenge).where(Challenge.status == "active")
    )
    absence_items = await collect_absence_items(session, list(active_result.scalars().all()))
    rescue_items = await collect_rescue_items(session, unchecked)
    return unchecked, absence_items, rescue_items


def _group_by_preference(
    unchecked: list[Challenge], prefs: dict[str, ReminderPref], current: int,
) -> dict[str, list[Challenge]]:
    grouped: dict[str, list[Challenge]] = {}
    for challenge in unchecked:
        if _prefers_now(prefs.get(str(challenge.user_id)), current):
            grouped.setdefault(str(challenge.user_id), []).append(challenge)
    return grouped


def _split_recall_entries(
    kind: str,
    entries: list[dict[str, object]],
    prefs: dict[str, ReminderPref],
    current: int,
) -> tuple[dict[str, list[dict[str, object]]], list[str]]:
    bucket: dict[str, list[dict[str, object]]] = {}
    held_ids: list[str] = []
    for entry in entries:
        uid = str(entry["user_id"])
        if not _recall_allowed(prefs.get(uid), current):
            held_ids.append(f"{kind}:ch{entry.get('challenge_id')}")
            continue
        bucket.setdefault(uid, []).append(entry)
    return bucket, held_ids


async def _filter_handed_off(
    session: AsyncSession, grouped: dict[str, list[Challenge]],
) -> dict[str, list[Challenge]]:
    last_dates = await CheckInRepository().last_checkin_dates(
        session, [c.id for cs in grouped.values() for c in cs],
    )
    fresh_grouped: dict[str, list[Challenge]] = {}
    handoff_count = 0
    for user_id, challenges in grouped.items():
        fresh = [
            c for c in challenges
            if _absence_days(last_dates.get(int(c.id)), today_str()) < NORMAL_HANDOFF_AFTER_DAYS
        ]
        handoff_count += len(challenges) - len(fresh)
        if fresh:
            fresh_grouped[user_id] = fresh
    if handoff_count:
        logger.info(
            "absence handoff: %d challenges owned by rescue engine (>=%d days absent)",
            handoff_count, NORMAL_HANDOFF_AFTER_DAYS,
        )
    return fresh_grouped


async def _gate_recipients(
    session: AsyncSession,
    unchecked: list[Challenge],
    absence_items: list[dict[str, object]],
    rescue_items: list[dict[str, object]],
    current: int,
) -> GatedSends | None:
    prefs = await _load_prefs(session)
    grouped = _group_by_preference(unchecked, prefs, current)
    # 召回通道独立分组：窗口内即发；被 hold 的条目逐个留痕（决策行↔发送行可对账）。
    absence_by_user, absence_held = _split_recall_entries("absence", absence_items, prefs, current)
    rescue_by_user, rescue_held = _split_recall_entries("rescue", rescue_items, prefs, current)
    hold_ids = absence_held + rescue_held
    if hold_ids:
        logger.info(
            "recall held: %d items (humane window or user disabled, hour=%d): %s",
            len(hold_ids), current, ",".join(hold_ids),
        )
    if not (grouped or absence_by_user or rescue_by_user):
        logger.info("No users preferring hour=%s, skipping.", current)
        return None
    grouped = await _filter_handed_off(session, grouped)
    return GatedSends(
        grouped=grouped,
        absence_by_user=absence_by_user,
        rescue_by_user=rescue_by_user,
    )


async def _render_notifications(session: AsyncSession, gated: GatedSends) -> RenderedLanes:
    checkins_repo = CheckInRepository()
    normal_payloads: list[dict[str, object]] = []
    for user_id, challenges in gated.grouped.items():
        representative = challenges[0]
        checkins = await checkins_repo.get_by_challenge(session, representative.id)
        valid = await load_valid_dates(session, representative.id)
        streak = calc_streak(valid, today_str())
        risk = assess_risk(checkins, valid, streak, today_str())
        content = _reminder_content(risk, len(challenges))
        if len(challenges) > 1:
            title = f"{len(challenges)} 个挑战待打卡"
        else:
            title = f"「{representative.title}」打卡提醒"
        priority = 4 if risk["level"] == "high" else 3
        normal_payloads.append(
            {
                "user_id": user_id,
                "title": title,
                "content": content,
                "type": "task",
                "priority": priority,
                "app_id": "challengePlanet",
                "channels": ["in_app", "email"],
                "link": "/challengePlanet/",
                "why_you": (
                    f"你立的「{representative.title or '挑战'}」今天还没打卡"
                    + (f"，已连着 {len(challenges)} 个挑战在等" if len(challenges) > 1 else "")
                ),
                "data": {"challenge_count": len(challenges)},
            }
        )
    return RenderedLanes(
        rescue_entries=[e for entries in gated.rescue_by_user.values() for e in entries],
        absence_entries=[e for entries in gated.absence_by_user.values() for e in entries],
        normal_payloads=normal_payloads,
    )


async def _dispatch_notifications(
    session: AsyncSession, gated: GatedSends, lanes: RenderedLanes, current: int,
) -> None:
    candidates = set(gated.grouped) | set(gated.absence_by_user) | set(gated.rescue_by_user)
    sendable = await sendable_users(candidates)
    skipped = candidates - sendable
    if skipped:
        logger.info(
            "audience guard: %d users skipped (orphan/test/disabled)", len(skipped),
        )
    grouped = {u: cs for u, cs in gated.grouped.items() if u in sendable}
    absence_by_user = {u: es for u, es in gated.absence_by_user.items() if u in sendable}
    rescue_by_user = {u: es for u, es in gated.rescue_by_user.items() if u in sendable}
    if not grouped and not absence_by_user and not rescue_by_user:
        logger.info("All candidates filtered by audience guard, skipping.")
        return
    rescue_flat = [e for entries in rescue_by_user.values() for e in entries]
    absence_flat = [e for entries in absence_by_user.values() for e in entries]
    normal_items = [p for p in lanes.normal_payloads if str(p["user_id"]) in sendable]
    logger.info(
        "Sending reminders to %d users at hour=%s (%d rescue + %d absence)...",
        len(set(grouped) | set(absence_by_user) | set(rescue_by_user)),
        current, len(rescue_flat), len(absence_flat),
    )
    client = get_notify_client()
    sent_counter = {"rescue": 0, "normal": 0, "absence": 0}
    gate_counter: dict[str, int] = {}
    for kind_name, entries in (
        ("rescue", rescue_flat), ("absence", absence_flat),
    ):
        for entry in entries:
            gate_counter[str((entry.get("gate") or {}).get("action", kind_name))] = (
                gate_counter.get(str((entry.get("gate") or {}).get("action", kind_name)), 0) + 1
            )
    per_user_budget: dict[str, int] = {}

    def _budget_left(user_id: str) -> int:
        return MAX_SENDS_PER_USER_PER_DAY - per_user_budget.get(str(user_id), 0)

    def _spend(user_id: str) -> None:
        per_user_budget[str(user_id)] = per_user_budget.get(str(user_id), 0) + 1

    rescue_ok: list[dict[str, object]] = []
    for entry in rescue_flat:
        if _budget_left(str(entry["user_id"])) <= 0:
            logger.warning("daily send budget exhausted for user %s — rescue held", entry["user_id"])
            continue
        rescue_ok.append(entry)
        _spend(str(entry["user_id"]))
    absence_ok: list[dict[str, object]] = []
    for entry in absence_flat:
        if _budget_left(str(entry["user_id"])) <= 0:
            logger.warning("daily send budget exhausted for user %s — absence held", entry["user_id"])
            continue
        absence_ok.append(entry)
        _spend(str(entry["user_id"]))
    normal_ok: list[dict[str, object]] = []
    for item in normal_items:
        if _budget_left(str(item["user_id"])) <= 0:
            logger.warning("daily send budget exhausted for user %s — reminder held", item["user_id"])
            continue
        normal_ok.append(item)
        _spend(str(item["user_id"]))

    if rescue_ok:
        rescue_results = await client.send_many([e["payload"] for e in rescue_ok])
        rescued_users: set[str] = set()
        for entry, result in zip(rescue_ok, rescue_results):
            if is_sent(result):
                rescued_users.add(str(entry["user_id"]))
                sent_counter["rescue"] += 1
                await mark_rescue_sent(
                    session, int(entry["challenge_id"]), str(entry["user_id"]),
                    int(entry["missed_days"]), gate=entry.get("gate"),
                    notif_id=int(result.get("id") or 0),
                )
            else:
                logger.warning(
                    "rescue not sent for challenge %s: %s — normal reminder keeps this user covered",
                    entry["challenge_id"],
                    result.get("reason") if isinstance(result, dict) else result,
                )
        await session.commit()
        if rescued_users:
            normal_ok = [i for i in normal_ok if str(i["user_id"]) not in rescued_users]
    if normal_ok:
        results = await client.send_many(normal_ok)
        for item, result in zip(normal_ok, results):
            if is_sent(result):
                sent_counter["normal"] += 1
    if absence_ok:
        results = await client.send_many([e["payload"] for e in absence_ok])
        for entry, result in zip(absence_ok, results):
            if is_sent(result):
                sent_counter["absence"] += 1
                await mark_absence_sent(
                    session, int(entry["challenge_id"]), str(entry["user_id"]),
                    entry["absence"], gate=entry.get("gate"),
                    notif_id=int(result.get("id") or 0),
                )
            else:
                logger.warning(
                    "absence care not sent for challenge %s: %s — mark skipped",
                    entry["challenge_id"],
                    result.get("status") if isinstance(result, dict) else result,
                )
        await session.commit()
    logger.info(
        "Check-in reminders processed: %d rescue + %d normal + %d absence for %d users; gates=%s",
        sent_counter["rescue"], sent_counter["normal"], sent_counter["absence"],
        len(set(grouped) | set(absence_by_user) | set(rescue_by_user)),
        gate_counter or {},
    )


async def send_checkin_reminders(current_hour: int | None = None) -> None:
    try:
        current = current_hour if current_hour is not None else now_china().hour
        async with async_session() as session:
            unchecked, absence_items, rescue_items = await _collect_reminder_data(session)
            if not unchecked and not absence_items:
                logger.info("No unchecked challenges found, skipping reminders.")
                return
            gated = await _gate_recipients(session, unchecked, absence_items, rescue_items, current)
            if gated is None:
                return
            lanes = await _render_notifications(session, gated)
            await _dispatch_notifications(session, gated, lanes, current)
    except Exception as e:
        logger.error("Check-in reminder task failed: %s", e)
