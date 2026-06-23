from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.employee import Employee


async def batch_load_employees(db: AsyncSession, employee_ids: set) -> dict[int, Employee]:
    if not employee_ids:
        return {}
    result = await db.execute(select(Employee).where(Employee.id.in_(employee_ids)))
    return {e.id: e for e in result.scalars().all()}
