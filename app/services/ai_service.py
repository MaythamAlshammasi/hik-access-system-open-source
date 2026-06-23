import importlib
import json
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select, delete, func
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.models.ai_request_log import AIRequestLog
from app.models.ai_settings import AISettings
from app.models.conversation import Conversation
from app.services.ai_providers import AIProvider, AIResponse, Message, ToolDef, get_provider

_key_env_map = {
    "openrouter": ("openrouter_api_key", "openrouter_model", "https://openrouter.ai/api/v1"),
    "openai": ("openai_api_key", "openai_model", "https://api.openai.com/v1"),
    "anthropic": ("anthropic_api_key", "anthropic_model", None),
    "gemini": ("gemini_api_key", "gemini_model", None),
    "deepseek": ("deepseek_api_key", "deepseek_model", "https://api.deepseek.com"),
    "local": ("local_llm_base_url", "local_llm_model", None),
    "azure_openai": ("azure_openai_api_key", "azure_openai_model", None),
}

_RESULT_TRUNCATE = 3000


def _truncate(text: str, limit: int = _RESULT_TRUNCATE) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n... (truncated, {len(text)} total chars)"


def _get_tool_defs() -> list[ToolDef]:
    return [
        ToolDef(
            name="who_is_in_now",
            description="List employees currently inside the building (checked in today but not yet checked out). Returns employee names, numbers, and departments.",
            parameters={"type": "object", "properties": {}},
        ),
        ToolDef(
            name="is_employee_in",
            description="Check whether a specific employee is inside the building right now by their employee number.",
            parameters={"type": "object", "properties": {"employee_number": {"type": "string", "description": "The employee's unique number e.g. EMP001"}}, "required": ["employee_number"]},
        ),
        ToolDef(
            name="late_arrivals",
            description="Get employees who arrived late on a given date or date range. Late is defined as first entry after 09:00 Riyadh time.",
            parameters={"type": "object", "properties": {
                "start_date": {"type": "string", "description": "Start date in YYYY-MM-DD format"},
                "end_date": {"type": "string", "description": "End date in YYYY-MM-DD format"},
                "department": {"type": "string", "description": "Optional department name to filter by"},
            }, "required": ["start_date", "end_date"]},
        ),
        ToolDef(
            name="weekly_report",
            description="Get a summary of attendance for the current work week (Sunday through Thursday in Riyadh). Optionally filtered by department.",
            parameters={"type": "object", "properties": {"department": {"type": "string", "description": "Optional department name filter"}}},
        ),
        ToolDef(
            name="access_logs",
            description="Retrieve door access events (entry/exit/denied) within a specific time window. Returns timestamps, employee names, event types, and authentication methods.",
            parameters={"type": "object", "properties": {
                "start": {"type": "string", "description": "Start of time range in ISO 8601 format e.g. 2026-06-19T00:00:00Z"},
                "end": {"type": "string", "description": "End of time range in ISO 8601 format e.g. 2026-06-19T23:59:59Z"},
                "department": {"type": "string", "description": "Optional department name filter"},
                "limit": {"type": "integer", "description": "Maximum number of events to return (default 50, max 200)"},
            }, "required": ["start", "end"]},
        ),
        ToolDef(
            name="employee_lookup",
            description="Look up an employee by their employee number, full name, or partial name. Returns details including department, email, and status.",
            parameters={"type": "object", "properties": {"query": {"type": "string", "description": "Employee number (e.g. EMP001) or name (e.g. Ahmed or Ahmed Al-Farsi)"}}, "required": ["query"]},
        ),
        ToolDef(
            name="health",
            description="Check the overall system health: device online/offline status, uptime, last sync time, and attendance processing state.",
            parameters={"type": "object", "properties": {}},
        ),
        ToolDef(
            name="recent_events",
            description="Get the most recent access events from the last N minutes. Useful for answering 'what just happened?' or 'who just entered?'.",
            parameters={"type": "object", "properties": {
                "minutes": {"type": "integer", "description": "Number of minutes to look back (default 60)"},
                "limit": {"type": "integer", "description": "Maximum number of events to return (default 20)"},
            }},
        ),
    ]


_shared_tool_defs: list[ToolDef] | None = None


def get_tool_defs() -> list[ToolDef]:
    global _shared_tool_defs
    if _shared_tool_defs is None:
        _shared_tool_defs = _get_tool_defs()
    return _shared_tool_defs


async def _get_db_settings(db: AsyncSession) -> dict:
    result = await db.execute(select(AISettings).order_by(AISettings.id.desc()).limit(1))
    row = result.scalar_one_or_none()
    if row and row.enabled:
        return {
            "provider": row.provider, "model": row.model, "temperature": row.temperature,
            "max_tokens": row.max_tokens, "system_prompt": row.system_prompt, "enabled": True,
        }
    return {}


_default_system_prompt = """You are a precise AI assistant for a door access and attendance management system in Riyadh, Saudi Arabia.

You have access to tools that query the system. Follow these rules strictly:

1. **Use tools first** — Never guess data. Call the appropriate tool before answering.
2. **Be concise** — Answer in 1-3 sentences. Use bullet points only for lists of people.
3. **Explain failures** — If a tool call errors, state what went wrong clearly.
4. **Dates & times** — All times are in Asia/Riyadh (UTC+3). Current: {current_time} on {current_date}.
5. **Employee identification** — Use employee_number (e.g. EMP001) for lookups when provided.
6. **No fabricated data** — Never make up names, numbers, or events.
7. **No emojis** — Never use emojis or special unicode characters.

Available queries you can answer:
- Who is in the building right now
- Employee details and attendance
- Late arrivals on a given day
- Access events (who entered/exited, when)
- System health and device status"""


async def _build_provider_for(db_settings: dict, provider_name: str | None = None, model_override: str | None = None) -> AIProvider | None:
    p = provider_name or db_settings.get("provider") or settings.ai_provider
    m = model_override or db_settings.get("model") or ""

    if not m:
        key_setting, model_setting, _ = _key_env_map.get(p, ("", "", None))
        m = getattr(settings, model_setting, "") or ""

    key_setting, _, default_base = _key_env_map.get(p, ("", "", None))
    api_key = getattr(settings, key_setting, "") if key_setting else ""

    if not api_key or not m:
        return None

    provider_cls = get_provider(p)
    base_url = (settings.local_llm_base_url or default_base) if p == "local" else default_base
    return provider_cls(api_key=api_key, model=m, base_url=base_url)


async def build_provider(db: AsyncSession) -> AIProvider | None:
    if not settings.ai_enabled:
        return None
    db_settings = await _get_db_settings(db)
    provider = await _build_provider_for(db_settings)
    return provider


# ── DB-backed conversation store ──────────────────────────────────────────

async def _load_history(db: AsyncSession, conversation_id: str, user_id: int = 0) -> list[dict]:
    result = await db.execute(
        select(Conversation)
        .where(Conversation.conversation_id == conversation_id)
        .order_by(Conversation.created_at.asc())
    )
    rows = result.scalars().all()
    history = []
    for row in rows:
        entry: dict[str, Any] = {"role": row.role, "content": row.content}
        if row.tool_calls:
            entry["tool_calls"] = json.loads(row.tool_calls)
        if row.tool_call_id:
            entry["tool_call_id"] = row.tool_call_id
            entry["tool_name"] = row.tool_name
            entry["tool_arguments"] = row.tool_arguments
        history.append(entry)
    return history


async def _append_message(db: AsyncSession, conversation_id: str, role: str, content: str, user_id: int = 0, **kwargs):
    msg = Conversation(
        conversation_id=conversation_id,
        user_id=user_id,
        role=role,
        content=content,
        tool_calls=json.dumps(kwargs.get("tool_calls", []), ensure_ascii=False) if kwargs.get("tool_calls") else "",
        tool_call_id=kwargs.get("tool_call_id", ""),
        tool_name=kwargs.get("tool_name", ""),
        tool_arguments=kwargs.get("tool_arguments", ""),
    )
    db.add(msg)


async def clear_conversation(db: AsyncSession, conversation_id: str):
    await db.execute(delete(Conversation).where(Conversation.conversation_id == conversation_id))
    await db.commit()


async def get_conversation_list(db: AsyncSession, user_id: int = 0, limit: int = 50) -> list[dict]:
    subq = (
        select(
            Conversation.conversation_id,
            Conversation.content,
            Conversation.created_at,
            func.row_number().over(
                partition_by=Conversation.conversation_id,
                order_by=Conversation.created_at.desc(),
            ).label("rn"),
        )
        .where(Conversation.role == "user")
        .subquery()
    )
    result = await db.execute(
        select(subq).where(subq.c.rn == 1).order_by(subq.c.created_at.desc()).limit(limit)
    )
    return [
        {"conversation_id": row.conversation_id, "last_query": row.content[:120], "created_at": row.created_at.isoformat()}
        for row in result
    ]


# ── Rate limiter (in-memory, per-user) ────────────────────────────────────

class TokenBudgetTracker:
    def __init__(self):
        self._rate_buckets: dict[str, list[int]] = defaultdict(list)
        self._token_buckets: dict[str, int] = defaultdict(int)

    def check(self, key: str, tokens: int = 0) -> tuple[bool, str]:
        now_ts = int(datetime.now(timezone.utc).timestamp())
        cutoff = now_ts - 60
        self._rate_buckets[key] = [ts for ts in self._rate_buckets[key] if ts > cutoff]
        rate_limit = settings.ai_rate_limit_per_minute
        budget_limit = settings.ai_max_tokens_per_conversation
        if len(self._rate_buckets[key]) >= rate_limit:
            return False, f"Rate limit exceeded ({rate_limit} requests/min)"
        conv_key = f"{key}:tokens"
        if self._token_buckets[conv_key] + tokens > budget_limit:
            return False, f"Token budget exceeded ({budget_limit} max per conversation)"
        return True, ""

    def record(self, key: str, tokens: int):
        self._rate_buckets[key].append(int(datetime.now(timezone.utc).timestamp()))
        conv_key = f"{key}:tokens"
        self._token_buckets[conv_key] += tokens


_token_tracker = TokenBudgetTracker()


# ── Tool execution ────────────────────────────────────────────────────────

async def _execute_tool(tool_name: str, arguments: dict, session_factory: async_sessionmaker) -> str:
    tool_map = {
        "who_is_in_now": "who_is_in_now",
        "is_employee_in": "is_employee_in",
        "late_arrivals": "late_arrivals",
        "weekly_report": "weekly_report",
        "access_logs": "access_logs",
        "employee_lookup": "employee_lookup",
        "health": "health",
        "recent_events": "recent_events",
    }
    func_name = tool_map.get(tool_name)
    if not func_name:
        return json.dumps({"error": f"Unknown tool: {tool_name}"})

    try:
        module = importlib.import_module("mcp_tools")
        fn = getattr(module, func_name, None)
        if fn is None:
            return json.dumps({"error": f"Tool function {func_name} not found"})

        if func_name == "health":
            result = await fn()
        else:
            async with session_factory() as session:
                result = await fn(db=session, **arguments)
        raw = json.dumps(result, default=str, ensure_ascii=False)
        return _truncate(raw)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


def _build_system_message(db_settings: dict) -> str:
    from zoneinfo import ZoneInfo
    now = datetime.now(ZoneInfo(settings.timezone))
    prompt = db_settings.get("system_prompt") or _default_system_prompt
    return prompt.format(current_time=now.strftime("%H:%M"), current_date=now.strftime("%Y-%m-%d %A"))


# ── Provider fallback chain ───────────────────────────────────────────────

async def _chat_with_fallback(
    messages: list[Message],
    tools: list[ToolDef],
    temperature: float,
    max_tokens: int,
    db_settings: dict,
) -> AIResponse:
    errors = []
    primary = await _build_provider_for(db_settings)
    providers_to_try = [p for p in [primary] if p is not None]

    if settings.ai_backup_provider and settings.ai_backup_model:
        backup = await _build_provider_for(db_settings, provider_name=settings.ai_backup_provider, model_override=settings.ai_backup_model)
        if backup:
            providers_to_try.append(backup)

    for provider in providers_to_try:
        try:
            return await provider.chat(messages, tools, temperature, max_tokens)
        except Exception as e:
            errors.append(str(e))
            continue

    raise RuntimeError(f"All providers failed: {'; '.join(errors)}")


# ── Main query processing ────────────────────────────────────────────────

async def process_query(
    db: AsyncSession,
    provider: AIProvider,
    conversation_id: str,
    user_query: str,
    session_factory: async_sessionmaker,
    db_settings: dict | None = None,
    user_id: int = 0,
) -> str:
    if db_settings is None:
        db_settings = await _get_db_settings(db)

    key = f"{conversation_id}:{user_id}" if user_id else conversation_id
    ok, msg = _token_tracker.check(key)
    if not ok:
        raise RuntimeError(msg)

    tools = get_tool_defs()
    system = _build_system_message(db_settings)
    temperature = db_settings.get("temperature", 0.7)
    max_tokens = db_settings.get("max_tokens", 1024)

    await _append_message(db, conversation_id, "user", user_query, user_id=user_id)
    history = await _load_history(db, conversation_id, user_id)

    provider_name = db_settings.get("provider") or settings.ai_provider
    model = db_settings.get("model") or settings.ai_default_model

    log = AIRequestLog(
        conversation_id=conversation_id,
        provider=provider_name,
        model=model,
        user_query=user_query,
    )
    start = time.monotonic()

    try:
        result = await _chat_loop(provider, system, history, tools, temperature, max_tokens, session_factory, conversation_id, user_id, db, db_settings)

        await _append_message(db, conversation_id, "assistant", result["content"], user_id=user_id)
        await db.commit()

        log.response = result["content"]
        log.tool_calls = json.dumps(result["tool_calls_log"], ensure_ascii=False)
        log.tool_results = json.dumps(result["tool_results_log"], ensure_ascii=False)
        log.tokens_in = result["tokens_in"]
        log.tokens_out = result["tokens_out"]
        log.duration_ms = int((time.monotonic() - start) * 1000)

        total_tokens = result["tokens_in"] + result["tokens_out"]
        _token_tracker.record(key, 1)
        _token_tracker.record(f"{key}:tokens", total_tokens)

        db.add(log)
        await db.commit()

        return result["content"]
    except Exception as e:
        log.error = str(e)
        log.duration_ms = int((time.monotonic() - start) * 1000)
        db.add(log)
        await db.commit()
        raise


async def _chat_loop(
    provider: AIProvider,
    system_prompt: str,
    history: list[dict],
    tools: list[ToolDef],
    temperature: float,
    max_tokens: int,
    session_factory: async_sessionmaker,
    conversation_id: str = "",
    user_id: int = 0,
    db: AsyncSession | None = None,
    db_settings: dict | None = None,
    max_iterations: int = 5,
) -> dict:
    messages = [Message(role="system", content=system_prompt)]
    for h in history:
        msg = Message(role=h["role"], content=h.get("content", ""))
        if h.get("tool_calls"):
            msg.tool_calls = h["tool_calls"]
        elif h.get("tool_call_id"):
            msg.tool_call_id = h.get("tool_call_id", "")
            msg.tool_name = h.get("tool_name", "")
            msg.tool_arguments = h.get("tool_arguments", "")
        messages.append(msg)

    tool_calls_log = []
    tool_results_log = []
    total_tokens = 0

    for iteration in range(max_iterations):
        response = await _chat_with_fallback(messages, tools, temperature, max_tokens, db_settings)

        total_tokens += response.tokens_in + response.tokens_out

        if not response.tool_calls:
            return {
                "content": response.content,
                "tokens_in": total_tokens,
                "tokens_out": response.tokens_out,
                "tool_calls_log": tool_calls_log,
                "tool_results_log": tool_results_log,
            }

        tool_calls_list = []
        for tc in response.tool_calls:
            tool_calls_log.append({"name": tc["name"], "arguments": tc["arguments"]})
            tool_calls_list.append({"id": tc["id"], "name": tc["name"], "arguments": tc["arguments"]})

        if tool_calls_list:
            messages.append(Message(role="assistant", content="", tool_calls=tool_calls_list))

        for tc in response.tool_calls:
            try:
                args = json.loads(tc["arguments"])
            except json.JSONDecodeError:
                args = {}

            result_str = await _execute_tool(tc["name"], args, session_factory)
            tool_results_log.append({"name": tc["name"], "result": result_str})
            messages.append(Message(role="tool", content=result_str, tool_call_id=tc["id"]))

    return {
        "content": "I encountered a limit while processing your request. Please try a simpler query.",
        "tokens_in": total_tokens,
        "tokens_out": 0,
        "tool_calls_log": tool_calls_log,
        "tool_results_log": tool_results_log,
    }
