import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.employee_service import get_all, get_by_id, get_by_number, create, update, delete


class TestEmployeeService:
    async def test_create_employee(self, db: AsyncSession):
        emp = await create(db, {
            "employee_number": "EMP002",
            "full_name": "Jane Doe",
            "department": "HR",
            "email": "jane@example.com",
        })
        assert emp.id is not None
        assert emp.employee_number == "EMP002"

    async def test_get_by_number(self, db: AsyncSession, sample_employee):
        emp = await get_by_number(db, "EMP001")
        assert emp is not None
        assert emp.full_name == "Test User"

    async def test_get_by_id(self, db: AsyncSession, sample_employee):
        emp = await get_by_id(db, sample_employee.id)
        assert emp is not None
        assert emp.employee_number == "EMP001"

    async def test_update_employee(self, db: AsyncSession, sample_employee):
        emp = await update(db, sample_employee.id, {"full_name": "Updated Name"})
        assert emp is not None
        assert emp.full_name == "Updated Name"

    async def test_employee_number_immutable(self, db: AsyncSession, sample_employee):
        emp = await update(db, sample_employee.id, {"employee_number": "NEW001"})
        assert emp.employee_number == "EMP001"

    async def test_delete_removes_employee(self, db: AsyncSession, sample_employee):
        ok = await delete(db, sample_employee.id)
        assert ok
        emp = await get_by_id(db, sample_employee.id)
        assert emp is None

    async def test_get_all(self, db: AsyncSession, sample_employee):
        emps = await get_all(db)
        assert len(emps) >= 1
