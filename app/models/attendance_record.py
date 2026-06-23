from datetime import date

from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"

    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False, index=True)
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False)
    first_entry: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_exit: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    total_hours: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    attendance_status: Mapped[str] = mapped_column(String(20), nullable=False, default="ABSENT")

    __table_args__ = (
        UniqueConstraint("employee_id", "attendance_date", name="uq_employee_date"),
    )
