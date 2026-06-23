from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetime_utils import to_local
from app.models.employee import Employee
from app.services import access_event_service


async def recent_events(
    db: AsyncSession,
    minutes: int = 60,
    limit: int = 20,
) -> dict:
    end = datetime.now(timezone.utc)
    start = end - timedelta(minutes=minutes)

    events = await access_event_service.get_events(db, start, end, 0, limit)
    from app.services import batch_load_employees
    employees = await batch_load_employees(db, {ev.employee_id for ev in events if ev.employee_id})
    result = []
    for ev in events:
        emp = employees.get(ev.employee_id)
        result.append({
            "id": ev.id,
            "event_id": ev.event_id,
            "employee_number": emp.employee_number if emp else "?",
            "full_name": emp.full_name if emp else "?",
            "event_type": ev.event_type,
            "method": ev.method,
            "timestamp": to_local(ev.timestamp).isoformat() if ev.timestamp else None,
        })
    return {"recent_events": result, "count": len(result), "lookback_minutes": minutes}
