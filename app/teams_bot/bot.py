import re
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import async_session_factory
from app.core.datetime_utils import to_local
from app.models.employee import Employee
from app.services import (
    attendance_service,
    employee_service,
    access_event_service,
    health_service,
)
from app.teams_bot.cards import (
    help_card,
    attendance_summary_card,
    employee_card,
    employee_attendance_card,
    access_events_card,
    late_arrivals_card,
    health_card,
    error_card,
    ai_response_card,
    attachment,
)

_CMD_HELP = re.compile(r"^(help|\?)$", re.IGNORECASE)
_CMD_ATTENDANCE = re.compile(r"^attendance(?:\s+(.+))?$", re.IGNORECASE)
_CMD_ACCESS = re.compile(r"^access(?:\s+(.+))?$", re.IGNORECASE)
_CMD_EMPLOYEE = re.compile(r"^employee\s+(.+)$", re.IGNORECASE)
_CMD_LATE = re.compile(r"^late(?:\s+(.+))?$", re.IGNORECASE)
_CMD_HEALTH = re.compile(r"^health$", re.IGNORECASE)


def _parse_date(text: str | None) -> date:
    if not text or text.strip().lower() in ("", "today"):
        return date.today()
    try:
        return datetime.strptime(text.strip(), "%Y-%m-%d").date()
    except ValueError:
        return date.today()


def _parse_int_opt(text: str | None, key: str = "-n") -> int:
    if not text:
        return 10
    m = re.search(rf"{key}\s+(\d+)", text)
    return int(m.group(1)) if m else 10


def _lookup_employee(emps: list, query: str) -> dict | None:
    q = query.strip().lower()
    for e in emps:
        if e.employee_number.lower() == q or q in e.full_name.lower():
            return {
                "id": e.id,
                "employee_number": e.employee_number,
                "full_name": e.full_name,
                "department": e.department,
                "email": e.email,
                "status": e.status,
            }
    return None


async def handle_command(text: str) -> dict:
    text = text.strip()
    if _CMD_HELP.match(text):
        return attachment(help_card())

    if _CMD_HEALTH.match(text):
        info = await health_service.check_health()
        return attachment(health_card(info))

    m = _CMD_ATTENDANCE.match(text)
    if m:
        return await _handle_attendance(m.group(1))

    m = _CMD_ACCESS.match(text)
    if m:
        return await _handle_access(m.group(1))

    m = _CMD_EMPLOYEE.match(text)
    if m:
        return await _handle_employee(m.group(1))

    m = _CMD_LATE.match(text)
    if m:
        return await _handle_late(m.group(1))

    return await _route_ai(text)


async def _handle_attendance(arg: str | None) -> dict:
    async with async_session_factory() as db:
        if arg and not re.match(r"^(today|\d{4}-\d{2}-\d{2})$", arg.strip(), re.IGNORECASE):
            return await _handle_employee_attendance(arg.strip(), db)

        day = _parse_date(arg)
        records = await attendance_service.get_attendance_for_date(db, day)
        if not records:
            return attachment(error_card(f"No attendance records for {day}"))

        from app.services import batch_load_employees
        employees = await batch_load_employees(db, {r.employee_id for r in records if r.employee_id})
        enriched = []
        for r in records:
            emp = employees.get(r.employee_id)
            enriched.append({
                "employee_number": emp.employee_number if emp else "?",
                "full_name": emp.full_name if emp else "?",
                "attendance_status": r.attendance_status,
                "first_entry": to_local(r.first_entry).strftime("%H:%M") if r.first_entry else "",
                "last_exit": to_local(r.last_exit).strftime("%H:%M") if r.last_exit else "",
                "total_hours": float(r.total_hours) if r.total_hours else None,
            })
        total = len(enriched)
        present = sum(1 for r in enriched if r["attendance_status"] == "PRESENT")
        late = sum(1 for r in enriched if r["attendance_status"] == "LATE")
        absent = sum(1 for r in enriched if r["attendance_status"] == "ABSENT")
        return attachment(attendance_summary_card(enriched, day, total, present, late, absent))


async def _handle_employee_attendance(query: str, db: AsyncSession) -> dict:
    emps = await employee_service.get_all(db, 0, 1000)
    emp = _lookup_employee(emps, query)
    if not emp:
        return attachment(error_card(f"Employee not found: {query}"))
    records = await attendance_service.get_attendance_for_employee(
        db, emp["id"], date.today() - timedelta(days=30), date.today()
    )
    if not records:
        return attachment(error_card(f"No attendance records for {emp['full_name']} in the last 30 days"))
    enriched = []
    for r in records:
        enriched.append({
            "attendance_date": str(r.attendance_date),
            "attendance_status": r.attendance_status,
            "first_entry": to_local(r.first_entry).strftime("%H:%M") if r.first_entry else "",
            "last_exit": to_local(r.last_exit).strftime("%H:%M") if r.last_exit else "",
            "total_hours": float(r.total_hours) if r.total_hours else None,
        })
    return attachment(employee_attendance_card(enriched, emp["full_name"], date.today() - timedelta(days=30), date.today()))


async def _handle_access(arg: str | None) -> dict:
    day = _parse_date(arg)
    limit = _parse_int_opt(arg) if arg else 10
    start = datetime.combine(day, datetime.min.time()).replace(tzinfo=timezone.utc)
    end = datetime.combine(day, datetime.max.time()).replace(tzinfo=timezone.utc)
    async with async_session_factory() as db:
        events = await access_event_service.get_events(db, start, end, 0, limit)
        if not events:
            return attachment(error_card(f"No access events for {day}"))
        from app.services import batch_load_employees
        employees = await batch_load_employees(db, {ev.employee_id for ev in events if ev.employee_id})
        enriched = []
        for ev in events:
            emp = employees.get(ev.employee_id)
            enriched.append({
                "timestamp": ev.timestamp.strftime("%H:%M:%S") if ev.timestamp else "",
                "full_name": emp.full_name if emp else "?",
                "event_type": ev.event_type,
                "method": ev.method,
            })
        return attachment(access_events_card(enriched, str(day)))


async def _handle_employee(query: str) -> dict:
    async with async_session_factory() as db:
        emps = await employee_service.get_all(db, 0, 1000)
        emp = _lookup_employee(emps, query)
        if not emp:
            return attachment(error_card(f"Employee not found: {query}"))
        return attachment(employee_card(emp))


async def _handle_late(arg: str | None) -> dict:
    day = _parse_date(arg)
    async with async_session_factory() as db:
        records = await attendance_service.get_attendance_for_date(db, day)
        late_records = [r for r in records if r.attendance_status == "LATE"]
        if not late_records:
            return attachment(error_card(f"No late arrivals on {day}"))
        from app.services import batch_load_employees
        employees = await batch_load_employees(db, {r.employee_id for r in late_records if r.employee_id})
        enriched = []
        for r in late_records:
            emp = employees.get(r.employee_id)
            enriched.append({
                "employee_number": emp.employee_number if emp else "?",
                "full_name": emp.full_name if emp else "?",
                "first_entry": to_local(r.first_entry).strftime("%H:%M") if r.first_entry else "",
                "total_hours": float(r.total_hours) if r.total_hours else None,
            })
        return attachment(late_arrivals_card(enriched, day))


async def _route_ai(text: str) -> dict:
    if not settings.ai_enabled:
        return attachment(error_card("Unknown command. Type 'help' for available commands."))

    from app.services.ai_service import build_provider, _get_db_settings, process_query

    async with async_session_factory() as db:
        provider = await build_provider(db)
        if not provider:
            return attachment(error_card("Unknown command. Type 'help' for available commands."))

        db_settings = await _get_db_settings(db)
        try:
            result = await process_query(db, provider, "teams_bot", text, async_session_factory, db_settings)
            return attachment(
                ai_response_card(result)
            )
        except Exception:
            return attachment(error_card("AI assistant unavailable right now. Type 'help' for commands."))
