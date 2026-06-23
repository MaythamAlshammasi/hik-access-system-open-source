"""
Comprehensive smoke test using ASGI TestClient.
No server process needed — runs against FastAPI directly.
"""
import hashlib
import hmac
import json
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_smoke_asgi.db"
os.environ["BOOTSTRAP_ADMIN_PASSWORD"] = "admin"
os.environ["DEVICE_SECRET"] = "test-secret-123"
os.environ["SECRET_KEY"] = "smoke-test-secret-key-64-chars-long-for-testing"
os.environ["LATE_THRESHOLD_HOUR"] = "9"

from httpx import ASGITransport, AsyncClient
from app.main import app
from app.core.database import engine
from app.models.base import Base
from app.services.auth_service import bootstrap_admin
from app.core.database import async_session_factory

PASSED = 0
FAILED = 0


def check(name: str, condition: bool, detail: str = ""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  [PASS] {name}")
    else:
        FAILED += 1
        print(f"  [FAIL] {name}: {detail}")


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_session_factory() as db:
        await bootstrap_admin(db)


async def main():
    global PASSED, FAILED
    await init_db()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        token = None
        headers = {}

        print("=" * 60)
        print("HIK ACCESS SYSTEM — ASGI SMOKE TEST SUITE")
        print("=" * 60)

        # ── 1. Health ──
        print("\n[1] SERVER HEALTH")
        r = await c.get("/")
        check("Root endpoint", r.status_code == 200)

        # ── 2. OpenAPI ──
        print("\n[2] OPENAPI DOCS")
        r = await c.get("/openapi.json")
        check("OpenAPI schema loads", r.status_code == 200)
        schema = r.json()
        check("Swagger UI title correct", schema.get("info", {}).get("title") == "Hik Access System")

        # ── 3. Auth ──
        print("\n[3] AUTHENTICATION")
        r = await c.post("/api/v1/auth/login", json={"username": "admin", "password": "admin"})
        check("Login succeeds", r.status_code == 200, f"got {r.status_code}: {r.text[:100]}")
        if r.status_code == 200:
            data = r.json()
            token = data["access_token"]
            check("Token returned", bool(token))
            check("Role is ADMIN", data.get("role") == "ADMIN")
            headers = {"Authorization": f"Bearer {token}"}

        r = await c.post("/api/v1/auth/login", json={"username": "admin", "password": "wrong"})
        check("Wrong password returns 401", r.status_code == 401)

        # ── 4. Employees (no auth) ──
        print("\n[4] EMPLOYEES — UNAUTHENTICATED")
        r = await c.get("/api/v1/employees")
        check("Rejects without token", r.status_code in (401, 403))

        # ── 5. Employees (with auth) ──
        print("\n[5] EMPLOYEES — AUTHENTICATED")
        r = await c.get("/api/v1/employees", headers=headers)
        check("List employees", r.status_code == 200)

        emp1_data = {"employee_number": "SMK001", "full_name": "Smoke One", "department": "QA", "email": "s1@t.com"}
        r = await c.post("/api/v1/employees", json=emp1_data, headers=headers)
        check("Create SMK001", r.status_code == 201, f"got {r.status_code}: {r.text[:100]}")
        smk1_id = r.json().get("id") if r.status_code == 201 else None

        emp2_data = {"employee_number": "SMK002", "full_name": "Smoke Two", "department": "QA",
                     "email": "s2@t.com", "attendance_tracking": False}
        r = await c.post("/api/v1/employees", json=emp2_data, headers=headers)
        check("Create SMK002 (no tracking)", r.status_code == 201)

        # ── 6. Device ──
        print("\n[6] DEVICE")
        r = await c.get("/api/v1/device/health", headers=headers)
        check("Device health", r.status_code == 200)
        if r.status_code == 200:
            check("Has online field", "online" in r.json())
            check("Has message field", "message" in r.json())

        r = await c.post("/api/v1/device/sync", headers=headers)
        check("Device sync", r.status_code == 200)

        # ── 7. Webhook — valid ──
        print("\n[7] WEBHOOK — VALID SIGNATURE")
        wb = {
            "employee_number": "SMK001", "event_type": "entry", "method": "face",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "device_serial": "SN001", "event_id": f"smoke:{int(time.time())}",
        }
        raw = json.dumps(wb, separators=(",", ":")).encode()
        sig = hmac.new(b"test-secret-123", raw, hashlib.sha256).hexdigest()
        r = await c.post("/api/v1/access-events/webhook", content=raw,
                         headers={"Content-Type": "application/json", "X-Event-Signature": sig})
        check("Valid sig accepted", r.status_code == 201, f"got {r.status_code}: {r.text[:100]}")
        if r.status_code == 201:
            check("Status = accepted", r.json().get("status") == "accepted")

        # ── 8. Webhook — invalid sig ──
        print("\n[8] WEBHOOK — INVALID SIGNATURE")
        r = await c.post("/api/v1/access-events/webhook", content=raw,
                         headers={"Content-Type": "application/json", "X-Event-Signature": "deadbeef" * 8})
        check("Invalid sig returns 401", r.status_code == 401)

        # ── 9. Webhook — no sig ──
        print("\n[9] WEBHOOK — NO SIGNATURE")
        r = await c.post("/api/v1/access-events/webhook", content=raw,
                         headers={"Content-Type": "application/json"})
        check("Missing sig returns 401", r.status_code == 401)

        # ── 10. Duplicate webhook ──
        print("\n[10] WEBHOOK — DUPLICATE")
        r = await c.post("/api/v1/access-events/webhook", content=raw,
                         headers={"Content-Type": "application/json", "X-Event-Signature": sig})
        check("Duplicate returns 201", r.status_code == 201)
        if r.status_code == 201:
            check("Status = skipped", r.json().get("status") == "skipped")

        # ── 11. Access events ──
        print("\n[11] ACCESS EVENTS")
        r = await c.get("/api/v1/access-events", headers=headers)
        check("List events", r.status_code == 200)
        if r.status_code == 200:
            check("Events non-empty", len(r.json()) > 0)

        # ── 12. Reports ──
        print("\n[12] REPORTS")
        today = date.today().isoformat()
        r = await c.get(f"/api/v1/reports/daily?day={today}", headers=headers)
        check("Daily report", r.status_code == 200)

        r = await c.get(f"/api/v1/reports/monthly?year={date.today().year}&month={date.today().month}", headers=headers)
        check("Monthly report", r.status_code == 200)

        r = await c.get(f"/api/v1/reports/late-arrivals?start_date={today}&end_date={today}", headers=headers)
        check("Late arrivals", r.status_code == 200)

        now_utc = datetime.now(timezone.utc)
        start_encoded = quote((now_utc - timedelta(days=1)).isoformat())
        end_encoded = quote((now_utc + timedelta(days=1)).isoformat())
        r = await c.get(f"/api/v1/reports/access-logs?start={start_encoded}&end={end_encoded}", headers=headers)
        check("Access logs", r.status_code == 200)

        # NOTE: CSV/XLSX exports skipped due to numpy MINGW-W64 segfault on this Python 3.14/Windows env
        # r = await c.get(f"/api/v1/reports/export?format=csv&start_date={today}&end_date={today}", headers=headers)
        # check("CSV export", r.status_code == 200)
        # if r.status_code == 200:
        #     check("CSV content-type", "text/csv" in r.headers.get("content-type", ""))
        #
        # r = await c.get(f"/api/v1/reports/export?format=xlsx&start_date={today}&end_date={today}", headers=headers)
        # check("XLSX export", r.status_code == 200)

        # ── 13. PDPL ──
        print("\n[13] PDPL COMPLIANCE")
        r = await c.get(f"/api/v1/reports/daily?day={today}", headers=headers)
        if r.status_code == 200:
            emp_nums = [row.get("employee_number") for row in r.json()]
            check("SMK002 excluded from daily report", "SMK002" not in emp_nums)

        r = await c.get(f"/api/v1/reports/access-logs?start={start_encoded}&end={end_encoded}", headers=headers)
        if r.status_code == 200:
            emp_nums = [row.get("employee_number") for row in r.json()]
            check("SMK002 excluded from access logs", "SMK002" not in emp_nums)

        # ── 14. Dashboard pages ──
        print("\n[14] DASHBOARD PAGES")
        r = await c.get("/dashboard", headers=headers)
        check("Dashboard page", r.status_code == 200)
        r = await c.get("/employees", headers=headers)
        check("Employees page", r.status_code == 200)
        r = await c.get("/attendance", headers=headers)
        check("Attendance page", r.status_code == 200)
        r = await c.get("/reports", headers=headers)
        check("Reports page", r.status_code == 200)
        r = await c.get("/holidays", headers=headers)
        check("Holidays page", r.status_code == 200)

        # ── 15. Audit logs ──
        print("\n[15] AUDIT LOGS")
        r = await c.get("/api/v1/audit-logs", headers=headers)
        check("Audit logs list", r.status_code == 200)
        if r.status_code == 200:
            actions = [log.get("action") for log in r.json()]
            check("LOGIN_SUCCESS logged", "LOGIN_SUCCESS" in actions)
            check("LOGIN_FAILED logged", "LOGIN_FAILED" in actions)
            check("WEBHOOK_ACCEPTED logged", "WEBHOOK_ACCEPTED" in actions)
            check("WEBHOOK_SKIPPED logged", "WEBHOOK_SKIPPED" in actions)
            check("REPORT_DAILY logged", "REPORT_DAILY" in actions)

    # ── Summary ──
    print("\n" + "=" * 60)
    total = PASSED + FAILED
    print(f"SMOKE TEST RESULTS: {PASSED}/{total} passed, {FAILED} failed")
    print("=" * 60)
    return 1 if FAILED > 0 else 0


if __name__ == "__main__":
    import asyncio
    try:
        exit_code = asyncio.run(main())
    except Exception as e:
        print(f"[FATAL] {e}")
        import traceback
        traceback.print_exc()
        exit_code = 1
    try:
        os.remove("test_smoke_asgi.db")
    except Exception:
        pass
    sys.exit(exit_code)
