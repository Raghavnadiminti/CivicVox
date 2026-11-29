from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ComplaintCategory(StrEnum):
    """Supported municipal complaint categories."""

    GARBAGE_COLLECTION = "Garbage collection"
    ROAD_DAMAGE = "Road damage"
    DRAINAGE = "Drainage"
    WATER_SUPPLY = "Water supply"
    STREETLIGHTS = "Streetlights"
    PUBLIC_SANITATION = "Public sanitation"
    OTHER = "Other"


class ComplaintStatus(StrEnum):
    """Lifecycle statuses for a municipal complaint."""

    REGISTERED = "Registered"
    ASSIGNED = "Assigned"
    IN_PROGRESS = "In Progress"
    RESOLVED = "Resolved"
    REJECTED = "Rejected"


class PreferredLanguage(StrEnum):
    """Supported citizen conversation languages."""

    ENGLISH = "English"
    TELUGU = "Telugu"
    HINDI = "Hindi"
    TELUGU_ENGLISH = "Telugu-English"


CATEGORY_ALIASES: dict[str, ComplaintCategory] = {
    item.value.lower(): item for item in ComplaintCategory
}
CATEGORY_ALIASES.update(
    {
        "garbage": ComplaintCategory.GARBAGE_COLLECTION,
        "waste": ComplaintCategory.GARBAGE_COLLECTION,
        "trash": ComplaintCategory.GARBAGE_COLLECTION,
        "road": ComplaintCategory.ROAD_DAMAGE,
        "pothole": ComplaintCategory.ROAD_DAMAGE,
        "potholes": ComplaintCategory.ROAD_DAMAGE,
        "drain": ComplaintCategory.DRAINAGE,
        "sewage": ComplaintCategory.DRAINAGE,
        "water": ComplaintCategory.WATER_SUPPLY,
        "streetlight": ComplaintCategory.STREETLIGHTS,
        "street lights": ComplaintCategory.STREETLIGHTS,
        "sanitation": ComplaintCategory.PUBLIC_SANITATION,
        "toilets": ComplaintCategory.PUBLIC_SANITATION,
    }
)

STATUS_ALIASES: dict[str, ComplaintStatus] = {item.value.lower(): item for item in ComplaintStatus}
STATUS_ALIASES.update(
    {
        "in_progress": ComplaintStatus.IN_PROGRESS,
        "inprogress": ComplaintStatus.IN_PROGRESS,
    }
)

LANGUAGE_ALIASES: dict[str, PreferredLanguage] = {
    item.value.lower(): item for item in PreferredLanguage
}
LANGUAGE_ALIASES.update(
    {
        "en": PreferredLanguage.ENGLISH,
        "eng": PreferredLanguage.ENGLISH,
        "te": PreferredLanguage.TELUGU,
        "tel": PreferredLanguage.TELUGU,
        "hi": PreferredLanguage.HINDI,
        "hin": PreferredLanguage.HINDI,
        "te-en": PreferredLanguage.TELUGU_ENGLISH,
        "en-te": PreferredLanguage.TELUGU_ENGLISH,
        "tenglish": PreferredLanguage.TELUGU_ENGLISH,
        "telugu english": PreferredLanguage.TELUGU_ENGLISH,
        "telugu and english": PreferredLanguage.TELUGU_ENGLISH,
    }
)


class Complaint(Base):
    __tablename__ = "complaints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    complaint_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[str] = mapped_column(String(300), nullable=False)
    landmark: Mapped[str] = mapped_column(String(300), nullable=False)
    citizen_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    citizen_phone: Mapped[str | None] = mapped_column(String(25), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ComplaintStatus.REGISTERED.value, index=True
    )
    dedup_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )


class ComplaintSequence(Base):
    __tablename__ = "complaint_sequences"

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
