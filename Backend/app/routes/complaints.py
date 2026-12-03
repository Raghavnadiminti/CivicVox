from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.schemas.complaint import (
    ComplaintCreate,
    ComplaintListResponse,
    ComplaintResponse,
    ComplaintStatusUpdate,
    ErrorResponse,
    normalize_category,
    normalize_language,
    normalize_status,
)
from app.services import complaint_service
from app.services.complaint_service import (
    ComplaintNotFoundError,
    DatabaseUnavailableError,
    DuplicateComplaintError,
)

router = APIRouter(prefix="/api/v1/complaints", tags=["complaints"])


@router.post(
    "",
    response_model=ComplaintResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {"model": ComplaintResponse, "description": "Idempotent replay of existing complaint"},
        409: {"model": ErrorResponse, "description": "Duplicate complaint detected"},
        503: {"model": ErrorResponse, "description": "Database unavailable"},
    },
)
async def create_complaint(
    payload: ComplaintCreate,
    response: Response,
    db: AsyncDatabase[dict[str, Any]] = Depends(get_db),
    settings: Settings = Depends(get_settings),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", max_length=128),
) -> ComplaintResponse:
    """Register a new municipal complaint."""
    try:
        complaint, is_replay = await complaint_service.register_complaint(
            db,
            payload,
            idempotency_key=idempotency_key,
            duplicate_window_seconds=settings.duplicate_window_seconds,
        )
    except DuplicateComplaintError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": "duplicate_complaint",
                "detail": str(exc),
                "existing_complaint_id": exc.existing_complaint_id,
            },
        ) from exc
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": "database_unavailable", "detail": str(exc)},
        ) from exc

    if is_replay:
        response.status_code = status.HTTP_200_OK
        response.headers["X-Idempotent-Replay"] = "true"
    return complaint


@router.get(
    "/{complaint_id}",
    response_model=ComplaintResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Complaint not found"},
        503: {"model": ErrorResponse, "description": "Database unavailable"},
    },
)
async def get_complaint(
    complaint_id: str,
    db: AsyncDatabase[dict[str, Any]] = Depends(get_db),
) -> ComplaintResponse:
    """Check the status and details of a complaint by ID."""
    try:
        return await complaint_service.get_complaint_by_id(db, complaint_id)
    except ComplaintNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "complaint_not_found", "detail": str(exc)},
        ) from exc
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": "database_unavailable", "detail": str(exc)},
        ) from exc


@router.get(
    "",
    response_model=ComplaintListResponse,
    responses={
        422: {"description": "Invalid filter parameters"},
        503: {"model": ErrorResponse, "description": "Database unavailable"},
    },
)
async def list_complaints(
    db: AsyncDatabase[dict[str, Any]] = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    category: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    preferred_language: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=120),
) -> ComplaintListResponse:
    """List complaints with pagination and optional category/status/language/search filters."""
    try:
        parsed_category = normalize_category(category) if category is not None else None
        parsed_status = normalize_status(status_filter) if status_filter is not None else None
        parsed_language = (
            normalize_language(preferred_language) if preferred_language is not None else None
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"error": "invalid_filter", "detail": str(exc)},
        ) from exc

    try:
        return await complaint_service.list_complaints(
            db,
            page=page,
            page_size=page_size,
            category=parsed_category,
            status=parsed_status,
            preferred_language=parsed_language,
            search=search,
        )
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": "database_unavailable", "detail": str(exc)},
        ) from exc


@router.patch(
    "/{complaint_id}",
    response_model=ComplaintResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Complaint not found"},
        503: {"model": ErrorResponse, "description": "Database unavailable"},
    },
)
async def update_complaint_status(
    complaint_id: str,
    payload: ComplaintStatusUpdate,
    db: AsyncDatabase[dict[str, Any]] = Depends(get_db),
) -> ComplaintResponse:
    """Update the workflow status of a complaint."""
    try:
        return await complaint_service.update_complaint_status(db, complaint_id, payload.status)
    except ComplaintNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "complaint_not_found", "detail": str(exc)},
        ) from exc
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": "database_unavailable", "detail": str(exc)},
        ) from exc
