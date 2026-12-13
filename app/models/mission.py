from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.datetime_utils import now_china
from app.db.database import Base


class DailyMission(Base):
    __tablename__ = "daily_missions"
    __table_args__ = (
        UniqueConstraint("challenge_id", "date", name="ux_daily_mission_day"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    challenge_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    date: Mapped[str] = mapped_column(String(10), nullable=False)
    mission_key: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    done_at: Mapped[datetime] = mapped_column(DateTime, default=now_china)
