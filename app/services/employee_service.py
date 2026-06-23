import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.base import DeviceAdapter, SyncResult
from app.adapters.hikvision_adapter import HikvisionAdapter
from app.adapters.mock_adapter import MockHikvisionAdapter
from app.core.config import settings
from app.models.employee import Employee

logger = logging.getLogger("hik-access")


def _device_adapter() -> DeviceAdapter:
    if settings.device_host:
        return HikvisionAdapter()
    return MockHikvisionAdapter()


async def get_all(db: AsyncSession, skip: int = 0, limit: int = 100) -> list[Employee]:
    result = await db.execute(select(Employee).offset(skip).limit(limit).order_by(Employee.id))
    return list(result.scalars().all())


async def get_by_id(db: AsyncSession, employee_id: int) -> Employee | None:
    return await db.get(Employee, employee_id)


async def get_by_number(db: AsyncSession, employee_number: str) -> Employee | None:
    result = await db.execute(select(Employee).where(Employee.employee_number == employee_number))
    return result.scalar_one_or_none()


async def create(db: AsyncSession, data: dict) -> Employee:
    emp = Employee(
        employee_number=data["employee_number"],
        full_name=data["full_name"],
        department=data.get("department", ""),
        email=data.get("email", ""),
        status=data.get("status", "active"),
        attendance_tracking=data.get("attendance_tracking", True),
        card_number=data.get("card_number"),
        face_image_path=data.get("face_image_path"),
        access_validity_start=data.get("access_validity_start"),
        access_validity_end=data.get("access_validity_end"),
        access_permissions=data.get("access_permissions"),
        sync_status="pending",
        sync_message=None,
    )
    db.add(emp)
    try:
        await db.flush()
        await db.refresh(emp)
    except Exception:
        await db.rollback()
        raise
    await _provision_employee(emp)
    db.add(emp)
    return emp


async def update(db: AsyncSession, employee_id: int, data: dict) -> Employee | None:
    emp = await db.get(Employee, employee_id)
    if emp is None:
        return None
    data.pop("employee_number", None)
    for key in ("full_name", "department", "email", "status", "attendance_tracking",
                "card_number", "face_image_path", "access_validity_start",
                "access_validity_end", "access_permissions"):
        if key in data:
            setattr(emp, key, data[key])
    emp.sync_status = "pending"
    emp.sync_message = None
    await db.flush()
    await db.refresh(emp)
    await _provision_employee(emp)
    db.add(emp)
    return emp


async def delete(db: AsyncSession, employee_id: int) -> bool:
    emp = await db.get(Employee, employee_id)
    if emp is None:
        return False
    adapter = _device_adapter()
    try:
        await adapter.delete_person(emp.employee_number)
    except Exception:
        pass
    try:
        await adapter.delete_face(emp.employee_number)
    except Exception:
        pass
    from app.models.access_event import AccessEvent
    from app.models.attendance_record import AttendanceRecord
    from sqlalchemy import delete as sa_delete
    await db.execute(sa_delete(AccessEvent).where(AccessEvent.employee_id == employee_id))
    await db.execute(sa_delete(AttendanceRecord).where(AttendanceRecord.employee_id == employee_id))
    await db.delete(emp)
    await db.flush()
    return True


async def _provision_employee(emp: Employee) -> None:
    adapter = _device_adapter()
    results = []

    card = emp.card_number
    validity_start = emp.access_validity_start.strftime("%Y-%m-%dT%H:%M:%S") if emp.access_validity_start else None
    validity_end = emp.access_validity_end.strftime("%Y-%m-%dT%H:%M:%S") if emp.access_validity_end else None

    # Step 1: Create person with all data in one POST
    result = await adapter.create_person(emp.employee_number, emp.full_name)
    results.append(("Person", result))

    if result:
        # Step 2: Update with card + validity via single PUT
        updated = await adapter.update_person(emp.employee_number, emp.full_name,
                                              card_number=card,
                                              validity_start=validity_start,
                                              validity_end=validity_end)
        if card or validity_start or validity_end:
            parts = []
            if card: parts.append("Card")
            if validity_start or validity_end: parts.append("Validity")
            results.append(("/".join(parts), updated))

    # Step 3: Face upload via URL
    if emp.face_image_path:
        face_url = f"http://{settings.device_face_url_host}/{emp.face_image_path}"
        try:
            result = await adapter.upload_face(emp.employee_number, face_url=face_url)
            results.append(("Face", result))
        except Exception as e:
            logger.warning("Face upload %s error: %s", emp.employee_number, e)
            results.append(("Face", False))

    success_count = sum(1 for _, ok in results if ok)
    total_count = len(results)
    if total_count == 0:
        emp.sync_status = "none"
        emp.sync_message = "No device sync needed"
    elif success_count == total_count:
        emp.sync_status = "synced"
        emp.sync_message = "All provisioning synced to device"
    elif success_count > 0:
        emp.sync_status = "partial"
        failed = [name for name, ok in results if not ok]
        emp.sync_message = f"Partial sync. Failed: {', '.join(failed)}"
    else:
        emp.sync_status = "failed"
        emp.sync_message = "Device sync failed. Check device connection and logs."


async def sync_from_device(db: AsyncSession) -> dict:
    adapter = _device_adapter()
    device_users = await adapter.fetch_persons()
    if not device_users:
        return {"status": "not_supported", "message": "This device firmware does not support listing users via ISAPI.", "created": 0, "skipped": 0, "total": 0}
    created = 0
    skipped = 0
    for user in device_users:
        emp_no = user.get("employeeNo", "")
        name = user.get("name", "")
        if not emp_no:
            continue
        existing = await get_by_number(db, emp_no)
        if existing:
            skipped += 1
            continue
        emp = Employee(
            employee_number=emp_no,
            full_name=name or f"Employee {emp_no}",
            department="",
            email=f"{emp_no}@device.local",
            status="active",
            attendance_tracking=True,
            sync_status="synced",
            sync_message="Imported from device",
        )
        db.add(emp)
        try:
            await db.flush()
            await db.refresh(emp)
            created += 1
        except Exception:
            await db.rollback()
            raise
    return {"status": "ok", "created": created, "skipped": skipped, "total": len(device_users)}


async def get_tracked_employees(db: AsyncSession) -> list[Employee]:
    result = await db.execute(
        select(Employee).where(Employee.status == "active", Employee.attendance_tracking.is_(True))
    )
    return list(result.scalars().all())
