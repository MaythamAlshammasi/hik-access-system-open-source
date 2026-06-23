from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetime_utils import ensure_aware_utc
from app.models.access_event import AccessEvent
from app.models.employee import Employee
from app.schemas.access_event import EventDTO
from app.services.employee_service import get_by_number


async def ingest_event(db: AsyncSession, event: EventDTO) -> AccessEvent | None:
    emp = await get_by_number(db, event.employee_number)
    if emp is None:
        return None
    if not emp.status == "active":
        return None
    event_id_val = event.event_id or f"{event.device_serial}:{event.timestamp.isoformat()}:{event.employee_number}"
    existing = await db.execute(select(AccessEvent).where(AccessEvent.event_id == event_id_val))
    if existing.scalar_one_or_none() is not None:
        return None
    access_event = AccessEvent(
        event_id=event_id_val,
        employee_id=emp.id,
        event_type=event.event_type,
        method=event.method,
        timestamp=ensure_aware_utc(event.timestamp),
    )
    db.add(access_event)
    await db.flush()
    await db.refresh(access_event)
    return access_event


async def get_events(
    db: AsyncSession,
    start: datetime | None = None,
    end: datetime | None = None,
    skip: int = 0,
    limit: int = 100,
) -> list[AccessEvent]:
    query = select(AccessEvent).order_by(AccessEvent.timestamp.desc())
    if start:
        query = query.where(AccessEvent.timestamp >= start)
    if end:
        query = query.where(AccessEvent.timestamp <= end)
    query = query.offset(skip).limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_events_for_employee(db: AsyncSession, employee_id: int, day: date) -> list[AccessEvent]:
    start = ensure_aware_utc(datetime.combine(day, datetime.min.time()))
    end = ensure_aware_utc(datetime.combine(day, datetime.max.time()))
    result = await db.execute(
        select(AccessEvent)
        .where(AccessEvent.employee_id == employee_id)
        .where(AccessEvent.timestamp >= start)
        .where(AccessEvent.timestamp < end)
        .order_by(AccessEvent.timestamp)
    )
    return list(result.scalars().all())
