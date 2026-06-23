import json
import asyncio

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import async_session_factory, get_db
from app.core.deps import require_role
from app.models.ai_request_log import AIRequestLog
from app.models.ai_settings import AISettings
from app.models.conversation import Conversation
from app.models.user import User
from app.services.ai_service import (
    _get_db_settings,
    build_provider,
    clear_conversation,
    get_conversation_list,
    get_tool_defs,
    process_query,
)
from app.services.ai_providers import get_provider

router = APIRouter(prefix="/api/v1/ai", tags=["AI"])


class AISettingsUpdate(BaseModel):
    provider: str = "openrouter"
    model: str = ""
    temperature: float = 0.7
    max_tokens: int = 1024
    system_prompt: str = ""
    enabled: bool = False


class ChatRequest(BaseModel):
    conversation_id: str = "default"
    query: str


class TestConnectionRequest(BaseModel):
    provider: str
    model: str
    temperature: float = 0.7
    max_tokens: int = 1024


@router.get("/settings")
async def get_ai_settings(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    result = await db.execute(select(AISettings).order_by(AISettings.id.desc()).limit(1))
    row = result.scalar_one_or_none()
    has_azure = bool(settings.azure_openai_api_key)
    if not row:
        return {
            "provider": settings.ai_provider,
            "model": settings.ai_default_model,
            "temperature": 0.7,
            "max_tokens": 1024,
            "system_prompt": "",
            "enabled": bool(settings.ai_enabled),
            "has_azure_openai_key": has_azure,
        }
    return {
        "provider": row.provider,
        "model": row.model,
        "temperature": row.temperature,
        "max_tokens": row.max_tokens,
        "system_prompt": row.system_prompt,
        "enabled": row.enabled,
        "has_azure_openai_key": has_azure,
    }


@router.post("/settings")
async def save_ai_settings(
    body: AISettingsUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    result = await db.execute(select(AISettings).order_by(AISettings.id.desc()).limit(1))
    row = result.scalar_one_or_none()
    if row:
        row.provider = body.provider
        row.model = body.model
        row.temperature = body.temperature
        row.max_tokens = body.max_tokens
        row.system_prompt = body.system_prompt
        row.enabled = body.enabled
    else:
        row = AISettings(
            provider=body.provider,
            model=body.model,
            temperature=body.temperature,
            max_tokens=body.max_tokens,
            system_prompt=body.system_prompt,
            enabled=body.enabled,
        )
        db.add(row)
    await db.commit()
    return {"status": "ok"}


@router.post("/chat")
async def ai_chat(
    body: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR", "VIEWER")),
):
    provider = await build_provider(db)
    if not provider:
        raise HTTPException(status_code=503, detail="AI not configured")

    db_settings = await _get_db_settings(db)
    result = await process_query(db, provider, body.conversation_id, body.query, async_session_factory, db_settings, user_id=current_user.id)
    return {"response": result, "conversation_id": body.conversation_id}


@router.post("/chat/clear")
async def clear_conversation_endpoint(
    body: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR", "VIEWER")),
):
    await clear_conversation(db, body.conversation_id)
    return {"status": "ok"}


@router.get("/conversations")
async def list_conversations(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR", "VIEWER")),
):
    convos = await get_conversation_list(db, limit=50)
    return convos


@router.get("/conversations/{conversation_id}")
async def get_conversation_history(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR", "VIEWER")),
):
    result = await db.execute(
        select(Conversation)
        .where(Conversation.conversation_id == conversation_id)
        .order_by(Conversation.created_at.asc())
    )
    rows = result.scalars().all()
    return [
        {
            "id": r.id,
            "role": r.role,
            "content": r.content,
            "tool_calls": json.loads(r.tool_calls) if r.tool_calls else [],
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/chat/stream")
async def ai_chat_stream(
    body: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN", "HR", "VIEWER")),
):
    provider = await build_provider(db)
    if not provider:
        raise HTTPException(status_code=503, detail="AI not configured")

    db_settings = await _get_db_settings(db)

    async def event_stream():
        try:
            result = await process_query(db, provider, body.conversation_id, body.query, async_session_factory, db_settings, user_id=current_user.id)
            yield f"data: {json.dumps({'type': 'response', 'content': result})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/test")
async def test_connection(
    body: TestConnectionRequest,
    current_user: User = Depends(require_role("ADMIN")),
):
    key_env_map = {
        "openrouter": ("openrouter_api_key", None, "https://openrouter.ai/api/v1"),
        "openai": ("openai_api_key", None, "https://api.openai.com/v1"),
        "anthropic": ("anthropic_api_key", None, None),
        "gemini": ("gemini_api_key", None, None),
        "deepseek": ("deepseek_api_key", None, "https://api.deepseek.com"),
        "local": ("local_llm_base_url", "local_llm_model", None),
        "azure_openai": ("azure_openai_api_key", None, None),
    }
    entry = key_env_map.get(body.provider)
    if not entry:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {body.provider}")

    key_attr, _, default_base = entry
    api_key = getattr(settings, key_attr, "")
    if not api_key:
        raise HTTPException(status_code=400, detail=f"API key for {body.provider} not configured in .env")

    base_url = settings.local_llm_base_url or default_base
    if body.provider == "azure_openai":
        base_url = settings.azure_openai_endpoint
    provider_cls = get_provider(body.provider)
    prov = provider_cls(api_key=api_key, model=body.model, base_url=base_url)

    try:
        from app.services.ai_providers.base import Message
        resp = await prov.chat(
            messages=[Message(role="user", content="Say 'ok' in one word.")],
            tools=get_tool_defs()[:2],
            temperature=body.temperature,
            max_tokens=body.max_tokens,
        )
        return {"status": "ok", "response": resp.content, "tokens_in": resp.tokens_in, "tokens_out": resp.tokens_out}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/tools")
async def list_tools(
    current_user: User = Depends(require_role("ADMIN")),
):
    tools = get_tool_defs()
    return [
        {"name": t.name, "description": t.description, "parameters": t.parameters}
        for t in tools
    ]


@router.get("/logs")
async def get_request_logs(
    page: int = 1,
    per_page: int = 20,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("ADMIN")),
):
    offset = (page - 1) * per_page
    total_q = await db.execute(select(func.count(AIRequestLog.id)))
    total = total_q.scalar() or 0
    result = await db.execute(
        select(AIRequestLog).order_by(AIRequestLog.created_at.desc()).offset(offset).limit(per_page)
    )
    logs = result.scalars().all()
    return {
        "total": total,
        "page": page,
        "per_page": per_page,
        "items": [
            {
                "id": row.id,
                "conversation_id": row.conversation_id,
                "provider": row.provider,
                "model": row.model,
                "user_query": row.user_query[:200],
                "response": row.response[:200],
                "tokens_in": row.tokens_in,
                "tokens_out": row.tokens_out,
                "duration_ms": row.duration_ms,
                "error": row.error,
                "created_at": row.created_at.isoformat(),
            }
            for row in logs
        ],
    }
