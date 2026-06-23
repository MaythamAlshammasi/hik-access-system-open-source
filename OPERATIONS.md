# Hik Access System — Operations Guide

Enterprise operations guide for day-to-day management of the Hik Access Control & Attendance Platform.

## Overview

Hik Access System runs as Docker containers on a Windows Server. All configuration is stored in environment variables (`.env` file), and persistent data is stored in Docker volumes and the local filesystem.

### Architecture

```
┌──────────────┐     ┌──────────────┐     ┌────────────────┐
│   Browser    │────▶│   FastAPI    │────▶│  PostgreSQL    │
│  Dashboard   │     │   (App)      │     │  (Database)    │
└──────────────┘     └──────┬───────┘     └────────────────┘
                            │
                    ┌───────▼───────┐     ┌────────────────┐
                    │  Hikvision    │◀───▶│  Hikvision     │
                    │  API Adapter  │     │  DS-K1T3...    │
                    └───────────────┘     └────────────────┘
                            │
                    ┌───────▼───────┐
                    │  AI Provider  │
                    │  (OpenRouter) │
                    └───────────────┘
                            │
                    ┌───────▼───────┐
                    │  Teams Bot    │
                    │  (Optional)   │
                    └───────────────┘
```

## Daily Operations

### Starting the Platform

**Method 1 — Desktop Shortcut (Recommended):**

Double-click `Start Hik Access System.bat`

This automatically:
1. Runs `start.ps1` with self-healing
2. Waits for dashboard health
3. Opens the dashboard in your default browser

**Method 2 — Command Line:**

```powershell
.\start.ps1
```

The startup script performs 7 checks with automatic repair:

| # | Check | Auto-Repair |
|---|-------|-------------|
| 1 | Docker Desktop running | Start Docker Desktop |
| 2 | Containers running | `docker compose up -d` |
| 3 | PostgreSQL healthy | Restart PostgreSQL |
| 4 | Dashboard responding | Restart app |
| 5 | MCP Tools operational | Status report |
| 6 | AI Services | Status report |
| 7 | Hikvision connectivity | Status report |

### Stopping the Platform

Graceful shutdown with data preservation:

```powershell
.\stop.ps1
```

This stops all containers with a 30-second timeout, then verifies all services have stopped. Docker volumes are preserved.

### Restarting the Platform

Full stop + start with health verification:

```powershell
.\restart.ps1
```

## Health Monitoring

### Running a Health Check

```powershell
.\health_check.ps1
```

This runs 7 categories of checks and produces a report:

- **PASS** (green) — All good
- **WARNING** (yellow) — Non-critical issue
- **FAIL** (red) — Requires attention

The report is saved to `logs/health-report.json` for automated monitoring.

### Dashboard Health Page

Open the dashboard at http://localhost:8000/dashboard and navigate to the **Health** page for a real-time 6-card grid:
- Database status
- Device connectivity
- Dashboard stats
- MCP tool health
- AI provider connectivity
- Teams bot status

## System Management

### Backup

Create a full timestamped backup:

```powershell
.\backup.ps1
```

Backup includes:
- PostgreSQL database dump (pg_dump) or SQLite file copy
- Uploaded employee photos
- Configuration files (.env, docker-compose.yml, etc.)
- Log files
- Documentation

Backups are stored in the `backups/` directory with the format `hik-access-backup-YYYYMMDD-HHmmss.zip`. The last 10 backups are retained automatically.

### Restore

Restore from a backup:

```powershell
.\restore.ps1
```

The script will:
1. Show available backups and prompt for selection
2. Stop all services
3. Restore database (PostgreSQL or SQLite)
4. Restore uploaded files
5. Restore configuration
6. Restart services
7. Verify restoration

### Upgrading

Perform a complete upgrade:

```powershell
.\upgrade.ps1
```

The upgrade process:
1. **Backup** — Creates a pre-upgrade backup
2. **Validate** — Checks .env and Docker availability
3. **Pull** — Git pull latest code
4. **Build** — Rebuild Docker images
5. **Migrate** — Apply database migrations
6. **Start** — Restart services
7. **Verify** — Run health checks

An upgrade report is generated at `logs/upgrade-report.json`.

## Service Management

### Viewing Container Logs

```powershell
# Application logs
docker logs hik-access-system-app-1

# Database logs
docker logs hik-access-system-db-1

# Follow logs in real-time
docker logs -f hik-access-system-app-1
```

### Accessing the Application Container

```powershell
docker exec -it hik-access-system-app-1 /bin/bash
```

### Running Commands Inside the Container

```powershell
# Run database migration
docker exec hik-access-system-app-1 python -m alembic upgrade head

# Open Python REPL
docker exec -it hik-access-system-app-1 python
```

### Checking Database Directly

```powershell
docker exec -it hik-access-system-db-1 psql -U hikaccess -d hikaccess
```

Common SQL queries:
```sql
-- Count employees
SELECT COUNT(*) FROM employees;

-- Recent events
SELECT * FROM access_events ORDER BY event_time DESC LIMIT 10;

-- Check sync status
SELECT * FROM device_sync_logs ORDER BY synced_at DESC LIMIT 5;
```

## Security Best Practices

### Password Management

1. **Change default passwords immediately**
2. Use strong, unique passwords for:
   - Admin account (Dashboard)
   - Hikvision device
   - PostgreSQL database
   - Teams bot secrets

### API Key Management

- API keys are stored in `.env` only — never in the database
- The Settings UI shows only `configured`/`not configured` status
- Keys are masked in all logs and reports
- Rotate keys periodically via `.env` updates

### Network Security

- The dashboard binds to `0.0.0.0:8000` by default
- Use a reverse proxy (nginx/IIS) for TLS termination in production
- Restrict access to port 8000 via Windows Firewall
- The Hikvision device port (443/80) should be on a secure internal network

### Log Management

- Logs are written to `logs/` directory
- Sensitive values are masked in logs
- Logs are included in backups
- Review logs regularly for unusual activity

## Monitoring Integration

### Health Check API

The health check API provides machine-readable status:

```powershell
# Basic health
curl http://localhost:8000/api/v1/health

# Full system health (requires auth)
curl -H "Authorization: Bearer <token>" http://localhost:8000/api/v1/settings/health/all
```

### Windows Event Log

The platform logs to both file (`logs/*.log`) and console. For Windows Event Log integration, use:

```powershell
# Pipe to Event Log
.\start.ps1 *>&1 | ForEach-Object {
    Write-EventLog -LogName Application -Source "Hik Access" -EntryType Information -EventId 1000 -Message $_
}
```

### Scheduled Tasks (Optional)

Schedule recurring operations:

```powershell
# Daily backup at 2 AM
schtasks /create /tn "Hik Access Backup" /tr "powershell -File C:\path\to\backup.ps1" /sc daily /st 02:00 /rl highest

# Weekly health check
schtasks /create /tn "Hik Access Health Check" /tr "powershell -File C:\path\to\health_check.ps1" /sc weekly /d sun /st 06:00 /rl highest
```

## Environment Variables Reference

All configuration is in `.env`. Key variables:

| Category | Variable | Description |
|----------|----------|-------------|
| Database | `DATABASE_URL` | Connection string |
| Security | `SECRET_KEY` | JWT signing key |
| Timezone | `TIMEZONE` | Server timezone |
| Attendance | `LATE_THRESHOLD_HOUR` | Late arrival hour |
| Attendance | `LATE_THRESHOLD_MINUTE` | Late arrival minute |
| Device | `DEVICE_HOST` | Device IP |
| Device | `DEVICE_PORT` | Device port |
| Device | `DEVICE_USERNAME` | Device username |
| Device | `DEVICE_PASSWORD` | Device password |
| AI | `AI_ENABLED` | Enable AI |
| AI | `AI_PROVIDER` | Provider name |
| AI | `OPENROUTER_API_KEY` | OpenRouter key |

## File Locations

| Item | Path |
|------|------|
| Application code | `app/` |
| Configuration | `.env` |
| Docker Compose | `docker-compose.yml` |
| Dockerfile | `Dockerfile` |
| Logs | `logs/` |
| Backups | `backups/` |
| Uploads | `uploads/` |
| Documentation | `docs/` |
| Operations scripts | `.ps1` files in root |

## Common Tasks

### Sync Employees from Device

```powershell
# Via API
curl -X POST http://localhost:8000/api/v1/device/sync-users \
  -H "Authorization: Bearer <token>"
```

Or via the Dashboard: Employees → Sync from Device.

### View Recent Events

```powershell
curl -H "Authorization: Bearer <token>" \
  "http://localhost:8000/api/v1/access-events?limit=10"
```

### Export Reports

```powershell
curl -H "Authorization: Bearer <token>" \
  "http://localhost:8000/api/v1/reports/export?format=csv" \
  -o attendance-report.csv
```

### Test Device Connection

```powershell
curl -X POST http://localhost:8000/api/v1/settings/test/device \
  -H "Authorization: Bearer <token>"
```

## Error Recovery

### Container Crashed

```powershell
# Restart specific container
docker compose restart app

# Check logs for cause
docker logs --tail 50 hik-access-system-app-1
```

### Database Corruption

```powershell
# Restore from latest backup
.\restore.ps1
```

### Configuration Lost

```powershell
# Restore .env from backup
# The backup archive contains config/.env

# Or re-run installer
.\install.ps1
```

### Full System Recovery

```powershell
# 1. Stop all services
.\stop.ps1

# 2. Restore from backup
.\restore.ps1

# 3. Verify health
.\health_check.ps1

# 4. Start again
.\start.ps1
```
