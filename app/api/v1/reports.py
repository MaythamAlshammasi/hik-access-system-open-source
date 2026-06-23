from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_role
from app.models.user import User
from app.schemas.report import (
    DailyReportRow, MonthlySummaryRow, EmployeeSummaryRow,
    LateArrivalRow, AccessLogRow,
)
from app.services import reporting_service, audit_service

router = APIRouter(prefix="/api/v1/reports", tags=["Reports"])


@router.get("/daily", response_model=list[DailyReportRow])
async def daily(
    request: Request,
    day: date | None = None,
    department: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR")),
):
    records = await reporting_service.daily_report(db, day or date.today(), department)
    await audit_service.log(db, current_user.username, "REPORT_DAILY", "report", None, f"day={day or date.today()}, dept={department}", ip_address=request.client.host if request.client else None)
    return records


@router.get("/monthly", response_model=list[MonthlySummaryRow])
async def monthly(
    request: Request,
    year: int,
    month: int,
    department: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR")),
):
    records = await reporting_service.monthly_summary(db, year, month, department)
    await audit_service.log(db, current_user.username, "REPORT_MONTHLY", "report", None, f"year={year}, month={month}, dept={department}", ip_address=request.client.host if request.client else None)
    return records


@router.get("/employee/{employee_id}", response_model=list[EmployeeSummaryRow])
async def employee_report(
    request: Request,
    employee_id: int,
    start_date: date,
    end_date: date,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR")),
):
    records = await reporting_service.employee_summary(db, employee_id, start_date, end_date)
    await audit_service.log(db, current_user.username, "REPORT_EMPLOYEE", "report", str(employee_id), f"start={start_date}, end={end_date}", ip_address=request.client.host if request.client else None)
    return records


@router.get("/late-arrivals", response_model=list[LateArrivalRow])
async def late_arrivals(
    request: Request,
    start_date: date,
    end_date: date,
    department: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR")),
):
    records = await reporting_service.late_arrivals(db, start_date, end_date, department)
    await audit_service.log(db, current_user.username, "REPORT_LATE_ARRIVALS", "report", None, f"start={start_date}, end={end_date}, dept={department}", ip_address=request.client.host if request.client else None)
    return records


@router.get("/access-logs", response_model=list[AccessLogRow])
async def access_logs(
    request: Request,
    start: datetime,
    end: datetime,
    department: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR")),
):
    records = await reporting_service.access_logs_report(db, start, end, department)
    await audit_service.log(db, current_user.username, "REPORT_ACCESS_LOGS", "report", None, f"start={start}, end={end}, dept={department}", ip_address=request.client.host if request.client else None)
    return records


@router.get("/export")
async def export_report(
    request: Request,
    format: str = "csv",
    start_date: date | None = None,
    end_date: date | None = None,
    department: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR")),
):
    from app.services.export_service import export_attendance
    fmt = format.lower()
    if fmt not in ("csv", "xlsx"):
        raise HTTPException(status_code=400, detail="Invalid format; use csv or xlsx")
    content, media_type, filename = await export_attendance(db, fmt, start_date or date.today(), end_date or date.today(), department)
    await audit_service.log(db, current_user.username, f"REPORT_EXPORT_{fmt.upper()}", "report", None, f"start={start_date}, end={end_date}, dept={department}", request.client.host if request.client else None)
    return StreamingResponse(content, media_type=media_type, headers={"Content-Disposition": f"attachment; filename={filename}"})
