import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger("hik-access")

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import require_role
from app.models.user import User
from app.schemas.device import DeviceHealthResponse, SyncResult
from app.services.device_service import check_device_health
from app.services.employee_service import sync_from_device
from app.services.reconciliation_service import run_reconciliation

router = APIRouter(prefix="/api/v1/device", tags=["Device"])


@router.get("/health", response_model=DeviceHealthResponse)
async def device_health(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR", "VIEWER")),
):
    return await check_device_health()


@router.post("/sync", response_model=SyncResult)
async def sync_device(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    return await run_reconciliation(db)


@router.post("/sync-users")
async def sync_device_users(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    result = await sync_from_device(db)
    return {"status": "ok", **result}


@router.post("/unlock")
async def device_unlock(current_user: User = Depends(require_role("ADMIN", "HR"))):
    base = f"{'https' if settings.device_use_https else 'http'}://{settings.device_host}:{settings.device_port}"
    auth = httpx.DigestAuth(settings.device_username, settings.device_password)
    combos = [
        ("/ISAPI/AccessControl/RemoteControl/door/1", 'application/xml', '<?xml version="1.0" encoding="UTF-8"?><RemoteControlDoor version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema"><cmd>open</cmd></RemoteControlDoor>'),
        ("/ISAPI/AccessControl/RemoteControl/door/1?format=json", 'application/json', '{"RemoteControlDoor":{"cmd":"open"}}'),
        ("/ISAPI/AccessControl/RemoteControl/door/1", 'application/xml', '<?xml version="1.0" encoding="UTF-8"?><RemoteControlDoor xmlns="http://www.hikvision.com/ver10/XMLSchema" version="2.0"><cmd>open</cmd></RemoteControlDoor>'),
        ("/ISAPI/AccessControl/RemoteControl/door/1", 'application/xml', '<RemoteControlDoor><cmd>open</cmd></RemoteControlDoor>'),
    ]
    for path, ctype, body in combos:
        try:
            async with httpx.AsyncClient(verify=False, timeout=10) as client:
                r = await client.put(f"{base}{path}", auth=auth, content=body, headers={"Content-Type": ctype})
                if r.is_success:
                    logger.info("Door unlocked via %s", path)
                    return {"status": "unlocked", "message": "Door unlocked successfully"}
                logger.warning("Unlock %s: HTTP %s - %s", path, r.status_code, r.text[:150])
        except Exception as e:
            logger.warning("Unlock %s error: %s", path, e)
    raise HTTPException(status_code=502, detail="Could not unlock door. Check device connection and try again.")


@router.get("/snapshot")
async def device_snapshot(current_user: User = Depends(require_role("ADMIN", "HR", "VIEWER"))):
    base = f"{'https' if settings.device_use_https else 'http'}://{settings.device_host}:{settings.device_port}"
    auth = httpx.DigestAuth(settings.device_username, settings.device_password)
    try:
        async with httpx.AsyncClient(verify=False, timeout=10) as client:
            r = await client.get(f"{base}/ISAPI/Streaming/channels/101/picture", auth=auth)
            if r.is_success:
                return Response(content=r.content, media_type="image/jpeg")
    except Exception:
        pass
    raise HTTPException(status_code=502, detail="Could not fetch camera snapshot")


@router.get("/network-interfaces")
async def get_network_interfaces():
    import socket
    interfaces = []
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None):
            addr = info[4][0]
            if addr and not addr.startswith("127.") and ":" not in addr:
                if addr not in interfaces:
                    interfaces.append(addr)
    except Exception:
        pass
    return {"interfaces": interfaces}
