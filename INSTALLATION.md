# Hik Access System — Installation Guide

Enterprise installation guide for the Hik Access Control & Attendance Platform.

## System Requirements

### Minimum Hardware

| Component | Requirement |
|-----------|-------------|
| CPU | 2 cores (x64 or ARM64) |
| RAM | 4 GB |
| Disk | 10 GB free |
| OS | Windows 10/11, Windows Server 2016+ |

### Software Prerequisites

| Software | Required | Purpose |
|----------|----------|---------|
| Docker Desktop | Yes | Container runtime |
| Git | Optional | Code updates and upgrades |
| Web Browser | Yes | Dashboard access |

### Network Requirements

| Port | Service | Notes |
|------|---------|-------|
| 8000 | Dashboard / API | Required for web interface |
| 5432 | PostgreSQL | Docker internal only |
| 443/80 | Hikvision Device | Device communication port |

### Hikvision Device Compatibility

- **Model**: DS-K1T342MFWX-E1 (and similar Hikvision door controllers)
- **Firmware**: ISAPI-compatible
- **Network**: Must be reachable from the server

## Installation Methods

### Method 1: Automated Installer (Recommended)

1. **Double-click `install.bat`** (runs as Administrator)

   Or run from an Administrator PowerShell:
   ```powershell
   .\install.ps1
   ```

2. **Follow the interactive prompts**:

   The installer will guide you through:
   - System requirement validation
   - Hardware checks
   - Configuration collection (device, database, AI, Teams)
   - .env file generation
   - Docker image build
   - Database migration
   - Admin account creation
   - Full health verification

3. **At the end**, the installer displays a summary report with PASS/WARNING/FAIL status for each component.

### Method 2: Manual Installation

#### Step 1: Clone the Repository
```powershell
git clone <repository-url> hik-access-system
cd hik-access-system
```

#### Step 2: Configure Environment
```powershell
cp .env.example .env
# Edit .env with your settings using any text editor
notepad .env
```

#### Step 3: Start Services
```powershell
docker compose up --build -d
```

#### Step 4: Verify Installation
```powershell
# Check container health
docker ps

# Open dashboard
start http://localhost:8000/dashboard
```

## Configuration Reference

### Core Settings

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `DATABASE_URL` | Database connection string | `sqlite+aiosqlite:///hikaccess.db` | Yes |
| `SECRET_KEY` | JWT signing key (64+ chars) | Auto-generated | Yes |
| `TIMEZONE` | Server timezone | `Asia/Riyadh` | Yes |
| `BOOTSTRAP_ADMIN_PASSWORD` | Initial admin password | `admin` | Yes |

### Hikvision Device

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `DEVICE_HOST` | Device IP address | — | Yes |
| `DEVICE_PORT` | Device port | `443` | Yes |
| `DEVICE_USERNAME` | Device username | `admin` | Yes |
| `DEVICE_PASSWORD` | Device password | — | Yes |
| `DEVICE_SERIAL` | Device serial number | — | No |
| `DEVICE_SECRET` | Webhook secret | — | No |
| `DEVICE_USE_HTTPS` | HTTPS mode | `true` | Yes |

### AI Providers

| Variable | Description | Default |
|----------|-------------|---------|
| `AI_ENABLED` | Enable AI assistant | `true` |
| `AI_PROVIDER` | Default provider | `openrouter` |
| `AI_DEFAULT_MODEL` | Default model | `deepseek/deepseek-v4-flash` |
| `OPENROUTER_API_KEY` | OpenRouter API key | — |
| `OPENAI_API_KEY` | OpenAI API key | — |
| `ANTHROPIC_API_KEY` | Anthropic API key | — |
| `GEMINI_API_KEY` | Google Gemini API key | — |
| `DEEPSEEK_API_KEY` | DeepSeek API key | — |
| `AZURE_OPENAI_ENDPOINT` | Azure OpenAI endpoint | — |
| `LOCAL_LLM_BASE_URL` | Local LLM base URL | — |

### Microsoft Teams

| Variable | Description | Default |
|----------|-------------|---------|
| `BOT_ENABLED` | Enable Teams bot | `false` |
| `BOT_APP_ID` | Azure Bot App ID | — |
| `BOT_APP_PASSWORD` | Azure Bot password | — |

## Installation Verification

After installation, verify the following:

### 1. Docker Containers
```powershell
docker ps
```
Expected: 2 containers running (`app`, `db`).

### 2. Dashboard
Open http://localhost:8000/dashboard in a browser.

### 3. API Health
```powershell
curl http://localhost:8000/api/v1/health
```

### 4. Device Connectivity
```powershell
.\health_check.ps1
```

### 5. Login
Default credentials: `admin` / (your admin password)

## Troubleshooting

### Docker Desktop fails to start

1. Ensure virtualization is enabled in BIOS
2. Check Windows features: "Virtual Machine Platform" and "WSL 2"
3. Restart Docker Desktop:
   ```powershell
   & "C:\Program Files\Docker\Docker\Docker Desktop.exe"
   ```

### Dashboard not loading (HTTP 500)

1. Check logs:
   ```powershell
   docker logs $(docker ps --filter name=app -q)
   ```

2. Check .env configuration:
   ```powershell
   notepad .env
   ```

3. Restart services:
   ```powershell
   .\restart.ps1
   ```

### Hikvision device unreachable

1. Verify device IP:
   ```powershell
   ping 192.168.1.100
   ```

2. Check device credentials in .env

3. Test device directly:
   ```powershell
   curl http://192.168.1.100/ISAPI/System/status
   ```

### Database connection failed

1. Check PostgreSQL logs:
   ```powershell
   docker logs $(docker ps --filter name=db -q)
   ```

2. Verify DATABASE_URL in .env

3. Restart database:
   ```powershell
   docker compose restart db
   ```

## Post-Installation Checklist

- [ ] Change default admin password
- [ ] Sync employees from device
- [ ] Configure attendance rules (Settings → Attendance)
- [ ] Configure AI provider (Settings → AI)
- [ ] Run health check
- [ ] Create first backup
- [ ] Review configuration guide
- [ ] Test Teams bot (if configured)
- [ ] Verify MCP tools
- [ ] Enable CSRF protection (if ready)

## Next Steps

1. Open the dashboard: http://localhost:8000/dashboard
2. Log in with your admin credentials
3. Navigate to **Settings** to configure:
   - Attendance rules (work hours, late thresholds)
   - AI provider settings
   - Hikvision device connection
   - Teams bot configuration (if applicable)
4. Go to **Employees** and sync from the device
5. Review the **Health** page for system status
6. Run `.\backup.ps1` to create your first backup
