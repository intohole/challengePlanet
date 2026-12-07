#!/usr/bin/env python3
"""fe8 前端体验轮守底: 终态挑战的状态可见性（真起服真浏览器）。

前置: tests/fe5_regression_env.py 已就绪（8610+stub 9535）。
覆盖: chips 终态徽章（completed「完成」/graduated「毕业」）+ hero 状态 pill（completed/graduated 在场、
active 不在场）+ completed 任务卡文案落点（右下角 ＋ 指路）+ resting 卡既有承接零回归 + 375/暗色 + 零 pageerror。
"""
from __future__ import annotations

import asyncio
import os
import sys
import time

import jwt

BASE = os.environ.get("CP_BASE", "http://127.0.0.1:8610")
DB = os.environ.get("CP_DB", "/tmp/cp_fe5_regression.db")
OUT = os.environ.get("CP_SHOTS", "tests/browser_shots")
os.makedirs(OUT, exist_ok=True)

uid = "fe8t" + str(int(time.time()))
SECRET = "cp-fe5-regression-secret" * 2
token = jwt.encode({"sub": uid, "exp": int(time.time()) + 7200}, SECRET, algorithm="HS256")

passed: list[str] = []
failed: list[tuple[str, str]] = []


def check(name, cond, detail=""):
    if cond:
        passed.append(name)
        print(f"  PASS {name}")
    else:
        failed.append((name, detail))
        print(f"  FAIL {name} :: {detail}")


def seed() -> dict:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import app.models  # noqa: F401
    from app.core.datetime_utils import now_china
    from app.services.streak_service import shift_date, today_str
    from app.models.challenge import Challenge
    from app.models.checkin import CheckIn
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    async def _seed() -> dict:
        eng = create_async_engine("sqlite+aiosqlite:///" + DB)
        SM = async_sessionmaker(eng, class_=AsyncSession, expire_on_commit=False)
        async with SM() as s:
            today = today_str()
            ch_g = Challenge(user_id=uid, title="减量戒烟：从 12 根到 3 根", category="quit",
                             duration_days=66, start_date="2026-09-09", end_date=shift_date(today, -10),
                             status="graduated", task_type="counter", target_value=20.0, unit="根",
                             direction="decrease", goal_rule="ladder", ladder_start=12.0,
                             ladder_goal=3.0, ladder_interval=7, ladder_step=1.0, icon="🚭")
            s.add(ch_g)
            await s.flush()
            for i in range(30):
                d = shift_date(today, -40 + i)
                s.add(CheckIn(challenge_id=ch_g.id, user_id=uid, day_number=i + 1, status="kept",
                              timestamp=now_china(), date=d, value=1.0, unit="根",
                              target_value=12.0, goal_type="hard", direction="decrease"))
            ch_c = Challenge(user_id=uid, title="每天阅读 30 分钟", category="learn",
                             duration_days=21, start_date=shift_date(today, -40), end_date=shift_date(today, -19),
                             status="completed", task_type="binary", target_value=1.0, unit="次",
                             direction="increase", icon="📚", goal_rule="fixed")
            s.add(ch_c)
            await s.flush()
            for i in range(21):
                d = shift_date(today, -40 + i)
                s.add(CheckIn(challenge_id=ch_c.id, user_id=uid, day_number=i + 1, status="kept",
                              timestamp=now_china(), date=d, value=1.0, unit="次",
                              target_value=1.0, goal_type="hard", direction="increase"))
            ch_r = Challenge(user_id=uid, title="早起七点打卡", category="life",
                             duration_days=30, start_date=shift_date(today, -20), end_date=shift_date(today, 10),
                             status="resting", task_type="binary", target_value=1.0, unit="次",
                             direction="increase", icon="🌅", goal_rule="fixed")
            s.add(ch_r)
            await s.flush()
            for i in range(8):
                d = shift_date(today, -20 + i)
                s.add(CheckIn(challenge_id=ch_r.id, user_id=uid, day_number=i + 1, status="kept",
                              timestamp=now_china(), date=d, value=1.0, unit="次",
                              target_value=1.0, goal_type="hard", direction="increase"))
            await s.commit()
            out = {"grad": int(ch_g.id), "done": int(ch_c.id), "rest": int(ch_r.id)}
        await eng.dispose()
        return out

    return asyncio.run(_seed())


def main() -> int:
    ids = seed()
    print("seeded:", ids)

    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1400, "height": 900})
        errs: list[str] = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(BASE + "/", wait_until="domcontentloaded")
        page.evaluate(
            """([t, u]) => { localStorage.setItem('uc_access_token', t);
                 localStorage.setItem('cp_user_id', u);
                 localStorage.setItem('cp_nickname', 'FE8守底'); }""",
            [token, uid],
        )

        def open_ch(pid):
            page.goto(BASE + "/", wait_until="domcontentloaded")
            page.wait_for_function(
                "window.appState && window.appState.booted && window.appState.challenges.length > 0",
                timeout=30000,
            )
            page.evaluate("pid => window.cpSelectChallenge(pid)", pid)
            page.wait_for_timeout(1200)

        open_ch(ids["done"])
        page.wait_for_selector(".cp-hero", timeout=15000)

        pill = page.locator('[data-testid="hero-status"]')
        check("hero pill on completed", pill.count() == 1, str(pill.count()))
        if pill.count():
            check("hero pill label 完成(short)", "完成" in pill.first.inner_text() and "已" not in pill.first.inner_text(), pill.first.inner_text())
            cls = pill.first.get_attribute("class") or ""
            check("hero pill done class", "st-done" in cls, cls)

        chips = page.locator(".cp-ch-chip")
        chip_texts = chips.all_inner_texts()
        check("chips count 3", chips.count() == 3, str(chips.count()))
        done_chip = [t for t in chip_texts if "完成" in t and "阅读" in t]
        grad_chip = [t for t in chip_texts if "毕业" in t and "戒烟" in t]
        rest_chip = [t for t in chip_texts if "告一段落" in t]
        check("chip done badge", len(done_chip) == 1, str(chip_texts))
        check("chip grad badge", len(grad_chip) == 1, str(chip_texts))
        check("chip resting badge intact", len(rest_chip) == 1, str(chip_texts))

        color = page.evaluate(
            "() => getComputedStyle(document.querySelector('.cp-chip-badge.st-done')).color").replace(" ", "")
        check("chip done emerald tint", color in ("rgb(16,185,129)", "rgb(5,150,105)"), color)

        card = page.locator(".cp-task-card")
        check("completed task card live", card.count() >= 1, str(card.count()))
        card_txt = " ".join(card.all_inner_texts())
        check("completed card copy honest re-create", "随时新建" in card_txt and "右下角" not in card_txt, card_txt[:80])
        check("completed card keeps archive note", "回看" in card_txt, card_txt[:80])
        check("completed page has FAB", page.locator(".cp-fab").count() == 1, str(page.locator(".cp-fab").count()))
        check("no checkin cta on completed", page.locator(".cp-cta-main").count() == 0,
              str(page.locator(".cp-cta-main").count()))

        chip_ok = page.evaluate(
            "() => { const c = document.querySelector('.cp-ch-chip.active');"
            " if (!c) return false; const r = c.getBoundingClientRect();"
            " const p = c.parentElement.getBoundingClientRect();"
            " return r.left >= p.left - 1 && r.right <= p.right + 1 }"
        )
        check("active chip within scroll viewport", chip_ok, "active chip clipped")
        page.screenshot(path=os.path.join(OUT, "fe8_completed_1400_light.png"))

        open_ch(ids["grad"])
        page.wait_for_selector(".cp-hero", timeout=15000)
        pill2 = page.locator('[data-testid="hero-status"]')
        check("hero pill on graduated", pill2.count() == 1, str(pill2.count()))
        if pill2.count():
            check("hero pill label 毕业(short)", "毕业" in pill2.first.inner_text() and "已" not in pill2.first.inner_text(), pill2.first.inner_text())
            cls2 = pill2.first.get_attribute("class") or ""
            check("hero pill grad class", "st-grad" in cls2, cls2)
        color2 = page.evaluate(
            "() => getComputedStyle(document.querySelector('.cp-hero-status.st-grad')).color").replace(" ", "")
        check("hero grad amber tint", color2 in ("rgb(245,158,11)", "rgb(251,191,36)"), color2)
        page.screenshot(path=os.path.join(OUT, "fe8_graduated_1400_light.png"))

        open_ch(ids["rest"])
        page.wait_for_selector('[data-testid="resting-card"]', timeout=15000)
        check("resting card intact (no hero pill leak)",
              page.locator('[data-testid="hero-status"]').count() == 0,
              str(page.locator('[data-testid="hero-status"]').count()))
        check("resting revive btn intact", page.locator('[data-testid="revive-btn"]').count() == 1,
              str(page.locator('[data-testid="revive-btn"]').count()))
        page.screenshot(path=os.path.join(OUT, "fe8_resting_1400_light.png"))

        dark = browser.new_page(viewport={"width": 375, "height": 812}, color_scheme="dark")
        dark.on("pageerror", lambda e: errs.append("dark:" + str(e)))
        dark.goto(BASE + "/", wait_until="domcontentloaded")
        dark.evaluate(
            """([t, u]) => { localStorage.setItem('uc_access_token', t);
                 localStorage.setItem('cp_user_id', u);
                 localStorage.setItem('cp_nickname', 'FE8守底'); }""",
            [token, uid],
        )
        dark.goto(BASE + "/", wait_until="domcontentloaded")
        dark.wait_for_function(
            "window.appState && window.appState.booted && window.appState.challenges.length > 0",
            timeout=30000,
        )
        dark.evaluate("pid => window.cpSelectChallenge(pid)", ids["grad"])
        dark.wait_for_selector(".cp-hero", timeout=15000)
        dark.wait_for_timeout(1200)
        dcolor = dark.evaluate(
            "() => getComputedStyle(document.querySelector('.cp-hero-status.st-grad')).color").replace(" ", "")
        check("dark hero grad lighter tint", dcolor == "rgb(251,191,36)", dcolor)
        dtab = dark.evaluate(
            "() => { const t = document.querySelector('.cp-tab.active');"
            " const cs = getComputedStyle(t); return { bg: cs.backgroundColor.replace(/ /g, ''), col: cs.color.replace(/ /g, '') } }")
        check("dark active tab not pure white", dtab["bg"] != "rgb(255,255,255)", str(dtab))
        dark.screenshot(path=os.path.join(OUT, "fe8_graduated_375_dark.png"))
        dark.close()

        real = [e for e in errs if "favicon" not in e]
        check("zero pageerror", not real, str(real[:3]))
        browser.close()

    print()
    print(f"fe8: {len(passed)} passed / {len(failed)} failed")
    if failed:
        for n, d in failed:
            print(f"  FAIL {n} :: {d}")
        return 1
    print("E2E F8 ALL PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
