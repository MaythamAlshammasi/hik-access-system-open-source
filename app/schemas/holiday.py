from datetime import date, datetime

from pydantic import BaseModel


class HolidayCreate(BaseModel):
    holiday_date: date
    name: str


class HolidayResponse(BaseModel):
    id: int
    holiday_date: date
    name: str
    created_at: datetime

    model_config = {"from_attributes": True}
