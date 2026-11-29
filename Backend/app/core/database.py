from __future__ import annotations

import logging
from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings

logger = logging.getLogger("backend.database")


class DatabaseManager:
    """Owns the SQLAlchemy async engine and session factory."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self.engine: AsyncEngine | None = None
        self.session_factory: async_sessionmaker[AsyncSession] | None = None

    async def connect(self) -> None:
        engine_kwargs: dict[str, object] = {
            "pool_pre_ping": True,
            "pool_size": self._settings.database_pool_size,
            "connect_args": {
                "timeout": self._settings.database_timeout_seconds,
            },
        }
        if self._settings.database_url.startswith("sqlite"):
            engine_kwargs.pop("pool_size")
            engine_kwargs.pop("connect_args")

        self.engine = create_async_engine(self._settings.database_url, **engine_kwargs)
        self.session_factory = async_sessionmaker(
            self.engine,
            expire_on_commit=False,
            class_=AsyncSession,
        )
        logger.info("PostgreSQL engine configured at %s", self._settings.safe_database_url())

    async def close(self) -> None:
        if self.engine is not None:
            await self.engine.dispose()
            self.engine = None
            self.session_factory = None
            logger.info("Database engine disposed")

    async def ping(self) -> bool:
        if self.engine is None:
            return False
        async with self.engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        return True


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    manager: DatabaseManager | None = getattr(request.app.state, "db_manager", None)
    if manager is None or manager.session_factory is None:
        raise RuntimeError("Database manager is not initialized")

    async with manager.session_factory() as session:
        yield session
