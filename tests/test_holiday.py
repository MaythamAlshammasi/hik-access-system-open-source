from datetime import date

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.holiday_service import get_all, create, delete, is_holiday


class TestHolidayService:
    async def test_create_holiday(self, db: AsyncSession):
        h = await create(db, date(2026, 12, 25), "Christmas")
        assert h.id is not None
        assert h.name == "Christmas"

    async def test_is_holiday(self, db: AsyncSession, sample_holiday):
        assert await is_holiday(db, date(2026, 6, 20))
        assert not await is_holiday(db, date(2026, 6, 21))

    async def test_delete_holiday(self, db: AsyncSession, sample_holiday):
        ok = await delete(db, sample_holiday.id)
        assert ok
        assert not await is_holiday(db, date(2026, 6, 20))

    async def test_get_all_by_year(self, db: AsyncSession, sample_holiday):
        holidays = await get_all(db, year=2026)
        assert len(holidays) >= 1
