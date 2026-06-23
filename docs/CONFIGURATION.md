# Configuration Reference

All configuration is via environment variables (loaded from `.env` at the project root).

## Database

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DATABASE_URL` | Yes | `postgresql+asyncpg://hikaccess:hikaccess@localhost:5432/hikaccess` | PostgreSQL async connection string |

**Example:**
```ini
DATABASE_URL=postgresql+asyncpg://hikaccess:hikaccess@localhost:5432/hikaccess
```

## Security

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `SECRET_KEY` | Yes | `change-this-to-a-random-64-char-secret-key` | JWT signing secret — generate a 64-char hex string |
| `ALGORITHM` | No | `HS256` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | `480` | JWT token expiration in minutes (8 hours) |

**Examples:**
```ini
SECRET_KEY=a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2
ACCESS_TOKEN_EXPIRE_MINUTES=480
```

## Attendance

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `LATE_THRESHOLD_HOUR` | No | `9` | Hour (0–23) after which arrival is considered late |
| `LATE_THRESHOLD_MINUTE` | No | `0` | Minute for the late threshold |
| `TIMEZONE` | No | `Asia/Riyadh` | Server timezone (IANA timezone names) |
| `CROSS_MIDNIGHT_THRESHOLD_HOUR` | No | `6` | Events before this hour are attributed to the previous day |

**Examples:**
```ini
LATE_THRESHOLD_HOUR=9
LATE_THRESHOLD_MINUTE=30
TIMEZONE=America/New_York
CROSS_MIDNIGHT_THRESHOLD_HOUR=6
```

## Hikvision Device

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DEVICE_HOST` | No | `` | IP address or hostname of the door controller |
| `DEVICE_PORT` | No | `443` | HTTPS port for the device |
| `DEVICE_USERNAME` | No | `admin` | Device administrator username |
| `DEVICE_PASSWORD` | No | `` | Device administrator password |
| `DEVICE_SERIAL` | No | `` | Device serial number (from label/web interface) |
| `DEVICE_SECRET` | No | `` | Shared secret for webhook HMAC verification |
| `DEVICE_USE_HTTPS` | No | `true` | Use HTTPS for device communication |

**Examples:**
```ini
DEVICE_HOST=192.168.1.100
DEVICE_PORT=443
DEVICE_USERNAME=admin
DEVICE_PASSWORD=StrongPassword123
DEVICE_SERIAL=DS-K1T342MFWX-E1-XXXXXXXXXXXXXX
DEVICE_SECRET=my-webhook-secret
DEVICE_USE_HTTPS=true
```

## First-Run Admin

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `BOOTSTRAP_ADMIN_PASSWORD` | No | `` | Password for the admin account created on first startup |

**Example:**
```ini
BOOTSTRAP_ADMIN_PASSWORD=MySecureAdminPassword123
```

## Microsoft Teams Bot

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `BOT_ENABLED` | No | `false` | Set to `true` to enable the Teams bot |
| `BOT_APP_ID` | Conditionally | `` | Microsoft App ID from Azure Bot registration |
| `BOT_APP_PASSWORD` | Conditionally | `` | Microsoft App Password (client secret) |
| `BOT_SERVICE_URL` | No | `https://smba.trafficmanager.net/teams` | Bot Framework service URL |

**Examples:**
```ini
BOT_ENABLED=true
BOT_APP_ID=11111111-2222-3333-4444-555555555555
BOT_APP_PASSWORD=your-client-secret-here
BOT_SERVICE_URL=https://smba.trafficmanager.net/teams
```

## AI / LLM Provider

### General

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `AI_ENABLED` | No | `false` | Set to `true` to enable the AI assistant |
| `AI_PROVIDER` | No | `openrouter` | Provider: `openrouter`, `openai`, `anthropic`, `gemini`, `deepseek`, `local` |
| `AI_DEFAULT_MODEL` | No | `` | Default model override (if empty, uses provider-specific default) |

### OpenRouter

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `OPENROUTER_API_KEY` | Conditionally | `` | API key from https://openrouter.ai/keys |
| `OPENROUTER_MODEL` | No | `deepseek/deepseek-v4-flash` | Model identifier for OpenRouter |

### OpenAI

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `OPENAI_API_KEY` | Conditionally | `` | API key from https://platform.openai.com/api-keys |
| `OPENAI_MODEL` | No | `gpt-4.1-mini` | Model name |

### Anthropic

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | Conditionally | `` | API key from https://console.anthropic.com |
| `ANTHROPIC_MODEL` | No | `` | Model name (e.g. `claude-sonnet-4-20250514`) |

### Google Gemini

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GEMINI_API_KEY` | Conditionally | `` | API key from https://aistudio.google.com/apikey |
| `GEMINI_MODEL` | No | `` | Model name (e.g. `gemini-2.0-flash`) |

### DeepSeek

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DEEPSEEK_API_KEY` | Conditionally | `` | API key from https://platform.deepseek.com |
| `DEEPSEEK_MODEL` | No | `deepseek-chat` | Model name |

### Local LLM

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `LOCAL_LLM_BASE_URL` | Conditionally | `` | Base URL for OpenAI-compatible endpoint (e.g. LM Studio, Ollama) |
| `LOCAL_LLM_MODEL` | No | `` | Model name for the local endpoint |

### Rate Limits

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `AI_RATE_LIMIT_PER_MINUTE` | No | `10` | Max AI requests per minute per conversation |
| `AI_MAX_TOKENS_PER_CONVERSATION` | No | `32000` | Max tokens per conversation before context reset |

### Fallback

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `AI_BACKUP_PROVIDER` | No | `` | Backup provider name (e.g. `openai`) |
| `AI_BACKUP_MODEL` | No | `` | Backup model (e.g. `gpt-4.1-mini`) |

**Examples:**
```ini
AI_ENABLED=true
AI_PROVIDER=openrouter
OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
OPENROUTER_MODEL=deepseek/deepseek-v4-flash
AI_RATE_LIMIT_PER_MINUTE=10
AI_MAX_TOKENS_PER_CONVERSATION=32000
AI_BACKUP_PROVIDER=openai
AI_BACKUP_MODEL=gpt-4.1-mini
```

## Open Source Mode

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `OS_MODE_ENABLED` | No | `false` | Set to `true` to enable open-source mode (removes company branding) |

**Example:**
```ini
OS_MODE_ENABLED=false
```

## Related Documentation

| Guide | Link |
|-------|------|
| Installation & quick start | [INSTALLATION.md](INSTALLATION.md) |
| Hikvision device setup | [HIKVISION_SETUP.md](HIKVISION_SETUP.md) |
| AI assistant configuration | [AI_SETUP.md](AI_SETUP.md) |
| Microsoft Teams bot setup | [TEAMS_SETUP.md](TEAMS_SETUP.md) |
| Security best practices | [SECURITY.md](SECURITY.md) |
| Upgrading from previous versions | [MIGRATION_GUIDE.md](MIGRATION_GUIDE.md) |

## Related External Resources

| Resource | Link |
|----------|------|
| FastAPI Settings & Environment Variables | [https://fastapi.tiangolo.com/advanced/settings/](https://fastapi.tiangolo.com/advanced/settings/) |
| pydantic-settings Documentation | [https://docs.pydantic.dev/latest/concepts/pydantic_settings/](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) |
| PostgreSQL Environment Variables | [https://www.postgresql.org/docs/16/libpq-envars.html](https://www.postgresql.org/docs/16/libpq-envars.html) |
| OpenSSL Random Key Generation | [https://www.openssl.org/docs/manmaster/man1/openssl-rand.html](https://www.openssl.org/docs/manmaster/man1/openssl-rand.html) |
| JWT.io (JSON Web Token Debugger) | [https://jwt.io/](https://jwt.io/) |
