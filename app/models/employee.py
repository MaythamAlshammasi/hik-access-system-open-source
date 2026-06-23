from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Employee(Base):
    __tablename__ = "employees"

    employee_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    department: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    attendance_tracking: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    card_number: Mapped[str | None] = mapped_column(String(50), nullable=True, default=None)
    face_image_path: Mapped[str | None] = mapped_column(String(255), nullable=True, default=None)
    access_validity_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    access_validity_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    access_permissions: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)

    sync_status: Mapped[str] = mapped_column(String(20), default="none", nullable=False)
    sync_message: Mapped[str | None] = mapped_column(String(255), nullable=True, default=None)
