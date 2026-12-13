from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.db.database import _ORPHAN_TABLES, _drop_orphan_tables


@pytest.mark.asyncio
async def test_orphan_tables_dropped() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        for table in _ORPHAN_TABLES:
            await conn.execute(text(f"CREATE TABLE {table} (id INTEGER PRIMARY KEY)"))
        await _drop_orphan_tables(conn)
        rows = await conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
        existing = {row[0] for row in rows.fetchall()}
    assert not (set(_ORPHAN_TABLES) & existing)
    await engine.dispose()


@pytest.mark.asyncio
async def test_orphan_drop_idempotent_without_tables() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await _drop_orphan_tables(conn)
    await engine.dispose()
