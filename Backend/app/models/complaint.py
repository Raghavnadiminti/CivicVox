from __future__ import annotations

from enum import StrEnum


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
        "street light": ComplaintCategory.STREETLIGHTS,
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
