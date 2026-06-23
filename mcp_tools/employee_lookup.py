from sqlalchemy.ext.asyncio import AsyncSession

from app.services import employee_service


async def employee_lookup(
    db: AsyncSession,
    query: str,
) -> dict:
    emp = await employee_service.get_by_number(db, query)
    if emp is None:
        all_emps = await employee_service.get_all(db, 0, 1000)
        q = query.lower()
        matches = [e for e in all_emps if q in e.full_name.lower()]
        if not matches:
            return {"error": "Employee not found", "query": query}
        result = []
        for e in matches[:20]:
            result.append({
                "id": e.id,
                "employee_number": e.employee_number,
                "full_name": e.full_name,
                "department": e.department,
                "email": e.email,
                "status": e.status,
            })
        return {"employees": result, "count": len(result), "query": query}
    return {
        "employees": [{
            "id": emp.id,
            "employee_number": emp.employee_number,
            "full_name": emp.full_name,
            "department": emp.department,
            "email": emp.email,
            "status": emp.status,
        }],
        "count": 1,
        "query": query,
    }
