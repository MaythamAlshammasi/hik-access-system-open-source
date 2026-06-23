from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class DeviceSyncLog(Base):
    __tablename__ = "device_sync_logs"

    status: Mapped[str] = mapped_column(String(20), nullable=False)
    events_synced: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    events_skipped: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
