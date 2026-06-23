# Architecture Decision Records

## ADR-001: Async SQLAlchemy 2.0
**Status:** Accepted  
**Context:** Need non-blocking database access for concurrent webhook handling.  
**Decision:** Use SQLAlchemy 2.0 async with asyncpg driver. No sync fallback — all services use async/await.  
**Consequence:** Slightly more complex test setup (requires aiosqlite for local tests) but full non-blocking I/O.

## ADR-002: PostgreSQL Only
**Status:** Accepted  
**Context:** Production database for reliability, JSON support, and deployment simplicity.  
**Decision:** PostgreSQL enforced in all environments. SQLite not used even in development.  
**Consequence:** Developers must run PostgreSQL locally or via Docker.

## ADR-003: Jinja2 + Bootstrap 5 (Server-Side Rendering)
**Status:** Accepted  
**Context:** Simpler internship deliverable — no frontend build pipeline, no SPA complexity.  
**Decision:** Render all dashboard pages server-side with Jinja2 templates and Bootstrap 5 CSS.  
**Consequence:** No client-side reactivity; each page navigation is a full HTTP request.

## ADR-004: Device Credentials from Environment Variables
**Status:** Accepted  
**Context:** Single-device deployment — no need for multi-device credential storage.  
**Decision:** Read `DEVICE_HOST`, `DEVICE_PORT`, `DEVICE_USERNAME`, `DEVICE_PASSWORD`, `DEVICE_SERIAL`, `DEVICE_SECRET`, `DEVICE_USE_HTTPS` from env vars. No device table in database.  
**Consequence:** Only one device supported; adding multi-device requires schema change.

## ADR-005: Webhook-Based Event Ingestion
**Status:** Accepted  
**Context:** Near-real-time access events without polling overhead.  
**Decision:** Device sends POST to `/api/v1/access-events/webhook` with EventDTO. Adapter pattern supports fallback polling.  
**Consequence:** Device must be configured to send webhooks; no historical backfill without polling.

## ADR-006: Employee Number Immutability
**Status:** Accepted  
**Context:** Employee number is a stable external identifier referenced by access events.  
**Decision:** Enforce immutability in service layer — `employee_number` is never updated even if included in update payload.  
**Consequence:** No DB-level constraint; service silently ignores attempts to change it.

## ADR-007: Monolithic Application
**Status:** Accepted  
**Context:** Single-team internship project — no need for microservices.  
**Decision:** Single FastAPI process serving API, dashboard, and MCP server.  
**Consequence:** Simpler deployment (one container) but no independent scaling of sub-components.

## ADR-008: PDPL Data Minimization
**Status:** Accepted  
**Context:** Saudi PDPL requires minimal personal data collection.  
**Decision:** Store only employee number, name, department, and email. No face images, templates, fingerprints, National IDs, or passport numbers. `attendance_tracking` boolean controls query visibility.  
**Consequence:** Limited identity verification capability; relies on device-level authentication.

## ADR-009: Cross-Midnight Attendance Boundary
**Status:** Accepted  
**Context:** Late shifts may cross midnight; events after midnight belong to the previous day.  
**Decision:** Events before `CROSS_MIDNIGHT_THRESHOLD_HOUR` (default 06:00) attributed to the previous calendar day.  
**Consequence:** Single configurable threshold supports both early-morning and late-night scenarios.

## ADR-010: Duplicate Event Deduplication
**Status:** Accepted  
**Context:** Hikvision devices may send duplicate webhooks under network uncertainty.  
**Decision:** Unique constraint on `event_id` column. Duplicates return HTTP 200 with `{"status": "skipped"}`.  
**Consequence:** At-most-once ingestion with idempotent webhook endpoint.
