from __future__ import annotations

from dataclasses import dataclass

from nexus.logging import get_logger

logger = get_logger("challengePlanet.scene")


@dataclass
class SceneTemplate:
    scene_id: str
    name: str
    icon: str
    color: str
    description: str
    task_type: str
    default_target: float
    unit: str
    steps: list[str]
    difficulty_curve: str
    sample_prompts: list[str]


_TEMPLATES: dict[str, SceneTemplate] = {
    "fitness": SceneTemplate(
        scene_id="fitness",
        name="健身",
        icon="💪",
        color="#f59e0b",
        description="力量与有氧训练打卡，支持俯卧撑、仰卧起坐等计数目标，渐进式难度递增",
        task_type="counter",
        default_target=30.0,
        unit="个",
        steps=["热身", "训练", "拉伸"],
        difficulty_curve="渐进式递增，起始50%基础量，第80%天数达到100%",
        sample_prompts=[
            "30天每天30个俯卧撑",
            "21天腹肌撕裂者计划",
            "我要坚持每天做50个深蹲",
        ],
    ),
    "study": SceneTemplate(
        scene_id="study",
        name="学习",
        icon="📚",
        color="#6366f1",
        description="按页数或章节累计学习进度，预习-学习-复习-输出四步法",
        task_type="counter",
        default_target=20.0,
        unit="页",
        steps=["预习", "学习", "复习", "输出"],
        difficulty_curve="渐进式递增，学习量逐步提升至满负荷",
        sample_prompts=[
            "30天每天读20页专业书",
            "考研复习66天计划",
            "每天学完一个章节",
        ],
    ),
    "reading": SceneTemplate(
        scene_id="reading",
        name="阅读",
        icon="📖",
        color="#10b981",
        description="按页数累计阅读量，培养长期阅读习惯",
        task_type="counter",
        default_target=30.0,
        unit="页",
        steps=[],
        difficulty_curve="周期累计，阅读量稳定增长",
        sample_prompts=[
            "一年读完50本书",
            "每天阅读30页",
            "21天养成阅读习惯",
        ],
    ),
    "meditation": SceneTemplate(
        scene_id="meditation",
        name="冥想",
        icon="🧘",
        color="#8b5cf6",
        description="计时冥想练习，记录练习前后情绪状态",
        task_type="timer",
        default_target=10.0,
        unit="分钟",
        steps=[],
        difficulty_curve="渐进式递增，时长从短到长平稳过渡",
        sample_prompts=[
            "每天冥想10分钟",
            "21天正念冥想入门",
            "坚持每天15分钟静坐",
        ],
    ),
    "morning": SceneTemplate(
        scene_id="morning",
        name="早起",
        icon="🌅",
        color="#f97316",
        description="记录每日起床时间，培养规律作息",
        task_type="timer",
        default_target=7.0,
        unit="点",
        steps=[],
        difficulty_curve="稳定目标，逐步提前起床时间",
        sample_prompts=[
            "30天早起6点起床",
            "坚持每天7点前起床",
            "21天养成早起习惯",
        ],
    ),
    "quit": SceneTemplate(
        scene_id="quit",
        name="戒断",
        icon="🚭",
        color="#ef4444",
        description="每抽一根记一笔，目标是逐日递减到 0",
        task_type="counter",
        default_target=20.0,
        unit="根",
        steps=["想抽时，先点一下记录这一根", "对照今日上限控制节奏", "记录每一天的进步"],
        difficulty_curve="减量阶梯，从当前量逐日递减到目标",
        sample_prompts=[
            "戒烟：每天20根，每周减2根",
            "戒奶茶：从每天2杯减到0",
            "戒掉熬夜66天",
            "我要戒烟30天",
        ],
    ),
    "diet": SceneTemplate(
        scene_id="diet",
        name="减重",
        icon="⚖️",
        color="#0ea5e9",
        description="控制每日摄入，科学减重",
        task_type="diet",
        default_target=300.0,
        unit="千卡",
        steps=["记录三餐", "控制摄入在目标内", "记录体重变化"],
        difficulty_curve="热量缺口稳定，体重每周温和下降",
        sample_prompts=[
            "30天减重3公斤",
            "66天饮食控制科学减脂",
            "每天控制摄入300千卡缺口",
        ],
    ),
    "water": SceneTemplate(
        scene_id="water",
        name="饮水",
        icon="💧",
        color="#06b6d4",
        description="每日饮水打卡，按杯数累计，养成规律饮水习惯",
        task_type="counter",
        default_target=8.0,
        unit="杯",
        steps=["晨起一杯", "上午两杯", "下午两杯", "晚上一杯"],
        difficulty_curve="稳定目标，从6杯起步逐步到8杯",
        sample_prompts=[
            "30天每天喝够8杯水",
            "21天养成喝水习惯",
            "每天喝水2升",
        ],
    ),
    "running": SceneTemplate(
        scene_id="running",
        name="跑步",
        icon="🏃",
        color="#f43f5e",
        description="跑步距离打卡，从慢跑1公里逐步提升到5公里",
        task_type="counter",
        default_target=3.0,
        unit="公里",
        steps=["热身", "跑步", "拉伸放松"],
        difficulty_curve="渐进递增，从1公里起步每周+0.5公里",
        sample_prompts=[
            "42天从0到5公里跑步计划",
            "每天跑步3公里",
            "21天跑步入门",
        ],
    ),
    "writing": SceneTemplate(
        scene_id="writing",
        name="写作",
        icon="✍️",
        color="#8b5cf6",
        description="每日写作打卡，记录思考与成长，支持自由书写或结构化模板",
        task_type="text",
        default_target=1.0,
        unit="篇",
        steps=["选题", "草稿", "修改", "发布"],
        difficulty_curve="字数递增，从100字起步逐步到500字",
        sample_prompts=[
            "30天每日写作打卡",
            "21天晨间日记",
            "每天写500字",
        ],
    ),
    "gratitude": SceneTemplate(
        scene_id="gratitude",
        name="感恩",
        icon="🙏",
        color="#fbbf24",
        description="每日感恩记录，写下3件值得感恩的事，培养积极心态",
        task_type="text",
        default_target=3.0,
        unit="件",
        steps=[],
        difficulty_curve="稳定目标，每天3件感恩小事",
        sample_prompts=[
            "21天感恩日记",
            "每天记录3件感恩的事",
            "30天感恩打卡",
        ],
    ),
    "english": SceneTemplate(
        scene_id="english",
        name="英语",
        icon="🔤",
        color="#3b82f6",
        description="每日背单词打卡，内置四级高频词库，认识/模糊/忘记分级反馈",
        task_type="word",
        default_target=20.0,
        unit="词",
        steps=["看释义", "记例句", "自测默写"],
        difficulty_curve="稳定目标，每日词量渐进温和递增",
        sample_prompts=[
            "30天每天背20个英语单词",
            "66天冲刺四级核心词汇",
            "每天积累10个高频词",
        ],
    ),
    "poem": SceneTemplate(
        scene_id="poem",
        name="古诗",
        icon="📜",
        color="#b45309",
        description="每日背诵一首诗词，内置唐诗精选，朗读-理解-背诵-默写",
        task_type="recite",
        default_target=1.0,
        unit="首",
        steps=["朗读全诗", "理解大意", "背诵全诗", "默写检验"],
        difficulty_curve="稳定目标，每天一首不增量",
        sample_prompts=[
            "30天背30首唐诗",
            "每天背诵一首古诗",
            "21天诗词积累",
        ],
    ),
    "pomodoro": SceneTemplate(
        scene_id="pomodoro",
        name="番茄",
        icon="🍅",
        color="#ef4444",
        description="番茄工作法专注打卡，25分钟专注+5分钟休息，内置倒计时器",
        task_type="timer",
        default_target=25.0,
        unit="分钟",
        steps=["设定任务", "专注25分钟", "休息5分钟"],
        difficulty_curve="稳定目标，每天1-4个番茄循环",
        sample_prompts=[
            "每天4个番茄钟专注学习",
            "25分钟专注力训练",
            "用番茄工作法戒掉拖延",
        ],
    ),
    "custom": SceneTemplate(
        scene_id="custom",
        name="自定义",
        icon="🎯",
        color="#8b5cf6",
        description="完全自定义的打卡挑战，灵活适配任意目标",
        task_type="binary",
        default_target=1.0,
        unit="次",
        steps=[],
        difficulty_curve="用户自定义，无固定难度曲线",
        sample_prompts=[
            "自定义我的挑战",
            "坚持每天做一件好事",
            "30天不喝奶茶",
        ],
    ),
}

_QUICK_TEMPLATES: list[dict[str, object]] = [
    {"title": "戒烟挑战", "category": "quit", "days": 42, "icon": "🚭", "desc": "抽一根记一根，目标逐日递减到 0", "scene": "quit"},
    {"title": "每天读书30分钟", "category": "learn", "days": 66, "icon": "📚", "desc": "用66天养成终身阅读习惯", "scene": "reading"},
    {"title": "坚持跑步", "category": "fitness", "days": 21, "icon": "🏃", "desc": "从1公里到5公里，循序渐进", "scene": "running"},
    {"title": "早睡早起", "category": "build", "days": 21, "icon": "🌙", "desc": "21天重建作息节律", "scene": "morning"},
    {"title": "每日冥想", "category": "mind", "days": 21, "icon": "🧘", "desc": "每天10分钟正念练习", "scene": "meditation"},
    {"title": "每日感恩", "category": "mind", "days": 21, "icon": "🙏", "desc": "每天记录3件感恩的事", "scene": "gratitude"},
]

QUICK_TEMPLATES: list[dict[str, object]] = _QUICK_TEMPLATES


class SceneService:
    def __init__(self) -> None:
        self._templates = _TEMPLATES

    def get_scene(self, scene_id: str) -> SceneTemplate | None:
        return self._templates.get(scene_id)

    def list_scenes(self) -> list[dict[str, object]]:
        scenes: list[dict[str, object]] = []
        for t in self._templates.values():
            scenes.append({
                "id": t.scene_id,
                "name": t.name,
                "icon": t.icon,
                "color": t.color,
                "task_type": t.task_type,
                "unit": t.unit,
                "desc": t.description,
                "default_target": t.default_target,
                "samples": list(t.sample_prompts),
                "steps": list(t.steps),
            })
        return scenes

    def list_quick_templates(self) -> list[dict[str, object]]:
        return [dict(t) for t in _QUICK_TEMPLATES]

