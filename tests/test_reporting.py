from datetime import date, datetime, timezone

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.access_event import AccessEvent
from app.models.attendance_record import AttendanceRecord
from app.services.reporting_service import daily_report, late_arrivals


class TestReportingService:
    async def test_daily_report_empty(self, db: AsyncSession):
        records = await daily_report(db, date.today())
        assert isinstance(records, list)

    async def test_late_arrivals(self, db: AsyncSession, sample_employee):
        from datetime import timedelta
        day = date.today()
        late_ts = datetime.combine(day, datetime.min.time()).replace(tzinfo=timezone.utc) + timedelta(hours=10)
        record = AttendanceRecord(
            employee_id=sample_employee.id,
            attendance_date=day,
            first_entry=late_ts,
            last_exit=late_ts,
            attendance_status="LATE",
        )
        db.add(record)
        await db.flush()

        results = await late_arrivals(db, day, day)
        assert len(results) == 1
        assert results[0]["employee_number"] == "EMP001"
