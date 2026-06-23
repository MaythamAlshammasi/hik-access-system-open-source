from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user, require_role
from app.models.user import User
from app.schemas.employee import EmployeeCreate, EmployeeResponse, EmployeeUpdate
from app.services import employee_service, audit_service

router = APIRouter(prefix="/api/v1/employees", tags=["Employees"])


@router.get("", response_model=list[EmployeeResponse])
async def list_employees(
    skip: int = 0, limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR", "VIEWER")),
):
    return await employee_service.get_all(db, skip, limit)


@router.get("/{employee_id}", response_model=EmployeeResponse)
async def get_employee(
    employee_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR", "VIEWER")),
):
    emp = await employee_service.get_by_id(db, employee_id)
    if emp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    return emp


@router.post("", response_model=EmployeeResponse, status_code=status.HTTP_201_CREATED)
async def create_employee(
    body: EmployeeCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR")),
):
    existing = await employee_service.get_by_number(db, body.employee_number)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Employee number already exists")
    emp = await employee_service.create(db, body.model_dump())
    await audit_service.log(db, current_user.username, "CREATE_EMPLOYEE", "employee", str(emp.id), ip_address=request.client.host if request.client else None)
    return emp


@router.put("/{employee_id}", response_model=EmployeeResponse)
async def update_employee(
    employee_id: int,
    body: EmployeeUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR")),
):
    emp = await employee_service.update(db, employee_id, body.model_dump(exclude_unset=True))
    if emp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    await audit_service.log(db, current_user.username, "UPDATE_EMPLOYEE", "employee", str(emp.id), ip_address=request.client.host if request.client else None)
    return emp


@router.delete("/{employee_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_employee(
    employee_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    ok = await employee_service.delete(db, employee_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    await audit_service.log(db, current_user.username, "DEACTIVATE_EMPLOYEE", "employee", str(employee_id), ip_address=request.client.host if request.client else None)
