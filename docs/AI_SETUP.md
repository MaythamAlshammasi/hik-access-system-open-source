# AI Setup Guide

The Hik Access System includes a multi-provider AI assistant that can answer questions about attendance, employees, access events, and more using [MCP (Model Context Protocol)](https://modelcontextprotocol.io/) tools.

## Supported Providers

| Provider | Configuration Variable | Base URL | Sign-Up |
|----------|----------------------|----------|---------|
| [OpenRouter](https://openrouter.ai) | `OPENROUTER_API_KEY` | `https://openrouter.ai/api/v1` | [API Keys](https://openrouter.ai/keys) |
| [OpenAI](https://platform.openai.com) | `OPENAI_API_KEY` | `https://api.openai.com/v1` | [API Keys](https://platform.openai.com/api-keys) |
| [Anthropic](https://console.anthropic.com) | `ANTHROPIC_API_KEY` | `https://api.anthropic.com/v1` | [Console](https://console.anthropic.com/) |
| [Google Gemini](https://aistudio.google.com) | `GEMINI_API_KEY` | `https://generativelanguage.googleapis.com/v1beta` | [API Key](https://aistudio.google.com/apikey) |
| [DeepSeek](https://platform.deepseek.com) | `DEEPSEEK_API_KEY` | `https://api.deepseek.com/v1` | [Platform](https://platform.deepseek.com/) |
| [Local LLM](https://lmstudio.ai/) | `LOCAL_LLM_BASE_URL` | User-configured | [LM Studio](https://lmstudio.ai/) / [Ollama](https://ollama.com/) |

## API Key Setup

### OpenRouter (Recommended)

1. Sign up at https://openrouter.ai
2. Generate an API key at https://openrouter.ai/keys
3. Set in `.env`:

```ini
AI_ENABLED=true
AI_PROVIDER=openrouter
OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
OPENROUTER_MODEL=deepseek/deepseek-v4-flash
```

### OpenAI

```ini
AI_ENABLED=true
AI_PROVIDER=openai
OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
OPENAI_MODEL=gpt-4.1-mini
```

### Anthropic

```ini
AI_ENABLED=true
AI_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
ANTHROPIC_MODEL=claude-sonnet-4-20250514
```

### Google Gemini

```ini
AI_ENABLED=true
AI_PROVIDER=gemini
GEMINI_API_KEY=AIzaSyXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX
GEMINI_MODEL=gemini-2.0-flash
```

### DeepSeek

```ini
AI_ENABLED=true
AI_PROVIDER=deepseek
DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
DEEPSEEK_MODEL=deepseek-chat
```

### Local LLM

For local models via [LM Studio](https://lmstudio.ai/), [Ollama](https://ollama.com/), or any OpenAI-compatible endpoint:

```ini
AI_ENABLED=true
AI_PROVIDER=local
LOCAL_LLM_BASE_URL=http://localhost:1234/v1
LOCAL_LLM_MODEL=llama-3.2-3b-instruct
```

**LM Studio:** Download from [https://lmstudio.ai/](https://lmstudio.ai/) — serves an OpenAI-compatible API at `http://localhost:1234/v1` by default.
**Ollama:** Download from [https://ollama.com/](https://ollama.com/) — serves at `http://localhost:11434/v1` when using the OpenAI-compatible endpoint.

## Provider/Model Selection

Set the active provider with `AI_PROVIDER` and the corresponding `*_MODEL` variable. If `AI_DEFAULT_MODEL` is set, it overrides the individual provider model.

**Priority order:**
1. `AI_DEFAULT_MODEL` (global override)
2. Provider-specific model (e.g. `OPENROUTER_MODEL`)
3. Provider-specific default (e.g. `deepseek/deepseek-v4-flash` for OpenRouter)

## System Prompt Configuration

The AI assistant uses a system prompt that defines its behavior, tools, and response format. The default system prompt includes:

- Role description (attendance assistant for Hik Access System)
- Available MCP tools and their usage
- Response formatting guidelines
- Security constraints (no biometric data access, no PII exposure)

To customize the system prompt, modify the AI service in `app/services/ai_service.py`.

## Fallback Configuration

If the primary provider fails (network error, rate limit, API down), the system can fall back to a secondary provider:

```ini
AI_BACKUP_PROVIDER=openai
AI_BACKUP_MODEL=gpt-4.1-mini
```

When the primary provider returns an error, the request is automatically retried with the backup provider and model. If the backup also fails, the user receives an error message.

## Rate Limiting

| Variable | Default | Description |
|----------|---------|-------------|
| `AI_RATE_LIMIT_PER_MINUTE` | 10 | Maximum AI requests per minute per conversation |
| `AI_MAX_TOKENS_PER_CONVERSATION` | 32000 | Maximum tokens before context window is reset |

Rate limits are enforced per-conversation (not globally). When the token budget is exceeded, older messages are dropped from the context.

## MCP Tools

The AI assistant has access to 8 read-only [MCP (Model Context Protocol)](https://modelcontextprotocol.io/) tools that query the database:

| Tool | Function | Description |
|------|----------|-------------|
| `who_is_in_now` | `get_current_occupancy()` | List employees currently present (checked in, not yet checked out today) |
| `is_employee_in` | `is_employee_in(identifier)` | Check if a specific employee is currently present |
| `late_arrivals` | `get_late_arrivals(date_range)` | List late arrivals for a given date range |
| `weekly_report` | `get_weekly_report()` | Attendance summary for the current week |
| `access_logs` | `get_access_logs(filters)` | Query access events with optional filters |
| `health` | `get_system_health()` | System and device health status |
| `recent_events` | `get_recent_events(limit)` | Most recent access events |
| `employee_lookup` | `lookup_employee(query)` | Look up employee by name or employee number |

All MCP tools are read-only — they cannot modify data. They run via the MCP server (`mcp_server.py`) which reads JSON-RPC requests from stdin.

### Running the MCP Server

```bash
python mcp_server.py
```

This starts the MCP server in stdio mode, compatible with AI frameworks that support the Model Context Protocol.

## Verification

After configuration, restart the application and check the startup logs:

```
AI assistant is ENABLED (provider: openrouter)
```

The AI endpoint is available at:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/ai/chat` | POST | Send a message (sync response) |
| `/api/v1/ai/chat/stream` | POST | SSE streaming response |
| `/api/v1/ai/settings` | GET/POST | View/update AI provider settings |
| `/api/v1/ai/conversations` | GET | List all conversations |
| `/api/v1/ai/conversations/{id}` | GET | Get conversation history |
| `/api/v1/ai/logs` | GET | View AI request logs (paginated) |
| `/api/v1/ai/tools` | GET | List available MCP tools |
| `/api/v1/ai/test` | POST | Test connection to configured provider |

**Chat request body:**
```json
{
  "message": "Who is in the office right now?",
  "conversation_id": "optional-existing-id"
}
```

## Related Resources

| Resource | Link |
|----------|------|
| Model Context Protocol | [https://modelcontextprotocol.io/](https://modelcontextprotocol.io/) |
| OpenAI API Reference | [https://platform.openai.com/docs/api-reference](https://platform.openai.com/docs/api-reference) |
| Anthropic API Reference | [https://docs.anthropic.com/en/api](https://docs.anthropic.com/en/api) |
| Google Gemini API | [https://ai.google.dev/gemini-api/docs](https://ai.google.dev/gemini-api/docs) |
| OpenRouter Documentation | [https://openrouter.ai/docs](https://openrouter.ai/docs) |
| DeepSeek API Docs | [https://platform.deepseek.com/api-docs](https://platform.deepseek.com/api-docs) |
| Server-Sent Events (SSE) | [https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events) |
