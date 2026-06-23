from app.services import health_service


async def health() -> dict:
    info = await health_service.check_health()
    return {"device_health": info}
