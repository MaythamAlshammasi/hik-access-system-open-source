from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class DeviceEvent:
    employee_number: str
    event_type: str
    method: str | None
    timestamp: str
    device_serial: str
    event_id: str | None = None


@dataclass
class SyncResult:
    person: bool = False
    card: bool = False
    face: bool = False
    permissions: bool = False


class DeviceAdapter(ABC):
    @abstractmethod
    async def get_health(self) -> dict:
        ...

    @abstractmethod
    async def fetch_events(self, last_event_id: str | None = None) -> list[DeviceEvent]:
        ...

    async def create_person(self, employee_number: str, full_name: str) -> bool:
        return False

    async def delete_person(self, employee_number: str) -> bool:
        return False

    async def update_person(self, employee_number: str, full_name: str, card_number: str | None = None,
                             validity_start: str | None = None, validity_end: str | None = None) -> bool:
        return False

    async def set_card(self, employee_number: str, card_number: str) -> bool:
        return False

    async def upload_face(self, employee_number: str, image_bytes: bytes = b"", face_url: str | None = None) -> bool:
        return False

    async def delete_face(self, employee_number: str) -> bool:
        return False

    async def set_validity(self, employee_number: str, start: str | None, end: str | None) -> bool:
        return False

    async def fetch_persons(self) -> list[dict]:
        return []
