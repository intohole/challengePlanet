from __future__ import annotations

import os
from pathlib import Path

from nexus.lion_sdk import lion_base_url as resolve_lion_base_url
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "星轨挑战"
    APP_VERSION: str = "1.0.0"
    DATABASE_URL: str = f"sqlite+aiosqlite:///{Path(__file__).parent.parent / 'data' / 'challenge.db'}"
    API_PREFIX: str = "/api/v1"
    FEEDBACK_TEMPERATURE: float = 0.8
    SERVICE_TOKEN: str = os.environ.get("SERVICE_TOKEN", "")
    LION_BASE_URL: str = resolve_lion_base_url()
    MONEY_PER_UNIT: float = 0.9
    MONEY_NOTE: str = "按约 ¥18/包（20 支）估算"

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
