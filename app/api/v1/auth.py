from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.auth import LoginRequest, TokenResponse
from app.services import auth_service, audit_service

router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    result = await auth_service.authenticate(db, body.username, body.password)
    if result is None:
        await audit_service.log(db, body.username, "LOGIN_FAILED", "auth", None, "Invalid credentials", ip_address=request.client.host if request.client else None)
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    await audit_service.log(db, body.username, "LOGIN_SUCCESS", "auth", None, ip_address=request.client.host if request.client else None)
    await db.commit()
    return result
