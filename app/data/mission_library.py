"""场景每日微任务库（r37 mission 体系）。

每条 ≤5 分钟、行为导向（业界 StopAdvisor missions/微干预研究口径），
按 scene_id 绑定，每日由 day_number 确定性轮换，零 LLM 零存储派生。
"""
from __future__ import annotations

MISSIONS: dict[str, list[dict[str, object]]] = {
    "quit": [
        {"key": "deep_breath", "title": "深呼吸 90 秒", "detail": "想抽的时候先做 5 组慢呼吸，冲动会自己退潮", "minutes": 2},
        {"key": "drink_water", "title": "先喝一大杯水", "detail": "很多「烟瘾」其实是口渴，300ml 水下肚再决定", "minutes": 1},
        {"key": "delay_10", "title": "推迟 10 分钟", "detail": "告诉自己是「稍后再抽」，10 分钟后冲动多半已过去", "minutes": 10},
        {"key": "walk_5", "title": "出门走 5 分钟", "detail": "换个环境，让手和脚忙起来", "minutes": 5},
        {"key": "brush_teeth", "title": "饭后立刻刷牙", "detail": "清爽的口腔会让烟变得没那么香", "minutes": 2},
        {"key": "count_money", "title": "算算省了多少", "detail": "打开减量旅程，看看累计少抽的根数和省下的钱", "minutes": 1},
    ],
    "fitness": [
        {"key": "stretch_2", "title": "拉伸 2 分钟", "detail": "训练前后各一组，防止受伤", "minutes": 2},
        {"key": "post_water", "title": "练后一杯水", "detail": "运动后 30 分钟内补上水分", "minutes": 1},
    ],
    "study": [
        {"key": "recall_3", "title": "合上书复述 3 句", "detail": "回忆比重读更牢，费曼式自测", "minutes": 3},
        {"key": "one_line", "title": "写一句今日收获", "detail": "一句话就够，积累就是复利", "minutes": 2},
    ],
    "reading": [
        {"key": "quote_copy", "title": "摘一句打动你的话", "detail": "抄下来，一句就好", "minutes": 2},
        {"key": "phone_away", "title": "读前把手机放远 2 米", "detail": "物理隔离比意志力可靠", "minutes": 1},
    ],
    "meditation": [
        {"key": "body_scan", "title": "扫描身体一遍", "detail": "从头到脚，45 秒，留意紧绷的地方", "minutes": 1},
        {"key": "three_breath", "title": "先做三次深呼吸", "detail": "让心先静下来再开始", "minutes": 1},
    ],
    "morning": [
        {"key": "sunlight_1", "title": "拉开窗帘晒 1 分钟", "detail": "晨光重置生物钟，比闹钟更管用", "minutes": 1},
        {"key": "warm_water", "title": "先喝一杯温水", "detail": "唤醒肠胃，也唤醒状态", "minutes": 1},
    ],
    "water": [
        {"key": "first_cup", "title": "晨起一杯", "detail": "起床 10 分钟内喝掉第一杯", "minutes": 1},
        {"key": "stop_early", "title": "睡前两小时停水", "detail": "不打扰睡眠的补水才是好补水", "minutes": 1},
    ],
    "running": [
        {"key": "dynamic_warm", "title": "跑前动态热身 2 分钟", "detail": "高抬腿和开合跳，膝盖会感谢你", "minutes": 2},
        {"key": "cool_walk", "title": "跑后慢走 3 分钟", "detail": "让心率平稳落地", "minutes": 3},
    ],
    "writing": [
        {"key": "three_lines", "title": "先写 3 行再润色", "detail": "烂开头好过空白页", "minutes": 3},
        {"key": "read_aloud", "title": "写完读一遍出声", "detail": "耳朵能抓到眼睛漏掉的别扭", "minutes": 2},
    ],
    "gratitude": [
        {"key": "be_specific", "title": "感恩具体到一个人", "detail": "越具体越真实，「谢谢今天的同事帮我…」", "minutes": 2},
        {"key": "write_why", "title": "写下「为什么」", "detail": "给今天的感恩补一个理由", "minutes": 2},
    ],
    "english": [
        {"key": "review_missed", "title": "把昨天错的词再过一遍", "detail": "错过的词优先重现，比新词更值", "minutes": 3},
        {"key": "read_example", "title": "大声读例句一遍", "detail": "例句里的搭配才是真正要学的", "minutes": 2},
    ],
    "poem": [
        {"key": "read_aloud", "title": "读出声一遍再背", "detail": "韵脚靠声音记忆", "minutes": 2},
        {"key": "check_origin", "title": "默写完对一遍原文", "detail": "错字当场纠正，记忆更牢", "minutes": 2},
    ],
    "pomodoro": [
        {"key": "clear_desk", "title": "开始前清空桌面", "detail": "视野里只留当前这一件事", "minutes": 2},
        {"key": "rest_on_bell", "title": "铃声响了就休息", "detail": "休息也是番茄法的一部分", "minutes": 5},
    ],
    "diet": [
        {"key": "photo_first", "title": "三餐拍照再吃", "detail": "记录本身就会让你自然少吃", "minutes": 1},
        {"key": "walk_10", "title": "餐后散步 10 分钟", "detail": "血糖曲线会平缓很多", "minutes": 10},
    ],
    "custom": [
        {"key": "tiny_next", "title": "给明天定一个最小目标", "detail": "小到不可能失败的那种", "minutes": 2},
    ],
}


def missions_of(scene_template: str) -> list[dict[str, object]]:
    return MISSIONS.get(str(scene_template or ""), [])
