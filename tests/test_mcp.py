from datetime import date

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from mcp_tools.who_is_in import who_is_in_now
from mcp_tools.is_employee_in import is_employee_in
from mcp_tools.late_arrivals import late_arrivals as mcp_late_arrivals
from mcp_tools.weekly_report import weekly_report


class TestMCPTools:
    async def test_who_is_in_now_empty(self, db: AsyncSession):
        result = await who_is_in_now(db)
        assert "who_is_in" in result
        assert isinstance(result["who_is_in"], list)

    async def test_is_employee_in_not_found(self, db: AsyncSession):
        result = await is_employee_in(db, "NONEXISTENT")
        assert "error" in result

    async def test_is_employee_in_found(self, db: AsyncSession, sample_employee):
        result = await is_employee_in(db, "EMP001")
        assert "error" not in result
        assert result["employee_number"] == "EMP001"

    async def test_late_arrivals_mcp(self, db: AsyncSession):
        result = await mcp_late_arrivals(db, date.today(), date.today())
        assert "late_arrivals" in result
        assert "count" in result

    async def test_weekly_report(self, db: AsyncSession):
        result = await weekly_report(db)
        assert "week_start" in result
        assert "records" in result
