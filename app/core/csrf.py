import secrets
import logging

from fastapi import Request
from fastapi.responses import JSONResponse, Response

logger = logging.getLogger("hik-access")


def generate_csrf_token() -> str:
    return secrets.token_hex(32)


def set_csrf_cookie(response: Response, token: str):
    response.set_cookie(
        key="csrf_token",
        value=token,
        httponly=False,
        samesite="lax",
        max_age=3600,
    )


async def csrf_middleware(request: Request, call_next):
    response = await call_next(request)
    if request.method == "GET" and not request.url.path.startswith("/api/"):
        if not request.cookies.get("csrf_token"):
            token = generate_csrf_token()
            set_csrf_cookie(response, token)
    return response
