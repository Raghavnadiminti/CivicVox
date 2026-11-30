from __future__ import annotations

import hashlib
import logging
import math
import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.complaint import (
    Complaint,
    ComplaintCategory,
    ComplaintSequence,
    ComplaintStatus,
    PreferredLanguage,
)
from app.schemas.complaint import (
    COMPLAINT_ID_PATTERN,
    ComplaintCreate,
    ComplaintListResponse,
    ComplaintResponse,
)

logger = logging.getLogger("backend.complaints")


class ComplaintServiceError(Exception):
    pass


class ComplaintNotFoundError(ComplaintServiceError):
    def __init__(self, complaint_id: str) -> None:
        self.complaint_id = complaint_id
        super().__init__(f"Complaint '{complaint_id}' not found")


class DuplicateComplaintError(ComplaintServiceError):
    def __init__(self, existing_complaint_id: str, message: str) -> None:
        self.existing_complaint_id = existing_complaint_id
        super().__init__(message)


class DatabaseUnavailableError(ComplaintServiceError):
    pass


def compute_dedup_hash(payload: ComplaintCreate) -> str:
    parts = [
        payload.category.value.lower(),
        " ".join(payload.location.lower().split()),
        " ".join(payload.landmark.lower().split()),
        " ".join(payload.description.lower().split()),
        re.sub(r"\D", "", payload.citizen_phone or ""),
    ]
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


def _to_response(record: Complaint) -> ComplaintResponse:
    return ComplaintResponse(
        complaint_id=record.complaint_id,
        category=ComplaintCategory(record.category),
        description=record.description,
        location=record.location,
        landmark=record.landmark,
        citizen_name=record.citizen_name,
        citizen_phone=record.citizen_phone,
        preferred_language=PreferredLanguage(record.preferred_language),
        status=ComplaintStatus(record.status),
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


async def register_complaint(
    db: AsyncSession,
    payload: ComplaintCreate,
    *,
    idempotency_key: str | None = None,
    duplicate_window_seconds: int = 300,
) -> tuple[ComplaintResponse, bool]:
    effective_key = idempotency_key or payload.idempotency_key

    try:
        if effective_key:
            existing = (
                await db.execute(
                    select(Complaint).where(Complaint.idempotency_key == effective_key)
                )
            ).scalar_one_or_none()
            if existing is not None:
                return _to_response(existing), True

        dedup_hash = compute_dedup_hash(payload)
        if duplicate_window_seconds > 0:
            cutoff = datetime.now(UTC) - timedelta(seconds=duplicate_window_seconds)
            duplicate = (
                await db.execute(
                    select(Complaint)
                    .where(
                        Complaint.dedup_hash == dedup_hash,
                        Complaint.created_at >= cutoff,
                        Complaint.status != ComplaintStatus.REJECTED.value,
                    )
                    .order_by(Complaint.created_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if duplicate is not None:
                raise DuplicateComplaintError(
                    existing_complaint_id=duplicate.complaint_id,
                    message=f"A matching complaint was already registered recently under ID {duplicate.complaint_id}.",
                )

        year = datetime.now(UTC).year
        sequence = (
            await db.execute(
                select(ComplaintSequence).where(ComplaintSequence.year == year).with_for_update()
            )
        ).scalar_one_or_none()
        if sequence is None:
            sequence = ComplaintSequence(year=year, seq=1)
            db.add(sequence)
        else:
            sequence.seq += 1
        complaint_id = f"MUN-{year}-{sequence.seq:06d}"

        now = datetime.now(UTC)
        record = Complaint(
            complaint_id=complaint_id,
            category=payload.category.value,
            description=payload.description,
            location=payload.location,
            landmark=payload.landmark,
            citizen_name=payload.citizen_name,
            citizen_phone=payload.citizen_phone,
            preferred_language=payload.preferred_language.value,
            status=ComplaintStatus.REGISTERED.value,
            dedup_hash=dedup_hash,
            idempotency_key=effective_key,
            created_at=now,
            updated_at=now,
        )
        db.add(record)
        await db.commit()
        await db.refresh(record)
        logger.info(
            "Registered complaint_id=%s category=%s language=%s",
            complaint_id,
            payload.category.value,
            payload.preferred_language.value,
        )
        return _to_response(record), False
    except DuplicateComplaintError:
        await db.rollback()
        raise
    except IntegrityError as exc:
        await db.rollback()
        if effective_key:
            existing = (
                await db.execute(
                    select(Complaint).where(Complaint.idempotency_key == effective_key)
                )
            ).scalar_one_or_none()
            if existing is not None:
                return _to_response(existing), True
        logger.error("Database integrity error while registering complaint: %s", type(exc).__name__)
        raise DatabaseUnavailableError(
            "Database integrity error while registering complaint"
        ) from exc
    except DBAPIError as exc:
        await db.rollback()
        logger.error("Database error while registering complaint: %s", type(exc).__name__)
        raise DatabaseUnavailableError("Database error while registering complaint") from exc


async def get_complaint_by_id(db: AsyncSession, complaint_id: str) -> ComplaintResponse:
    normalized = complaint_id.strip().upper()
    if not COMPLAINT_ID_PATTERN.match(normalized):
        raise ComplaintNotFoundError(normalized)

    try:
        record = (
            await db.execute(select(Complaint).where(Complaint.complaint_id == normalized))
        ).scalar_one_or_none()
    except DBAPIError as exc:
        logger.error("Database error while retrieving complaint: %s", type(exc).__name__)
        raise DatabaseUnavailableError("Database error while retrieving complaint") from exc

    if record is None:
        raise ComplaintNotFoundError(normalized)
    return _to_response(record)


async def list_complaints(
    db: AsyncSession,
    *,
    page: int = 1,
    page_size: int = 20,
    category: ComplaintCategory | None = None,
    status: ComplaintStatus | None = None,
    preferred_language: PreferredLanguage | None = None,
    search: str | None = None,
) -> ComplaintListResponse:
    query = select(Complaint)
    count_query = select(func.count()).select_from(Complaint)

    filters = []
    if category is not None:
        filters.append(Complaint.category == category.value)
    if status is not None:
        filters.append(Complaint.status == status.value)
    if preferred_language is not None:
        filters.append(Complaint.preferred_language == preferred_language.value)
    if search and search.strip():
        escaped = f"%{search.strip()}%"
        filters.append(
            Complaint.complaint_id.ilike(escaped)
            | Complaint.location.ilike(escaped)
            | Complaint.landmark.ilike(escaped)
            | Complaint.description.ilike(escaped)
            | Complaint.citizen_name.ilike(escaped)
        )

    if filters:
        query = query.where(*filters)
        count_query = count_query.where(*filters)

    try:
        total = int((await db.execute(count_query)).scalar_one())
        result = await db.execute(
            query.order_by(Complaint.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        records = result.scalars().all()
    except DBAPIError as exc:
        logger.error("Database error while listing complaints: %s", type(exc).__name__)
        raise DatabaseUnavailableError("Database error while listing complaints") from exc

    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return ComplaintListResponse(
        items=[_to_response(record) for record in records],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


async def update_complaint_status(
    db: AsyncSession,
    complaint_id: str,
    status: ComplaintStatus,
) -> ComplaintResponse:
    normalized = complaint_id.strip().upper()
    if not COMPLAINT_ID_PATTERN.match(normalized):
        raise ComplaintNotFoundError(normalized)

    try:
        record = (
            await db.execute(select(Complaint).where(Complaint.complaint_id == normalized))
        ).scalar_one_or_none()
        if record is None:
            raise ComplaintNotFoundError(normalized)

        record.status = status.value
        record.updated_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(record)
        return _to_response(record)
    except ComplaintNotFoundError:
        await db.rollback()
        raise
    except DBAPIError as exc:
        await db.rollback()
        logger.error("Database error while updating complaint: %s", type(exc).__name__)
        raise DatabaseUnavailableError("Database error while updating complaint") from exc
