from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.datetime_utils import to_local
from app.core.deps import require_role
from app.models.user import User
from app.schemas.attendance import AttendanceResponse
from app.services import attendance_service

router = APIRouter(prefix="/api/v1/attendance", tags=["Attendance"])


def _to_local(dt: datetime | None) -> datetime | None:
    return to_local(dt) if dt else None


@router.get("", response_model=list[AttendanceResponse])
async def get_attendance(
    day: date | None = None,
    department: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR", "VIEWER")),
):
    records = await attendance_service.get_attendance_for_date(db, day or date.today(), department)
    from app.services import batch_load_employees
    employees = await batch_load_employees(db, {r.employee_id for r in records if r.employee_id})
    enriched = []
    for r in records:
        emp = employees.get(r.employee_id)
        enriched.append({
            "id": r.id,
            "employee_id": r.employee_id,
            "employee_number": emp.employee_number if emp else "?",
            "full_name": emp.full_name if emp else "?",
            "department": emp.department if emp else "?",
            "attendance_date": r.attendance_date,
            "first_entry": _to_local(r.first_entry),
            "last_exit": _to_local(r.last_exit),
            "total_hours": float(r.total_hours) if r.total_hours else None,
            "attendance_status": r.attendance_status,
        })
    return enriched


@router.get("/employee/{employee_id}", response_model=list[AttendanceResponse])
async def get_employee_attendance(
    employee_id: int,
    start_date: date,
    end_date: date,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR", "VIEWER")),
):
    records = await attendance_service.get_attendance_for_employee(db, employee_id, start_date, end_date)
    from app.models.employee import Employee
    emp = await db.get(Employee, employee_id)
    if emp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    return [
        {
            "id": r.id,
            "employee_id": r.employee_id,
            "employee_number": emp.employee_number,
            "full_name": emp.full_name,
            "department": emp.department,
            "attendance_date": r.attendance_date,
            "first_entry": _to_local(r.first_entry),
            "last_exit": _to_local(r.last_exit),
            "total_hours": float(r.total_hours) if r.total_hours else None,
            "attendance_status": r.attendance_status,
        }
        for r in records
    ]
