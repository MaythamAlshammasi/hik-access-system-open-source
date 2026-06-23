from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetime_utils import to_local
from app.models.access_event import AccessEvent
from app.models.attendance_record import AttendanceRecord
from app.models.employee import Employee

RECENCY_MINUTES = 120


async def who_is_in_now(db: AsyncSession) -> dict:
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=RECENCY_MINUTES)
    recent = await db.execute(
        select(AccessEvent.employee_id, AccessEvent.timestamp)
        .where(AccessEvent.timestamp >= cutoff)
        .order_by(AccessEvent.timestamp.desc())
    )
    seen = {}
    for eid, ts in recent:
        if eid not in seen:
            seen[eid] = ts

    from app.services import batch_load_employees
    employees = await batch_load_employees(db, set(seen.keys()))
    result = []
    for eid, last_time in seen.items():
        emp = employees.get(eid)
        if not emp or not emp.attendance_tracking or emp.status != "active":
            continue
        result.append({
            "employee_number": emp.employee_number,
            "full_name": emp.full_name,
            "department": emp.department,
            "last_event": to_local(last_time).isoformat(),
        })

    return {"who_is_in": result, "count": len(result)}
