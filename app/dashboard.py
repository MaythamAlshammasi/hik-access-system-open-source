import os
from datetime import date, datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, HTTPException, UploadFile, File, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.datetime_utils import to_local
from app.core.deps import get_current_user, get_current_user_from_cookie
from app.core.security import create_access_token, decode_access_token
from app.models.attendance_record import AttendanceRecord
from app.models.employee import Employee
from app.models.user import User
from app.services import auth_service
from app.services.access_event_service import get_events
from app.services.audit_service import get_logs
from app.services.device_service import check_device_health
from app.services.holiday_service import create as create_holiday, get_all as get_holidays, get_by_id as get_holiday, update as update_holiday, delete as delete_holiday

templates = Jinja2Templates(directory="app/templates")
templates.env.globals["version"] = "v1.1.0"
router = APIRouter()


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, error: str = None):
    return templates.TemplateResponse(request, "auth/login.html", {"error": error})


@router.post("/login")
async def login_submit(request: Request, db: AsyncSession = Depends(get_db)):
    form = await request.form()
    username = form.get("username", "")
    password = form.get("password", "")
    auth_result = await auth_service.authenticate(db, username, password)
    if auth_result is None:
        return templates.TemplateResponse(request, "auth/login.html", {"error": "Invalid credentials"}, status_code=401)
    resp = RedirectResponse(url="/dashboard", status_code=303)
    resp.set_cookie(key="access_token", value=auth_result["access_token"], httponly=True, max_age=28800, samesite="lax", secure=True)
    return resp


@router.get("/logout")
async def logout():
    resp = RedirectResponse(url="/login", status_code=302)
    resp.delete_cookie("access_token")
    return resp


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(request: Request, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user_from_cookie)):
    today = date.today()
    total = await db.execute(select(func.count(Employee.id)))
    total_employees = total.scalar() or 0

    present = await db.execute(
        select(func.count(AttendanceRecord.id))
        .where(AttendanceRecord.attendance_date == today, AttendanceRecord.attendance_status == "PRESENT")
    )
    late = await db.execute(
        select(func.count(AttendanceRecord.id))
        .where(AttendanceRecord.attendance_date == today, AttendanceRecord.attendance_status == "LATE")
    )
    absent = await db.execute(
        select(func.count(AttendanceRecord.id))
        .where(AttendanceRecord.attendance_date == today, AttendanceRecord.attendance_status == "ABSENT")
    )

    recent = await get_events(db, limit=10)
    from app.services import batch_load_employees
    employees = await batch_load_employees(db, {ev.employee_id for ev in recent if ev.employee_id})
    enriched = []
    for ev in recent:
        emp = employees.get(ev.employee_id)
        enriched.append({
            "full_name": emp.full_name if emp else "?",
            "event_type": ev.event_type,
            "timestamp": to_local(ev.timestamp, settings.timezone) if ev.timestamp else None,
        })

    device_status = await check_device_health()

    return templates.TemplateResponse(request, "dashboard/index.html", {
        "user_role": current_user.role,
        "stats": {
            "total_employees": total_employees,
            "present_today": present.scalar() or 0,
            "late_today": late.scalar() or 0,
            "absent_today": absent.scalar() or 0,
        },
        "recent_events": enriched,
        "device_status": device_status,
    })


@router.get("/employees", response_class=HTMLResponse)
async def employees_page(request: Request, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user_from_cookie)):
    from app.services.employee_service import get_all
    emps = await get_all(db)
    return templates.TemplateResponse(request, "employees/list.html", {"user_role": current_user.role, "employees": emps})


@router.get("/employees/new", response_class=HTMLResponse)
async def employee_new_page(request: Request, current_user: User = Depends(get_current_user_from_cookie), error: str = None):
    return templates.TemplateResponse(request, "employees/new.html", {"user_role": current_user.role, "values": {}, "error": error})


@router.post("/employees/new")
async def employee_new_submit(request: Request, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user_from_cookie)):
    from app.services.employee_service import create as create_employee
    form = await request.form()
    values = {}
    for k in ("employee_number", "full_name", "department", "email", "card_number", "access_permissions"):
        values[k] = form.get(k, "")
    values["attendance_tracking"] = form.get("attendance_tracking") == "true"
    values["status"] = form.get("status", "active")
    start = form.get("access_validity_start")
    end = form.get("access_validity_end")
    values["access_validity_start"] = datetime.fromisoformat(start) if start else None
    values["access_validity_end"] = datetime.fromisoformat(end) if end else None

    # Handle face upload
    upload = None
    for field in ("face_image", "face_image_file"):
        f = form.get(field)
        if hasattr(f, "filename") and f.filename:
            upload = f
            break
    if upload and upload.filename:
        ext = os.path.splitext(upload.filename)[1] or ".jpg"
        filename = f"{values['employee_number']}_{uuid4().hex[:8]}{ext}"
        dest = os.path.join("app", "static", "uploads", "faces", filename)
        content = await upload.read()
        with open(dest, "wb") as f:
            f.write(content)
        values["face_image_path"] = os.path.join("uploads", "faces", filename).replace("\\", "/")

    try:
        await create_employee(db, values)
        return RedirectResponse(url="/employees", status_code=303)
    except Exception:
        await db.rollback()
        return RedirectResponse(url="/employees/new?error=Email+already+exists", status_code=303)


@router.get("/employees/{employee_id}/edit", response_class=HTMLResponse)
async def employee_edit_page(request: Request, employee_id: int, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user_from_cookie), error: str = None):
    from app.services.employee_service import get_by_id
    emp = await get_by_id(db, employee_id)
    if emp is None:
        return RedirectResponse(url="/employees", status_code=303)
    return templates.TemplateResponse(request, "employees/edit.html", {"user_role": current_user.role, "emp": emp, "error": error})


@router.post("/employees/{employee_id}/edit")
async def employee_edit_submit(request: Request, employee_id: int, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user_from_cookie)):
    from app.services.employee_service import update as update_employee, get_by_id
    emp = await get_by_id(db, employee_id)
    if emp is None:
        return RedirectResponse(url="/employees", status_code=303)
    form = await request.form()
    data = {
        "full_name": form.get("full_name", "").strip(),
        "department": form.get("department", "").strip(),
        "email": form.get("email", "").strip(),
        "status": form.get("status", "active"),
        "attendance_tracking": form.get("attendance_tracking") == "true",
        "card_number": form.get("card_number", "").strip() or None,
        "access_permissions": form.get("access_permissions", "").strip() or None,
    }
    start = form.get("access_validity_start")
    end = form.get("access_validity_end")
    data["access_validity_start"] = datetime.fromisoformat(start) if start else None
    data["access_validity_end"] = datetime.fromisoformat(end) if end else None

    upload = form.get("face_image")
    if hasattr(upload, "filename") and upload.filename:
        ext = os.path.splitext(upload.filename)[1] or ".jpg"
        filename = f"{emp.employee_number}_{uuid4().hex[:8]}{ext}"
        dest = os.path.join("app", "static", "uploads", "faces", filename)
        content = await upload.read()
        with open(dest, "wb") as f:
            f.write(content)
        data["face_image_path"] = os.path.join("uploads", "faces", filename).replace("\\", "/")

    if not data["full_name"] or not data["department"] or not data["email"]:
        return RedirectResponse(url=f"/employees/{employee_id}/edit?error=All+fields+required", status_code=303)
    try:
        await update_employee(db, employee_id, data)
        return RedirectResponse(url="/employees", status_code=303)
    except Exception:
        await db.rollback()
        return RedirectResponse(url=f"/employees/{employee_id}/edit?error=Email+already+exists", status_code=303)


@router.post("/employees/{employee_id}/remove")
async def employee_remove(request: Request, employee_id: int, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user_from_cookie)):
    from app.services.employee_service import delete as delete_employee
    ok = await delete_employee(db, employee_id)
    if not ok:
        return RedirectResponse(url="/employees", status_code=303)
    return RedirectResponse(url="/employees", status_code=303)


@router.get("/attendance", response_class=HTMLResponse)
async def attendance_page(request: Request, day: date | None = None, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user_from_cookie)):
    from app.core.datetime_utils import to_local
    from app.services.attendance_service import get_attendance_for_date
    records = await get_attendance_for_date(db, day or date.today())
    from app.services import batch_load_employees
    employees = await batch_load_employees(db, {r.employee_id for r in records if r.employee_id})
    enriched = []
    for r in records:
        emp = employees.get(r.employee_id)
        enriched.append({
            "full_name": emp.full_name if emp else "?",
            "department": emp.department if emp else "?",
            "first_entry": to_local(r.first_entry) if r.first_entry else None,
            "attendance_status": r.attendance_status,
        })
    return templates.TemplateResponse(request, "attendance/index.html", {"user_role": current_user.role, "records": enriched, "day": (day or date.today()).isoformat()})


@router.get("/ai/settings", response_class=HTMLResponse)
async def ai_settings_page(request: Request, current_user: User = Depends(get_current_user_from_cookie)):
    return templates.TemplateResponse(request, "ai/settings.html", {"user_role": current_user.role})


@router.get("/ai/logs", response_class=HTMLResponse)
async def ai_logs_page(request: Request, current_user: User = Depends(get_current_user_from_cookie)):
    return templates.TemplateResponse(request, "ai/logs.html", {"user_role": current_user.role})


@router.get("/reports", response_class=HTMLResponse)
async def reports_page(
    request: Request,
    report_type: str = "daily",
    day: date | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    year: int | None = None,
    month: int | None = None,
    department: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    from app.services import reporting_service
    from app.services.employee_service import get_all as get_employees

    today = date.today()
    day = day or today
    start_date = start_date or today.replace(day=1)
    end_date = end_date or today
    year = year or today.year
    month = month or today.month

    rows = []
    if report_type == "daily":
        rows = await reporting_service.daily_report(db, day, department)
    elif report_type == "monthly":
        rows = await reporting_service.monthly_summary(db, year, month, department)
    elif report_type == "access_logs":
        start_dt = datetime.combine(start_date, datetime.min.time())
        end_dt = datetime.combine(end_date, datetime.max.time())
        rows = await reporting_service.access_logs_report(db, start_dt, end_dt, department)
    elif report_type == "late_arrivals":
        rows = await reporting_service.late_arrivals(db, start_date, end_date, department)

    depts_result = await db.execute(select(Employee.department).distinct().where(Employee.department.isnot(None)))
    departments = sorted({r[0] for r in depts_result.all()})

    return templates.TemplateResponse(request, "reports/index.html", {
        "user_role": current_user.role,
        "report_type": report_type,
        "rows": rows,
        "day": day.isoformat(),
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "year": year,
        "month": month,
        "department": department or "",
        "departments": departments,
    })


@router.get("/holidays/new", response_class=HTMLResponse)
async def holidays_new_page(request: Request, current_user: User = Depends(get_current_user_from_cookie), error: str = None):
    return templates.TemplateResponse(request, "holidays/new.html", {"user_role": current_user.role, "error": error, "values": {}})


@router.post("/holidays/new", response_class=HTMLResponse)
async def holidays_new_submit(request: Request, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user_from_cookie)):
    form = await request.form()
    try:
        holiday_date = date.fromisoformat(form.get("holiday_date", ""))
        name = form.get("name", "").strip()
        if not name:
            return RedirectResponse(url="/holidays/new?error=Name+is+required", status_code=303)
        await create_holiday(db, holiday_date, name)
        return RedirectResponse(url="/holidays", status_code=303)
    except Exception:
        return RedirectResponse(url="/holidays/new?error=Invalid+date+format", status_code=303)


@router.get("/holidays", response_class=HTMLResponse)
async def holidays_page(request: Request, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user_from_cookie)):
    holidays = await get_holidays(db)
    return templates.TemplateResponse(request, "holidays/list.html", {"user_role": current_user.role, "holidays": holidays})


@router.get("/holidays/{holiday_id}/edit", response_class=HTMLResponse)
async def holidays_edit_page(request: Request, holiday_id: int, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user_from_cookie), error: str = None):
    h = await get_holiday(db, holiday_id)
    if h is None:
        return RedirectResponse(url="/holidays", status_code=303)
    return templates.TemplateResponse(request, "holidays/edit.html", {"user_role": current_user.role, "holiday": h, "error": error})


@router.post("/holidays/{holiday_id}/edit")
async def holidays_edit_submit(request: Request, holiday_id: int, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user_from_cookie)):
    form = await request.form()
    try:
        holiday_date = date.fromisoformat(form.get("holiday_date", ""))
        name = form.get("name", "").strip()
        if not name:
            return RedirectResponse(url=f"/holidays/{holiday_id}/edit?error=Name+is+required", status_code=303)
        await update_holiday(db, holiday_id, holiday_date, name)
        return RedirectResponse(url="/holidays", status_code=303)
    except Exception:
        return RedirectResponse(url=f"/holidays/{holiday_id}/edit?error=Invalid+date+format", status_code=303)


@router.post("/holidays/{holiday_id}/remove")
async def holidays_remove(request: Request, holiday_id: int, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user_from_cookie)):
    await delete_holiday(db, holiday_id)
    return RedirectResponse(url="/holidays", status_code=303)


@router.get("/audit-logs", response_class=HTMLResponse)
async def audit_logs_page(request: Request, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user_from_cookie)):
    logs = await get_logs(db)
    return templates.TemplateResponse(request, "audit_logs/list.html", {"user_role": current_user.role, "logs": logs})


@router.get("/device/config", response_class=HTMLResponse)
async def device_config_page(request: Request, current_user: User = Depends(get_current_user_from_cookie)):
    import xml.etree.ElementTree as ET
    import httpx
    config = None
    try:
        base = f"{'https' if settings.device_use_https else 'http'}://{settings.device_host}:{settings.device_port}"
        auth = httpx.DigestAuth(settings.device_username, settings.device_password)
        async with httpx.AsyncClient(verify=False, timeout=5) as client:
            r = await client.get(f"{base}/ISAPI/System/deviceInfo", auth=auth)
            if r.is_success:
                root = ET.fromstring(r.text)
                config = {}
                for child in root:
                    tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                    config[tag] = child.text or ""
    except Exception:
        pass
    return templates.TemplateResponse(request, "device/config.html", {"user_role": current_user.role, "config": config})


@router.get("/device/users", response_class=HTMLResponse)
async def device_users_page(request: Request, current_user: User = Depends(get_current_user_from_cookie)):
    from app.adapters.hikvision_adapter import HikvisionAdapter
    adapter = HikvisionAdapter()
    users = []
    try:
        users = await adapter.fetch_persons()
    except Exception:
        pass
    return templates.TemplateResponse(request, "device/users.html", {"user_role": current_user.role, "users": users})


@router.get("/device/match-report", response_class=HTMLResponse)
async def device_match_report_page(request: Request, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user_from_cookie)):
    from app.adapters.hikvision_adapter import HikvisionAdapter
    from app.models.employee import Employee as EmployeeModel
    adapter = HikvisionAdapter()
    device_users = []
    db_employees = []
    try:
        device_users = await adapter.fetch_persons()
        result = await db.execute(select(EmployeeModel).where(EmployeeModel.status == "active"))
        db_employees = list(result.scalars().all())
    except Exception:
        pass
    device_nos = {u.get("employeeNo", "") for u in device_users}
    db_nos = {e.employee_number for e in db_employees}
    total_on_device = len(device_users)
    total_in_db = len(db_employees)
    matched = len(device_nos & db_nos)
    only_in_db = [e for e in db_employees if e.employee_number not in device_nos]
    only_on_device = [u for u in device_users if u.get("employeeNo", "") not in db_nos]
    return templates.TemplateResponse(request, "device/match_report.html", {
        "user_role": current_user.role,
        "total_on_device": total_on_device,
        "total_in_db": total_in_db,
        "matched": matched,
        "only_in_db": only_in_db,
        "only_on_device": only_on_device,
    })


@router.get("/camera/live", response_class=HTMLResponse)
async def camera_live_page(request: Request, current_user: User = Depends(get_current_user_from_cookie)):
    return templates.TemplateResponse(request, "camera/live.html", {"user_role": current_user.role})


@router.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request, current_user: User = Depends(get_current_user_from_cookie)):
    return templates.TemplateResponse(request, "settings/index.html", {"user_role": current_user.role})


@router.get("/health", response_class=HTMLResponse)
async def health_page(request: Request, current_user: User = Depends(get_current_user_from_cookie)):
    return templates.TemplateResponse(request, "health/index.html", {"user_role": current_user.role})


@router.get("/setup", response_class=HTMLResponse)
async def setup_wizard_page(request: Request):
    return templates.TemplateResponse(request, "setup/wizard.html")
