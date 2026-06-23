import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.access_event import EventDTO
from app.services.access_event_service import ingest_event, get_events


class TestAccessEventService:
    async def test_ingest_event(self, db: AsyncSession, sample_employee):
        event = EventDTO(
            employee_number="EMP001",
            event_type="entry",
            method="face",
            timestamp="2026-06-01T08:00:00Z",
            device_serial="SN001",
            event_id="evt:001",
        )
        result = await ingest_event(db, event)
        assert result is not None
        assert result.event_id == "evt:001"

    async def test_duplicate_event_rejected(self, db: AsyncSession, sample_employee):
        event = EventDTO(
            employee_number="EMP001",
            event_type="entry",
            method="card",
            timestamp="2026-06-01T09:00:00Z",
            device_serial="SN001",
            event_id="evt:dup",
        )
        first = await ingest_event(db, event)
        assert first is not None

        second = await ingest_event(db, event)
        assert second is None

    async def test_unknown_employee(self, db: AsyncSession):
        event = EventDTO(
            employee_number="UNKNOWN",
            event_type="entry",
            method="face",
            timestamp="2026-06-01T08:00:00Z",
            device_serial="SN001",
            event_id="evt:unknown",
        )
        result = await ingest_event(db, event)
        assert result is None

    async def test_get_events(self, db: AsyncSession, sample_employee):
        event = EventDTO(
            employee_number="EMP001",
            event_type="exit",
            method="face",
            timestamp="2026-06-01T17:00:00Z",
            device_serial="SN001",
            event_id="evt:listtest",
        )
        await ingest_event(db, event)
        events = await get_events(db)
        assert len(events) >= 1
