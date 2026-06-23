from datetime import date, datetime

from pydantic import BaseModel


class AttendanceResponse(BaseModel):
    id: int
    employee_id: int
    employee_number: str
    full_name: str
    department: str
    attendance_date: date
    first_entry: datetime | None
    last_exit: datetime | None
    total_hours: float | None
    attendance_status: str

    model_config = {"from_attributes": True}
