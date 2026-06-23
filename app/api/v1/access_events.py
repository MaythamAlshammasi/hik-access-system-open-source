import json as json_module
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.datetime_utils import to_local
from app.core.deps import require_role
from app.core.security import verify_webhook_signature
from app.models.user import User
from app.schemas.access_event import AccessEventResponse, EventDTO
from app.services import access_event_service, attendance_service

logger = logging.getLogger("hik-access")
router = APIRouter(prefix="/api/v1/access-events", tags=["Access Events"])


@router.post("/webhook", status_code=status.HTTP_201_CREATED)
async def webhook(request: Request, db: AsyncSession = Depends(get_db)):
    raw_body = await request.body()
    sig = request.headers.get("X-Event-Signature")
    if not verify_webhook_signature(raw_body, sig):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook signature")

    body_str = raw_body.decode("utf-8", errors="replace") if raw_body else ""
    if not raw_body.strip():
        return {"status": "heartbeat"}

    payload = None
    ct = request.headers.get("content-type", "")
    if "multipart" in ct:
        idx_start = body_str.find("Content-Type: application/json")
        if idx_start >= 0:
            after_ct = body_str[idx_start + len("Content-Type: application/json"):]
            header_end = after_ct.find("\r\n\r\n")
            if header_end < 0:
                header_end = after_ct.find("\n\n")
            if header_end >= 0:
                json_start = header_end + 4 if "\r\n\r\n" in after_ct[header_end:header_end+4] else header_end + 2
                json_part = after_ct[json_start:]
                boundary_idx = json_part.find("\n--")
                json_text = (json_part[:boundary_idx] if boundary_idx >= 0 else json_part).strip()
                try:
                    payload = json_module.loads(json_text)
                except Exception:
                    pass

    if payload is None:
        try:
            payload = await request.json()
        except Exception:
            return {"status": "skipped", "reason": "invalid_json"}

    if not isinstance(payload, dict):
        return {"status": "skipped", "reason": "not_dict"}

    if payload.get("eventType") == "heartBeat" or "heartbeat" in payload:
        return {"status": "heartbeat"}

    event_data = payload.get("AccessControllerEvent") or payload
    emp_no = event_data.get("employeeNoString") if isinstance(event_data, dict) else None
    if not isinstance(event_data, dict) or not emp_no:
        return {"status": "skipped", "reason": "no_employee"}

    try:
        event = EventDTO(
            employee_number=str(emp_no),
            event_type=event_data.get("eventType", "unknown"),
            method=event_data.get("method"),
            timestamp=datetime.fromisoformat(event_data.get("time", datetime.utcnow().isoformat())),
            device_serial=event_data.get("serialNumber", payload.get("serialNumber", "")),
            event_id=event_data.get("eventID"),
        )
    except Exception:
        return {"status": "skipped", "reason": "parse_error"}

    result = await access_event_service.ingest_event(db, event)
    if result is None:
        return {"status": "skipped"}

    await attendance_service.process_event_for_attendance(db, result)
    return {"status": "accepted", "event_id": result.event_id}


@router.get("", response_model=list[AccessEventResponse])
async def list_events(
    start: datetime | None = None,
    end: datetime | None = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR", "VIEWER")),
):
    events = await access_event_service.get_events(db, start, end, skip, limit)
    from app.services import batch_load_employees
    employees = await batch_load_employees(db, {ev.employee_id for ev in events if ev.employee_id})
    enriched = []
    for ev in events:
        emp = employees.get(ev.employee_id)
        enriched.append({
            "id": ev.id,
            "event_id": ev.event_id,
            "employee_id": ev.employee_id,
            "employee_number": emp.employee_number if emp else "?",
            "full_name": emp.full_name if emp else "?",
            "event_type": ev.event_type,
            "method": ev.method,
            "timestamp": to_local(ev.timestamp) if ev.timestamp else None,
        })
    return enriched
