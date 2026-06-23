from datetime import datetime, timezone, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetime_utils import ensure_aware_utc, to_local
from app.models.access_event import AccessEvent
from app.models.attendance_record import AttendanceRecord
from app.schemas.access_event import EventDTO
from app.services.access_event_service import ingest_event


class TestEnsureAwareUtc:
    def test_naive_dt_treated_as_utc(self):
        dt = datetime(2026, 6, 8, 5, 5, 0)
        result = ensure_aware_utc(dt)
        assert result.tzinfo is not None
        assert result.tzinfo == timezone.utc
        assert result.hour == 5

    def test_aware_positive_offset_converted_to_utc(self):
        tz_plus3 = timezone(timedelta(hours=3))
        dt = datetime(2026, 6, 8, 8, 5, 0, tzinfo=tz_plus3)
        result = ensure_aware_utc(dt)
        assert result.tzinfo == timezone.utc
        assert result.hour == 5
        assert result.minute == 5

    def test_aware_negative_offset_converted_to_utc(self):
        tz_minus5 = timezone(timedelta(hours=-5))
        dt = datetime(2026, 6, 8, 3, 0, 0, tzinfo=tz_minus5)
        result = ensure_aware_utc(dt)
        assert result.tzinfo == timezone.utc
        assert result.hour == 8

    def test_already_utc_stays_utc(self):
        dt = datetime(2026, 6, 8, 5, 5, 0, tzinfo=timezone.utc)
        result = ensure_aware_utc(dt)
        assert result.tzinfo == timezone.utc
        assert result == dt


class TestToLocal:
    def test_utc_to_riyadh(self):
        utc_dt = datetime(2026, 6, 8, 5, 5, 0, tzinfo=timezone.utc)
        local = to_local(utc_dt, "Asia/Riyadh")
        assert local.hour == 8
        assert local.minute == 5

    def test_naive_dt_treated_as_utc_then_converted(self):
        naive = datetime(2026, 6, 8, 5, 5, 0)
        local = to_local(naive, "Asia/Riyadh")
        assert local.hour == 8

    def test_cross_midnight(self):
        utc_dt = datetime(2026, 6, 8, 21, 0, 0, tzinfo=timezone.utc)
        local = to_local(utc_dt, "Asia/Riyadh")
        assert local.day == 9


class TestIngestNormalizesToUtc:
    """Verify ingest_event normalizes +03:00 timestamps to UTC before storing."""

    async def test_plus_three_stored_as_utc(self, db: AsyncSession, sample_employee):
        event = EventDTO(
            employee_number="EMP001",
            event_type="entry",
            method="face",
            timestamp="2026-06-08T08:05:00+03:00",
            device_serial="SN001",
            event_id="test:store:1",
        )
        result = await ingest_event(db, event)
        assert result is not None

        stored = result.timestamp
        stored_tz = stored.tzinfo
        if stored_tz is None:
            stored_utc = stored.replace(tzinfo=timezone.utc)
        else:
            stored_utc = stored
        assert stored_utc.hour == 5
        assert stored_utc.minute == 5


class TestDbRoundTripAfterIngest:
    """Full pipeline: ingest → store → read → attendance decision.
    All timestamps are UTC-normalized by ingest_event, so SQLite's
    tzinfo-dropping is harmless — naive values are correctly treated as UTC.
    """

    async def _simulate_entry(self, db: AsyncSession, iso_timestamp: str, event_id: str, sample_employee) -> None:
        event = EventDTO(
            employee_number="EMP001",
            event_type="entry",
            method="face",
            timestamp=iso_timestamp,
            device_serial="SN001",
            event_id=event_id,
        )
        await ingest_event(db, event)

    async def test_eight_five_plus_three_is_present(self, db: AsyncSession, sample_employee):
        from app.services.attendance_service import process_event_for_attendance

        event = EventDTO(
            employee_number="EMP001",
            event_type="entry",
            method="face",
            timestamp="2026-06-08T08:05:00+03:00",
            device_serial="SN001",
            event_id="test:tzfix:on_time",
        )
        ingested = await ingest_event(db, event)
        record = await process_event_for_attendance(db, ingested)
        assert record is not None
        assert record.attendance_status == "PRESENT", (
            f"08:05+03:00 should be PRESENT but got {record.attendance_status}"
        )

    async def test_nine_twenty_plus_three_is_late(self, db: AsyncSession, sample_employee):
        from app.services.attendance_service import process_event_for_attendance

        event = EventDTO(
            employee_number="EMP001",
            event_type="entry",
            method="face",
            timestamp="2026-06-08T09:20:00+03:00",
            device_serial="SN001",
            event_id="test:tzfix:late",
        )
        ingested = await ingest_event(db, event)
        record = await process_event_for_attendance(db, ingested)
        assert record is not None
        assert record.attendance_status == "LATE", (
            f"09:20+03:00 should be LATE but got {record.attendance_status}"
        )

    async def test_naive_db_dt_treated_as_utc(self, db: AsyncSession, sample_employee):
        from app.services.attendance_service import process_event_for_attendance

        event = EventDTO(
            employee_number="EMP001",
            event_type="entry",
            method="face",
            timestamp="2026-06-08T05:05:00",  # no tz → parsed as naive by Pydantic
            device_serial="SN001",
            event_id="test:tzfix:naive",
        )
        ingested = await ingest_event(db, event)
        record = await process_event_for_attendance(db, ingested)
        assert record is not None
        assert record.attendance_status == "PRESENT", (
            f"05:05 UTC (naive input) should be PRESENT "
            f"(08:05 Riyadh < 09:00) but got {record.attendance_status}"
        )

    async def test_cross_midnight_threshold(self, db: AsyncSession, sample_employee):
        from app.services.attendance_service import process_event_for_attendance

        event = EventDTO(
            employee_number="EMP001",
            event_type="entry",
            method="face",
            timestamp="2026-06-09T02:00:00+00:00",  # 05:00 Riyadh → before threshold
            device_serial="SN001",
            event_id="test:tzfix:cross",
        )
        ingested = await ingest_event(db, event)
        record = await process_event_for_attendance(db, ingested)
        assert record is not None
        assert record.attendance_date == ingested.timestamp.date() - timedelta(days=1), (
            f"02:00 UTC (05:00 Riyadh) should map to previous day "
            f"but got {record.attendance_date}"
        )
