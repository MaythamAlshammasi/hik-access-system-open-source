# Security Documentation

## PDPL Compliance (Personal Data Protection Law)

The Hik Access System is designed to comply with PDPL requirements for processing and storing personal data:

### Data NOT Stored

| Data Type | Status | Rationale |
|-----------|--------|-----------|
| Face images / templates | **Not stored** | Never transmitted to or stored in the system |
| Fingerprint templates | **Not stored** | Handled entirely on-device |
| National ID / Passport numbers | **Not stored** | Employee records use internal employee numbers |
| Biometric data of any kind | **Not stored** | Device handles biometric matching locally |

### Data That IS Stored

| Data Type | Purpose | Retention |
|-----------|---------|-----------|
| Employee name & employee number | Attendance tracking | Until employee deactivated |
| Access event timestamps | Attendance calculation | Configurable retention period |
| Attendance records | Reporting | Configurable retention period |
| Audit logs | Compliance monitoring | Configurable retention period |

### PDPL Measures

- `attendance_tracking` boolean on employee records controls attendance query visibility
- No PII exposed through the AI assistant or Teams bot
- Audit logging for all data access operations
- Role-based access control limits data exposure

## Authentication & Authorization

### JWT (JSON Web Tokens)

- **Algorithm**: HS256 (HMAC with SHA-256)
- **Signing secret**: Configurable via `SECRET_KEY` (must be a 64-character random hex string)
- **Expiration**: Configurable via `ACCESS_TOKEN_EXPIRE_MINUTES` (default: 480 minutes / 8 hours)
- **Token payload**: Contains `sub` (username) and `role`
- **Generation**: `app/core/security.py:create_access_token()`
- **Verification**: `app/core/security.py:decode_access_token()`

### Role-Based Access Control (RBAC)

| Role | Permissions |
|------|------------|
| `ADMIN` | Full access — all CRUD operations, device management, user management, reports |
| `HR` | Read/write on employees, attendance, reports. No device or user management |
| `VIEWER` | Read-only access to employees, attendance, reports |

### Endpoint Authorization

Authorization is enforced via dependency injection in `app/core/deps.py`:

```python
# Example usage in router
from app.core.deps import get_current_user, require_role

@router.get("/employees")
async def list_employees(user: dict = Depends(get_current_user)):
    # Requires valid JWT — any role works
    ...

@router.post("/employees")
async def create_employee(user: dict = Depends(require_role("ADMIN", "HR"))):
    # Requires ADMIN or HR role
    ...
```

## Environment Variable Security

| Best Practice | Description |
|---------------|-------------|
| Never commit `.env` | The `.gitignore` file excludes `.env` (but tracks `.env.example`) |
| Rotate secrets regularly | Change `SECRET_KEY`, `DEVICE_PASSWORD`, and `DEVICE_SECRET` periodically |
| Use strong secrets | Generate 64-character random hex strings for `SECRET_KEY` |
| Device credentials in env only | Device passwords are never stored in the database |
| Set `BOT_APP_PASSWORD` securely | Teams bot credentials are environment-only |

## Network Security

### HTTPS Recommendations

1. **Production**: Always use a reverse proxy (nginx, Caddy) with Let's Encrypt for HTTPS termination.
2. **Device communication**: Use HTTPS (`DEVICE_USE_HTTPS=true`) for communication with Hikvision devices.
3. **PostgreSQL**: Database should not be exposed to the internet — use Docker internal network or private VNet.
4. **CORS**: In production, restrict `allow_origins` to specific domains.

### Webhook Security

Access events received via webhook are verified using HMAC-SHA256 signatures:

```python
# app/core/security.py:verify_webhook_signature()
def verify_webhook_signature(payload: bytes, signature_header: str | None) -> bool:
    if not signature_header or not settings.device_secret:
        return True  # Skip validation if not configured
    expected = hmac.new(settings.device_secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)
```

If `DEVICE_SECRET` is not set, webhook signatures are not validated (logged as a warning at startup).

### Teams Bot Security

| Layer | Mechanism |
|-------|-----------|
| Bot-to-App | JWT signed with Bot Framework public keys (RS256), validated via OpenID Connect |
| App-to-Bot-Framework | OAuth2 client credentials grant |
| Endpoint access | Returns 404 when `BOT_ENABLED=false` |
| Secrets | `BOT_APP_PASSWORD` stored in `.env` only, never logged |

## Audit Logging

All sensitive operations are logged to the `audit_logs` table:

| Action Type | Logged Fields |
|-------------|--------------|
| Employee CRUD | `action`, `actor_id`, `target_id`, `details`, `timestamp` |
| User management | `action`, `actor_id`, `target_id`, `details`, `timestamp` |
| Device operations | `action`, `actor_id`, `details` (door unlock, etc.) |
| Authentication | `action`, `actor_id` (login, logout, failed attempts) |
| Configuration changes | `action`, `actor_id`, `details` |

Audit logs are read-only via the API (`GET /api/v1/audit-logs`) and require ADMIN role.

## Password Security

- Passwords are hashed using **bcrypt** with auto-generated salts
- No plain-text password storage anywhere in the system
- Bootstrap admin password is read from environment variable only

## Best Practices Checklist

- [ ] Change `SECRET_KEY` from default before production deployment
- [ ] Set a strong `BOOTSTRAP_ADMIN_PASSWORD`
- [ ] Enable HTTPS on the reverse proxy
- [ ] Configure `DEVICE_SECRET` for webhook verification
- [ ] Restrict CORS origins in production
- [ ] Review audit logs regularly
- [ ] Rotate `BOT_APP_PASSWORD` on a schedule
- [ ] Keep PostgreSQL isolated from the public internet
- [ ] Use strong device passwords (not default `admin`)
- [ ] Monitor startup logs for security warnings

## Related Resources

| Resource | Link |
|----------|------|
| PDPL (Personal Data Protection Law) | [https://www.pdpl.sa/](https://www.pdpl.sa/) |
| OWASP Authentication Cheat Sheet | [https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) |
| JWT.io Debugger | [https://jwt.io/](https://jwt.io/) |
| python-jose (JWT library) | [https://github.com/mpdavis/python-jose](https://github.com/mpdavis/python-jose) |
| bcrypt Password Hashing | [https://pypi.org/project/bcrypt/](https://pypi.org/project/bcrypt/) |
| OAuth 2.0 for Bot Framework | [https://learn.microsoft.com/en-us/azure/bot-service/bot-builder-authentication](https://learn.microsoft.com/en-us/azure/bot-service/bot-builder-authentication) |
| Mozilla HTTP Authentication (MDN) | [https://developer.mozilla.org/en-US/docs/Web/HTTP/Authentication](https://developer.mozilla.org/en-US/docs/Web/HTTP/Authentication) |
| Let's Encrypt (Free HTTPS) | [https://letsencrypt.org/](https://letsencrypt.org/) |
| nginx Reverse Proxy Guide | [https://docs.nginx.com/nginx/admin-guide/web-server/reverse-proxy/](https://docs.nginx.com/nginx/admin-guide/web-server/reverse-proxy/) |
