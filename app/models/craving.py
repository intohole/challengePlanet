from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.datetime_utils import now_china
from app.db.database import Base


class CravingRecord(Base):
    __tablename__ = "craving_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    challenge_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    date: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    trigger: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    intensity: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    resisted: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_china)
