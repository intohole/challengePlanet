from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.schemas._dates import ensure_date_str


class CheckInCreate(BaseModel):
    value: float = Field(1.0, ge=0, le=10000, description="本次打卡值(如本次抽1根)")
    mood: str = Field("", description="心情: good/normal/bad")
    reflection: str = Field("", description="心得")
    context_tag: str = Field("", description="情境标签: home/work/social/stress")
    timestamp: Optional[datetime] = Field(None, description="打卡时间(默认当前时间)")
    sport_type: str = Field("", description="运动类型: running/walking 等, 减肥目标记运动用")
    sport_minutes: float = Field(0.0, description="运动时长(分钟), 减肥目标记运动用")

    model_config = {"extra": "ignore"}


class CheckInPatchRequest(BaseModel):
    mood: str = Field("", description="心情")
    reflection: str = Field("", description="心得体会")


class CheckInMetaPatch(BaseModel):
    context_tag: str = Field("", description="情境标签: home/work/social/stress，空串表示清除")
    mood: str = Field("", description="心情: good/normal/bad，空串表示清除")


class InsightStreamRequest(BaseModel):
    force: bool = Field(False, description="是否忽略本周缓存强制重新生成")


class FeedbackStreamRequest(BaseModel):
    checkin_id: int = Field(..., description="目标打卡记录ID")
    force: bool = Field(False, description="已有反馈时是否强制重新生成")


class CheckInResponse(BaseModel):
    id: int
    challenge_id: int
    user_id: str
    day_number: int = 0
    timestamp: datetime
    date: str
    status: str = "completed"
    value: float = 0.0
    unit: str = "次"
    calories: float = 0.0
    target_value: float = 0.0
    goal_type: str = "hard"
    direction: str = "increase"
    completion_pct: float = 100.0
    mood: str = ""
    reflection: str = ""
    ai_feedback: str = ""
    context_tag: str = ""
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ForecastResponse(BaseModel):
    enabled: bool = False
    projected: float = 0.0
    confidence: float = 0.0
    confidence_label: str = ""
    basis: str = ""
    touch_at: str = ""
    remaining_hours: float = 0.0
    remaining_units: float = 0.0
    risk_level: int = 0
    coach_nudge: str = ""
    nudge_level: int = 0
    reach_at: str = ""
    quiet: bool = False
    ladder_outlook: Optional[dict[str, object]] = None
    risk_window: str = ""
    risk_window_msg: str = ""
    risk_window_context: str = ""
    context_pattern: str = ""


class CheckInResultResponse(BaseModel):
    checkin: CheckInResponse
    ai_feedback: str = ""
    points_earned: int = 0
    chest_points: int = 0
    streak: int = 0
    already_checked: bool = False
    declaration: str = ""
    shields: int = 0

    today_total: float = 0.0
    today_target: float = 0.0
    dynamic_baseline: float = 0.0
    remaining: float = 0.0
    is_soft_exceeded: bool = False
    soft_exceeded_amount: float = 0.0
    coach_nudge: str = ""
    nudge_level: int = 0
    forecast: ForecastResponse = Field(default_factory=ForecastResponse)
    return_block: Optional[dict[str, object]] = None
    return_state: Optional[dict[str, object]] = None


class DateActionRequest(BaseModel):
    date: str = Field(..., description="目标日期 YYYY-MM-DD")

    @field_validator("date")
    @classmethod
    def _check_date(cls, v: str) -> str:
        return ensure_date_str(v)


class DateActionResponse(BaseModel):
    date: str
    cost: int = 0
    streak: int = 0


class RepairResponse(BaseModel):
    ok: bool = False
    message: str = ""
    streak: int = 0


class MercyStatusResponse(BaseModel):
    mend_left_this_month: int = 0
    freeze_left_this_week: int = 0
    repair_available: bool = False
    missed_dates: list[str] = Field(default_factory=list)
    streak: int = 0
    shields: int = 0
    shield_activated: bool = False
