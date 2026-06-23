from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.reporting_service import access_logs_report


async def access_logs(
    db: AsyncSession,
    start: datetime,
    end: datetime,
    department: str | None = None,
    limit: int = 50,
) -> dict:
    records = await access_logs_report(db, start, end, department)
    limited = records[:limit]
    return {"access_logs": limited, "total": len(records), "returned": len(limited)}
