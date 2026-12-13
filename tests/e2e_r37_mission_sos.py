"""r37 任务体系丰富轮真链行为验证：场景单源/mission/SOS/评估/三餐。

HTTP 造数（不走跨进程直插 seed——fe8 存量腐化形态绕开）+真浏览器双段。
前置：python3 tests/fe5_regression_env.py 已起（8610+stub 9535）。
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import urllib.request

import jwt

BASE = os.environ.get("CP_BASE", "http://127.0.0.1:8610")
SECRET = "cp-fe5-regression-secret" * 2
OUT = os.environ.get("CP_SHOTS", "tests/browser_shots")
os.makedirs(OUT, exist_ok=True)

passed: list[str] = []
failed: list[tuple[str, str]] = []


def check(name, cond, detail=""):
    if cond:
        passed.append(name)
        print(f"  PASS {name}")
    else:
        failed.append((name, detail))
        print(f"  FAIL {name} :: {detail}")


def http(method, path, token=None, payload=None):
    req = urllib.request.Request(BASE + path, method=method)
    if token:
        req.add_header("Authorization", "Bearer " + token)
    body = None
    if payload is not None:
        req.add_header("Content-Type", "application/json")
        body = json.dumps(payload).encode()
    try:
        with urllib.request.urlopen(req, body, timeout=15) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def main_http() -> dict:
    uid = "r37t" + str(int(time.time()))
    token = jwt.encode({"sub": uid, "exp": int(time.time()) + 7200}, SECRET, algorithm="HS256")
    results = {}

    st, scenes = http("GET", "/api/v1/scenes", token)
    check("场景 API 200", st == 200, f"status={st}")
    quit_scene = next((s for s in scenes.get("scenes", []) if s["id"] == "quit"), None)
    check("quit 场景 counter/根", bool(quit_scene) and quit_scene.get("task_type") == "counter" and quit_scene.get("unit") == "根", json.dumps(quit_scene, ensure_ascii=False)[:120])
    check("diet 场景在场", any(s["id"] == "diet" for s in scenes.get("scenes", [])))
    check("快速模板 6 条含戒烟置顶", len(scenes.get("quick_templates", [])) == 6 and scenes["quick_templates"][0]["scene"] == "quit")
    results["token"] = token
    results["uid"] = uid

    today = time.strftime("%Y-%m-%d")
    st, ch = http("POST", "/api/v1/challenges/confirm", token, {
        "title": "戒烟挑战", "description": "r37 真链验证", "category": "quit",
        "duration_days": 30, "start_date": today, "task_type": "counter",
        "scene_template": "quit", "target_value": 20.0, "unit": "根",
        "direction": "decrease", "goal_type": "soft", "goal_rule": "ladder",
        "goal_mode": "ceiling", "ladder_start": 20.0, "ladder_goal": 0.0,
        "ladder_interval": 1, "ladder_step": 1.0,
    })
    check("创建 quit 挑战 200", st == 200, f"status={st} {json.dumps(ch, ensure_ascii=False)[:160]}")
    cid = ch.get("id")
    results["cid"] = cid

    st, today_data = http("GET", f"/api/v1/challenges/{cid}/today", token)
    mission = today_data.get("mission")
    check("today 透出 mission 块", st == 200 and bool(mission) and mission.get("key") == "deep_breath", f"mission={json.dumps(mission, ensure_ascii=False)[:120]}")
    check("mission 未完成态", bool(mission) and mission.get("done") is False)

    st, done = http("POST", f"/api/v1/challenges/{cid}/mission/complete", token)
    check("mission 完成 +2 分", st == 200 and done.get("points_earned") == 2 and done.get("done") is True, json.dumps(done, ensure_ascii=False)[:120])
    st, again = http("POST", f"/api/v1/challenges/{cid}/mission/complete", token)
    check("mission 幂等 already", st == 200 and again.get("already") is True and again.get("points_earned") == 0, json.dumps(again, ensure_ascii=False)[:160])

    st, cr = http("POST", f"/api/v1/challenges/{cid}/craving", token, {"trigger": "stress", "intensity": 5, "resisted": True})
    check("craving 记录 边界强度 5", st == 200 and cr.get("today_count") == 1, json.dumps(cr, ensure_ascii=False)[:140])
    st, cr_bad = http("POST", f"/api/v1/challenges/{cid}/craving", token, {"trigger": "stress", "intensity": 9, "resisted": True})
    check("craving 越界强度 422（schema 先拦）", st == 422, f"status={st}")
    st, cr_bad2 = http("POST", f"/api/v1/challenges/{cid}/craving", token, {"trigger": "stress", "intensity": 0, "resisted": False})
    check("craving 强度 0 422（schema 先拦）", st == 422, f"status={st}")
    st, snap = http("GET", f"/api/v1/challenges/{cid}/cravings/today", token)
    check("cravings today 计数 1", st == 200 and snap.get("today_count") == 1, json.dumps(snap)[:100])
    return results


async def main_browser(results: dict) -> None:
    from playwright.async_api import async_playwright

    token = results["token"]
    cid = results["cid"]
    async with async_playwright() as p:
        b = await p.chromium.launch()
        page = await (await b.new_context()).new_page()
        errs: list[str] = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        await page.goto(BASE + "/", wait_until="domcontentloaded")
        await page.evaluate("(args) => { localStorage.setItem('uc_access_token', args[0]); localStorage.setItem('cp_user_id', args[1]); localStorage.setItem('cp_nickname', 'r37探针') }", [token, results["uid"]])
        await page.goto(BASE + "/", wait_until="domcontentloaded")
        page.wait_for_function("window.appState && window.appState.booted && window.appState.challenges.length > 0", timeout=30000)
        await page.evaluate("pid => window.cpSelectChallenge(pid)", cid)
        page.wait_for_function("window.cpViews.home.data && window.cpViews.home.data.today && window.cpViews.home.data.today.mission", timeout=30000)

        unit = await (await b.new_context()).new_page()
        await unit.goto("about:blank")
        await unit.evaluate("() => { window.cpEsc = s => String(s == null ? '' : s).replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c])) }")
        await unit.add_script_tag(path="static/js/views/home-mission.js")
        await unit.add_script_tag(path="static/js/views/home-sos.js")
        mission_render = await unit.evaluate("""() => {
          const t = { mission: { key: 'deep_breath', title: '深呼吸 90 秒', detail: 'x', minutes: 2, done: true } }
          const ch = { status: 'active', direction: 'decrease' }
          const h = window.cpViews.home
          const mHtml = h._missionCard(t, ch)
          const sHtml = h._sosEntry(t, ch)
          const tDone = { mission: { key: 'x', title: 'x', detail: 'x', minutes: 1, done: false } }
          const mPending = h._missionCard(tDone, ch)
          return {
            card: mHtml.includes('cp-mission-card'),
            title: mHtml.includes('深呼吸 90 秒'),
            doneTag: mHtml.includes('cp-mission-done'),
            pendingBtn: mPending.includes('cp-mission-btn') && mPending.includes('完成了'),
            sos: sHtml.includes('cp-sos-entry') && sHtml.includes('烟瘾来袭'),
          }
        }""")
        check("mission 卡渲染（注入直调）", mission_render.get("card") is True and mission_render.get("title") is True, json.dumps(mission_render))
        check("mission 标题=深呼吸", mission_render.get("title") is True)
        check("mission 已完成态呈现", mission_render.get("doneTag") is True and mission_render.get("pendingBtn") is True)
        check("SOS 入口常驻减量打卡区", mission_render.get("sos") is True)

        sos_panel_probe = await page.evaluate("""() => {
          const h = window.cpViews.home
          h.openSos()
          const panelHtml = h.sosPanel()
          const hasBreath = panelHtml.includes('cp-sos-breath') && panelHtml.includes('cp-sos-count')
          h.sosSkipBreath()
          const logHtml = h.sosPanel()
          const hasLog = logHtml.includes('cp-sos-log') && logHtml.includes('cp-sos-save') && logHtml.includes('撑住了')
          h.setSosTrigger('stress'); h.setSosIntensity(4)
          const picked = h.data.sos && h.data.sos.trigger === 'stress' && h.data.sos.intensity === 4
          h.closeSos()
          return { hasBreath, hasLog, picked, closed: !h.data.sos }
        }""")
        check("SOS 呼吸阶段渲染+倒计时", sos_panel_probe.get("hasBreath") is True)
        check("SOS 记录表单（跳过呼吸）", sos_panel_probe.get("hasLog") is True)
        check("SOS 诱因/强度选择", sos_panel_probe.get("picked") is True)
        check("SOS 关闭清状态", sos_panel_probe.get("closed") is True)

        await page.evaluate("() => window.cpCreate.open()")
        await page.wait_for_timeout(600)
        await page.evaluate("() => window.cpCreate.selectScene('quit')")
        await page.wait_for_timeout(400)
        toggle = await page.locator('[data-testid="quiz-toggle"]').count()
        check("评估入口在场（quit 场景）", toggle >= 1, f"count={toggle}")
        if toggle:
            await page.locator('[data-testid="quiz-toggle"]').first.evaluate("el => el.scrollIntoView({ block: 'center' })")
            await page.wait_for_timeout(600)
            await page.locator('[data-testid="quiz-toggle"]').first.click(force=True)
            await page.wait_for_timeout(400)
            check("评估面板展开", (await page.locator('[data-testid="quiz-panel"]').count()) >= 1)
            opts = page.locator('[data-testid="quiz-panel"] .cp-pick-btn')
            for idx in (0, 5, 7, 8):
                await opts.nth(idx).evaluate("el => el.scrollIntoView({ block: 'center' })")
                await opts.nth(idx).click(force=True)
                await page.wait_for_timeout(150)
            await page.wait_for_timeout(200)
            score = await page.evaluate("() => window.cpCreate.quizScore()")
            check("评估满分 7", score == 7, f"score={score}")
            await page.locator('[data-testid="quiz-apply"]').first.evaluate("el => el.scrollIntoView({ block: 'center' })")
            await page.wait_for_timeout(300)
            await page.locator('[data-testid="quiz-apply"]').first.click(force=True)
            await page.wait_for_timeout(400)
            interval = await page.evaluate("() => window.appState.create.ladderInterval")
            step = await page.evaluate("() => window.appState.create.ladderStep")
            check("高依赖推荐 缓节奏 2 天 1 根", interval == 2 and step == 1, f"interval={interval} step={step}")

        check("零 pageerror", not errs, "; ".join(errs[:3]))
        try:
            await page.screenshot(path=os.path.join(OUT, "r37_mission_sos.png"), full_page=False)
        except Exception:
            pass
        await b.close()


def main() -> int:
    print("== r37 真链行为验证 ==")
    results = main_http()
    asyncio.run(main_browser(results))
    print(f"\nPASS {len(passed)} / FAIL {len(failed)}")
    for name, detail in failed:
        print(f"  FAIL {name} :: {detail}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    raise SystemExit(main())
