from pydantic import BaseModel


class DailyReportRow(BaseModel):
    employee_number: str
    full_name: str
    department: str
    first_entry: str | None = None
    attendance_status: str


class MonthlySummaryRow(BaseModel):
    employee_number: str
    full_name: str
    department: str
    total_days: int = 0
    present: int = 0
    absent: int = 0
    late: int = 0
    total_hours: float = 0.0


class EmployeeSummaryRow(BaseModel):
    employee_number: str
    full_name: str
    department: str
    date: str
    first_entry: str | None = None
    attendance_status: str


class LateArrivalRow(BaseModel):
    employee_number: str
    full_name: str
    department: str
    date: str
    first_entry: str | None = None


class AccessLogRow(BaseModel):
    event_id: str
    employee_number: str
    full_name: str
    department: str
    event_type: str
    method: str | None = None
    timestamp: str
