import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.v1 import auth, employees, attendance, access_events, audit_logs, holidays, reports, device
from app.api.v1.ai import router as ai_router
from app.api.v1.settings import router as settings_router
from app.api.v1.setup import router as setup_router
from app.core.config import settings

from app.core.csrf import csrf_middleware
from app.core.database import async_session_factory, engine
from app.core.logging import setup_logging
from app.dashboard import router as dashboard_router
from app.models.base import Base
import app.models.user  # noqa: F401
import app.models.employee  # noqa: F401
import app.models.attendance_record  # noqa: F401
import app.models.access_event  # noqa: F401
import app.models.holiday  # noqa: F401
import app.models.audit_log  # noqa: F401
import app.models.device_sync_log  # noqa: F401
import app.models.ai_settings  # noqa: F401
import app.models.ai_request_log  # noqa: F401
import app.models.conversation  # noqa: F401
import app.models.system_settings  # noqa: F401

logger = setup_logging()

_poll_stop_event: asyncio.Event | None = None


def _ensure_tables(sync_conn):
    Base.metadata.create_all(sync_conn, checkfirst=True)
    logger.info("Ensured any missing ORM tables")


def _run_alembic_migrations():
    import subprocess
    import sys
    import os
    project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=project_dir,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        logger.error("Alembic migration failed: %s", result.stderr)
        raise RuntimeError(f"Alembic migration failed: {result.stderr}")
    logger.info("Alembic migrations up to date")


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _poll_stop_event
    logger.info("Starting Hik Access System")
    await asyncio.to_thread(_run_alembic_migrations)
    async with engine.begin() as conn:
        await conn.run_sync(_ensure_tables)
        await conn.run_sync(_migrate_columns)
        await conn.run_sync(_bootstrap_system_settings)
        await conn.run_sync(_bootstrap_sync)
    logger.info("Device health at startup: %s", await check_device_status())
    _poll_stop_event = asyncio.Event()
    poll_task = asyncio.create_task(_run_polling(_poll_stop_event))
    yield
    _poll_stop_event.set()
    poll_task.cancel()
    try:
        await poll_task
    except asyncio.CancelledError:
        pass
    await engine.dispose()
    logger.info("Shutdown complete")


def _bootstrap_system_settings(sync_conn):
    from datetime import datetime, timezone
    from sqlalchemy import text as sa_text
    import json
    defaults = {
        "system": {"deployment_mode": "localhost", "server_host": "0.0.0.0", "server_port": 8000, "custom_domain": "", "setup_completed": False},
        "attendance": {"work_start_time": "09:00", "late_threshold_time": "09:00", "grace_period_minutes": 5, "cross_midnight_threshold": "06:00", "work_days": ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday"], "weekend_days": ["Friday", "Saturday"], "min_hours_full": 8.0, "min_hours_half": 4.0},
        "device": {"device_host": "", "device_port": 443, "device_use_https": True, "device_username": "admin", "device_password": "", "polling_interval": 30, "heartbeat_interval": 60},
        "ai": {"enabled": False, "provider": "openrouter", "fallback_provider": "", "model": "deepseek/deepseek-v4-flash", "fallback_model": "", "temperature": 0.7, "max_tokens": 1024, "system_prompt": ""},
        "teams": {"enabled": False, "bot_app_id": "", "bot_secret": "", "messaging_endpoint": "", "allowed_users": ""},
    }
    now = datetime.now(timezone.utc)
    for cat, cfg in defaults.items():
        r = sync_conn.execute(sa_text("SELECT COUNT(*) FROM system_settings WHERE category = :cat"), {"cat": cat})
        if r.scalar() == 0:
            sync_conn.execute(
                sa_text("INSERT INTO system_settings (category, settings, created_at, updated_at) VALUES (:cat, :cfg, :c, :u)"),
                {"cat": cat, "cfg": json.dumps(cfg), "c": now, "u": now},
            )
    logger.info("System settings bootstrapped")


def _bootstrap_sync(sync_conn):
    from datetime import datetime, timezone
    from sqlalchemy import text
    r = sync_conn.execute(text("SELECT COUNT(*) FROM users"))
    if r.scalar() == 0:
        from app.core.security import hash_password
        now = datetime.now(timezone.utc)
        pw = settings.bootstrap_admin_password or "admin"
        sync_conn.execute(
            text("INSERT INTO users (username, password_hash, role, is_active, created_at, updated_at) VALUES (:u, :p, :r, :a, :c, :u2)"),
            {"u": "admin", "p": hash_password(pw), "r": "ADMIN", "a": True, "c": now, "u2": now},
        )
        logger.info("Bootstrap admin user created")


def _migrate_columns(sync_conn):
    from sqlalchemy import text
    # SQLite does not support ADD COLUMN IF NOT EXISTS
    if sync_conn.dialect.name == "sqlite":
        logger.info("Skipping column migrations for SQLite")
        return
    cols = [
        ("attendance_records", "attendance_date", "DATE"),
        ("attendance_records", "attendance_status", "VARCHAR(20)"),
        ("attendance_records", "first_entry", "TIMESTAMP WITH TIME ZONE"),
        ("attendance_records", "last_exit", "TIMESTAMP WITH TIME ZONE"),
        ("attendance_records", "employee_id", "INTEGER"),
        ("access_events", "employee_id", "INTEGER"),
        ("access_events", "raw_payload", "TEXT"),
        ("audit_logs", "actor", "VARCHAR(100)"),
        ("audit_logs", "resource_type", "VARCHAR(50)"),
        ("audit_logs", "resource_id", "VARCHAR(50)"),
        ("audit_logs", "ip_address", "VARCHAR(45)"),
        ("attendance_records", "total_hours", "NUMERIC(5,2)"),
        ("device_sync_logs", "events_synced", "INTEGER DEFAULT 0"),
        ("device_sync_logs", "events_skipped", "INTEGER DEFAULT 0"),
        ("device_sync_logs", "synced_at", "TIMESTAMP WITH TIME ZONE"),
        ("holidays", "holiday_date", "DATE"),
    ]
    for table, col, coltype in cols:
        try:
            sync_conn.execute(text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {col} {coltype}"))
        except Exception:
            pass
    # Drop old 'date' column from holidays (renamed to holiday_date)
    for drop in [
        ("holidays", "date"),
    ]:
        try:
            sync_conn.execute(text(f"ALTER TABLE {drop[0]} DROP COLUMN IF EXISTS {drop[1]}"))
        except Exception:
            pass


async def check_device_status() -> dict:
    from app.services.device_service import check_device_health
    return await check_device_health()


async def _run_polling(stop_event: asyncio.Event):
    from app.services.reconciliation_service import poll_loop
    await poll_loop(stop_event)


app = FastAPI(title="Hik Access System", version="1.0.0", lifespan=lifespan)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response


app.add_middleware(SecurityHeadersMiddleware)
app.middleware("http")(csrf_middleware)


@app.exception_handler(HTTPException)
async def redirect_unauthorized(request: Request, exc: HTTPException):
    if exc.status_code in (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN) and not request.url.path.startswith("/api/"):
        return RedirectResponse(url="/login", status_code=302)
    if exc.status_code in (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8000", "http://127.0.0.1:8000", "https://localhost:8000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-CSRF-Token"],
)

app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.mount("/uploads", StaticFiles(directory="app/static/uploads"), name="uploads")

app.include_router(dashboard_router)
app.include_router(auth.router)
app.include_router(employees.router)
app.include_router(attendance.router)
app.include_router(access_events.router)
app.include_router(audit_logs.router)
app.include_router(holidays.router)
app.include_router(reports.router)
app.include_router(device.router)
app.include_router(ai_router)
app.include_router(settings_router)
app.include_router(setup_router)


@app.get("/")
async def root():
    return {"message": "Hik Access System API", "version": "1.0.0"}
