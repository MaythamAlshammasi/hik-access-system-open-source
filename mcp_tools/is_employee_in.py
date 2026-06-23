from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetime_utils import to_local
from app.models.access_event import AccessEvent
from app.models.employee import Employee


async def is_employee_in(db: AsyncSession, employee_number: str) -> dict:
    emp_result = await db.execute(
        select(Employee).where(Employee.employee_number == employee_number)
    )
    emp = emp_result.scalar_one_or_none()
    if emp is None:
        return {"error": "Employee not found"}
    if not emp.attendance_tracking:
        return {"employee_number": employee_number, "is_in": False}

    today = date.today()
    today_start = datetime.combine(today, datetime.min.time()).replace(tzinfo=timezone.utc)
    today_end = datetime.combine(today, datetime.max.time()).replace(tzinfo=timezone.utc)

    events = await db.execute(
        select(AccessEvent)
        .where(
            AccessEvent.employee_id == emp.id,
            AccessEvent.timestamp >= today_start,
            AccessEvent.timestamp <= today_end,
        )
        .order_by(AccessEvent.timestamp.desc())
    )
    events_list = list(events.scalars().all())

    if not events_list:
        return {"employee_number": employee_number, "is_in": False}

    latest = events_list[0]
    is_in = latest.event_type == "entry"

    return {
        "employee_number": employee_number,
        "full_name": emp.full_name,
        "is_in": is_in,
        "last_event": latest.event_type,
        "last_time": to_local(latest.timestamp).isoformat(),
    }
