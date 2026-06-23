from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_role
from app.models.user import User
from app.schemas.holiday import HolidayCreate, HolidayResponse
from app.services import holiday_service, audit_service

router = APIRouter(prefix="/api/v1/holidays", tags=["Holidays"])


@router.get("", response_model=list[HolidayResponse])
async def list_holidays(
    year: int | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR", "VIEWER")),
):
    return await holiday_service.get_all(db, year)


@router.post("", response_model=HolidayResponse, status_code=status.HTTP_201_CREATED)
async def create_holiday(
    body: HolidayCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    h = await holiday_service.create(db, body.holiday_date, body.name)
    await audit_service.log(db, current_user.username, "CREATE_HOLIDAY", "holiday", str(h.id), ip_address=request.client.host if request.client else None)
    return h


@router.delete("/{holiday_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_holiday(
    holiday_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    ok = await holiday_service.delete(db, holiday_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Holiday not found")
    await audit_service.log(db, current_user.username, "DELETE_HOLIDAY", "holiday", str(holiday_id), ip_address=request.client.host if request.client else None)
