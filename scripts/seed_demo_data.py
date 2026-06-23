"""Seed demo employees into the database.

Usage:
    cd hik-access-system
    set DATABASE_URL=sqlite+aiosqlite:///./demo.db
    python scripts/seed_demo_data.py
"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select
from app.core.config import settings
from app.core.database import async_session_factory, engine
from app.models.base import Base
from app.models.employee import Employee
from app.models.user import User
from app.core.security import hash_password
from app.services.auth_service import bootstrap_admin

DEMO_EMPLOYEES = [
    {"employee_number": "EMP001", "full_name": "Ahmed Al-Saud", "department": "Engineering", "email": "ahmed@demo.com"},
    {"employee_number": "EMP002", "full_name": "Sara Al-Qahtani", "department": "Engineering", "email": "sara@demo.com"},
    {"employee_number": "EMP003", "full_name": "Mohammed Al-Otaibi", "department": "Security", "email": "mohammed@demo.com"},
    {"employee_number": "EMP004", "full_name": "Nora Al-Shammari", "department": "HR", "email": "nora@demo.com"},
    {"employee_number": "EMP005", "full_name": "Faisal Al-Anazi", "department": "Engineering", "email": "faisal@demo.com"},
    {"employee_number": "EMP006", "full_name": "Lama Al-Ghamdi", "department": "Engineering", "email": "lama@demo.com", "attendance_tracking": False},
]


async def main():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("[OK] Tables ready")

    async with async_session_factory() as db:
        admin = await bootstrap_admin(db)
        if admin:
            print(f"[OK] Admin user created: {admin.username}")
        else:
            existing = await db.execute(select(User).where(User.username == "admin"))
            if existing.scalar_one_or_none():
                print("[OK] Admin user already exists")
            else:
                print("[SKIP] No BOOTSTRAP_ADMIN_PASSWORD set — skipping admin creation")

        created = 0
        skipped = 0
        for data in DEMO_EMPLOYEES:
            emp_data = dict(data)
            result = await db.execute(select(Employee).where(Employee.employee_number == emp_data["employee_number"]))
            if result.scalar_one_or_none():
                print(f"[SKIP] {emp_data['employee_number']} already exists")
                skipped += 1
                continue
            emp = Employee(**emp_data)
            db.add(emp)
            await db.flush()
            await db.refresh(emp)
            print(f"[OK] {emp.employee_number} — {emp.full_name} ({emp.department})")
            created += 1

        await db.commit()

    print(f"\n[DONE] {created} employees created, {skipped} already existed")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
