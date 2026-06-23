import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.base import DeviceEvent
from app.adapters.hikvision_adapter import HikvisionAdapter
from app.adapters.mock_adapter import MockHikvisionAdapter
from app.core.config import settings
from app.schemas.access_event import EventDTO
from app.services.access_event_service import ingest_event
from app.services.attendance_service import process_event_for_attendance
from app.services.device_service import sync_events_log

POLL_INTERVAL_SECONDS = 30


def _create_adapter():
    if settings.device_host:
        return HikvisionAdapter()
    return MockHikvisionAdapter()


async def run_reconciliation(db: AsyncSession) -> dict:
    adapter = _create_adapter()
    synced = 0
    skipped = 0
    errors = []

    try:
        raw_events = await adapter.fetch_events()
        for raw in raw_events:
            try:
                ts = datetime.fromisoformat(raw.timestamp) if isinstance(raw.timestamp, str) else raw.timestamp
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
                dto = EventDTO(
                    employee_number=raw.employee_number,
                    event_type=raw.event_type,
                    method=raw.method,
                    timestamp=ts,
                    device_serial=raw.device_serial,
                    event_id=raw.event_id,
                )
                result = await ingest_event(db, dto)
                if result is not None:
                    await process_event_for_attendance(db, result)
                    synced += 1
                else:
                    skipped += 1
            except Exception as e:
                skipped += 1
                errors.append(str(e))
    except Exception as e:
        error_msg = str(e)
        await sync_events_log(db, "FAILED", synced, skipped, error_msg)
        return {"status": "failed", "synced": synced, "skipped": skipped, "error": error_msg}

    status = "COMPLETED" if not errors else "COMPLETED_WITH_ERRORS"
    await sync_events_log(db, status, synced, skipped, "; ".join(errors) if errors else None)
    return {"status": status, "synced": synced, "skipped": skipped}


async def poll_loop(stop_event: asyncio.Event):
    while not stop_event.is_set():
        from app.core.database import async_session_factory
        logger = logging.getLogger("hik-access")
        async with async_session_factory() as db:
            try:
                result = await run_reconciliation(db)
                await db.commit()
                if result["synced"] > 0:
                    logger.info("Polling synced %d events", result["synced"])
                if result.get("error"):
                    logger.warning("Polling error: %s", result["error"])
            except Exception as e:
                await db.rollback()
                logger.error("Polling exception: %s", e)
        try:
            await asyncio.wait_for(asyncio.sleep(POLL_INTERVAL_SECONDS), timeout=POLL_INTERVAL_SECONDS)
        except asyncio.TimeoutError:
            pass
