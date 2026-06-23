"""
Comprehensive smoke test suite for Hik Access System.
Runs against a test SQLite instance, then against the live FastAPI app.

Usage:
    # With app running on SQLite:
    $env:DATABASE_URL="sqlite+aiosqlite:///./test_smoke.db"
    python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 &
    python tests/smoke_test.py
"""

import asyncio
import hashlib
import hmac
import json
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urljoin

import httpx

BASE_URL = os.environ.get("SMOKE_TEST_URL", "http://127.0.0.1:8000")
DEVICE_SECRET = os.environ.get("DEVICE_SECRET", "test-secret-123")
ADMIN_PASS = os.environ.get("BOOTSTRAP_ADMIN_PASSWORD", "admin")

PASSED = 0
FAILED = 0
SKIPPED = 0


def check(name: str, condition: bool, detail: str = ""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  [PASS] {name}")
    else:
        FAILED += 1
        print(f"  [FAIL] {name}: {detail}")


async def main():
    global PASSED, FAILED, SKIPPED
    client = httpx.AsyncClient(base_url=BASE_URL, timeout=30)
    token = None

    print("=" * 60)
    print("HIK ACCESS SYSTEM — SMOKE TEST SUITE")
    print("=" * 60)

    # ── Health check ──
    print("\n[1] SERVER HEALTH")
    try:
        r = await client.get("/")
        check("Root endpoint", r.status_code == 200)
    except Exception as e:
        check("Server reachable", False, str(e))
        await client.aclose()
        return

    # ── OpenAPI docs ──
    print("\n[2] OPENAPI DOCS")
    r = await client.get("/openapi.json")
    check("OpenAPI schema loads", r.status_code == 200)
    r = await client.get("/docs")
    check("Swagger UI loads", r.status_code == 200)

    # ── Auth ──
    print("\n[3] AUTHENTICATION")
    r = await client.post("/api/v1/auth/login", json={"username": "admin", "password": ADMIN_PASS})
    check("Login succeeds", r.status_code == 200, f"got {r.status_code}: {r.text[:100]}")
    if r.status_code == 200:
        token = r.json()["access_token"]
        check("Token is returned", bool(token))
        check("Role is ADMIN", r.json().get("role") == "ADMIN")

    r = await client.post("/api/v1/auth/login", json={"username": "admin", "password": "wrong"})
    check("Login with wrong password returns 401", r.status_code == 401)

    # ── Employees (no auth) ──
    print("\n[4] EMPLOYEES — UNAUTHENTICATED")
    r = await client.get("/api/v1/employees")
    check("List employees without token returns 403", r.status_code == 403)

    # ── Employees (with auth) ──
    print("\n[5] EMPLOYEES — AUTHENTICATED")
    headers = {"Authorization": f"Bearer {token}"}
    r = await client.get("/api/v1/employees", headers=headers)
    check("List employees", r.status_code == 200)

    emp1 = {"employee_number": "SMK001", "full_name": "Smoke Test One", "department": "QA", "email": "smoke1@test.com"}
    r = await client.post("/api/v1/employees", json=emp1, headers=headers)
    check("Create employee SMK001", r.status_code == 201, f"got {r.status_code}: {r.text[:100]}")
    emp1_id = r.json().get("id") if r.status_code == 201 else None

    emp2 = {"employee_number": "SMK002", "full_name": "Smoke Test Two", "department": "QA", "email": "smoke2@test.com", "attendance_tracking": False}
    r = await client.post("/api/v1/employees", json=emp2, headers=headers)
    check("Create employee SMK002 (no tracking)", r.status_code == 201)
    emp2_id = r.json().get("id") if r.status_code == 201 else None

    # ── Device ──
    print("\n[6] DEVICE")
    r = await client.get("/api/v1/device/health", headers=headers)
    check("Device health returns OK", r.status_code == 200)
    if r.status_code == 200:
        check("Device health has online field", "online" in r.json())
        check("Device health has message field", "message" in r.json())

    r = await client.post("/api/v1/device/sync", headers=headers)
    check("Device sync returns result", r.status_code == 200)
    if r.status_code == 200:
        check("Sync result has status field", "status" in r.json())

    # ── Access events webhook (valid signature) ──
    print("\n[7] WEBHOOK — VALID SIGNATURE")
    webhook_body = {
        "employee_number": "SMK001",
        "event_type": "entry",
        "method": "face",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "device_serial": "SMOKE-TEST-001",
        "event_id": f"smoke:entry:{int(time.time())}",
    }
    raw = json.dumps(webhook_body, separators=(",", ":")).encode()
    sig = hmac.new(DEVICE_SECRET.encode(), raw, hashlib.sha256).hexdigest()
    r = await client.post(
        "/api/v1/access-events/webhook",
        content=raw,
        headers={"Content-Type": "application/json", "X-Event-Signature": sig},
    )
    check("Webhook with valid signature accepted", r.status_code == 201, f"got {r.status_code}: {r.text[:100]}")
    if r.status_code == 201:
        check("Webhook returns accepted status", r.json().get("status") == "accepted")

    # ── Access events webhook (invalid signature) ──
    print("\n[8] WEBHOOK — INVALID SIGNATURE")
    bad_sig = "deadbeef" * 8
    r = await client.post(
        "/api/v1/access-events/webhook",
        content=raw,
        headers={"Content-Type": "application/json", "X-Event-Signature": bad_sig},
    )
    check("Webhook with invalid signature returns 401", r.status_code == 401, f"got {r.status_code}")

    # ── Access events webhook (no signature) ──
    print("\n[9] WEBHOOK — NO SIGNATURE (when secret set)")
    # DEVICE_SECRET is set in env, so verification is enforced
    r = await client.post(
        "/api/v1/access-events/webhook",
        content=raw,
        headers={"Content-Type": "application/json"},
    )
    check("Webhook without signature returns 401", r.status_code == 401, f"got {r.status_code}")

    # ── Duplicate webhook ──
    print("\n[10] WEBHOOK — DUPLICATE")
    r = await client.post(
        "/api/v1/access-events/webhook",
        content=raw,
        headers={"Content-Type": "application/json", "X-Event-Signature": sig},
    )
    check("Duplicate webhook returns skipped", r.status_code == 201)
    if r.status_code == 201:
        check("Duplicate status is skipped", r.json().get("status") == "skipped")

    # ── Access events list ──
    print("\n[11] ACCESS EVENTS")
    r = await client.get("/api/v1/access-events", headers=headers)
    check("List access events", r.status_code == 200)
    if r.status_code == 200:
        check("Events list is non-empty", len(r.json()) > 0)

    # ── Reports ──
    print("\n[12] REPORTS")
    today_str = date.today().isoformat()

    r = await client.get(f"/api/v1/reports/daily?day={today_str}", headers=headers)
    check("Daily report", r.status_code == 200)

    r = await client.get(f"/api/v1/reports/monthly?year={date.today().year}&month={date.today().month}", headers=headers)
    check("Monthly report", r.status_code == 200)

    r = await client.get(f"/api/v1/reports/late-arrivals?start_date={today_str}&end_date={today_str}", headers=headers)
    check("Late arrivals report", r.status_code == 200)

    now = datetime.now(timezone.utc)
    start = (now - timedelta(days=1)).isoformat()
    end = (now + timedelta(days=1)).isoformat()
    r = await client.get(f"/api/v1/reports/access-logs?start={start}&end={end}", headers=headers)
    check("Access logs report", r.status_code == 200)

    r = await client.get(f"/api/v1/reports/export?format=csv&start_date={today_str}&end_date={today_str}", headers=headers)
    check("CSV export", r.status_code == 200)
    if r.status_code == 200:
        check("CSV content-type", "text/csv" in r.headers.get("content-type", ""))

    r = await client.get(f"/api/v1/reports/export?format=xlsx&start_date={today_str}&end_date={today_str}", headers=headers)
    check("XLSX export", r.status_code == 200)

    # ── PDPL verification ──
    print("\n[13] PDPL COMPLIANCE")
    # SMK002 has attendance_tracking=False
    # They should NOT appear in reports
    r = await client.get(f"/api/v1/reports/daily?day={today_str}", headers=headers)
    if r.status_code == 200:
        emp_numbers = [row.get("employee_number") for row in r.json()]
        check("SMK002 excluded from daily report", "SMK002" not in emp_numbers)

    r = await client.get(f"/api/v1/reports/access-logs?start={start}&end={end}", headers=headers)
    if r.status_code == 200:
        emp_numbers = [row.get("employee_number") for row in r.json()]
        check("SMK002 excluded from access logs", "SMK002" not in emp_numbers)

    # ── Dashboard ──
    print("\n[14] DASHBOARD PAGES")
    r = await client.get("/dashboard", headers=headers)
    check("Dashboard page", r.status_code == 200)

    r = await client.get("/employees", headers=headers)
    check("Employees page", r.status_code == 200)

    r = await client.get("/attendance", headers=headers)
    check("Attendance page", r.status_code == 200)

    r = await client.get("/holidays", headers=headers)
    check("Holidays page", r.status_code == 200)

    r = await client.get("/audit-logs", headers=headers)
    check("Audit logs page", r.status_code == 200)

    # ── Audit logs ──
    print("\n[15] AUDIT LOGS")
    r = await client.get("/api/v1/audit-logs", headers=headers)
    check("Audit logs list", r.status_code == 200)
    if r.status_code == 200:
        logs = r.json()
        actions = [log.get("action") for log in logs]
        check("LOGIN_SUCCESS logged", "LOGIN_SUCCESS" in actions)
        check("WEBHOOK_ACCEPTED logged", "WEBHOOK_ACCEPTED" in actions)
        check("WEBHOOK_SKIPPED logged", "WEBHOOK_SKIPPED" in actions)
        check("REPORT_DAILY logged", "REPORT_DAILY" in actions)

    # ── Summary ──
    print("\n" + "=" * 60)
    total = PASSED + FAILED
    print(f"SMOKE TEST RESULTS: {PASSED}/{total} passed, {FAILED} failed")
    print("=" * 60)

    await client.aclose()
    return 1 if FAILED > 0 else 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
