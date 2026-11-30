from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.complaint import (
    CATEGORY_ALIASES,
    LANGUAGE_ALIASES,
    STATUS_ALIASES,
    ComplaintCategory,
    ComplaintStatus,
    PreferredLanguage,
)

COMPLAINT_ID_PATTERN = re.compile(r"^MUN-\d{4}-\d{6,}$")
_PHONE_ALLOWED_CHARS = re.compile(r"^[\d+\-\s()]+$")


def _clean_required_text(value: object, field_name: str, min_len: int, max_len: int) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string")
    cleaned = " ".join(value.split())
    if len(cleaned) < min_len:
        raise ValueError(f"{field_name} must be at least {min_len} characters")
    if len(cleaned) > max_len:
        raise ValueError(f"{field_name} must be at most {max_len} characters")
    return cleaned


def _clean_optional_text(value: object, max_len: int) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Value must be a string")
    cleaned = " ".join(value.split())
    if not cleaned:
        return None
    if len(cleaned) > max_len:
        raise ValueError(f"Value must be at most {max_len} characters")
    return cleaned


def normalize_category(value: object) -> ComplaintCategory:
    """Normalize category strings case-insensitively and via known aliases."""
    if isinstance(value, ComplaintCategory):
        return value
    if isinstance(value, str):
        key = " ".join(value.split()).lower()
        if key in CATEGORY_ALIASES:
            return CATEGORY_ALIASES[key]
    allowed = ", ".join(c.value for c in ComplaintCategory)
    raise ValueError(f"Invalid category. Allowed values: {allowed}")


def normalize_status(value: object) -> ComplaintStatus:
    """Normalize complaint status strings case-insensitively."""
    if isinstance(value, ComplaintStatus):
        return value
    if isinstance(value, str):
        key = " ".join(value.split()).lower()
        if key in STATUS_ALIASES:
            return STATUS_ALIASES[key]
    allowed = ", ".join(s.value for s in ComplaintStatus)
    raise ValueError(f"Invalid status. Allowed values: {allowed}")


def normalize_language(value: object) -> PreferredLanguage:
    """Normalize preferred language strings and codes (en/te/hi/te-en)."""
    if isinstance(value, PreferredLanguage):
        return value
    if isinstance(value, str):
        key = " ".join(value.split()).lower()
        if key in LANGUAGE_ALIASES:
            return LANGUAGE_ALIASES[key]
    allowed = ", ".join(lang.value for lang in PreferredLanguage)
    raise ValueError(f"Invalid preferred_language. Allowed values: {allowed}")


class ComplaintCreate(BaseModel):
    """Payload to register a new municipal complaint."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    category: ComplaintCategory
    description: str = Field(..., min_length=5, max_length=2000)
    location: str = Field(..., min_length=2, max_length=300)
    landmark: str = Field(..., min_length=2, max_length=300)
    citizen_name: str | None = Field(default=None, max_length=120)
    citizen_phone: str | None = Field(default=None, max_length=25)
    preferred_language: PreferredLanguage = Field(default=PreferredLanguage.ENGLISH)
    idempotency_key: str | None = Field(default=None, max_length=128)

    @field_validator("category", mode="before")
    @classmethod
    def _validate_category(cls, value: object) -> ComplaintCategory:
        return normalize_category(value)

    @field_validator("description")
    @classmethod
    def _validate_description(cls, value: str) -> str:
        return _clean_required_text(value, "description", 5, 2000)

    @field_validator("location")
    @classmethod
    def _validate_location(cls, value: str) -> str:
        return _clean_required_text(value, "location", 2, 300)

    @field_validator("landmark")
    @classmethod
    def _validate_landmark(cls, value: str) -> str:
        return _clean_required_text(value, "landmark", 2, 300)

    @field_validator("citizen_name", mode="before")
    @classmethod
    def _validate_citizen_name(cls, value: object) -> str | None:
        return _clean_optional_text(value, 120)

    @field_validator("citizen_phone", mode="before")
    @classmethod
    def _validate_citizen_phone(cls, value: object) -> str | None:
        cleaned = _clean_optional_text(value, 25)
        if cleaned is None:
            return None
        if not _PHONE_ALLOWED_CHARS.match(cleaned):
            raise ValueError("citizen_phone may only contain digits, +, -, spaces, and parentheses")
        digits = re.sub(r"\D", "", cleaned)
        if len(digits) < 7 or len(digits) > 15:
            raise ValueError("citizen_phone must contain between 7 and 15 digits")
        return cleaned

    @field_validator("preferred_language", mode="before")
    @classmethod
    def _validate_language(cls, value: object) -> PreferredLanguage:
        if value is None or (isinstance(value, str) and not value.strip()):
            return PreferredLanguage.ENGLISH
        return normalize_language(value)

    @field_validator("idempotency_key", mode="before")
    @classmethod
    def _validate_idempotency_key(cls, value: object) -> str | None:
        return _clean_optional_text(value, 128)


class ComplaintResponse(BaseModel):
    """Canonical representation of a municipal complaint returned by the API."""

    complaint_id: str
    category: ComplaintCategory
    description: str
    location: str
    landmark: str
    citizen_name: str | None = None
    citizen_phone: str | None = None
    preferred_language: PreferredLanguage
    status: ComplaintStatus
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_document(cls, doc: dict[str, Any]) -> ComplaintResponse:
        """Convert a MongoDB complaint document into a validated response model."""
        return cls(
            complaint_id=doc["complaint_id"],
            category=ComplaintCategory(doc["category"]),
            description=doc["description"],
            location=doc["location"],
            landmark=doc["landmark"],
            citizen_name=doc.get("citizen_name"),
            citizen_phone=doc.get("citizen_phone"),
            preferred_language=PreferredLanguage(doc["preferred_language"]),
            status=ComplaintStatus(doc["status"]),
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
        )


class ComplaintListResponse(BaseModel):
    """Paginated list of municipal complaints."""

    items: list[ComplaintResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class HealthResponse(BaseModel):
    """Service and database health status."""

    status: Literal["ok", "degraded"]
    service: str
    version: str
    database: Literal["connected", "disconnected"]
    timestamp: datetime


class ErrorResponse(BaseModel):
    """Consistent JSON error envelope."""

    error: str
    detail: str
    existing_complaint_id: str | None = None


class ComplaintStatusUpdate(BaseModel):
    """Payload for municipal officers to change a complaint lifecycle status."""

    status: ComplaintStatus

    @field_validator("status", mode="before")
    @classmethod
    def _validate_status(cls, value: object) -> ComplaintStatus:
        return normalize_status(value)
