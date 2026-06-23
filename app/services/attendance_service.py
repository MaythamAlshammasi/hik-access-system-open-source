from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.datetime_utils import ensure_aware_utc, to_local
from app.models.access_event import AccessEvent
from app.models.attendance_record import AttendanceRecord
from app.models.employee import Employee


def _late_threshold() -> timedelta:
    return timedelta(hours=settings.late_threshold_hour, minutes=settings.late_threshold_minute)


def _compute_attendance_day(event_ts: datetime) -> date:
    local_ts = to_local(event_ts)
    if local_ts.hour < settings.cross_midnight_threshold_hour:
        return local_ts.date() - timedelta(days=1)
    return local_ts.date()


def _check_late(first_entry: datetime, attendance_day: date) -> bool:
    fe = ensure_aware_utc(first_entry)
    fe_local = to_local(fe)
    start_of_day = datetime.combine(attendance_day, datetime.min.time()).replace(tzinfo=fe_local.tzinfo)
    return (fe_local - start_of_day) > _late_threshold()


async def process_event_for_attendance(db: AsyncSession, access_event: AccessEvent) -> AttendanceRecord | None:
    emp = await db.get(Employee, access_event.employee_id)
    if emp is None or not emp.attendance_tracking or emp.status != "active":
        return None

    event_ts = ensure_aware_utc(access_event.timestamp)
    attendance_day = _compute_attendance_day(event_ts)

    result = await db.execute(
        select(AttendanceRecord).where(
            AttendanceRecord.employee_id == emp.id,
            AttendanceRecord.attendance_date == attendance_day,
        )
    )
    record = result.scalar_one_or_none()

    if record is None:
        record = AttendanceRecord(
            employee_id=emp.id,
            attendance_date=attendance_day,
            first_entry=event_ts,
            last_exit=event_ts,
            attendance_status="PRESENT" if not _check_late(event_ts, attendance_day) else "LATE",
        )
        db.add(record)
    else:
        fe = ensure_aware_utc(record.first_entry) if record.first_entry else None
        le = ensure_aware_utc(record.last_exit) if record.last_exit else None

        if fe is None or event_ts < fe:
            record.first_entry = event_ts
        if le is None or event_ts > le:
            record.last_exit = event_ts

        rfe = ensure_aware_utc(record.first_entry) if record.first_entry else None
        rle = ensure_aware_utc(record.last_exit) if record.last_exit else None
        if rfe is not None and rle is not None:
            delta = rle - rfe
            record.total_hours = round(delta.total_seconds() / 3600, 2)

        if record.first_entry is not None:
            record.attendance_status = "LATE" if _check_late(record.first_entry, attendance_day) else "PRESENT"

    await db.flush()
    await db.refresh(record)
    return record


async def get_attendance_for_date(
    db: AsyncSession,
    day: date,
    department: str | None = None,
) -> list[AttendanceRecord]:
    query = (
        select(AttendanceRecord)
        .where(AttendanceRecord.attendance_date == day)
        .order_by(AttendanceRecord.id)
    )
    result = await db.execute(query)
    records = list(result.scalars().all())

    if department:
        emp_ids_result = await db.execute(
            select(Employee.id).where(Employee.department == department)
        )
        dept_ids = {r[0] for r in emp_ids_result.all()}
        records = [r for r in records if r.employee_id in dept_ids]

    return records


async def get_attendance_for_employee(
    db: AsyncSession,
    employee_id: int,
    start_date: date,
    end_date: date,
) -> list[AttendanceRecord]:
    result = await db.execute(
        select(AttendanceRecord)
        .where(
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.attendance_date >= start_date,
            AttendanceRecord.attendance_date <= end_date,
        )
        .order_by(AttendanceRecord.attendance_date)
    )
    return list(result.scalars().all())


async def generate_daily_records(db: AsyncSession, day: date) -> None:
    employees = await db.execute(
        select(Employee).where(
            Employee.status == "active",
            Employee.attendance_tracking.is_(True),
        )
    )
    for emp in employees.scalars().all():
        existing = await db.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.employee_id == emp.id,
                AttendanceRecord.attendance_date == day,
            )
        )
        if existing.scalar_one_or_none() is None:
            record = AttendanceRecord(
                employee_id=emp.id,
                attendance_date=day,
                attendance_status="ABSENT",
            )
            db.add(record)
    await db.flush()
