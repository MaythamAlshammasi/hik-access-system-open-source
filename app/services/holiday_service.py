from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.holiday import Holiday


async def get_all(db: AsyncSession, year: int | None = None) -> list[Holiday]:
    query = select(Holiday).order_by(Holiday.holiday_date)
    if year:
        query = query.where(
            Holiday.holiday_date >= date(year, 1, 1),
            Holiday.holiday_date <= date(year, 12, 31),
        )
    result = await db.execute(query)
    return list(result.scalars().all())


async def create(db: AsyncSession, holiday_date: date, name: str) -> Holiday:
    h = Holiday(holiday_date=holiday_date, name=name)
    db.add(h)
    await db.flush()
    await db.refresh(h)
    return h


async def get_by_id(db: AsyncSession, holiday_id: int) -> Holiday | None:
    return await db.get(Holiday, holiday_id)


async def update(db: AsyncSession, holiday_id: int, holiday_date: date, name: str) -> Holiday | None:
    h = await db.get(Holiday, holiday_id)
    if h is None:
        return None
    h.holiday_date = holiday_date
    h.name = name
    await db.flush()
    await db.refresh(h)
    return h


async def delete(db: AsyncSession, holiday_id: int) -> bool:
    h = await db.get(Holiday, holiday_id)
    if h is None:
        return False
    await db.delete(h)
    await db.flush()
    return True


async def is_holiday(db: AsyncSession, day: date) -> bool:
    result = await db.execute(select(Holiday).where(Holiday.holiday_date == day))
    return result.scalar_one_or_none() is not None
