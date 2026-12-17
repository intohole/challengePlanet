from __future__ import annotations

from pathlib import Path
from typing import AsyncGenerator

from nexus import Base, DatabaseManager
from nexus.config import DatabaseConfig, NexusConfig
from nexus.logging import get_logger
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings

logger = get_logger("challengePlanet.db")

__all__ = ["Base", "get_db", "init_db", "run_migrations", "engine", "async_session"]

_db_path = Path(settings.DATABASE_URL.replace("sqlite+aiosqlite:///", ""))
_db_path.parent.mkdir(parents=True, exist_ok=True)

db_manager = DatabaseManager(
    NexusConfig(
        database=DatabaseConfig(
            url=settings.DATABASE_URL,
            echo=False,
            sqlite_pragma=True,
        )
    )
)


class _EngineProxy:
    def __getattr__(self, name: str) -> object:
        return getattr(db_manager.engine, name)


engine = _EngineProxy()


class _SessionFactoryProxy:
    def __call__(self) -> AsyncSession:
        return db_manager.session_factory()


async_session = _SessionFactoryProxy()

_EXPECTED_TABLES = (
    "challenges",
    "checkins",
    "ai_insights",
    "points_ledger",
    "streak_actions",
    "challenge_meta",
    "adaptive_suggestions",
    "weight_records",
    "reminder_prefs",
    "journey_archives",
    "daily_missions",
    "craving_records",
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with db_manager.session_factory() as session:
        yield session


def _import_models() -> None:
    from app.models import (  # noqa: F401
        adaptive,
        archive,
        challenge,
        checkin,
        craving,
        mission,
        points,
        recall,
        reminder,
    )

_WHITELIST_TABLES = frozenset({"challenges", "checkins", "adaptive_suggestions", "points_ledger"})

async def _run_versioned_backfills(conn: object) -> None:
    """一次性数据回填，PRAGMA user_version 门控——每次启动重跑会把新增的
    value=0 合法行（mend 补签/饮食运动打卡）永久伪造，故只许跑一次。"""
    row = await conn.execute(text("PRAGMA user_version"))
    version = int(row.scalar() or 0)
    if version < 1:
        await conn.execute(text(
            "UPDATE checkins SET value = 1.0"
            " WHERE value = 0.0 AND completion_pct >= 100.0 AND status != 'mended'"
        ))
        await conn.execute(text("PRAGMA user_version = 1"))


async def _ensure_column(conn: object, table: str, column: str, ddl: str) -> None:
    from nexus import ensure_column

    if table not in _WHITELIST_TABLES:
        raise ValueError(f"migration: table {table} not in whitelist")
    col_type = ddl[len(column):].strip() if ddl.startswith(column) else ddl
    await ensure_column(conn, table, column, col_type)


async def _drop_legacy_column_compat(conn: object) -> None:
    rows = await conn.execute(text("PRAGMA table_info(checkins)"))
    cols = {row[1] for row in rows.fetchall()}
    legacy = ("checkin_type", "task_type", "task_data")
    for col in legacy:
        if col in cols:
            logger.info("migration: legacy column checkins.%s kept (sqlite drop limited)", col)


async def _drop_dropped_model_columns(conn: object) -> None:
    rows = await conn.execute(text("PRAGMA table_info(challenges)"))
    cols = {row[1] for row in rows.fetchall()}
    for col in ("slot_hours", "slot_target_value"):
        if col in cols:
            logger.info("migration: dropping challenges.%s", col)
            await conn.execute(text(f"ALTER TABLE challenges DROP COLUMN {col}"))


_ORPHAN_TABLES = ("squads", "squad_members", "squad_nudges", "sub_goals")


async def _rebuild_checkins_drop_legacy_fk(conn: object) -> None:
    from app.models.checkin import CheckIn

    rows = await conn.execute(text("PRAGMA foreign_key_list(checkins)"))
    if not any(row[2] in _ORPHAN_TABLES for row in rows.fetchall()):
        return
    logger.warning("migration: rebuilding checkins to drop legacy FK to orphan table")
    await conn.execute(text("ALTER TABLE checkins RENAME TO checkins_legacy_fk"))
    index_rows = await conn.execute(text(
        "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='checkins_legacy_fk'"
        " AND name NOT LIKE 'sqlite_%'"
    ))
    for (index_name,) in index_rows.fetchall():
        await conn.execute(text(f"DROP INDEX IF EXISTS {index_name}"))
    await conn.run_sync(CheckIn.__table__.create)
    old_rows = await conn.execute(text("PRAGMA table_info(checkins_legacy_fk)"))
    old_cols = {row[1] for row in old_rows.fetchall()}
    shared = ", ".join(col.name for col in CheckIn.__table__.columns if col.name in old_cols)
    await conn.execute(text(
        f"INSERT INTO checkins ({shared}) SELECT {shared} FROM checkins_legacy_fk AS legacy"
        " WHERE EXISTS (SELECT 1 FROM challenges parent WHERE parent.id = legacy.challenge_id)"
    ))
    left = (await conn.execute(text(
        "SELECT COUNT(*) FROM checkins_legacy_fk AS legacy"
        " WHERE NOT EXISTS (SELECT 1 FROM challenges parent WHERE parent.id = legacy.challenge_id)"
    ))).scalar() or 0
    if left:
        logger.warning("migration: %d orphan checkins kept in checkins_legacy_fk", left)
    else:
        await conn.execute(text("DROP TABLE checkins_legacy_fk"))
    logger.info("migration: checkins rebuilt without legacy sub_goal_id")


async def _drop_orphan_tables(conn: object) -> None:
    for table in _ORPHAN_TABLES:
        await conn.execute(text(f"DROP TABLE IF EXISTS {table}"))


async def init_db() -> None:
    _import_models()
    await db_manager.init()
    async with db_manager.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def run_migrations() -> None:
    _import_models()
    async with db_manager.engine.begin() as conn:
        rows = await conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
        existing = {row[0] for row in rows.fetchall()}
        for table in _EXPECTED_TABLES:
            if table not in existing:
                logger.warning("migration: missing table %s, creating", table)
        await conn.run_sync(Base.metadata.create_all)

        await _ensure_column(conn, "challenges", "target_value", "target_value REAL DEFAULT 1.0")
        await _ensure_column(conn, "challenges", "unit", "unit VARCHAR(16) DEFAULT '次'")
        await _ensure_column(conn, "challenges", "direction", "direction VARCHAR(8) DEFAULT 'increase'")
        await _ensure_column(conn, "challenges", "goal_type", "goal_type VARCHAR(8) DEFAULT 'hard'")
        await _ensure_column(conn, "challenges", "goal_rule", "goal_rule VARCHAR(12) DEFAULT 'fixed'")
        await _ensure_column(conn, "challenges", "goal_mode", "goal_mode VARCHAR(8) DEFAULT 'auto'")
        await _ensure_column(conn, "challenges", "ladder_start", "ladder_start REAL DEFAULT 0.0")
        await _ensure_column(conn, "challenges", "ladder_goal", "ladder_goal REAL DEFAULT 0.0")
        await _ensure_column(conn, "challenges", "ladder_interval", "ladder_interval INTEGER DEFAULT 1")
        await _ensure_column(conn, "challenges", "ladder_step", "ladder_step REAL DEFAULT 1.0")
        await _ensure_column(conn, "challenges", "ladder_adjust", "ladder_adjust TEXT DEFAULT ''")
        await _ensure_column(conn, "challenges", "ladder_restart", "ladder_restart TEXT DEFAULT ''")
        await _ensure_column(conn, "challenges", "decompose_mode", "decompose_mode VARCHAR(16) DEFAULT 'none'")
        await _ensure_column(conn, "challenges", "gender", "gender VARCHAR(8) DEFAULT ''")
        await _ensure_column(conn, "challenges", "age", "age INTEGER DEFAULT 0")
        await _ensure_column(conn, "challenges", "height_cm", "height_cm REAL DEFAULT 0.0")
        await _ensure_column(conn, "challenges", "weight_kg", "weight_kg REAL DEFAULT 0.0")
        await _ensure_column(conn, "challenges", "goal_weight", "goal_weight REAL DEFAULT 0.0")
        await _ensure_column(conn, "challenges", "activity_level", "activity_level INTEGER DEFAULT 2")
        await _ensure_column(conn, "challenges", "daily_calorie_target", "daily_calorie_target REAL DEFAULT 0.0")
        await _ensure_column(conn, "challenges", "period_days", "period_days INTEGER DEFAULT 7")
        await _ensure_column(conn, "challenges", "period_target", "period_target REAL DEFAULT 0.0")
        await _ensure_column(conn, "challenges", "period_unit", "period_unit VARCHAR(16) DEFAULT ''")
        await _ensure_column(conn, "challenges", "sport_met", "sport_met REAL DEFAULT 0.0")

        await _ensure_column(conn, "checkins", "calories", "calories REAL DEFAULT 0.0")

        await _ensure_column(conn, "checkins", "timestamp", "timestamp DATETIME")
        await _ensure_column(conn, "checkins", "value", "value REAL DEFAULT 0.0")
        await _ensure_column(conn, "checkins", "unit", "unit VARCHAR(16) DEFAULT '次'")
        await _ensure_column(conn, "checkins", "target_value", "target_value REAL DEFAULT 0.0")
        await _ensure_column(conn, "checkins", "goal_type", "goal_type VARCHAR(8) DEFAULT 'hard'")
        await _ensure_column(conn, "checkins", "direction", "direction VARCHAR(8) DEFAULT 'increase'")
        await _ensure_column(conn, "checkins", "context_tag", "context_tag VARCHAR(32) DEFAULT ''")
        await _ensure_column(conn, "checkins", "declaration", "declaration TEXT DEFAULT ''")

        await conn.execute(text(
            "UPDATE checkins SET timestamp = created_at WHERE timestamp IS NULL"
        ))
        await _run_versioned_backfills(conn)
        await _ensure_column(conn, "points_ledger", "checkin_id", "checkin_id INTEGER")

        await _drop_legacy_column_compat(conn)
        await _drop_dropped_model_columns(conn)
        await _rebuild_checkins_drop_legacy_fk(conn)
        await _drop_orphan_tables(conn)

        await conn.execute(text(
            "UPDATE adaptive_suggestions SET status='expired' WHERE status='pending' AND id NOT IN ("
            "SELECT MAX(id) FROM adaptive_suggestions WHERE status='pending' GROUP BY challenge_id)"
        ))
        await conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ux_adaptive_pending "
            "ON adaptive_suggestions(challenge_id) WHERE status='pending'"
        ))

        rows = await conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
        existing = {row[0] for row in rows.fetchall()}
        missing = [t for t in _EXPECTED_TABLES if t not in existing]
        if missing:
            raise RuntimeError(f"migration failed, tables still missing: {missing}")
    logger.info("migrations check passed: %d tables ready", len(_EXPECTED_TABLES))
