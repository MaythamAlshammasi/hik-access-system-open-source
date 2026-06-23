import asyncio
import logging
from datetime import datetime, timezone
from urllib.parse import urlparse, urlunparse

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from jose import jwk, jwt
from jose.exceptions import JWTError

from app.core.config import settings
from app.teams_bot.bot import handle_command
from app.teams_bot.cards import attachment, help_card

logger = logging.getLogger("hik-access")

router = APIRouter(prefix="/api", tags=["Teams Bot"])

_OPENID_CONFIG_URL = "https://api.botframework.com/.well-known/openid-configuration"
_OPENID_CONFIG_CACHE: dict | None = None
_JWKS_CACHE: dict | None = None


async def _get_openid_config() -> dict:
    global _OPENID_CONFIG_CACHE
    if _OPENID_CONFIG_CACHE is None:
        async with httpx.AsyncClient() as client:
            resp = await client.get(_OPENID_CONFIG_URL)
            resp.raise_for_status()
            _OPENID_CONFIG_CACHE = resp.json()
    return _OPENID_CONFIG_CACHE


async def _get_jwks(jwks_uri: str) -> dict:
    global _JWKS_CACHE
    if _JWKS_CACHE is None:
        async with httpx.AsyncClient() as client:
            resp = await client.get(jwks_uri)
            resp.raise_for_status()
            _JWKS_CACHE = resp.json()
    return _JWKS_CACHE


def _find_jwk(jwks: dict, kid: str) -> dict | None:
    for key in jwks.get("keys", []):
        if key.get("kid") == kid:
            return key
    return None


async def _validate_jwt(token: str) -> bool:
    if not settings.bot_app_id:
        return True
    try:
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")
        if not kid:
            return False
        config = await _get_openid_config()
        jwks = await _get_jwks(config["jwks_uri"])
        jwk_dict = _find_jwk(jwks, kid)
        if not jwk_dict:
            return False
        key = jwk.construct(jwk_dict)
        payload = jwt.decode(token, key, audience=settings.bot_app_id, algorithms=["RS256"])
        app_id = payload.get("appid") or payload.get("azp", "")
        return app_id == settings.bot_app_id
    except JWTError:
        return False


def _resolve_service_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.hostname in ("localhost", "127.0.0.1", "0.0.0.0"):
        parsed = parsed._replace(netloc=f"host.docker.internal:{parsed.port}")
        return urlunparse(parsed)
    return url


async def _send_activity(service_url: str, conversation_id: str, activity: dict, token: str | None = None) -> None:
    service_url = _resolve_service_url(service_url)
    url = f"{service_url.rstrip('/')}/v3/conversations/{conversation_id}/activities"
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    async with httpx.AsyncClient(timeout=10.0) as client:
        await client.post(url, json=activity, headers=headers)


async def _acquire_token() -> str | None:
    if not settings.bot_app_id or not settings.bot_app_password:
        logger.debug("Skipping token acquisition: BOT_APP_ID or BOT_APP_PASSWORD not set")
        return None
    url = "https://login.microsoftonline.com/botframework.com/oauth2/v2.0/token"
    data = {
        "grant_type": "client_credentials",
        "client_id": settings.bot_app_id,
        "client_secret": settings.bot_app_password,
        "scope": f"{settings.bot_app_id}/.default",
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(url, data=data)
        if resp.is_success:
            return resp.json().get("access_token")
    logger.warning("Failed to acquire OAuth token (HTTP %s)", resp.status_code)
    return None


def _build_reply(activity: dict, response: dict | None) -> dict | None:
    """Stamp recipient/conversation/replyToId onto a response activity."""
    if response is None:
        return None
    import uuid
    now = datetime.now(timezone.utc)
    response["id"] = str(uuid.uuid4())
    response["from"] = activity.get("recipient", {"id": "bot1", "name": "Bot", "role": "bot"})
    response["recipient"] = activity.get("from", {"id": "user1", "name": "User", "role": "user"})
    response["conversation"] = activity.get("conversation", {"id": str(uuid.uuid4())})
    response["channelId"] = activity.get("channelId", "emulator")
    response["serviceUrl"] = activity.get("serviceUrl", "")
    response["timestamp"] = now.isoformat()
    response["localTimestamp"] = now.isoformat()
    response["entities"] = []
    if not response.get("attachments"):
        response["attachments"] = []
    if activity.get("id"):
        response["replyToId"] = activity["id"]
    if response.get("attachments"):
        att = response["attachments"][0].get("content", {})
        text_blocks = [b.get("text","") for b in att.get("body",[]) if b.get("type")=="TextBlock"]
        if not response.get("text"):
            response["text"] = text_blocks[0] if text_blocks else "(card)"
    return response


async def _send_welcome(activity: dict, service_url: str, conversation_id: str) -> None:
    """Send a welcome Adaptive Card when the bot is first added."""
    welcome = attachment(help_card())
    _build_reply(activity, welcome)
    try:
        token = await _acquire_token()
        await _send_activity(service_url, conversation_id, welcome, token)
        logger.info("Welcome card sent to conversation %s", conversation_id)
    except Exception as exc:
        logger.warning("Failed to send welcome via connector: %s", exc)


@router.get("/messages")
async def messages_get():
    """Health check endpoint — Bot Framework Emulator sends GET first."""
    return Response(status_code=200)


@router.post("/messages")
async def messages(request: Request):
    if not settings.bot_enabled:
        raise HTTPException(status_code=404, detail="Bot is not enabled")

    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        valid = await _validate_jwt(auth_header[7:])
        if not valid:
            raise HTTPException(status_code=401, detail="Invalid JWT")

    body = await request.json()
    activity_type = body.get("type", "")
    service_url = body.get("serviceUrl") or settings.bot_service_url
    conversation_id = (body.get("conversation") or {}).get("id", "")

    logger.debug("Teams activity: type=%s conv=%s", activity_type, conversation_id)

    # --- conversationUpdate: bot added to a conversation ---
    if activity_type == "conversationUpdate":
        members_added = body.get("membersAdded", [])
        bot_id = (body.get("recipient") or {}).get("id", "")
        for member in members_added:
            if member.get("id") == bot_id:
                await _send_welcome(body, service_url, conversation_id)
        return Response(status_code=200)

    # --- typing / invoke: just acknowledge ---
    if activity_type in ("typing", "invoke"):
        return Response(status_code=200)

    # --- message: process user command ---
    if activity_type == "message":
        text = _strip_mention((body.get("text") or "").strip(), body)
        if not text:
            return Response(status_code=200)

        logger.info("Teams command: %s", text)
        response_activity = await handle_command(text)
        reply = _build_reply(body, response_activity)
        logger.info("Bot response: type=%s text=%s attachments=%d", reply.get("type"), reply.get("text"), len(reply.get("attachments") or []))
        if reply:
            # Out-of-band POST to serviceUrl (standard Bot Framework SDK pattern)
            asyncio.create_task(_send_activity(service_url, conversation_id, reply))
            # Return 202 Accepted with empty body — Emulator relies on the serviceUrl POST
            return Response(status_code=202)
        return Response(status_code=202)

    # --- fallback: acknowledge unknown activity types silently ---
    logger.debug("Unhandled Teams activity type: %s", activity_type)
    return Response(status_code=200)


def _strip_mention(text: str, activity: dict) -> str:
    entities = activity.get("entities", [])
    for ent in entities:
        if ent.get("type") == "mention":
            mentioned = ent.get("mentioned", {}).get("name", "")
            if mentioned:
                text = text.replace(mentioned, "", 1).strip()
    if text.startswith("<at>") and "</at>" in text:
        text = text.split("</at>", 1)[-1].strip()
    return text.strip()
