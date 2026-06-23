from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_role
from app.models.user import User
from app.services.settings_service import (
    apply_settings_to_config,
    create_full_backup,
    export_settings,
    get_all_category_defs,
    get_all_settings,
    get_settings,
    import_settings,
    restore_full_backup,
    test_ai_connection,
    test_database_connection,
    test_device_connection,
    test_teams_connection,
    update_settings,
)

router = APIRouter(prefix="/api/v1/settings", tags=["Settings"])


@router.get("/categories")
async def list_categories():
    defs = get_all_category_defs()
    return [
        {"key": k, "label": v["label"], "fields": list(v["fields"].keys())}
        for k, v in defs.items()
    ]


@router.get("/definitions")
async def get_field_definitions():
    return get_all_category_defs()


@router.get("/{category}")
async def read_settings(
    category: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    cat_def = get_all_category_defs().get(category)
    if cat_def is None:
        raise HTTPException(status_code=404, detail=f"Unknown settings category: {category}")
    settings = await get_settings(db, category)
    if settings is None:
        raise HTTPException(status_code=404, detail="Settings not found")
    return {"category": category, "settings": settings}


@router.put("/{category}")
async def write_settings(
    category: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    cat_def = get_all_category_defs().get(category)
    if cat_def is None:
        raise HTTPException(status_code=404, detail=f"Unknown settings category: {category}")
    try:
        result = await update_settings(db, category, body)
        return {"status": "ok", "category": category, "settings": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/export")
async def export_settings_json(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    raw = await export_settings(db)
    return {"settings": raw}


@router.post("/import")
async def import_settings_json(
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    raw = body.get("settings", "")
    if not raw:
        raise HTTPException(status_code=400, detail="No settings data provided")
    try:
        count = await import_settings(db, raw)
        return {"status": "ok", "categories_updated": count}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ── Connection tests ────────────────────────────────────────────────────

class TestConnectionRequest(BaseModel):
    provider: str | None = None
    model: str | None = None


@router.post("/test/device")
async def test_device(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    result = await test_device_connection()
    return result


@router.post("/test/ai")
async def test_ai(
    body: TestConnectionRequest,
    current_user: User = Depends(require_role("ADMIN")),
):
    result = await test_ai_connection(body.provider, body.model)
    return result


@router.post("/test/teams")
async def test_teams(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    result = await test_teams_connection()
    return result


@router.post("/test/database")
async def test_database(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    result = await test_database_connection(db)
    return result


# ── Health ──────────────────────────────────────────────────────────────

@router.get("/health/all")
async def system_health(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    db_result = await test_database_connection(db)
    device_result = await test_device_connection()
    ai_enabled = (await get_settings(db, "ai")).get("enabled", False)
    ai_result = await test_ai_connection() if ai_enabled else {"status": "disabled", "message": "AI not enabled"}
    teams_settings = await get_settings(db, "teams")
    teams_enabled = teams_settings.get("enabled", False) and bool(teams_settings.get("bot_app_id", ""))
    teams_result = await test_teams_connection() if teams_enabled else {"status": "disabled", "message": "Teams not configured"}

    dashboard_status = {"status": "ok", "message": "Dashboard operational"}

    mcp_tools = []
    try:
        from mcp_tools import __all__ as mcp_all
        mcp_tools = list(mcp_all)
    except (ImportError, AttributeError):
        try:
            from mcp_tools import who_is_in_now, is_employee_in
            mcp_tools = ["who_is_in_now", "is_employee_in"]
        except ImportError:
            pass
    mcp_status = {"status": "ok", "message": f"{len(mcp_tools)} tools registered", "tools": mcp_tools}

    return {
        "database": db_result,
        "device": device_result,
        "dashboard": dashboard_status,
        "mcp": mcp_status,
        "ai": ai_result,
        "teams": teams_result,
    }


# ── Backup & Restore ────────────────────────────────────────────────────

@router.post("/backup")
async def create_backup(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    try:
        raw = await create_full_backup(db)
        return {"backup": raw}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class RestoreRequest(BaseModel):
    backup: str


@router.post("/restore")
async def restore_backup(
    body: RestoreRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    if not body.backup:
        raise HTTPException(status_code=400, detail="No backup data provided")
    try:
        result = await restore_full_backup(db, body.backup)
        return {"status": "ok", **result}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
