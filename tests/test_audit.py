import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.audit_service import log, get_logs


class TestAuditService:
    async def test_log_and_retrieve(self, db: AsyncSession):
        entry = await log(db, "admin", "TEST_ACTION", "employee", "1", "test details", "127.0.0.1")
        assert entry.id is not None
        assert entry.actor == "admin"
        assert entry.action == "TEST_ACTION"

    async def test_get_logs(self, db: AsyncSession):
        await log(db, "user1", "ACTION1")
        await log(db, "user2", "ACTION2")
        logs = await get_logs(db)
        assert len(logs) >= 2
