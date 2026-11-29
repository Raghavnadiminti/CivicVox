from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.models.complaint import Base
from app.schemas.complaint import ComplaintCreate
from app.services import complaint_service
from app.services.complaint_service import DuplicateComplaintError


@pytest.fixture
async def session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db:
        yield db
    await engine.dispose()


@pytest.mark.asyncio
async def test_register_check_and_list(session):
    payload = ComplaintCreate(
        category="Garbage",
        description="Garbage has not been collected for three days",
        location="Ward 12, Gachibowli",
        landmark="Near Community Hall",
        citizen_name="Ravi",
        citizen_phone="+91 98765 43210",
        preferred_language="en",
    )

    registered, replay = await complaint_service.register_complaint(session, payload)
    assert replay is False
    assert registered.complaint_id.startswith("MUN-")

    checked = await complaint_service.get_complaint_by_id(session, registered.complaint_id)
    assert checked.status.value == "Registered"

    listed = await complaint_service.list_complaints(session, page=1, page_size=20)
    assert listed.total == 1
    assert listed.items[0].location == "Ward 12, Gachibowli"


@pytest.mark.asyncio
async def test_idempotency_replay(session):
    payload = ComplaintCreate(
        category="Road damage",
        description="Large pothole blocking the lane",
        location="Madhapur",
        landmark="Beside metro station",
        preferred_language="Telugu-English",
    )

    first, replay1 = await complaint_service.register_complaint(
        session, payload, idempotency_key="voice-session-123"
    )
    second, replay2 = await complaint_service.register_complaint(
        session, payload, idempotency_key="voice-session-123"
    )
    assert replay1 is False
    assert replay2 is True
    assert first.complaint_id == second.complaint_id


@pytest.mark.asyncio
async def test_duplicate_submission_is_blocked(session):
    payload = ComplaintCreate(
        category="Water supply",
        description="No drinking water since this morning",
        location="Kukatpally",
        landmark="Near bus stop",
        preferred_language="Hindi",
    )

    await complaint_service.register_complaint(session, payload)
    with pytest.raises(DuplicateComplaintError):
        await complaint_service.register_complaint(session, payload)


def test_payload_validation():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        ComplaintCreate(
            category="Not a real category",
            description="bad",
            location="x",
            landmark="y",
        )
