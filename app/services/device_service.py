from datetime import datetime, timezone

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.device_sync_log import DeviceSyncLog


def _device_base_url() -> str | None:
    if not settings.device_host:
        return None
    scheme = "https" if settings.device_use_https else "http"
    return f"{scheme}://{settings.device_host}:{settings.device_port}"


async def check_device_health() -> dict:
    base = _device_base_url()
    if base is None:
        return {"online": False, "message": "Device not configured"}
    try:
        async with httpx.AsyncClient(verify=False, timeout=5) as client:
            auth = httpx.DigestAuth(settings.device_username, settings.device_password)
            resp = await client.get(f"{base}/ISAPI/System/deviceInfo", auth=auth)
            if resp.is_success:
                return {"online": True, "message": "OK", "model": resp.text or ""}
            return {"online": False, "message": f"HTTP {resp.status_code}"}
    except Exception as e:
        return {"online": False, "message": str(e)}


async def sync_events_log(db: AsyncSession, status: str, synced: int, skipped: int, error: str | None = None) -> DeviceSyncLog:
    log_entry = DeviceSyncLog(
        status=status,
        events_synced=synced,
        events_skipped=skipped,
        error_message=error,
        synced_at=datetime.now(timezone.utc),
    )
    db.add(log_entry)
    await db.flush()
    await db.refresh(log_entry)
    return log_entry
