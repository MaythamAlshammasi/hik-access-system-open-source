# Local Demo Testing Guide

Test the Hik Access System entirely offline — no physical Hikvision device needed.

## Prerequisites

- Python 3.12+ with dependencies installed (`pip install -r requirements.txt`)
- PostgreSQL running on `localhost:5432`, **or** use SQLite for quick testing

## Quick Start (SQLite — no PostgreSQL required)

```powershell
cd hik-access-system
$env:PYTHONPATH="$PWD"
$env:DATABASE_URL="sqlite+aiosqlite:///./demo.db"
$env:SECRET_KEY="a-random-64-char-secret-key-for-demo"
$env:DEVICE_SECRET="demo-secret-456"
$env:BOOTSTRAP_ADMIN_PASSWORD="admin"

# 1. Seed demo data
python scripts/seed_demo_data.py

# 2. Start the server
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Start with PostgreSQL

```powershell
# Make sure PostgreSQL is running, then:
alembic upgrade head
python scripts/seed_demo_data.py
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## URLs to Open

| URL | Description |
|-----|-------------|
| http://127.0.0.1:8000/docs | Swagger UI — interact with all API endpoints |
| http://127.0.0.1:8000/dashboard | Dashboard — attendance stats, device status |
| http://127.0.0.1:8000/employees | Employee list |
| http://127.0.0.1:8000/attendance | Daily attendance view |
| http://127.0.0.1:8000/reports | Report filters |
| http://127.0.0.1:8000/api/v1/device/health | Device health check (shows offline — expected) |

## Send One Demo Event

```powershell
cd hik-access-system
$env:PYTHONPATH="$PWD"
$env:DEVICE_SECRET="demo-secret-456"

# ENTRY — employee arrives
python scripts/send_demo_event.py --employee EMP001 --event ENTRY --timestamp "2026-06-08T08:05:00+03:00"

# EXIT — employee leaves
python scripts/send_demo_event.py --employee EMP001 --event EXIT --timestamp "2026-06-08T17:05:00+03:00"

# ACCESS_DENIED — unauthorised attempt
python scripts/send_demo_event.py --employee EMP003 --event ACCESS_DENIED --method card

# LATE arrival (after 09:00)
python scripts/send_demo_event.py --employee EMP002 --event ENTRY --timestamp "2026-06-08T09:20:00+03:00"
```

## Run the Full Demo Scenario

```powershell
cd hik-access-system
$env:PYTHONPATH="$PWD"
$env:DATABASE_URL="sqlite+aiosqlite:///./demo.db"
$env:SECRET_KEY="a-random-64-char-secret-key-for-demo"
$env:DEVICE_SECRET="demo-secret-456"
$env:BOOTSTRAP_ADMIN_PASSWORD="admin"

python scripts/run_demo_scenario.py
```

This script:
1. Seeds 6 demo employees
2. Sends 8 signed webhook events (ENTRY/EXIT/ACCESS_DENIED)
3. Verifies attendance records, reports, and audit logs
4. Confirms PDPL exclusion (EMP006 with `attendance_tracking=False`)

## What to Expect

### Device Health
`GET /api/v1/device/health` returns `{"online": false, "message": "Device not configured"}` until the real Hikvision DS-K1T342MFWX-E1 arrives. All other features work without it.

### Attendance Results (demo scenario)

| Employee | Entry | Exit | Status | Hours | Notes |
|----------|-------|------|--------|-------|-------|
| EMP001 Ahmed | 08:05 | 17:05 | PRESENT | 9.0h | On time |
| EMP002 Sara | 09:20 | 17:10 | LATE | 7.8h | After 09:00 threshold |
| EMP003 Mohammed | — | — | — | — | ACCESS_DENIED logged, no attendance |
| EMP004 Nora | 08:55 | 16:30 | PRESENT | 7.6h | On time |
| EMP005 Faisal | — | — | ABSENT | — | No events |
| EMP006 Lama | 08:40 | — | — | — | excluded from reports (tracking=false) |

### Reports
- **Daily**: shows EMP001-004 with status and hours; EMP005 absent; EMP006 excluded
- **Late arrivals**: only EMP002 (09:20 entry > 09:00 threshold)
- **Access logs**: all events visible except EMP006's (PDPL)
- **CSV/XLSX**: download from `/api/v1/reports/export`

### PDPL Verification
- EMP006 (`attendance_tracking=False`) is **excluded** from all report endpoints and MCP presence tools
- EMP006 events **do appear** in the raw `/api/v1/access-events` list (direct event access is not filtered)
- No face images, fingerprints, or National IDs are stored

## Re-running

To reset demo data:
```powershell
Remove-Item -Force demo.db -ErrorAction SilentlyContinue
```

Then re-run seed and scenario scripts.
