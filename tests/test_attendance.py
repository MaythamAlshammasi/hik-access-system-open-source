from datetime import date, datetime, timezone, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.access_event import AccessEvent
from app.models.attendance_record import AttendanceRecord
from app.services.attendance_service import process_event_for_attendance, get_attendance_for_date


class TestAttendanceService:
    async def test_process_entry_event(self, db: AsyncSession, sample_employee):
        now = datetime.now(timezone.utc)
        event = AccessEvent(
            event_id="test:001",
            employee_id=sample_employee.id,
            event_type="entry",
            timestamp=now,
        )
        db.add(event)
        await db.flush()

        record = await process_event_for_attendance(db, event)
        assert record is not None
        assert record.employee_id == sample_employee.id
        assert record.attendance_status in ("PRESENT", "LATE")

    async def test_process_multiple_events_updates_hours(self, db: AsyncSession, sample_employee):
        day = date.today()
        entry_ts = datetime.combine(day, datetime.min.time()).replace(tzinfo=timezone.utc) + timedelta(hours=8)
        exit_ts = datetime.combine(day, datetime.min.time()).replace(tzinfo=timezone.utc) + timedelta(hours=17)

        entry_event = AccessEvent(event_id="test:entry", employee_id=sample_employee.id, event_type="entry", timestamp=entry_ts)
        exit_event = AccessEvent(event_id="test:exit", employee_id=sample_employee.id, event_type="exit", timestamp=exit_ts)
        db.add_all([entry_event, exit_event])
        await db.flush()

        await process_event_for_attendance(db, entry_event)
        record = await process_event_for_attendance(db, exit_event)

        assert record is not None
        assert record.total_hours is not None
        assert float(record.total_hours) == pytest.approx(9.0, rel=0.1)

    async def test_event_with_naive_timestamp_is_handled(self, db: AsyncSession, sample_employee):
        from datetime import datetime as dt_no_tz
        naive = dt_no_tz(2026, 6, 1, 8, 0, 0)
        event = AccessEvent(event_id="test:naive", employee_id=sample_employee.id, event_type="entry", timestamp=naive)
        db.add(event)
        await db.flush()
        record = await process_event_for_attendance(db, event)
        assert record is not None

    async def test_get_attendance_for_date_empty(self, db: AsyncSession):
        records = await get_attendance_for_date(db, date.today())
        assert isinstance(records, list)
