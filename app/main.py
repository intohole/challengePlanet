from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from nexus import (
    close_uc_sdk,
    create_auth_router,
    ensure_ironman,
    get_bm_sdk,
    get_uc_sdk,
    init_uc_sdk_from_lion,
    is_ironman_available,
    register_health_endpoints,
)
from nexus.logging import get_logger, setup_loguru
from nexus.middleware import LoadingSplashMiddleware, StaticAssetsCacheMiddleware
from nexus.notify import async_init_notify_client, register_notify_proxy
from nexus.scheduler import get_scheduler

from app.api.adaptive import router as adaptive_router
from app.api.archives import router as archives_router
from app.api.brief import router as brief_router
from app.api.challenge import router as challenge_router
from app.api.checkin import router as checkin_router
from app.api.craving import router as craving_router
from app.api.diet import router as diet_router
from app.api.ladder import router as ladder_router
from app.api.mission import router as mission_router
from app.api.points import router as points_router
from app.api.probe import register_probe
from app.api.recall import router as recall_router
from app.api.reminder import router as reminder_router
from app.api.report import router as report_router
from app.api.scenes import router as scenes_router
from app.chatkit.engine import ChatEngine
from app.chatkit.middleware.memory import MemoryMiddleware
from app.chatkit.router import chat_router
from app.config import settings
from app.core.middleware import register_middleware
from app.db.database import async_session, init_db, run_migrations
from app.db.database import engine as db_engine
from app.services.challenge_chat_handler import challenge_chat_handler
from app.services.challenge_service import ChallengeService
from app.services.forecast_alert_service import send_forecast_alerts
from app.services.graduation_service import GraduationPushService
from app.services.reminder_service import send_checkin_reminders
from app.services.slip_service import send_slip_care

setup_loguru(app_name="challengeplanet")
logger = get_logger("challengePlanet.main")

_STATIC_DIR = Path(__file__).parent.parent / "static"


async def close_finished_challenges() -> None:
    try:
        async with async_session() as session:
            closed = await ChallengeService().close_finished(session)
            rested = await ChallengeService().close_resting(session)
            if closed or rested:
                logger.info("已结束挑战自动归档 %d 个, 告一段落 %d 个", closed, rested)
    except Exception as e:
        logger.error("close finished challenges failed: %s", e)


def _start_scheduler_gated(scheduler) -> None:
    """调度器门禁（nexus scheduler_gate，geniusStudent 判例）：

    gated 只有 SCHEDULER_ENABLED=1 显式在场才启动——本地/E2E 残留实例的 cron
    是通往生产触达的暗道。"""
    try:
        scheduler.start(mode="gated")
    except Exception as e:
        logger.warning("scheduler gated start refused: %s", e)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await run_migrations()
    if not is_ironman_available():
        await ensure_ironman("ChallengePlanet")
    logger.info("Ironman available: %s", is_ironman_available())
    await async_init_notify_client()
    try:
        await init_uc_sdk_from_lion()
        logger.info("UC SDK initialized from Lion")
    except Exception as e:
        logger.warning("UC SDK init failed: %s", e)
    scheduler = get_scheduler()
    from app.infra.backup import register_backup

    register_backup()
    scheduler.add_cron_job(
        send_checkin_reminders,
        job_id="cp-checkin-reminder",
        hour="*",
        minute=0,
    )
    scheduler.add_cron_job(
        send_forecast_alerts,
        job_id="cp-forecast-alert",
        hour=18,
        minute=30,
    )
    scheduler.add_cron_job(
        send_slip_care,
        job_id="cp-slip-care",
        hour=8,
        minute=5,
    )
    scheduler.add_cron_job(
        GraduationPushService().send_journey_pushes,
        job_id="cp-journey-push",
        hour="*",
        minute=40,
    )
    scheduler.add_cron_job(
        close_finished_challenges,
        job_id="cp-close-finished",
        hour=0,
        minute=10,
    )
    _start_scheduler_gated(scheduler)
    logger.info("Scheduler started: check-in reminders hourly by user preference")
    yield
    try:
        scheduler.shutdown(wait=False)
    except Exception:
        pass
    try:
        await close_uc_sdk()
    except Exception:
        pass


app = FastAPI(
    title="星轨挑战",
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    openapi_url="/openapi.json",
)
app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")
register_middleware(app)
app.add_middleware(LoadingSplashMiddleware, app_name="星轨挑战")
app.add_middleware(StaticAssetsCacheMiddleware, path_prefix="/static")

API_PREFIX = settings.API_PREFIX
app.include_router(create_auth_router(prefix="/api/v1/auth", uc_sdk_provider=get_uc_sdk, tags=["认证"], endpoints={"config", "login", "register"}))
app.include_router(challenge_router, prefix=API_PREFIX + "/challenges")
app.include_router(checkin_router, prefix=API_PREFIX + "/challenges")
app.include_router(diet_router, prefix=API_PREFIX + "/challenges")
app.include_router(report_router, prefix=API_PREFIX + "/challenges")
app.include_router(adaptive_router, prefix=API_PREFIX + "/challenges")
app.include_router(reminder_router, prefix=API_PREFIX + "/challenges")
app.include_router(ladder_router, prefix=API_PREFIX + "/challenges")
app.include_router(mission_router, prefix=API_PREFIX + "/challenges")
app.include_router(craving_router, prefix=API_PREFIX + "/challenges")
app.include_router(points_router, prefix=API_PREFIX)
app.include_router(archives_router, prefix=API_PREFIX)
app.include_router(brief_router, prefix=API_PREFIX + "/brief")
app.include_router(recall_router, prefix=API_PREFIX)
app.include_router(scenes_router, prefix=API_PREFIX)
challenge_chat_engine = (
    ChatEngine(db_engine)
    .register("challengePlanet", challenge_chat_handler)
    .use(MemoryMiddleware(get_bm_sdk(app_name="ChallengePlanet"), channel=os.environ.get("BEEMEMORY_CHANNEL") or None))
)
app.include_router(chat_router(challenge_chat_engine, "challengePlanet"))

register_notify_proxy(app)

from nexus import register_voice_endpoints

register_voice_endpoints(app)


def _scheduler_next_runs() -> dict[str, str]:
    scheduler = get_scheduler()
    raw = getattr(scheduler, "_scheduler", None)
    if raw is None or not scheduler.running:
        return {}
    runs: dict[str, str] = {}
    try:
        for job in raw.get_jobs():
            nxt = getattr(job, "next_run_time", None)
            if nxt is not None:
                runs[str(job.id)] = nxt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return {}
    return runs


async def _scheduler_check() -> str:
    scheduler = get_scheduler()
    if not scheduler.running:
        return "stopped"
    runs = _scheduler_next_runs()
    if not runs:
        return "no-jobs"
    return f"ok ({len(runs)} scheduled)"




@app.get("/api/v1/tools/cron-status")
async def cron_status() -> dict[str, object]:
    scheduler = get_scheduler()
    return {
        "alive": scheduler.running,
        "jobs_registered": scheduler.list_jobs(),
        "jobs_next_run_at": _scheduler_next_runs(),
    }


async def _health_db_check() -> str:
    from sqlalchemy import text

    from app.db.database import async_session

    async with async_session() as session:
        result = await session.execute(text("SELECT 1"))
        return "ok" if result.scalar() == 1 else "error"


async def _health_lion_check() -> str:
    import httpx
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.get(f"{settings.LION_BASE_URL}/health")
        return "ok" if resp.status_code == 200 else f"status:{resp.status_code}"


async def _health_uc_check() -> str:
    import httpx
    try:
        sdk = get_uc_sdk()
    except Exception:
        return "unavailable"
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.get(f"{sdk.base_url}/health")
        return "ok" if resp.status_code == 200 else f"status:{resp.status_code}"


async def _health_ironman_check() -> str:
    return "ok" if is_ironman_available() else "unavailable"

register_probe(app)

register_health_endpoints(
    app,
    app_name=settings.APP_NAME,
    app_version=settings.APP_VERSION,
    checks={
        "database": _health_db_check,
        "lion": _health_lion_check,
        "usercenter": _health_uc_check,
        "ironman": _health_ironman_check,
        "scheduler": _scheduler_check,
    },
)




@app.get("/")
async def index() -> FileResponse:
    return FileResponse(str(_STATIC_DIR / "index.html"))


@app.get("/login")
async def login_page() -> FileResponse:
    login_path = _STATIC_DIR / "login.html"
    if login_path.exists():
        return FileResponse(str(login_path))
    return FileResponse(str(_STATIC_DIR / "index.html"))
