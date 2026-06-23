from datetime import datetime

from pydantic import BaseModel, EmailStr


class EmployeeCreate(BaseModel):
    employee_number: str
    full_name: str
    department: str
    email: EmailStr
    status: str = "active"
    attendance_tracking: bool = True


class EmployeeUpdate(BaseModel):
    full_name: str | None = None
    department: str | None = None
    email: EmailStr | None = None
    status: str | None = None
    attendance_tracking: bool | None = None


class EmployeeResponse(BaseModel):
    id: int
    employee_number: str
    full_name: str
    department: str
    email: str
    status: str
    attendance_tracking: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
