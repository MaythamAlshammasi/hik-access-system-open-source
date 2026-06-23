from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import require_role
from app.models.system_settings import SystemSettings
from app.models.user import User
from app.services.settings_service import get_settings, update_settings

router = APIRouter(prefix="/api/v1/setup", tags=["Setup"])


@router.get("/status")
async def get_setup_status(
    db: AsyncSession = Depends(get_db),
):
    sys_settings = await get_settings(db, "system")
    is_completed = bool(sys_settings and sys_settings.get("setup_completed", False))
    return {
        "setup_completed": is_completed,
        "has_device_configured": bool(settings.device_host and settings.device_password),
        "has_ai_configured": bool(settings.openrouter_api_key or settings.openai_api_key),
    }


class SetupCompleteRequest(BaseModel):
    deployment_mode: str = "localhost"
    server_host: str = "0.0.0.0"
    server_port: int = 8000
    custom_domain: str = ""
    device_host: str = ""
    device_port: int = 80
    device_use_https: bool = False
    device_username: str = "admin"
    device_password: str = ""


@router.post("/complete")
async def complete_setup(
    body: SetupCompleteRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    sys_data = {
        "deployment_mode": body.deployment_mode,
        "server_host": body.server_host,
        "server_port": body.server_port,
        "custom_domain": body.custom_domain,
        "setup_completed": True,
    }
    await update_settings(db, "system", sys_data)
    dev_data = {
        "device_host": body.device_host,
        "device_port": body.device_port,
        "device_use_https": body.device_use_https,
        "device_username": body.device_username,
        "device_password": body.device_password,
    }
    await update_settings(db, "device", dev_data)
    return {"status": "ok", "setup_completed": True}
