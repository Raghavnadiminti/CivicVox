from __future__ import annotations

import logging
from typing import Any

from fastapi import Request
from pymongo import ASCENDING, DESCENDING, AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from app.core.config import Settings

logger = logging.getLogger("backend.database")

COMPLAINTS_COLLECTION = "complaints"
COUNTERS_COLLECTION = "counters"


class DatabaseManager:
    """Manages the async MongoDB client lifecycle and collection indexes."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self.client: AsyncMongoClient[dict[str, Any]] | None = None
        self.db: AsyncDatabase[dict[str, Any]] | None = None

    async def connect(self) -> None:
        """Create the AsyncMongoClient, verify connectivity, and ensure indexes."""
        logger.info(
            "Connecting to MongoDB at %s (db=%s)",
            self._settings.safe_mongodb_url(),
            self._settings.mongodb_db_name,
        )
        self.client = AsyncMongoClient(
            self._settings.mongodb_url,
            serverSelectionTimeoutMS=self._settings.mongodb_timeout_ms,
            connectTimeoutMS=self._settings.mongodb_timeout_ms,
            socketTimeoutMS=self._settings.mongodb_timeout_ms,
        )
        self.db = self.client[self._settings.mongodb_db_name]
        try:
            await self.ping()
            await self.ensure_indexes()
            logger.info("MongoDB connected and indexes verified")
        except PyMongoError as exc:
            logger.warning("MongoDB unavailable during startup: %s", type(exc).__name__)

    async def close(self) -> None:
        """Close the MongoDB client cleanly."""
        if self.client is not None:
            await self.client.close()
            self.client = None
            self.db = None
            logger.info("MongoDB connection closed")

    async def ping(self) -> bool:
        """Return True if MongoDB responds to ping, otherwise raise PyMongoError."""
        if self.client is None:
            raise RuntimeError("Database client is not initialized")
        await self.client.admin.command("ping")
        return True

    async def ensure_indexes(self) -> None:
        """Create idempotent indexes required for uniqueness, deduplication, and queries."""
        if self.db is None:
            raise RuntimeError("Database is not initialized")
        complaints = self.db[COMPLAINTS_COLLECTION]
        await complaints.create_index([("complaint_id", ASCENDING)], unique=True, name="uq_complaint_id")
        await complaints.create_index(
            [("idempotency_key", ASCENDING)],
            unique=True,
            partialFilterExpression={"idempotency_key": {"$type": "string"}},
            name="uq_idempotency_key",
        )
        await complaints.create_index(
            [("dedup_hash", ASCENDING), ("created_at", DESCENDING)],
            name="idx_dedup_recent",
        )
        await complaints.create_index(
            [("status", ASCENDING), ("category", ASCENDING), ("created_at", DESCENDING)],
            name="idx_status_category_created",
        )
        await complaints.create_index([("created_at", DESCENDING)], name="idx_created_at_desc")


def get_db(request: Request) -> AsyncDatabase[dict[str, Any]]:
    """FastAPI dependency returning the active AsyncDatabase from app state."""
    manager: DatabaseManager | None = getattr(request.app.state, "db_manager", None)
    if manager is None or manager.db is None:
        raise RuntimeError("Database manager is not initialized")
    return manager.db
