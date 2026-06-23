from app.services import device_service


async def check_health() -> dict:
    return await device_service.check_device_health()
