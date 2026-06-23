from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.reporting_service import late_arrivals as get_late_arrivals


async def late_arrivals(
    db: AsyncSession,
    start_date: date,
    end_date: date,
    department: str | None = None,
) -> dict:
    records = await get_late_arrivals(db, start_date, end_date, department)
    return {"late_arrivals": records, "count": len(records)}
