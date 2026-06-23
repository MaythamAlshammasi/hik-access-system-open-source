"""Run a full demo scenario: seed data, send events, verify results.

Usage:
    cd hik-access-system
    set DATABASE_URL=sqlite+aiosqlite:///./demo.db
    set BOOTSTRAP_ADMIN_PASSWORD=admin
    set DEVICE_SECRET=demo-secret-456
    python scripts/run_demo_scenario.py
"""

import asyncio
import hashlib
import hmac
import json
import os
import sys
from datetime import date, datetime, timezone, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from httpx import ASGITransport, AsyncClient
from app.main import app
from app.core.database import engine, async_session_factory
from app.core.config import settings
from app.models.attendance_record import AttendanceRecord
from app.models.access_event import AccessEvent
from app.models.base import Base
from sqlalchemy import select

PASSED = 0
FAILED = 0

SCENARIO_DATE = date(2026, 6, 8)
TZ = "+03:00"


def check(name: str, condition: bool, detail: str = ""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  [PASS] {name}")
    else:
        FAILED += 1
        print(f"  [FAIL] {name}: {detail}")


def sign(payload: bytes, secret: str) -> str:
    return hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


async def seed_demo_data():
    """Run the seed script logic inline."""
    from app.models.employee import Employee
    from app.models.user import User
    from app.services.auth_service import bootstrap_admin

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_factory() as db:
        await bootstrap_admin(db)
        emp_data = [
            ("EMP001", "Ahmed Al-Saud", "Engineering", "ahmed@demo.com", True),
            ("EMP002", "Sara Al-Qahtani", "Engineering", "sara@demo.com", True),
            ("EMP003", "Mohammed Al-Otaibi", "Security", "mohammed@demo.com", True),
            ("EMP004", "Nora Al-Shammari", "HR", "nora@demo.com", True),
            ("EMP005", "Faisal Al-Anazi", "Engineering", "faisal@demo.com", True),
            ("EMP006", "Lama Al-Ghamdi", "Engineering", "lama@demo.com", False),
        ]
        for num, name, dept, email, tracking in emp_data:
            result = await db.execute(select(Employee).where(Employee.employee_number == num))
            if result.scalar_one_or_none() is None:
                emp = Employee(employee_number=num, full_name=name, department=dept, email=email, attendance_tracking=tracking)
                db.add(emp)
        await db.commit()
        print("[OK] Demo data seeded")


def make_event(employee: str, event_type: str, timestamp_str: str, secret: str, device: str = "DEMO-SN-001"):
    body = {
        "employee_number": employee,
        "event_type": event_type,
        "method": "face",
        "timestamp": timestamp_str,
        "device_serial": device,
    }
    raw = json.dumps(body, separators=(",", ":")).encode()
    sig = sign(raw, secret)
    return raw, sig


async def main():
    global PASSED, FAILED
    secret = settings.device_secret or "demo-secret-456"

    await seed_demo_data()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        # --- Login ---
        r = await c.post("/api/v1/auth/login", json={"username": "admin", "password": settings.bootstrap_admin_password})
        if r.status_code != 200:
            print("[FATAL] Cannot login — is BOOTSTRAP_ADMIN_PASSWORD set?")
            return 1
        token = r.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        print("\n" + "=" * 60)
        print("DEMO SCENARIO — SENDING WEBHOOK EVENTS")
        print("=" * 60)

        events = [
            ("EMP001", "ENTRY", f"2026-06-08T08:05:00{TZ}"),
            ("EMP001", "EXIT", f"2026-06-08T17:05:00{TZ}"),
            ("EMP002", "ENTRY", f"2026-06-08T09:20:00{TZ}"),
            ("EMP002", "EXIT", f"2026-06-08T17:10:00{TZ}"),
            ("EMP003", "ACCESS_DENIED", f"2026-06-08T10:00:00{TZ}"),
            ("EMP004", "ENTRY", f"2026-06-08T08:55:00{TZ}"),
            ("EMP004", "EXIT", f"2026-06-08T16:30:00{TZ}"),
            ("EMP006", "ENTRY", f"2026-06-08T08:40:00{TZ}"),
        ]

        for emp, etype, ts in events:
            raw, sig = make_event(emp, etype, ts, secret)
            r = await c.post("/api/v1/access-events/webhook", content=raw, headers={
                "Content-Type": "application/json",
                "X-Event-Signature": sig,
            })
            status = r.json().get("status", "?")
            status_ok = r.status_code == 201 and status == "accepted"
            note = f" — already exists" if status == "skipped" else ""
            if status == "skipped":
                check(f"{emp} {etype} (duplicate — OK)", True)
            else:
                check(f"{emp} {etype} at {ts.split('T')[1].split('+')[0]}", status_ok, f"got {r.status_code}/{status}")

        # --- Verify ---
        print("\n" + "=" * 60)
        print("VERIFYING RESULTS")
        print("=" * 60)

        today_str = SCENARIO_DATE.isoformat()

        # Attendance records
        async with async_session_factory() as db:
            recs = await db.execute(select(AttendanceRecord).where(AttendanceRecord.attendance_date == SCENARIO_DATE))
            attendance_rows = list(recs.scalars().all())
            print(f"\n[Attendance Records for {today_str}]: {len(attendance_rows)} found")

            from zoneinfo import ZoneInfo
            tz = ZoneInfo(settings.timezone)
            from app.core.config import settings as s
            late_hr = timedelta(hours=s.late_threshold_hour, minutes=s.late_threshold_minute)
            for rec in attendance_rows:
                from app.models.employee import Employee
                emp = await db.get(Employee, rec.employee_id)
                en = emp.employee_number if emp else "?"
                tracking = emp.attendance_tracking if emp else True
                fe = rec.first_entry
                if fe:
                    fe_local = fe.astimezone(tz)
                    offset = fe_local - datetime.combine(rec.attendance_date, datetime.min.time()).replace(tzinfo=tz)
                    late_test = offset > late_hr
                    print(f"  {en}: status={rec.attendance_status}, "
                          f"in={fe_local.strftime('%H:%M')}, "
                          f"out={rec.last_exit.strftime('%H:%M') if rec.last_exit else '-'}, "
                          f"hours={float(rec.total_hours) if rec.total_hours else 'N/A'}, "
                          f"tracking={tracking}, late_offset={int(offset.total_seconds()//60)}min, "
                          f"late_thr={int(late_hr.total_seconds()//60)}min, late_test={late_test}")
                else:
                    print(f"  {en}: status={rec.attendance_status}, no first_entry")

            # Daily report
            r = await c.get(f"/api/v1/reports/daily?day={today_str}", headers=headers)
            check("Daily report returns 200", r.status_code == 200)
            if r.status_code == 200:
                report = r.json()
                emp_nums = [row.get("employee_number") for row in report]
                check("EMP001 in daily report", "EMP001" in emp_nums)
                check("EMP002 in daily report", "EMP002" in emp_nums)
                check("EMP004 in daily report", "EMP004" in emp_nums)
                check("EMP006 excluded (tracking=false)", "EMP006" not in emp_nums)
                # EMP005 has no events → no attendance record → not in daily report

                emp1 = next(r for r in report if r["employee_number"] == "EMP001")
                hours1 = emp1["total_hours"]
                check(f"EMP001 ~9h ({hours1})", hours1 is not None and 8.5 < hours1 < 9.5)
                check("EMP001 PRESENT (08:05 < 09:00)", emp1["attendance_status"] == "PRESENT")

                emp2 = next(r for r in report if r["employee_number"] == "EMP002")
                check("EMP002 LATE (09:20 > 09:00)", emp2["attendance_status"] == "LATE")

            # Late arrivals
            r = await c.get(f"/api/v1/reports/late-arrivals?start_date={today_str}&end_date={today_str}", headers=headers)
            check("Late arrivals 200", r.status_code == 200)
            if r.status_code == 200:
                late = r.json()
                late_nums = [row.get("employee_number") for row in late]
                check("EMP002 is late", "EMP002" in late_nums)
                check("EMP001 not late", "EMP001" not in late_nums)

            # Access events
            r = await c.get("/api/v1/access-events", headers=headers)
            check("Access events 200", r.status_code == 200)
            if r.status_code == 200:
                access_list = r.json()
                check("EMP006 events visible in access-events", any(ev.get("employee_number") == "EMP006" for ev in access_list))

            # Audit logs
            r = await c.get("/api/v1/audit-logs", headers=headers)
            check("Audit logs 200", r.status_code == 200)
            if r.status_code == 200:
                actions = [log.get("action") for log in r.json()]
                check("WEBHOOK_ACCEPTED logged", "WEBHOOK_ACCEPTED" in actions)
                check("REPORT_DAILY logged", "REPORT_DAILY" in actions)

    # --- Summary ---
    print("\n" + "=" * 60)
    print("EXPECTED RESULTS SUMMARY")
    print("=" * 60)
    print("""
  EMP001 Ahmed     ENTRY 08:05 -> PRESENT, ~9.0h
  EMP002 Sara      ENTRY 09:20 -> LATE,   ~7.8h  (after 09:00 threshold)
  EMP003 Mohammed  ACCESS_DENIED -> event recorded, no attendance impact
  EMP004 Nora      ENTRY 08:55 -> PRESENT, ~7.6h
  EMP005 Faisal    (no events) -> ABSENT (auto-generated)
  EMP006 Lama      ENTRY 08:40 -> excluded from reports (tracking=false)
    """)

    total = PASSED + FAILED
    print(f"RESULTS: {PASSED}/{total} passed, {FAILED} failed")
    print("=" * 60)
    return 1 if FAILED > 0 else 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
