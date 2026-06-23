# KNOWN LIMITATIONS — Hik Access System v1.0.0 (MVP)

---

## 1. CSV/XLSX Export Crashes on Windows Python 3.14

**Severity:** Medium — affects Windows development only
**Workaround:** Export works correctly on Linux, macOS, and Python <= 3.13. The target deployment is Docker/Linux, where this is not an issue.
**Root Cause:** numpy MINGW-W64 segfault in openpyxl on Python 3.14 Windows.

## 2. LOGIN_FAILED Audit Entry Uses Extra DB Commit

**Severity:** Low
**Description:** The failed-login path commits the audit record before raising `HTTPException(401)`. This means a committed audit entry can exist even though the request ultimately fails. An acceptable trade-off for complete audit coverage.
**Impact:** A failed login attempt generates an audit entry regardless of whether the transaction rolls back.

## 3. No Biometric Data Handling (PDPL Compliance)

**Severity:** By design
**Description:** Face templates, fingerprints, National IDs, and passport numbers are never stored. The Hikvision device handles biometric matching locally and sends only `employee_number` + `event_type` via webhook.
**Impact:** Cannot retrieve biometric data from the system — this is intentional for PDPL compliance.

## 4. Single Device Support

**Severity:** Low
**Description:** Device configuration comes from environment variables (`DEVICE_HOST`, `DEVICE_PORT`, `DEVICE_USERNAME`, `DEVICE_PASSWORD`, `DEVICE_SERIAL`, `DEVICE_SECRET`). Only a single Hikvision device is configurable.
**Impact:** Sites with multiple door terminals require code changes or a load-balanced setup.

## 5. No Real-Time WebSocket Push

**Severity:** Low
**Description:** The dashboard does not auto-refresh. Users must refresh the browser page to see new events or attendance changes.
**Impact:** Real-time presence monitoring requires manual page refresh.

## 6. No Pagination on Audit Logs Endpoint

**Severity:** Low
**Description:** The `/api/v1/audit-logs` endpoint returns up to 100 most recent entries without pagination support.
**Impact:** Large audit histories cannot be browsed incrementally.

## 7. No User Self-Service

**Severity:** Low
**Description:** User credentials (username, password, role) are managed by ADMIN role only. No password reset flow, no registration, no profile management.
**Impact:** All user administration requires an ADMIN API call.

## 8. Device Polling Interval Fixed at 60 Seconds

**Severity:** Low
**Description:** The reconciliation polling interval is hardcoded at 60 seconds in `reconciliation_service.py` (`POLL_INTERVAL_SECONDS = 60`). Not configurable via environment variable.
**Impact:** Cannot adjust polling frequency without code modification.

## 9. Alembic Migration 0001 Only

**Severity:** Low
**Description:** The project includes a single initial migration (`0001_initial_schema`). No migration history exists for incremental schema changes. The app also auto-creates tables at startup via `Base.metadata.create_all()`.
**Impact:** Schema changes require creating new Alembic migrations. The `create_all()` call reduces migration necessity but means schema drift is not tracked.

## 10. Device Health Does Not Block Startup

**Severity:** Low
**Description:** If the Hikvision device is offline, the application starts normally and logs "Device health at startup: {offline}". The device health endpoint returns `{"online": false}` but does not block any functionality.
**Impact:** System can be used for attendance management without the physical device present (e.g., manual event entry, demo mode).

## 11. Device Secret Empty Disables Webhook Verification

**Severity:** Informational
**Description:** If `DEVICE_SECRET` is an empty string, `verify_webhook_signature()` returns `True` and any webhook payload is accepted without signature checking.
**Impact:** Production deployments MUST configure a non-empty `DEVICE_SECRET`.
