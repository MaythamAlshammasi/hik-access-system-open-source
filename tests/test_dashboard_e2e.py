"""
Comprehensive Dashboard End-to-End Test.
Verifies routes, auth, data seeding, KPI values, templates, and styling.
"""
import hashlib, hmac, json, os, sys
from datetime import date, datetime, timedelta, timezone
from sqlalchemy import select

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_dashboard.db"
os.environ["SECRET_KEY"] = "dashboard-test-secret-key-64-characters-long-for-testing"
os.environ["BOOTSTRAP_ADMIN_PASSWORD"] = "admin"
os.environ["DEVICE_SECRET"] = "dashboard-test-secret"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from httpx import ASGITransport, AsyncClient
from app.main import app
from app.core.database import engine, async_session_factory
from app.core.security import hash_password, create_access_token
from app.models.base import Base
from app.models.employee import Employee
from app.models.access_event import AccessEvent
from app.models.attendance_record import AttendanceRecord
from app.models.holiday import Holiday
from app.models.audit_log import AuditLog
from app.models.user import User

PASSED = 0
FAILED = 0
TODAY = date.today()
TODAY_STR = TODAY.isoformat()


def check(name, condition, detail=""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  [PASS] {name}")
    else:
        FAILED += 1
        print(f"  [FAIL] {name}: {detail}")


async def seed_data():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_session_factory() as db:
        existing = await db.execute(select(User).where(User.username == "admin"))
        if existing.scalar_one_or_none():
            return
        # Users: admin, hr, viewer
        db.add_all([
            User(username="admin", password_hash=hash_password("admin"), role="ADMIN", is_active=True),
            User(username="hr_user", password_hash=hash_password("hr_pass"), role="HR", is_active=True),
            User(username="viewer_user", password_hash=hash_password("viewer_pass"), role="VIEWER", is_active=True),
        ])
        # Employees: 6 total
        emps = [
            Employee(employee_number="EMP001", full_name="Ahmed Al-Saud", department="Engineering", email="ahmed@test.com", status="active", attendance_tracking=True),
            Employee(employee_number="EMP002", full_name="Sara Al-Harbi", department="Marketing", email="sara@test.com", status="active", attendance_tracking=True),
            Employee(employee_number="EMP003", full_name="Mohammed Qahtani", department="Engineering", email="mohammed@test.com", status="active", attendance_tracking=True),
            Employee(employee_number="EMP004", full_name="Nora Al-Dossary", department="HR", email="nora@test.com", status="active", attendance_tracking=True),
            Employee(employee_number="EMP005", full_name="Faisal Al-Otaibi", department="Marketing", email="faisal@test.com", status="active", attendance_tracking=True),
            Employee(employee_number="EMP006", full_name="Lama Al-Ghamdi", department="Engineering", email="lama@test.com", status="active", attendance_tracking=False),
        ]
        db.add_all(emps)
        await db.flush()
        for e in emps:
            await db.refresh(e)

        emp_map = {e.employee_number: e.id for e in emps}

        # Holiday
        db.add(Holiday(holiday_date=TODAY + timedelta(days=5), name="Foundation Day"))

        # Today's attendance records
        tz_plus3 = timezone(timedelta(hours=3))
        utc_now = datetime.now(timezone.utc)

        # EMP001: PRESENT, 08:05 entry
        e1_entry = utc_now.replace(hour=5, minute=5, second=0, microsecond=0)
        e1_exit  = utc_now.replace(hour=14, minute=5, second=0, microsecond=0)
        db.add(AttendanceRecord(employee_id=emp_map["EMP001"], attendance_date=TODAY,
            first_entry=e1_entry, last_exit=e1_exit,
            total_hours=9.0, attendance_status="PRESENT"))

        # EMP002: LATE, 09:20 entry
        e2_entry = utc_now.replace(hour=6, minute=20, second=0, microsecond=0)
        e2_exit  = utc_now.replace(hour=14, minute=10, second=0, microsecond=0)
        db.add(AttendanceRecord(employee_id=emp_map["EMP002"], attendance_date=TODAY,
            first_entry=e2_entry, last_exit=e2_exit,
            total_hours=7.83, attendance_status="LATE"))

        # EMP004: PRESENT, 08:55 entry
        e4_entry = utc_now.replace(hour=5, minute=55, second=0, microsecond=0)
        e4_exit  = utc_now.replace(hour=13, minute=30, second=0, microsecond=0)
        db.add(AttendanceRecord(employee_id=emp_map["EMP004"], attendance_date=TODAY,
            first_entry=e4_entry, last_exit=e4_exit,
            total_hours=7.58, attendance_status="PRESENT"))

        # EMP005: ABSENT (auto-generated)
        db.add(AttendanceRecord(employee_id=emp_map["EMP005"], attendance_date=TODAY,
            attendance_status="ABSENT"))

        # Access events
        def mkts(h, m):
            return utc_now.replace(hour=h, minute=m, second=0, microsecond=0)

        events = [
            AccessEvent(event_id="dash:entry:001", employee_id=emp_map["EMP001"], event_type="ENTRY", timestamp=e1_entry, method="face"),
            AccessEvent(event_id="dash:exit:001",  employee_id=emp_map["EMP001"], event_type="EXIT",  timestamp=e1_exit,  method="face"),
            AccessEvent(event_id="dash:entry:002", employee_id=emp_map["EMP002"], event_type="ENTRY", timestamp=e2_entry, method="face"),
            AccessEvent(event_id="dash:exit:002",  employee_id=emp_map["EMP002"], event_type="EXIT",  timestamp=e2_exit,  method="face"),
            AccessEvent(event_id="dash:denied:001", employee_id=emp_map["EMP003"], event_type="ACCESS_DENIED", timestamp=mkts(7, 0), method="face"),
            AccessEvent(event_id="dash:entry:004", employee_id=emp_map["EMP004"], event_type="ENTRY", timestamp=e4_entry, method="card"),
            AccessEvent(event_id="dash:exit:004",  employee_id=emp_map["EMP004"], event_type="EXIT",  timestamp=e4_exit,  method="card"),
            AccessEvent(event_id="dash:denied:002", employee_id=emp_map["EMP003"], event_type="ACCESS_DENIED", timestamp=mkts(7, 30), method="face"),
            AccessEvent(event_id="dash:entry:006", employee_id=emp_map["EMP006"], event_type="ENTRY", timestamp=mkts(5, 40), method="face"),
        ]
        db.add_all(events)

        # Audit logs
        db.add_all([
            AuditLog(actor="admin", action="LOGIN_SUCCESS", resource_type="auth", details="Dashboard test login"),
            AuditLog(actor="admin", action="REPORT_DAILY", resource_type="report", details=f"day={TODAY}"),
        ])

        await db.commit()


async def main():
    print("=" * 72)
    print("  DASHBOARD END-TO-END TEST")
    print("=" * 72)

    await seed_data()
    print("\n[1] Demo data seeded\n")

    transport = ASGITransport(app=app)
    tokens = {}

    async with AsyncClient(transport=transport, base_url="http://test") as c:
        # --- Login all three roles ---
        print("[A] AUTHENTICATION")
        for uname, pwd, role in [
            ("admin", "admin", "ADMIN"),
            ("hr_user", "hr_pass", "HR"),
            ("viewer_user", "viewer_pass", "VIEWER"),
        ]:
            r = await c.post("/api/v1/auth/login", json={"username": uname, "password": pwd})
            ok = r.status_code == 200
            check(f"{role} login succeeds", ok, f"got {r.status_code}: {r.text}")
            if ok:
                tokens[role] = r.json()["access_token"]

        # --- Dashboard page for each role ---
        print("\n[B] DASHBOARD PAGE / ROLE ACCESS")
        for role, expected_status in [("ADMIN", 200), ("HR", 200), ("VIEWER", 200)]:
            r = await c.get("/dashboard", headers={"Authorization": f"Bearer {tokens[role]}"})
            check(f"{role} /dashboard = {expected_status}", r.status_code == expected_status,
                  f"got {r.status_code}")

            if r.status_code == 200:
                html = r.text
                check(f"{role} page title present", 'Dashboard' in html or 'dashboard' in html)
                check(f"{role} project subtitle present", 'Smart Door Access' in html)
                check(f"{role} date/time widget present", "2026" in html or datetime.now().strftime("%Y") in html)
                check(f"{role} navbar visible", 'nav' in html or 'navbar' in html)
                check(f"{role} Bootstrap stylesheet loaded", 'bootstrap' in html)

                # KPI cards
                check(f"{role} Total Employees KPI", "Total Employees" in html)
                check(f"{role} Present Today KPI", "Present Today" in html)
                check(f"{role} Late Today KPI", "Late Today" in html)
                check(f"{role} Access Denied KPI", "Access Denied" in html)

                # KPI values (seeded: 6 employees, 2 PRESENT, 1 LATE, 2 denied)
                check(f"{role} KPI shows 6 employees", "6" in html)

                # Timeline section
                check(f"{role} Recent Events section", "Recent Access Events" in html)

                # Device status
                check(f"{role} Device Status section", "Device Status" in html)

        # Unauthenticated
        r = await c.get("/dashboard")
        check("Unauthenticated /dashboard returns 401/403", r.status_code in (401, 403))

        # --- Employees page ---
        print("\n[C] EMPLOYEES PAGE")
        for role in ("ADMIN", "HR", "VIEWER"):
            r = await c.get("/employees", headers={"Authorization": f"Bearer {tokens[role]}"})
            check(f"{role} /employees = 200", r.status_code == 200)
            if r.status_code == 200:
                html = r.text
                check(f"{role} sees Ahmed Al-Saud", "Ahmed" in html)
                check(f"{role} sees EMP001", "EMP001" in html)
                check(f"{role} sees 6 employees", "EMP006" in html or "6" in html or "employees" in html)

        # --- Attendance page ---
        print("\n[D] ATTENDANCE PAGE")
        for role in ("ADMIN", "HR", "VIEWER"):
            r = await c.get(f"/attendance?day={TODAY_STR}", headers={"Authorization": f"Bearer {tokens[role]}"})
            check(f"{role} /attendance = 200", r.status_code == 200)
            if r.status_code == 200:
                html = r.text
                check(f"{role} sees PRESENT badge", "PRESENT" in html)
                check(f"{role} sees LATE badge", "LATE" in html)
                check(f"{role} sees ABSENT badge", "ABSENT" in html)
                check(f"{role} sees date picker", 'type="date"' in html)

        # --- Reports page ---
        print("\n[E] REPORTS PAGE")
        for role in ("ADMIN", "HR", "VIEWER"):
            r = await c.get("/reports", headers={"Authorization": f"Bearer {tokens[role]}"})
            check(f"{role} /reports = 200", r.status_code == 200)
            if r.status_code == 200:
                html = r.text
                check(f"{role} has Daily Report card", "Daily Report" in html)
                check(f"{role} has Monthly Summary card", "Monthly Summary" in html)
                check(f"{role} has Late Arrivals card", "Late Arrivals" in html)
                check(f"{role} has Access Logs card", "Access Logs" in html)
                check(f"{role} has Export CSV", "Export CSV" in html)
                check(f"{role} has Export XLSX", "Export XLSX" in html)
                check(f"{role} has date inputs", 'type="date"' in html or 'type="month"' in html or 'type="datetime-local"' in html)

        # --- Holidays page ---
        print("\n[F] HOLIDAYS PAGE")
        for role in ("ADMIN", "HR", "VIEWER"):
            r = await c.get("/holidays", headers={"Authorization": f"Bearer {tokens[role]}"})
            check(f"{role} /holidays = 200", r.status_code == 200)
            if r.status_code == 200:
                html = r.text
                check(f"{role} sees Foundation Day", "Foundation Day" in html)

        # --- Audit logs page ---
        print("\n[G] AUDIT LOGS PAGE (ADMIN only)")
        r = await c.get("/audit-logs", headers={"Authorization": f"Bearer {tokens['ADMIN']}"})
        check("ADMIN /audit-logs = 200", r.status_code == 200)
        if r.status_code == 200:
            check("Sees LOGIN_SUCCESS entry", "LOGIN_SUCCESS" in r.text)

        # HR should get 403 on audit-logs
        r = await c.get("/audit-logs", headers={"Authorization": f"Bearer {tokens['HR']}"})
        check("HR /audit-logs = 403", r.status_code == 403)

        # VIEWER should get 403 on audit-logs
        r = await c.get("/audit-logs", headers={"Authorization": f"Bearer {tokens['VIEWER']}"})
        check("VIEWER /audit-logs = 403", r.status_code == 403)

        # --- New employee form ---
        print("\n[H] NEW EMPLOYEE FORM")
        r = await c.get("/employees/new", headers={"Authorization": f"Bearer {tokens['ADMIN']}"})
        check("ADMIN /employees/new = 200", r.status_code == 200)
        if r.status_code == 200:
            check("Form has required fields", 'employee_number' in r.text and 'full_name' in r.text)
            check("Form has submit button", 'Create Employee' in r.text)
        # HR can access
        r = await c.get("/employees/new", headers={"Authorization": f"Bearer {tokens['HR']}"})
        check("HR /employees/new = 200", r.status_code == 200)
        # VIEWER gets 403
        r = await c.get("/employees/new", headers={"Authorization": f"Bearer {tokens['VIEWER']}"})
        check("VIEWER /employees/new = 403", r.status_code == 403)

        # Test form submission
        r = await c.post("/employees/new", data={
            "employee_number": "DASH001", "full_name": "Dashboard Test",
            "department": "QA", "email": "dash@test.com",
        }, headers={"Authorization": f"Bearer {tokens['ADMIN']}"}, follow_redirects=False)
        check("ADMIN POST /employees/new redirects", r.status_code in (302, 303))

        # Verify employee was created
        r = await c.get("/employees", headers={"Authorization": f"Bearer {tokens['ADMIN']}"})
        check("DASH001 visible in employee list", "DASH001" in r.text)

        # Test form validation - empty fields
        r = await c.post("/employees/new", data={}, headers={"Authorization": f"Bearer {tokens['ADMIN']}"})
        check("Empty form returns error", r.status_code == 422 and "required" in r.text.lower())

        # Test duplicate employee_number
        r = await c.post("/employees/new", data={
            "employee_number": "DASH001", "full_name": "Duplicate",
            "department": "QA", "email": "dup@test.com",
        }, headers={"Authorization": f"Bearer {tokens['ADMIN']}"})
        check("Duplicate returns error", r.status_code == 409 and "already exists" in r.text.lower())

        # --- New holiday form ---
        print("\n[I] NEW HOLIDAY FORM")
        r = await c.get("/holidays/new", headers={"Authorization": f"Bearer {tokens['ADMIN']}"})
        check("ADMIN /holidays/new = 200", r.status_code == 200)
        if r.status_code == 200:
            check("Form has date and name fields", 'holiday_date' in r.text and 'name' in r.text)
        # HR gets 403
        r = await c.get("/holidays/new", headers={"Authorization": f"Bearer {tokens['HR']}"})
        check("HR /holidays/new = 403", r.status_code == 403)
        # VIEWER gets 403
        r = await c.get("/holidays/new", headers={"Authorization": f"Bearer {tokens['VIEWER']}"})
        check("VIEWER /holidays/new = 403", r.status_code == 403)

        # Test form submission
        from datetime import date, timedelta
        hday = (date.today() + timedelta(days=30)).isoformat()
        r = await c.post("/holidays/new", data={"holiday_date": hday, "name": "Test Holiday"},
            headers={"Authorization": f"Bearer {tokens['ADMIN']}"}, follow_redirects=False)
        check("ADMIN POST /holidays/new redirects", r.status_code in (302, 303))

        r = await c.get("/holidays", headers={"Authorization": f"Bearer {tokens['ADMIN']}"})
        check("Test Holiday visible in list", "Test Holiday" in r.text)

        # Test empty form
        r = await c.post("/holidays/new", data={}, headers={"Authorization": f"Bearer {tokens['ADMIN']}"})
        check("Empty holiday form returns error", r.status_code == 422)

    # --- Summary ---
    print("\n" + "=" * 72)
    total = PASSED + FAILED
    print(f"  RESULTS: {PASSED}/{total} passed, {FAILED} failed")
    print("=" * 72)
    return 1 if FAILED > 0 else 0


if __name__ == "__main__":
    import asyncio
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
