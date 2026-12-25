"""r39 僵尸重启建议 e2e：resting 挑战带旧旅程 pending restart 建议 → POST revive → GET today
必须不再弹重启卡（旧旅程 gap/cap 快照不得泄漏到新 episode 承接面）。

ASGITransport 真路由全链；临时库隔离；鉴权走 dependency_overrides；不触 lifespan。
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("SERVICE_TOKEN", "e2e-r39-svc")

import app.models  # noqa: F401 register all tables
from app.db.database import Base, get_db
from app.main import app
from app.models.adaptive import AdaptiveSuggestion
from app.models.challenge import Challenge
from app.services.streak_service import shift_date, today_str
from nexus import get_current_user_id_required

E2E_UID = "e2e_r39_user"
API = "/api/v1/challenges"

passed: list[str] = []
failed: list[str] = []


def check(name: str, cond: bool, extra: str = "") -> None:
    (passed if cond else failed).append(name)
    print(("PASS " if cond else FAIL_PREFIX) + name + (" :: " + extra if extra and not cond else ""))


FAIL_PREFIX = "FAIL "


async def _seed_resting_with_stale(SM, uid: str) -> int:
    async with SM() as s:
        ch = Challenge(
            user_id=uid, title="戒断挑战", category="quit", task_type="counter", unit="根",
            direction="decrease", goal_type="soft", goal_rule="ladder", goal_mode="ceiling",
            duration_days=66, status="resting",
            ladder_start=12.0, ladder_goal=3.0, ladder_interval=2, ladder_step=1.0,
            target_value=12.0, ai_plan="[]", share_token="r39tok", color="#ef4444", icon="🚭",
            start_date=shift_date(today_str(), -40), end_date=shift_date(today_str(), 25),
        )
        s.add(ch)
        await s.flush()
        s.add(AdaptiveSuggestion(
            challenge_id=int(ch.id), user_id=uid, kind="restart",
            reason="离开 30 天，阶梯按日历走到了每天 3 根——上次你守在 7 根。",
            task_json=json.dumps({"restart_cap": 7.0, "current_cap": 3.0, "gap_days": 30,
                                  "unit": "根", "title": "戒断挑战"}, ensure_ascii=False),
            target_day=39, status="pending",
            created_at=datetime.now() - timedelta(days=30),
        ))
        await s.commit()
        return int(ch.id)


async def main() -> int:
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    eng = create_async_engine("sqlite+aiosqlite:///" + db_path)
    SM = async_sessionmaker(eng, class_=AsyncSession, expire_on_commit=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    ch_id = await _seed_resting_with_stale(SM, E2E_UID)

    async def override_user() -> str:
        return E2E_UID

    async def override_db():
        async with SM() as s:
            yield s

    app.dependency_overrides[get_current_user_id_required] = override_user
    app.dependency_overrides[get_db] = override_db

    transport = httpx.ASGITransport(app=app)
    headers = {"Authorization": "Bearer e2e-r39-svc"}
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        async with SM() as s:
            stale = await s.get(AdaptiveSuggestion, 1)
            check("种子：旧旅程 pending 建议在场", stale is not None and stale.status == "pending", "")

        r = await client.post(f"{API}/{ch_id}/revive", headers=headers)
        check("revive 200", r.status_code == 200, r.text[:200])
        check("revived=true", (r.json() or {}).get("revived") is True, r.text[:200])

        async with SM() as s:
            rows = (await s.execute(
                __import__("sqlalchemy").select(AdaptiveSuggestion).where(
                    AdaptiveSuggestion.challenge_id == ch_id,
                    AdaptiveSuggestion.status == "pending",
                )
            )).scalars().all()
            check("revive 后无 pending 建议残留", len(rows) == 0, f"残留 {len(rows)} 条")

        r = await client.get(f"{API}/{ch_id}/today", headers=headers)
        check("today 200", r.status_code == 200, r.text[:200])
        t = r.json()
        rst = (t.get("return_state") or {}).get("restart") or {}
        check("承接面无僵尸重启卡", not rst, str(rst)[:120])
        rs = t.get("return_state") or {}
        check("回归态 gap 为新 episode 真实值（<7）", int(rs.get("gap_days") or 0) < 7, str(rs.get("gap_days")))

    app.dependency_overrides.clear()
    print(f"\n== r39 stale-suggestion E2E: {len(passed)} passed / {len(failed)} failed ==")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
