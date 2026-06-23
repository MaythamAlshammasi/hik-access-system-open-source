from datetime import date, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.reporting_service import daily_report


async def weekly_report(db: AsyncSession, department: str | None = None) -> dict:
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    days = [monday + timedelta(days=i) for i in range(7)]

    all_records = []
    for d in days:
        records = await daily_report(db, d, department)
        for r in records:
            r["date"] = d.isoformat()
            all_records.append(r)

    return {"week_start": monday.isoformat(), "week_end": (monday + timedelta(days=6)).isoformat(), "records": all_records, "total": len(all_records)}
