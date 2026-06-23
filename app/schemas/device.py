from pydantic import BaseModel


class DeviceHealthResponse(BaseModel):
    online: bool
    message: str


class SyncResult(BaseModel):
    status: str
    synced: int
    skipped: int
    error: str | None = None
