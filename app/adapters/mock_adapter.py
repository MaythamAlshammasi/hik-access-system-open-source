from datetime import datetime, timezone

from app.adapters.base import DeviceAdapter, DeviceEvent


class MockHikvisionAdapter(DeviceAdapter):
    def __init__(self):
        self._events: list[DeviceEvent] = []
        self._online = True

    async def get_health(self) -> dict:
        return {"online": self._online, "message": "Mock OK"}

    async def fetch_events(self, last_event_id: str | None = None) -> list[DeviceEvent]:
        events = self._events.copy()
        self._events.clear()
        return events

    def add_event(self, employee_number: str, event_type: str = "entry", method: str | None = None):
        self._events.append(DeviceEvent(
            employee_number=employee_number,
            event_type=event_type,
            method=method,
            timestamp=datetime.now(timezone.utc).isoformat(),
            device_serial="MOCK-SN-001",
            event_id=f"mock:{len(self._events)}",
        ))
