# Hik Access System — Backup & Recovery Guide

Enterprise backup and recovery procedures for the Hik Access Control & Attendance Platform.

## Backup Overview

The backup system creates timestamped archives containing all critical data, configuration, and documentation. Backups are stored in the `backups/` directory with automatic retention of the last 10 archives.

### What Gets Backed Up

| Component | Description | Size Estimate |
|-----------|-------------|---------------|
| **Database** | Full PostgreSQL dump (pg_dump) or SQLite file copy | 1-100 MB |
| **Uploads** | Employee photos and uploaded files | 1-500 MB |
| **Configuration** | `.env`, `.env.example`, `docker-compose.yml`, `Dockerfile`, `alembic.ini`, `requirements.txt` | < 1 MB |
| **Logs** | All log files from `logs/` directory | 1-50 MB |
| **Documentation** | All files from `docs/` directory | < 1 MB |

### Backup File Naming

Backups are named in the format:
```
hik-access-backup-YYYYMMDD-HHmmss.zip
```

Example: `hik-access-backup-20250623-143000.zip`

## Creating Backups

### Manual Backup

Run the backup script from an Administrator PowerShell:

```powershell
.\backup.ps1
```

The script:
1. Creates a PostgreSQL dump (or copies SQLite file)
2. Copies uploaded employee photos
3. Copies configuration files
4. Copies log files
5. Copies documentation
6. Creates a timestamped ZIP archive
7. Removes backups older than the last 10

### Automated Backup (Scheduled Task)

Schedule daily backups using Windows Task Scheduler:

```powershell
schtasks /create /tn "Hik Access Daily Backup" `
  /tr "powershell -ExecutionPolicy Bypass -File `"C:\path\to\hik-access-system\backup.ps1`"" `
  /sc daily /st 02:00 /rl highest /f
```

To verify the scheduled task:
```powershell
schtasks /query /tn "Hik Access Daily Backup"
```

### Backup via API

```powershell
curl -X POST http://localhost:8000/api/v1/settings/backup \
  -H "Authorization: Bearer <token>"
```

## Restoring from Backup

### Interactive Restore

```powershell
.\restore.ps1
```

The script will:
1. List all available backups (sorted newest first)
2. Prompt you to select a backup
3. Confirm before proceeding (data will be overwritten)
4. Stop all running services
5. Restore the database (PostgreSQL or SQLite)
6. Restore uploaded files
7. Restore configuration files
8. Start services
9. Verify dashboard is responding

### Restore via API

```powershell
curl -X POST http://localhost:8000/api/v1/settings/restore \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d "{\"backup_file\": \"hik-access-backup-20250623-143000.zip\"}"
```

## Disaster Recovery

### Scenario 1: Database Corruption

**Symptoms:**
- Dashboard errors on data queries
- API returns 500 errors
- Missing employee or attendance data

**Recovery:**
```powershell
# 1. Stop services
.\stop.ps1

# 2. Restore from latest backup
.\restore.ps1

# 3. Verify
.\health_check.ps1
```

### Scenario 2: Server Failure

**Symptoms:**
- Server is offline or unreachable
- No access to the application

**Recovery on a new server:**
```powershell
# 1. Install prerequisites (Docker Desktop, Git)
# 2. Clone or copy the application
git clone <repository-url> hik-access-system
cd hik-access-system

# 3. Run the installer
.\install.ps1

# 4. After installation, restore from backup
#    Copy backup file to backups/ directory
.\restore.ps1
```

### Scenario 3: Configuration Lost

**Symptoms:**
- `.env` file missing or corrupted
- Application fails to start

**Recovery:**
```powershell
# Option 1: Restore .env from backup
# Extract the backup ZIP and copy config/.env to root

# Option 2: Re-run installer (will create new .env)
.\install.ps1

# Option 3: Restore full system
.\restore.ps1
```

### Scenario 4: Accidental Data Deletion

**Symptoms:**
- Employees deleted accidentally
- Attendance records missing

**Recovery:**
```powershell
# 1. Stop services immediately to prevent data overwrite
.\stop.ps1

# 2. Restore from the most recent backup before the deletion
.\restore.ps1

# 3. If data was deleted recently, check if automated backup
#    from last night is available in backups/ directory
Get-ChildItem .\backups\ | Sort-Object LastWriteTime -Descending | Select-Object -First 5
```

### Scenario 5: Failed Upgrade

**Symptoms:**
- Application errors after upgrade
- Services fail to start

**Recovery:**
```powershell
# The upgrade script (.\upgrade.ps1) automatically creates
# a pre-upgrade backup. To roll back:

# 1. Find the pre-upgrade backup
Get-ChildItem .\backups\ | Sort-Object LastWriteTime -Descending | Select-Object -First 1

# 2. Restore
.\restore.ps1

# 3. Revert code changes
git reset --hard HEAD@{1}
```

## Backup Storage Best Practices

### Local Retention

The backup script automatically retains the last 10 backups. To change retention:

Edit `backup.ps1` and modify:
```powershell
# Change "10" to your preferred retention count
if ($backups.Count -gt 10) {
```

### Off-Site Backup

Copy backups to an external location:
```powershell
# Copy to network share
Copy-Item .\backups\hik-access-backup-*.zip \\nas\backups\hik-access\

# Copy to Azure Blob (using azcopy)
azcopy copy .\backups\hik-access-backup-*.zip "https://<storage>.blob.core.windows.net/backups/"
```

### Cloud Backup (Optional)

Using AWS S3:
```powershell
aws s3 sync .\backups\ s3://hik-access-backups/
```

Using Azure Blob:
```powershell
az storage blob upload-batch -d backups --account-name <storage> -s .\backups\
```

## Verifying Backup Integrity

### Manual Verification

```powershell
# Check backup file size
Get-ChildItem .\backups\hik-access-backup-*.zip | Select-Object Name, Length, LastWriteTime

# List contents without extracting
powershell -Command "
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [System.IO.Compression.ZipFile]::OpenRead('.\backups\hik-access-backup-20250623-143000.zip')
$zip.Entries | Group-Object { $_.FullName.Split('/')[0] } | Select-Object Name, Count
$zip.Dispose()
"
```

### Automated Verification

The backup script outputs a log entry for each step. Check `logs/backup.log`:
```powershell
Get-Content .\logs\backup.log -Tail 10
```

## Backup Configuration

### Database Connection for pg_dump

The backup script uses the Docker container's pg_dump:
```powershell
docker exec <db-container> pg_dump -U hikaccess hikaccess
```

For standalone PostgreSQL, configure in `.env`:
```
# The backup script uses the DATABASE_URL from .env
DATABASE_URL=postgresql+asyncpg://user:password@host:5432/dbname
```

### Excluding Sensitive Data

API keys and passwords are automatically excluded from the `.env` export in the Settings UI. The backup script backs up the raw `.env` file — ensure backup storage is secure.

## Recovery Testing

### Monthly Recovery Drill

```powershell
# 1. Note current employee count
curl -H "Authorization: Bearer <token>" http://localhost:8000/api/v1/employees | ConvertFrom-Json | Measure-Object

# 2. Create a test backup
.\backup.ps1

# 3. Stop services
.\stop.ps1

# 4. Simulate data loss by renaming the database
Rename-Item .\hikaccess.db .\hikaccess.db.bak

# 5. Restore from backup
.\restore.ps1

# 6. Verify employee count matches
curl -H "Authorization: Bearer <token>" http://localhost:8000/api/v1/employees | ConvertFrom-Json | Measure-Object

# 7. Document results
Write-Host "Recovery drill PASSED at $(Get-Date)" | Out-File -FilePath .\logs\recovery-drill.log -Append
```

## Troubleshooting

### Backup fails with "pg_dump not found"

**Cause:** Docker container not running.

**Solution:** Ensure services are running:
```powershell
.\start.ps1
```

### Restore fails with "No backups found"

**Cause:** Backups directory is empty.

**Solution:** Check backup location and ensure backups exist:
```powershell
Get-ChildItem .\backups\
# If empty, check if backups are stored elsewhere
Get-ChildItem C:\backups\hik-access\*.zip
```

### Restore succeeds but dashboard returns 500

**Cause:** Configuration mismatch after restore.

**Solution:** 
```powershell
# Check .env was restored correctly
notepad .env

# Restart services
.\restart.ps1

# Check logs
Get-Content .\logs\*.log -Tail 20
```

### Backup ZIP file is corrupted

**Cause:** Disk full or interruption during backup.

**Solution:**
```powershell
# Check disk space
Get-PSDrive C

# Try to repair ZIP (if minor corruption)
# Or use the previous backup
Get-ChildItem .\backups\ | Sort-Object LastWriteTime -Descending | Select-Object -Skip 1 -First 1
```
