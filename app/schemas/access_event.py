from datetime import datetime

from pydantic import BaseModel


class EventDTO(BaseModel):
    employee_number: str
    event_type: str
    method: str | None = None
    timestamp: datetime
    device_serial: str
    event_id: str | None = None


class AccessEventResponse(BaseModel):
    id: int
    event_id: str
    employee_id: int
    employee_number: str
    full_name: str
    event_type: str
    method: str | None
    timestamp: datetime

    model_config = {"from_attributes": True}
