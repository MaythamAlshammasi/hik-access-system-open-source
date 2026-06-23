# Configuration Guide — Hik Access System v1.0.0

---

## Overview

All configuration is managed through a single `.env` file located at the project root. The application reads these variables at startup. A template (`.env.example`) is provided in the repository — copy it to `.env` and fill in your values.

**Never commit `.env` to version control.**

---

## 1. Application Settings

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `APP_NAME` | Application display name | Hik Access System | No | `Hik Access Smart Access` |
| `APP_URL` | Public-facing URL of the application | `http://localhost:8000` | **Yes** | `https://access.example.com` |
| `DEBUG` | Enable debug mode (verbose logs, hot reload) | `true` | No | `false` _(production)_ |
| `LOG_LEVEL` | Logging verbosity | `INFO` | No | `DEBUG`, `WARNING`, `ERROR` |
| `SECRET_KEY` | JWT signing key (generate with `secrets.token_urlsafe(32)`) | _(none)_ | **Yes** | `dGhpcyBpcyBhIHNlY3JldCBrZXk=` |
| `ALLOWED_HOSTS` | Comma-separated allowed hostnames | `*` | No | `access.example.com,localhost` |
| `CORS_ORIGINS` | Comma-separated CORS allowed origins | `*` | No | `https://app.example.com` |
| `SESSION_TIMEOUT_MINUTES` | Session idle timeout | `60` | No | `120` |

**Best Practices:**
- **Production:** Set `DEBUG=false`, `LOG_LEVEL=WARNING`, generate a strong `SECRET_KEY` (minimum 32 bytes).
- **Development:** Keep `DEBUG=true` for hot reload and verbose error pages.

---

## 2. Database Settings

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `DB_HOST` | PostgreSQL hostname | `localhost` | **Yes** | `db` _(Docker)_ or `postgres.example.com` |
| `DB_PORT` | PostgreSQL port | `5432` | No | `5432` |
| `DB_USER` | Database user | `hik-access` | **Yes** | `hik-access` |
| `DB_PASSWORD` | Database password | _(none)_ | **Yes** | `P@ssw0rd!2026` |
| `DB_NAME` | Database name | `hik-access` | **Yes** | `hik-access_prod` |
| `DB_POOL_SIZE` | Connection pool size | `10` | No | `20` _(high traffic)_ |
| `DB_MAX_OVERFLOW` | Max overflow connections | `20` | No | `40` |
| `DB_ECHO_SQL` | Log all SQL queries | `false` | No | `false` _(production)_ |

**Best Practices:**
- Use a strong, unique password (16+ chars with mixed case, numbers, symbols).
- Production DB should run on dedicated host or Docker volume with regular backups.
- Set `DB_ECHO_SQL=false` in production to avoid log bloat.

---

## 3. Device Settings (Hikvision)

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `DEVICE_IP` | Hikvision device IP address | _(none)_ | **Yes** | `192.168.1.100` |
| `DEVICE_PORT` | Hikvision device HTTPS port | `443` | No | `443` |
| `DEVICE_USERNAME` | Device admin username | `admin` | No | `admin` |
| `DEVICE_PASSWORD` | Device admin password | _(none)_ | **Yes** | `DeviceP@ss123` |
| `DEVICE_SERIAL` | Device serial number | _(none)_ | **Yes** | `DS-K1T342MFWX-E1XXXXXXXX` |
| `DEVICE_SECRET` | Device validation secret | _(none)_ | **Yes** | `abcd1234-5678-efgh` |
| `DEVICE_CONNECTION_POOL_SIZE` | Concurrent connections to device | `5` | No | `3` _(lower for older devices)_ |
| `DEVICE_REQUEST_TIMEOUT` | HTTP request timeout (seconds) | `30` | No | `60` _(slow network)_ |
| `DEVICE_SYNC_INTERVAL` | Person sync interval (seconds) | `300` | No | `600` |
| `EVENT_POLL_INTERVAL` | Event polling fallback (seconds) | `60` | No | `30` _(critical events)_ |
| `ENABLE_ALERT_STREAM` | Enable real-time alertStream | `true` | No | `false` _(if device unsupported)_ |

**Best Practices:**
- Verify device credentials by accessing `https://<DEVICE_IP>/ISAPI/System/status` in a browser first.
- For local network devices, use a static IP configured on the device.
- `EVENT_POLL_INTERVAL` minimum is 30 seconds; lower values may overload the device.

---

## 4. AI Provider Settings

### 4.1 OpenRouter (Default)

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `OPENROUTER_API_KEY` | OpenRouter API key | _(none)_ | **Yes** | `sk-or-v1-xxxxxxxxxxxx` |
| `OPENROUTER_MODEL` | Model identifier | `deepseek/deepseek-v4-flash` | No | `openai/gpt-4o`, `anthropic/claude-sonnet` |
| `OPENROUTER_BASE_URL` | API base URL | `https://openrouter.ai/api/v1` | No | _(rarely changed)_ |

### 4.2 OpenAI

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `OPENAI_API_KEY` | OpenAI API key | _(none)_ | If used | `sk-proj-xxxxxxxxxxxx` |
| `OPENAI_MODEL` | Model name | `gpt-4o` | No | `gpt-4o-mini`, `gpt-4-turbo` |

### 4.3 Anthropic

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `ANTHROPIC_API_KEY` | Anthropic API key | _(none)_ | If used | `sk-ant-xxxxxxxxxxxx` |
| `ANTHROPIC_MODEL` | Model name | `claude-sonnet-4` | No | `claude-opus-4`, `claude-haiku-4` |

### 4.4 Google Gemini

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `GOOGLE_API_KEY` | Google AI API key | _(none)_ | If used | `AIzaxxxxxxxxxxxx` |
| `GOOGLE_MODEL` | Model name | `gemini-2.0-flash` | No | `gemini-2.0-pro` |

### 4.5 DeepSeek

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `DEEPSEEK_API_KEY` | DeepSeek API key | _(none)_ | If used | `sk-xxxxxxxxxxxx` |
| `DEEPSEEK_MODEL` | Model name | `deepseek-v4` | No | `deepseek-v4-lite` |

### 4.6 Azure OpenAI

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `AZURE_OPENAI_API_KEY` | Azure OpenAI API key | _(none)_ | If used | `xxxxxxxxxxxx` |
| `AZURE_OPENAI_ENDPOINT` | Azure OpenAI resource endpoint | _(none)_ | If used | `https://my-resource.openai.azure.com` |
| `AZURE_OPENAI_DEPLOYMENT_NAME` | Deployment name | `gpt-4o` | If used | `gpt-4o-deployment` |
| `AZURE_OPENAI_API_VERSION` | API version string | `2024-08-01-preview` | No | `2024-10-01-preview` |

### 4.7 Local LLM

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `LOCAL_LLM_BASE_URL` | Local LLM server URL | `http://localhost:11434` | No | `http://192.168.1.50:8080/v1` |
| `LOCAL_LLM_MODEL` | Local model name | `llama3.2` | No | `mistral`, `phi4` |

### 4.8 General AI Settings

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `AI_DEFAULT_PROVIDER` | Active provider | `openrouter` | No | `openai`, `anthropic`, `azure` |
| `AI_RATE_LIMIT` | Max requests/minute per user | `10` | No | `30` _(heavy usage)_ |
| `AI_ENABLE_FALLBACK` | Enable automatic provider fallback | `true` | No | `false` |
| `AI_RETRY_ATTEMPTS` | Retry count on failure | `2` | No | `3` |
| `AI_SYSTEM_PROMPT` | System prompt for AI assistant | _(default)_ | No | Custom prompt text |

**Best Practices:**
- Configure at least one provider (OpenRouter recommended as it provides access to multiple models with a single key).
- Set `AI_ENABLE_FALLBACK=true` for production resilience.
- Rate limit of 10 requests/minute per user is appropriate for most deployments.

---

## 5. Teams Bot Settings

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `BOT_APP_ID` | Microsoft Bot Framework App ID | _(none)_ | For Teams | `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx` |
| `BOT_APP_PASSWORD` | Microsoft Bot Framework client secret | _(none)_ | For Teams | `xxxxxxxxxxxxxxxx` |
| `BOT_TENANT_ID` | Azure AD tenant ID | `common` | No | `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx` |
| `BOT_MESSAGING_ENDPOINT` | Bot messaging endpoint | `http://localhost:3978/api/messages` | No | `https://my-ngrok.ngrok.io/api/messages` |

**Best Practices:**
- For local development, use ngrok to expose the bot endpoint.
- Store `BOT_APP_PASSWORD` in Azure Key Vault for production.

---

## 6. Authentication & Security Settings

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT access token TTL | `30` | No | `15` |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh token TTL | `7` | No | `30` |
| `PASSWORD_MIN_LENGTH` | Minimum password length | `8` | No | `12` |
| `FAILED_LOGIN_ATTEMPTS` | Max failed attempts before lockout | `5` | No | `10` |
| `ACCOUNT_LOCKOUT_MINUTES` | Lockout duration | `15` | No | `30` |
| `MFA_ENABLED` | Enable multi-factor auth | `false` | No | `true` _(production)_ |

---

## 7. Bootstrap & Admin Settings

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `BOOTSTRAP_ADMIN_USERNAME` | Auto-created admin username | `admin` | No | `admin` |
| `BOOTSTRAP_ADMIN_PASSWORD` | Auto-created admin password | _(none)_ | **Yes** | `AdminP@ss2026!` |
| `BOOTSTRAP_ADMIN_EMAIL` | Admin email address | `admin@example.com` | No | `sysadmin@company.com` |

**Note:** The bootstrap admin account is created automatically on first database migration. Change these values before deployment for production instances.

---

## 8. Email & Notification Settings

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `SMTP_HOST` | SMTP server hostname | _(none)_ | For email | `smtp.gmail.com` |
| `SMTP_PORT` | SMTP server port | `587` | No | `465` _(SSL)_ |
| `SMTP_USER` | SMTP username | _(none)_ | For email | `noreply@example.com` |
| `SMTP_PASSWORD` | SMTP password | _(none)_ | For email | `AppPassword123` |
| `SMTP_USE_TLS` | Enable STARTTLS | `true` | No | `true` |
| `EMAIL_FROM` | From address | `noreply@example.com` | No | `noreply@company.com` |
| `REPORT_SCHEDULE_CRON` | Report email cron expression | `0 8 * * 1` | No | `0 7 * * 1-5` |

---

## 9. Redis Settings

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `REDIS_URL` | Redis connection string | _(none)_ | Optional | `redis://localhost:6379/0` |
| `REDIS_TOKEN_BLACKLIST_TTL` | Token blacklist expiry (seconds) | `86400` | No | `604800` _(7 days)_ |

**Note:** Redis is optional. Without it, token blacklisting is disabled (tokens remain valid until expiry). Always enable Redis in production.

---

## 10. External Services

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `SENTRY_DSN` | Sentry error tracking DSN | _(none)_ | Optional | `https://xxxxx@sentry.io/123` |
| `SENTRY_TRACES_SAMPLE_RATE` | Sentry performance sampling | `0.1` | No | `1.0` _(full tracing)_ |
| `AWS_ACCESS_KEY_ID` | AWS access key | _(none)_ | If using S3 | `AKIAxxxxxxxxxxxx` |
| `AWS_SECRET_ACCESS_KEY` | AWS secret key | _(none)_ | If using S3 | `xxxxxxxxxxxxxxxx` |
| `AWS_REGION` | AWS region | `eu-west-1` | No | `us-east-1` |
| `S3_BUCKET_NAME` | S3 bucket for photo storage | _(none)_ | If using S3 | `hik-photos` |

---

## 11. Docker-Specific Settings

| Variable | Description | Default | Required | Example |
|---|---|---|---|---|
| `DOCKER_APP_PORT` | Host port mapping for app | `8000` | No | `80` _(production)_ |
| `DOCKER_DB_PORT` | Host port mapping for DB | `5432` | No | `5432` |
| `DOCKER_NETWORK_NAME` | Docker network name | `hik-network` | No | `hik-network` |
| `DOCKER_VOLUME_DATA` | Data volume name | `postgres_data` | No | `hik_data` |
| `DOCKER_VOLUME_MEDIA` | Media volume name | `media_data` | No | `hik_media` |

---

## 12. Development vs. Production Configuration

| Setting | Development | Production |
|---|---|---|
| `DEBUG` | `true` | `false` |
| `LOG_LEVEL` | `DEBUG` | `WARNING` |
| `DB_ECHO_SQL` | `true` | `false` |
| `SECRET_KEY` | Any value | Strong 32+ byte random |
| `ALLOWED_HOSTS` | `*` | Specific hostname(s) |
| `SESSION_TIMEOUT_MINUTES` | `120` | `30` |
| `AI_RATE_LIMIT` | `50` | `10` |
| `REDIS_URL` | _(not set)_ | Set to Redis instance |
| `MFA_ENABLED` | `false` | `true` |
| `SENTRY_DSN` | _(not set)_ | Set to Sentry project |

---

## 13. Configuration Validation

The application validates critical settings at startup. Common validation failures:

| Error | Likely Cause | Fix |
|---|---|---|
| `SECRET_KEY is not set` | Missing `SECRET_KEY` in `.env` | Add a 32+ byte random key |
| `DB_PASSWORD is not set` | Missing database password | Set `DB_PASSWORD` |
| `DEVICE_IP is not set` | Missing device IP | At least one device must be configured |
| `Invalid DEVICE_PORT` | Port out of range | Use 1–65535 |
| `No AI provider configured` | No API keys set | Configure at least one provider |
| `BOT_APP_ID required but missing` | Teams bot configured incompletely | Set `BOT_APP_ID` and `BOT_APP_PASSWORD` together or remove both |
| `Invalid cron expression` | Bad `REPORT_SCHEDULE_CRON` | Use standard 5-field cron format |
