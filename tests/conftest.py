import asyncio
from datetime import date, datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.base import Base
from app.models.employee import Employee
from app.models.holiday import Holiday
from app.models.user import User
from app.core.security import hash_password

TEST_DATABASE_URL = "sqlite+aiosqlite:///"


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session")
async def async_engine():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db(async_engine) -> AsyncSession:
    session = async_sessionmaker(async_engine, class_=AsyncSession, expire_on_commit=False)()
    try:
        yield session
    finally:
        await session.rollback()
        await session.close()


@pytest_asyncio.fixture
async def admin_user(db: AsyncSession) -> User:
    user = User(
        username="admin",
        password_hash=hash_password("admin123"),
        role="ADMIN",
        is_active=True,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


@pytest_asyncio.fixture
async def sample_employee(db: AsyncSession) -> Employee:
    emp = Employee(
        employee_number="EMP001",
        full_name="Test User",
        department="Engineering",
        email="test@example.com",
        status="active",
        attendance_tracking=True,
    )
    db.add(emp)
    await db.flush()
    await db.refresh(emp)
    return emp


@pytest_asyncio.fixture
async def sample_holiday(db: AsyncSession) -> Holiday:
    h = Holiday(holiday_date=date(2026, 6, 20), name="Foundation Day")
    db.add(h)
    await db.flush()
    await db.refresh(h)
    return h
