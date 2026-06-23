# QUICK REFERENCE — Setup, Development, Test, Demo, Deploy

## First-Time Setup

```bash
# Clone the repository
git clone <repo-url> hik-access-system
cd hik-access-system

# Create environment config
cp .env.example .env

# Edit .env with your settings:
#   SECRET_KEY=<64-char-random>
#   BOOTSTRAP_ADMIN_PASSWORD=<initial-admin-password>
#   DATABASE_URL=postgresql+asyncpg://hikaccess:<db-password>@localhost:5432/hikaccess
#   DEVICE_HOST=<hikvision-ip>
#   DEVICE_SECRET=<webhook-signing-secret>
```

## Local Development

### Prerequisites
- Python 3.12+ (recommended: Python 3.12/3.13)
- PostgreSQL 16 running on localhost:5432
- OR SQLite for development without PostgreSQL

### Setup
```bash
cd hik-access-system

# Create virtual environment
python -m venv .venv
.venv\Scripts\activate       # Windows
source .venv/bin/activate    # Linux/macOS

# Install dependencies
pip install -r requirements.txt

# Set environment variables (Windows PowerShell)
$env:DATABASE_URL="postgresql+asyncpg://hikaccess:<db-password>@localhost:5432/hikaccess"
$env:BOOTSTRAP_ADMIN_PASSWORD="admin"
$env:SECRET_KEY="your-64-char-secret-key"
$env:DEVICE_SECRET="your-device-secret"

# Or set environment variables (Linux/macOS)
# export DATABASE_URL="postgresql+asyncpg://hikaccess:<db-password>@localhost:5432/hikaccess"
# export BOOTSTRAP_ADMIN_PASSWORD="admin"
# export SECRET_KEY="your-64-char-secret-key"
# export DEVICE_SECRET="your-device-secret"

# Run Alembic migrations (optional — app auto-creates tables at startup)
alembic upgrade head

# Start development server
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### SQLite Development (No PostgreSQL Required)
```bash
cd hik-access-system
$env:DATABASE_URL="sqlite+aiosqlite:///./dev.db"
$env:BOOTSTRAP_ADMIN_PASSWORD="admin"
$env:SECRET_KEY="dev-secret-key"
$env:DEVICE_SECRET="dev-secret"
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Running Tests

```bash
cd hik-access-system
$env:PYTHONPATH="$((Get-Item .).FullName)"

# Run all unit tests (48 tests)
python -m pytest -v --tb=short

# Run a specific test file
python -m pytest tests/test_datetime_utils.py -v --tb=short

# Run ASGI smoke tests (40 tests)
python -u tests/smoke_test_asgi.py

# Run all tests at once
python -m pytest -v --tb=short && python -u tests/smoke_test_asgi.py
```

## Running Demo Scenario

The demo scenario simulates 8 webhook events for 6 employees and verifies attendance, reports, and PDPL exclusion.

```bash
cd hik-access-system

# Set environment variables (Windows PowerShell)
$env:DATABASE_URL="sqlite+aiosqlite:///./demo.db"
$env:BOOTSTRAP_ADMIN_PASSWORD="admin"
$env:DEVICE_SECRET="demo-secret-456"
$env:SECRET_KEY="demo-secret-key"

# Run the full demo scenario
$env:PYTHONPATH="$((Get-Item .).FullName)"
python scripts/run_demo_scenario.py

# Expected output: 24/24 passed, 0 failed
```

### Individual Demo Scripts
```bash
# Seed demo data (EMP001-EMP006, admin user)
python scripts/seed_demo_data.py

# Send a single webhook event
python scripts/send_demo_event.py --employee EMP001 --event ENTRY --timestamp "2026-06-08T08:05:00+03:00"

# For more options:
python scripts/send_demo_event.py --help
```

## Docker Deployment

### Production
```bash
cd hik-access-system

# Build and start
docker compose up --build

# Open http://localhost:8000/dashboard
# Login: admin / <BOOTSTRAP_ADMIN_PASSWORD>

# Run in background
docker compose up --build -d

# View logs
docker compose logs -f app

# Stop
docker compose down

# Stop and remove volumes (reset database)
docker compose down -v
```

### Docker Configuration
- The `docker-compose.yml` at the project root starts PostgreSQL 16 + the application
- Database credentials: `hikaccess` / `<your-password>` / `hikaccess` (database)
- `SECRET_KEY` default is a placeholder — change it for production
- `BOOTSTRAP_ADMIN_PASSWORD` defaults to `admin` — change it for production
- Device variables (`DEVICE_*`) are NOT included in `docker-compose.yml` by default — add them to the `app` service's `environment:` section

### Adding Device Configuration to Docker
Edit `docker-compose.yml` and add under `app.environment:`:
```yaml
      DEVICE_HOST: 192.168.1.100
      DEVICE_PORT: 443
      DEVICE_USERNAME: admin
      DEVICE_PASSWORD: <device-password>
      DEVICE_SERIAL: DS-K1T342MFWX-E1-XXXXXX
      DEVICE_SECRET: <webhook-secret>
      DEVICE_USE_HTTPS: "true"
```

### Health Check
```bash
# API health
curl http://localhost:8000/
# Response: {"message":"Hik Access System API","version":"1.0.0"}

# Device health
curl http://localhost:8000/api/v1/device/health
# Response: {"online":true/false,"message":"..."}
```

## MCP Tools

Start the MCP server for AI assistant integration:
```bash
cd hik-access-system
$env:DATABASE_URL="sqlite+aiosqlite:///./dev.db"
python mcp_server.py
```

Then configure your AI assistant to use `mcp_server.py` as a stdio MCP server.

## First Login

1. Open http://localhost:8000/dashboard
2. Login with username `admin` and password from `BOOTSTRAP_ADMIN_PASSWORD`
3. Use `POST /api/v1/auth/login` for API authentication (returns JWT)

## Useful API Endpoints

| Method | Path | Auth Required | Description |
|--------|------|---------------|-------------|
| POST | `/api/v1/auth/login` | No | Get JWT token |
| GET | `/api/v1/employees` | Yes | List employees |
| POST | `/api/v1/employees` | ADMIN/HR | Create employee |
| POST | `/api/v1/access-events/webhook` | No (HMAC) | Ingest device event |
| GET | `/api/v1/attendance/daily?day=YYYY-MM-DD` | Yes | Daily attendance |
| GET | `/api/v1/reports/daily?day=YYYY-MM-DD` | Yes | Daily report |
| GET | `/api/v1/device/health` | Yes | Device status |
| POST | `/api/v1/device/sync` | Yes | Trigger reconciliation |
| GET | `/api/v1/audit-logs` | ADMIN | View audit trail |
