from __future__ import annotations

import hashlib
import logging
import math
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from pymongo import DESCENDING, ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.core.database import COMPLAINTS_COLLECTION, COUNTERS_COLLECTION
from app.models.complaint import ComplaintCategory, ComplaintStatus, PreferredLanguage
from app.schemas.complaint import (
    COMPLAINT_ID_PATTERN,
    ComplaintCreate,
    ComplaintListResponse,
    ComplaintResponse,
)

logger = logging.getLogger("backend.complaints")


class ComplaintServiceError(Exception):
    """Base domain error for complaint operations."""


class ComplaintNotFoundError(ComplaintServiceError):
    """Raised when a complaint ID does not exist."""

    def __init__(self, complaint_id: str) -> None:
        self.complaint_id = complaint_id
        super().__init__(f"Complaint '{complaint_id}' not found")


class DuplicateComplaintError(ComplaintServiceError):
    """Raised when an identical complaint was recently submitted."""

    def __init__(self, existing_complaint_id: str, message: str) -> None:
        self.existing_complaint_id = existing_complaint_id
        super().__init__(message)


class DatabaseUnavailableError(ComplaintServiceError):
    """Raised when MongoDB fails or times out during an operation."""


def compute_dedup_hash(payload: ComplaintCreate) -> str:
    """Build a deterministic SHA-256 fingerprint for duplicate-submission detection."""
    parts = [
        payload.category.value.lower(),
        " ".join(payload.location.lower().split()),
        " ".join(payload.landmark.lower().split()),
        " ".join(payload.description.lower().split()),
        re.sub(r"\D", "", payload.citizen_phone or ""),
    ]
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


async def generate_complaint_id(db: AsyncDatabase[dict[str, Any]]) -> str:
    """Atomically increment the yearly MongoDB sequence counter and format MUN-YYYY-XXXXXX."""
    year = datetime.now(UTC).year
    counter_doc = await db[COUNTERS_COLLECTION].find_one_and_update(
        {"_id": f"complaint_{year}"},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    seq = int(counter_doc["seq"])
    return f"MUN-{year}-{seq:06d}"


async def register_complaint(
    db: AsyncDatabase[dict[str, Any]],
    payload: ComplaintCreate,
    *,
    idempotency_key: str | None = None,
    duplicate_window_seconds: int = 300,
) -> tuple[ComplaintResponse, bool]:
    """Register a new complaint with idempotency and duplicate-submission protection."""
    effective_key = idempotency_key or payload.idempotency_key
    complaints = db[COMPLAINTS_COLLECTION]

    try:
        if effective_key:
            existing = await complaints.find_one({"idempotency_key": effective_key})
            if existing is not None:
                logger.info(
                    "Idempotent replay returned existing complaint_id=%s",
                    existing["complaint_id"],
                )
                return ComplaintResponse.from_document(existing), True

        dedup_hash = compute_dedup_hash(payload)
        if duplicate_window_seconds > 0:
            cutoff = datetime.now(UTC) - timedelta(seconds=duplicate_window_seconds)
            duplicate_doc = await complaints.find_one(
                {
                    "dedup_hash": dedup_hash,
                    "created_at": {"$gte": cutoff},
                    "status": {"$ne": ComplaintStatus.REJECTED.value},
                },
                sort=[("created_at", DESCENDING)],
            )
            if duplicate_doc is not None:
                existing_id = duplicate_doc["complaint_id"]
                logger.info(
                    "Blocked duplicate complaint submission matching complaint_id=%s",
                    existing_id,
                )
                raise DuplicateComplaintError(
                    existing_complaint_id=existing_id,
                    message=f"A matching complaint was already registered recently under ID {existing_id}.",
                )

        now = datetime.now(UTC)
        for _attempt in range(3):
            complaint_id = await generate_complaint_id(db)
            doc: dict[str, Any] = {
                "complaint_id": complaint_id,
                "category": payload.category.value,
                "description": payload.description,
                "location": payload.location,
                "landmark": payload.landmark,
                "citizen_name": payload.citizen_name,
                "citizen_phone": payload.citizen_phone,
                "preferred_language": payload.preferred_language.value,
                "status": ComplaintStatus.REGISTERED.value,
                "dedup_hash": dedup_hash,
                "created_at": now,
                "updated_at": now,
            }
            if effective_key:
                doc["idempotency_key"] = effective_key

            try:
                await complaints.insert_one(doc)
                logger.info(
                    "Registered complaint_id=%s category=%s language=%s",
                    complaint_id,
                    payload.category.value,
                    payload.preferred_language.value,
                )
                return ComplaintResponse.from_document(doc), False
            except DuplicateKeyError as exc:
                if effective_key:
                    existing = await complaints.find_one({"idempotency_key": effective_key})
                    if existing is not None:
                        return ComplaintResponse.from_document(existing), True
                logger.warning("DuplicateKeyError while inserting complaint: %s", exc)
                continue

        raise DatabaseUnavailableError("Unable to allocate a unique complaint ID after retries")
    except DuplicateComplaintError:
        raise
    except PyMongoError as exc:
        logger.error("MongoDB error in register_complaint: %s", type(exc).__name__)
        raise DatabaseUnavailableError("Database error while registering complaint") from exc


async def get_complaint_by_id(
    db: AsyncDatabase[dict[str, Any]],
    complaint_id: str,
) -> ComplaintResponse:
    """Fetch a single complaint by its municipal complaint ID (e.g. MUN-2026-000001)."""
    normalized = complaint_id.strip().upper()
    if not COMPLAINT_ID_PATTERN.match(normalized):
        raise ComplaintNotFoundError(normalized)

    try:
        doc = await db[COMPLAINTS_COLLECTION].find_one({"complaint_id": normalized})
    except PyMongoError as exc:
        logger.error("MongoDB error in get_complaint_by_id: %s", type(exc).__name__)
        raise DatabaseUnavailableError("Database error while retrieving complaint") from exc

    if doc is None:
        raise ComplaintNotFoundError(normalized)
    return ComplaintResponse.from_document(doc)


async def list_complaints(
    db: AsyncDatabase[dict[str, Any]],
    *,
    page: int = 1,
    page_size: int = 20,
    category: ComplaintCategory | None = None,
    status: ComplaintStatus | None = None,
    preferred_language: PreferredLanguage | None = None,
    search: str | None = None,
) -> ComplaintListResponse:
    """List complaints with pagination and optional filters."""
    query: dict[str, Any] = {}
    if category is not None:
        query["category"] = category.value
    if status is not None:
        query["status"] = status.value
    if preferred_language is not None:
        query["preferred_language"] = preferred_language.value
    if search and search.strip():
        escaped = re.escape(search.strip())
        regex = {"$regex": escaped, "$options": "i"}
        query["$or"] = [
            {"complaint_id": regex},
            {"location": regex},
            {"landmark": regex},
            {"description": regex},
            {"citizen_name": regex},
        ]

    complaints = db[COMPLAINTS_COLLECTION]
    try:
        total = await complaints.count_documents(query)
        skip = (page - 1) * page_size
        cursor = complaints.find(query).sort("created_at", DESCENDING).skip(skip).limit(page_size)
        docs = await cursor.to_list(length=page_size)
    except PyMongoError as exc:
        logger.error("MongoDB error in list_complaints: %s", type(exc).__name__)
        raise DatabaseUnavailableError("Database error while listing complaints") from exc

    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return ComplaintListResponse(
        items=[ComplaintResponse.from_document(doc) for doc in docs],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


async def update_complaint_status(
    db: AsyncDatabase[dict[str, Any]],
    complaint_id: str,
    status: ComplaintStatus,
) -> ComplaintResponse:
    """Update the workflow status of an existing complaint."""
    normalized = complaint_id.strip().upper()
    if not COMPLAINT_ID_PATTERN.match(normalized):
        raise ComplaintNotFoundError(normalized)

    try:
        updated_doc = await db[COMPLAINTS_COLLECTION].find_one_and_update(
            {"complaint_id": normalized},
            {
                "$set": {
                    "status": status.value,
                    "updated_at": datetime.now(UTC),
                }
            },
            return_document=ReturnDocument.AFTER,
        )
    except PyMongoError as exc:
        logger.error("MongoDB error in update_complaint_status: %s", type(exc).__name__)
        raise DatabaseUnavailableError("Database error while updating complaint") from exc

    if updated_doc is None:
        raise ComplaintNotFoundError(normalized)
    return ComplaintResponse.from_document(updated_doc)
