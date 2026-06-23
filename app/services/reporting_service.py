from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetime_utils import to_local
from app.models.access_event import AccessEvent
from app.models.attendance_record import AttendanceRecord
from app.models.employee import Employee


def _local_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return to_local(dt).strftime("%Y-%m-%d %H:%M:%S")


async def daily_report(
    db: AsyncSession,
    day: date,
    department: str | None = None,
) -> list[dict]:
    result = await db.execute(
        select(AttendanceRecord)
        .where(AttendanceRecord.attendance_date == day)
        .order_by(AttendanceRecord.id)
    )
    records = result.scalars().all()
    from app.services import batch_load_employees
    employees = await batch_load_employees(db, {r.employee_id for r in records if r.employee_id})
    out = []
    for r in records:
        emp = employees.get(r.employee_id)
        if emp is None or not emp.attendance_tracking:
            continue
        if department and emp.department != department:
            continue
        out.append({
            "employee_number": emp.employee_number,
            "full_name": emp.full_name,
            "department": emp.department,
            "first_entry": _local_iso(r.first_entry),
            "attendance_status": r.attendance_status,
        })
    return out


async def monthly_summary(
    db: AsyncSession,
    year: int,
    month: int,
    department: str | None = None,
) -> list[dict]:
    start = date(year, month, 1)
    if month == 12:
        end = date(year + 1, 1, 1)
    else:
        end = date(year, month + 1, 1)

    query = (
        select(AttendanceRecord)
        .where(
            AttendanceRecord.attendance_date >= start,
            AttendanceRecord.attendance_date < end,
        )
    )
    result = await db.execute(query)
    records = result.scalars().all()

    from app.services import batch_load_employees
    employees = await batch_load_employees(db, {r.employee_id for r in records if r.employee_id})
    summary = {}
    for r in records:
        emp = employees.get(r.employee_id)
        if emp is None or not emp.attendance_tracking:
            continue
        if department and emp.department != department:
            continue
        eid = r.employee_id
        if eid not in summary:
            summary[eid] = {
                "employee_number": emp.employee_number,
                "full_name": emp.full_name,
                "department": emp.department,
                "total_days": 0,
                "present": 0,
                "absent": 0,
                "late": 0,
                "total_hours": 0.0,
            }
        s = summary[eid]
        s["total_days"] += 1
        if r.attendance_status == "ABSENT":
            s["absent"] += 1
        elif r.attendance_status == "LATE":
            s["late"] += 1
            s["present"] += 1
        else:
            s["present"] += 1
        if r.total_hours:
            s["total_hours"] += float(r.total_hours)

    return list(summary.values())


async def employee_summary(
    db: AsyncSession,
    employee_id: int,
    start_date: date,
    end_date: date,
) -> list[dict]:
    records = await db.execute(
        select(AttendanceRecord)
        .where(
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.attendance_date >= start_date,
            AttendanceRecord.attendance_date <= end_date,
        )
        .order_by(AttendanceRecord.attendance_date)
    )
    emp = await db.get(Employee, employee_id)
    emp_data = {
        "employee_number": emp.employee_number if emp else "?",
        "full_name": emp.full_name if emp else "?",
        "department": emp.department if emp else "?",
    }
    out = []
    for r in records.scalars().all():
        out.append({
            **emp_data,
            "date": r.attendance_date.isoformat(),
            "first_entry": _local_iso(r.first_entry),
            "attendance_status": r.attendance_status,
        })
    return out


async def late_arrivals(
    db: AsyncSession,
    start_date: date,
    end_date: date,
    department: str | None = None,
) -> list[dict]:
    records = await db.execute(
        select(AttendanceRecord)
        .where(
            AttendanceRecord.attendance_date >= start_date,
            AttendanceRecord.attendance_date <= end_date,
            AttendanceRecord.attendance_status == "LATE",
        )
        .order_by(AttendanceRecord.attendance_date, AttendanceRecord.first_entry)
    )
    records_list = records.scalars().all()
    from app.services import batch_load_employees
    employees = await batch_load_employees(db, {r.employee_id for r in records_list if r.employee_id})
    out = []
    for r in records_list:
        emp = employees.get(r.employee_id)
        if emp is None or not emp.attendance_tracking or (department and emp.department != department):
            continue
        out.append({
            "employee_number": emp.employee_number,
            "full_name": emp.full_name,
            "department": emp.department,
            "date": r.attendance_date.isoformat(),
            "first_entry": _local_iso(r.first_entry),
        })
    return out


async def access_logs_report(
    db: AsyncSession,
    start: datetime,
    end: datetime,
    department: str | None = None,
) -> list[dict]:
    query = (
        select(AccessEvent)
        .where(AccessEvent.timestamp >= start, AccessEvent.timestamp <= end)
        .order_by(AccessEvent.timestamp.desc())
    )
    result = await db.execute(query)
    events = result.scalars().all()
    from app.services import batch_load_employees
    employees = await batch_load_employees(db, {ev.employee_id for ev in events if ev.employee_id})
    out = []
    for ev in events:
        emp = employees.get(ev.employee_id)
        if emp is None or not emp.attendance_tracking or (department and emp.department != department):
            continue
        out.append({
            "event_id": ev.event_id,
            "employee_number": emp.employee_number,
            "full_name": emp.full_name,
            "department": emp.department,
            "event_type": ev.event_type,
            "method": ev.method,
            "timestamp": _local_iso(ev.timestamp),
        })
    return out
