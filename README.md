# Hik Access System

**Hik Access Control & Attendance Platform**

Enterprise-grade door access control and attendance management system integrating Hikvision DS-K1T342MFWX-E1 door controllers with a modern FastAPI backend, PostgreSQL storage, Docker deployment, and multi-provider AI assistant.

## Fresh PC — Setup from Scratch

### What You Need

| Item | Notes |
|------|-------|
| Windows 10/11 or Windows Server 2016+ | x64 or ARM64 |
| Docker Desktop | [Download](https://www.docker.com/products/docker-desktop/) |
| 4 GB+ RAM, 10 GB+ free disk | |
| Hikvision device IP & credentials | DS-K1T342MFWX-E1 or similar |

### Step 1: Install Docker Desktop

1. Download Docker Desktop from [docker.com](https://www.docker.com/products/docker-desktop/)
2. Run the installer, accept defaults, restart when prompted
3. Launch Docker Desktop, wait for the whale icon in system tray (turns steady)

### Step 2: Get the Code

Copy the `hik-access-system` folder to your PC (USB drive, network share, or git clone).

### Step 3: Run the Installer

**Right-click `install.bat` → Run as Administrator**

The installer will guide you through:

```
1. System requirements check
2. Hardware check
3. Configuration — prompts you for:
   - Hikvision device IP, port, username, password
   - Admin password
   - AI provider API keys (optional)
   - Teams bot settings (optional)
4. Creates .env file
5. Builds and starts Docker containers
6. Runs database migrations
7. Creates admin account
8. Verifies everything works
```

At the end you'll see a report like:

```
Overall Status : PASS
Dashboard: http://localhost:8000/dashboard
Login: admin / (your admin password)
```

### Step 4: Open Dashboard

Double-click `Start Hik Access System.bat` — this starts services and opens the browser.

Or open: **http://localhost:8000/dashboard**

### Step 5: First-Time Setup (in Dashboard)

1. **Log in** with admin credentials
2. Go to **Settings → Device** — verify Hikvision connection
3. Go to **Employees → Sync from Device**
4. Go to **Settings → AI** — configure AI provider (optional)
5. Go to **Health** — verify all systems green

---

## Daily Operations

### Start the Platform

Double-click `Start Hik Access System.bat`

Or run from PowerShell (as Admin):
```powershell
.\start.ps1
```

The startup script automatically repairs common issues:
- If Docker isn't running → starts it
- If containers are stopped → restarts them
- If the database is unhealthy → restarts PostgreSQL
- Then verifies Dashboard, API, Device connectivity

### Stop the Platform
```powershell
.\stop.ps1
```

### Health Check
```powershell
.\health_check.ps1
```

### Backup
```powershell
.\backup.ps1
```
Creates a timestamped ZIP in `backups/` with database, config, uploads, logs, and docs.

### Restore
```powershell
.\restore.ps1
```
Lists available backups and restores one interactively.

### Upgrade
```powershell
.\upgrade.ps1
```
Backs up, pulls latest code, rebuilds, migrates, and verifies.

---

## Features

- **Door Access Control** — Real-time Hikvision device monitoring via ISAPI
- **Attendance Tracking** — Automatic daily records, late detection, cross-midnight handling
- **AI Assistant** — Multi-provider LLM (OpenAI, Anthropic, OpenRouter, Gemini, DeepSeek, Azure OpenAI, Local)
- **Microsoft Teams Bot** — Adaptive Cards, 6 commands + AI fallback
- **Dashboard** — Enterprise dark theme dashboard with KPI cards, charts, device status
- **Role-Based Access Control** — JWT + bcrypt with ADMIN, HR, VIEWER roles
- **Reporting & Export** — Daily, monthly, late-arrival reports with CSV/XLSX
- **MCP Tools** — 8 read-only tools for AI integration
- **Audit Logging** — Full audit trail for sensitive operations
- **PDPL Compliant** — No biometric data, National IDs, or passport numbers stored

## Documentation

Full documentation in the [`docs/`](docs/) directory:

| Document | Description |
|----------|-------------|
| [Installation Guide](INSTALLATION.md) | Detailed installation walkthrough |
| [Operations Guide](OPERATIONS.md) | Daily operations, health monitoring, maintenance |
| [Backup & Recovery](BACKUP_AND_RECOVERY.md) | Backup/restore procedures, disaster recovery |
| [Configuration Guide](docs/CONFIGURATION_GUIDE.md) | All settings documented |
| [Theme Guide](docs/THEME_GUIDE.md) | Design system reference |

## Configuration

Copy `.env.example` to `.env` and configure, or use `install.ps1` which does this interactively.

### Database
- `DATABASE_URL` — PostgreSQL async connection string (Docker handles this)

### Security
- `SECRET_KEY` — 64-char random secret for JWT signing
- `BOOTSTRAP_ADMIN_PASSWORD` — initial admin password

### Attendance
- `LATE_THRESHOLD_HOUR` / `LATE_THRESHOLD_MINUTE` — late arrival threshold (default: 09:00)
- `TIMEZONE` — timezone (default: Asia/Riyadh)
- `CROSS_MIDNIGHT_THRESHOLD_HOUR` — hour for cross-midnight boundary (default: 6)

### Hikvision Device
- `DEVICE_HOST` — IP/hostname of the device
- `DEVICE_PORT` — port (default: 443)
- `DEVICE_USERNAME` / `DEVICE_PASSWORD` — device credentials
- `DEVICE_SERIAL` — device serial number
- `DEVICE_SECRET` — webhook secret
- `DEVICE_USE_HTTPS` — true/false

All device config from environment variables only — no device credentials stored in database.

## System Health Dashboard

After startup, check the Health page at **http://localhost:8000/dashboard#health** or run:

```powershell
.\health_check.ps1
```

Expected output on a healthy system:
```
Docker          [PASS]
App Container   [PASS]
DB Container    [PASS]
Database        [PASS]
Dashboard       [PASS]
API Auth        [PASS]
Device          [PASS]
MCP Tools       [PASS]
AI Service      [WARN] — optional, configure in Settings
Teams Bot       [WARN] — optional, configure in Settings
```

## API Endpoints

### Authentication
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/auth/login` | Get JWT token |

### Employees
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/employees` | ADMIN/HR/VIEWER | List all |
| GET | `/api/v1/employees/{id}` | ADMIN/HR/VIEWER | Get by ID |
| POST | `/api/v1/employees` | ADMIN/HR | Create |
| PUT | `/api/v1/employees/{id}` | ADMIN/HR | Update |
| DELETE | `/api/v1/employees/{id}` | ADMIN | Deactivate |

### Attendance
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/attendance` | Query by date/department |
| GET | `/api/v1/attendance/employee/{id}` | Employee in date range |

### Access Events
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/access-events/webhook` | Ingest event from device |
| GET | `/api/v1/access-events` | List events with filters |

### Reports
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/reports/daily` | Daily attendance |
| GET | `/api/v1/reports/monthly` | Monthly summary |
| GET | `/api/v1/reports/employee/{id}` | Employee summary |
| GET | `/api/v1/reports/late-arrivals` | Late arrivals |
| GET | `/api/v1/reports/access-logs` | Access events |
| GET | `/api/v1/reports/export` | CSV or XLSX export |

### Device
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/device/health` | Device health check |

## MCP Tools

8 read-only MCP tools available:

1. **who_is_in_now** — currently present employees
2. **is_employee_in** — check specific employee
3. **late_arrivals** — late arrivals for date range
4. **weekly_report** — current week attendance
5. **access_logs** — query access events
6. **health** — system and device health
7. **recent_events** — most recent access events
8. **employee_lookup** — lookup by name or employee number

## Testing

```bash
pip install -r requirements.txt
pytest -v
```

## Database Tables

| Table | Description |
|-------|-------------|
| `users` | System users with RBAC roles |
| `employees` | Employee profiles |
| `attendance_records` | Daily attendance (one per employee per day) |
| `access_events` | Raw door events from Hikvision device |
| `audit_logs` | Audit trail for sensitive actions |
| `device_sync_logs` | Device synchronization status |
| `holidays` | Holiday calendar |
| `ai_settings` | AI provider configuration |
| `conversations` | AI conversation history |
| `ai_request_logs` | AI request logging |

## PDPL Compliance

No biometric data (face images, templates, fingerprints), National IDs, or passport numbers are stored.
The `attendance_tracking` boolean on employees controls query visibility.

---

*Hik Access System v1.0.0 — Hik Access Control & Attendance Platform*
