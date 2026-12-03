from __future__ import annotations

import os
import uuid

import pytest
from pymongo import AsyncMongoClient

from app.core.database import COMPLAINTS_COLLECTION, COUNTERS_COLLECTION
from app.models.complaint import ComplaintStatus
from app.schemas.complaint import ComplaintCreate
from app.services import complaint_service
from app.services.complaint_service import ComplaintNotFoundError, DuplicateComplaintError

TEST_MONGODB_URL = os.getenv("MONGODB_TEST_URL", "mongodb://localhost:27017")


@pytest.fixture
async def db():
    client = AsyncMongoClient(TEST_MONGODB_URL, serverSelectionTimeoutMS=5000)
    db_name = f"municipal_complaints_test_{uuid.uuid4().hex[:8]}"
    database = client[db_name]
    try:
        await client.admin.command("ping")
    except Exception:
        await client.close()
        pytest.skip("Local MongoDB is not available for integration tests")

    await database[COMPLAINTS_COLLECTION].create_index("complaint_id", unique=True)
    await database[COMPLAINTS_COLLECTION].create_index(
        "idempotency_key",
        unique=True,
        partialFilterExpression={"idempotency_key": {"$type": "string"}},
    )
    try:
        yield database
    finally:
        await database[COMPLAINTS_COLLECTION].drop()
        await database[COUNTERS_COLLECTION].drop()
        await client.drop_database(db_name)
        await client.close()


@pytest.mark.asyncio
async def test_register_check_list_and_update(db):
    payload = ComplaintCreate(
        category="Garbage",
        description="Garbage has not been collected for three days",
        location="Ward 12, Gachibowli",
        landmark="Near Community Hall",
        citizen_name="Ravi",
        citizen_phone="+91 98765 43210",
        preferred_language="en",
    )

    registered, replay = await complaint_service.register_complaint(db, payload)
    assert replay is False
    assert registered.complaint_id.startswith("MUN-")
    assert registered.status == ComplaintStatus.REGISTERED

    checked = await complaint_service.get_complaint_by_id(db, registered.complaint_id)
    assert checked.status == ComplaintStatus.REGISTERED

    updated = await complaint_service.update_complaint_status(
        db, registered.complaint_id, ComplaintStatus.IN_PROGRESS
    )
    assert updated.status == ComplaintStatus.IN_PROGRESS

    listed = await complaint_service.list_complaints(db, page=1, page_size=20)
    assert listed.total == 1
    assert listed.items[0].location == "Ward 12, Gachibowli"
    assert listed.items[0].status == ComplaintStatus.IN_PROGRESS


@pytest.mark.asyncio
async def test_get_unknown_complaint_raises(db):
    with pytest.raises(ComplaintNotFoundError):
        await complaint_service.get_complaint_by_id(db, "MUN-2026-999999")


@pytest.mark.asyncio
async def test_idempotency_replay(db):
    payload = ComplaintCreate(
        category="Road damage",
        description="Large pothole blocking the lane",
        location="Madhapur",
        landmark="Beside metro station",
        preferred_language="Telugu-English",
    )

    first, replay1 = await complaint_service.register_complaint(
        db, payload, idempotency_key="voice-session-123"
    )
    second, replay2 = await complaint_service.register_complaint(
        db, payload, idempotency_key="voice-session-123"
    )
    assert replay1 is False
    assert replay2 is True
    assert first.complaint_id == second.complaint_id


@pytest.mark.asyncio
async def test_duplicate_submission_is_blocked(db):
    payload = ComplaintCreate(
        category="Water supply",
        description="No drinking water since this morning",
        location="Kukatpally",
        landmark="Near bus stop",
        preferred_language="Hindi",
    )

    await complaint_service.register_complaint(db, payload)
    with pytest.raises(DuplicateComplaintError):
        await complaint_service.register_complaint(db, payload)


def test_payload_validation():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        ComplaintCreate(
            category="Not a real category",
            description="bad",
            location="x",
            landmark="y",
        )
