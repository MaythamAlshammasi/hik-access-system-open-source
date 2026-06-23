import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.system_settings import SystemSettings

_AI_PROVIDERS = [
    {"value": "openrouter", "label": "OpenRouter"},
    {"value": "openai", "label": "OpenAI"},
    {"value": "anthropic", "label": "Claude (Anthropic)"},
    {"value": "azure_openai", "label": "Azure OpenAI"},
    {"value": "gemini", "label": "Google Gemini"},
    {"value": "deepseek", "label": "DeepSeek"},
    {"value": "local", "label": "Local (OpenAI-compatible)"},
]

_AI_KEY_MAP = {
    "openrouter": ("openrouter_api_key", "OpenRouter"),
    "openai": ("openai_api_key", "OpenAI"),
    "anthropic": ("anthropic_api_key", "Anthropic"),
    "gemini": ("gemini_api_key", "Gemini"),
    "deepseek": ("deepseek_api_key", "DeepSeek"),
    "azure_openai": ("azure_openai_api_key", "Azure OpenAI"),
    "local": ("local_llm_base_url", "Local LLM"),
}

_CATEGORIES = {
    "system": {
        "label": "Network",
        "fields": {
            "deployment_mode": {"type": "select", "label": "Deployment Mode", "options": ["localhost", "lan", "custom_domain"], "default": "localhost"},
            "server_host": {"type": "text", "label": "Server Host", "default": "0.0.0.0"},
            "server_port": {"type": "number", "label": "Server Port", "default": 8000},
            "custom_domain": {"type": "text", "label": "Custom Domain", "default": ""},
            "setup_completed": {"type": "bool", "label": "Setup Completed", "default": False},
            "secret_key": {"type": "password", "label": "Secret Key", "default": "", "sensitive": True},
        },
    },
    "attendance": {
        "label": "Attendance",
        "fields": {
            "work_start_time": {"type": "time", "label": "Work Start Time", "default": "09:00"},
            "late_threshold_time": {"type": "time", "label": "Late Threshold", "default": "09:00"},
            "grace_period_minutes": {"type": "number", "label": "Grace Period (minutes)", "default": 5},
            "cross_midnight_threshold": {"type": "time", "label": "Cross Midnight Threshold", "default": "06:00"},
            "work_days": {"type": "multiselect", "label": "Work Days", "options": ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"], "default": ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday"]},
            "weekend_days": {"type": "multiselect", "label": "Weekend Days", "options": ["Friday", "Saturday", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday"], "default": ["Friday", "Saturday"]},
            "min_hours_full": {"type": "number", "label": "Minimum Hours for Full Attendance", "default": 8.0},
            "min_hours_half": {"type": "number", "label": "Minimum Hours for Half Day", "default": 4.0},
        },
    },
    "device": {
        "label": "Device",
        "fields": {
            "device_host": {"type": "text", "label": "Device IP", "default": ""},
            "device_port": {"type": "number", "label": "Device Port", "default": 443},
            "device_use_https": {"type": "bool", "label": "Use HTTPS", "default": True},
            "device_username": {"type": "text", "label": "Device Username", "default": "admin"},
            "device_password": {"type": "password", "label": "Device Password", "default": "", "sensitive": True},
            "device_timezone": {"type": "text", "label": "Device Timezone", "default": "Asia/Riyadh"},
            "polling_interval": {"type": "number", "label": "Polling Interval (seconds)", "default": 30},
            "heartbeat_interval": {"type": "number", "label": "Heartbeat Interval (seconds)", "default": 60},
        },
    },
    "ai": {
        "label": "AI",
        "fields": {
            "enabled": {"type": "bool", "label": "Enable AI Assistant", "default": False},
            "provider": {"type": "select", "label": "Primary Provider", "options": [p["value"] for p in _AI_PROVIDERS], "default": "openrouter"},
            "fallback_provider": {"type": "select", "label": "Fallback Provider", "options": [""] + [p["value"] for p in _AI_PROVIDERS], "default": ""},
            "model": {"type": "text", "label": "Model", "default": "deepseek/deepseek-v4-flash"},
            "fallback_model": {"type": "text", "label": "Fallback Model", "default": ""},
            "temperature": {"type": "number", "label": "Temperature", "default": 0.7},
            "max_tokens": {"type": "number", "label": "Max Tokens", "default": 1024},
            "system_prompt": {"type": "textarea", "label": "System Prompt", "default": ""},
        },
    },
    "teams": {
        "label": "Teams",
        "fields": {
            "enabled": {"type": "bool", "label": "Teams Enabled", "default": False},
            "bot_app_id": {"type": "text", "label": "Bot App ID", "default": ""},
            "bot_secret": {"type": "password", "label": "Bot Secret", "default": "", "sensitive": True},
            "messaging_endpoint": {"type": "text", "label": "Messaging Endpoint", "default": ""},
            "allowed_users": {"type": "text", "label": "Allowed Users (comma-separated)", "default": ""},
        },
    },
}

_SENSITIVE_KEYS = {"secret_key", "device_password", "bot_secret"}
_MASK = "********"


def get_category_def(category: str) -> dict | None:
    return _CATEGORIES.get(category)


def get_all_category_defs() -> dict:
    return _CATEGORIES


def get_ai_key_status() -> dict:
    from app.core.config import settings
    status = {}
    for key_attr, label in _AI_KEY_MAP.values():
        val = getattr(settings, key_attr, "") or ""
        status[key_attr] = bool(val)
    return status


def _strip_sensitive(settings: dict, category: str) -> dict:
    cat_def = _CATEGORIES.get(category, {})
    result = dict(settings)
    for key, field in cat_def.get("fields", {}).items():
        if field.get("sensitive") and key in result:
            result[key] = _MASK if result[key] else ""
    return result


def _merge_defaults(category: str, overrides: dict) -> dict:
    cat_def = _CATEGORIES.get(category, {})
    result = {}
    for key, field in cat_def.get("fields", {}).items():
        default = field.get("default")
        is_sensitive = field.get("sensitive", False)
        value = overrides.get(key, default)
        if is_sensitive and not value:
            result[key] = ""
        elif is_sensitive:
            result[key] = value
        else:
            result[key] = value
    return result


async def get_settings(db: AsyncSession, category: str, strip_sensitive: bool = True) -> dict | None:
    cat_def = _CATEGORIES.get(category)
    if cat_def is None:
        return None

    if category == "ai":
        settings = await _get_ai_settings(db)
    else:
        result = await db.execute(
            select(SystemSettings).where(SystemSettings.category == category)
        )
        row = result.scalar_one_or_none()
        if row is None:
            settings = {k: f["default"] for k, f in cat_def["fields"].items()}
        else:
            settings = dict(row.settings)

    if category == "ai":
        settings["_key_status"] = get_ai_key_status()

    if strip_sensitive:
        return _strip_sensitive(settings, category)
    return settings


async def get_all_settings(db: AsyncSession) -> dict:
    result = await db.execute(select(SystemSettings))
    rows = result.scalars().all()
    stored = {r.category: r.settings for r in rows}
    output = {}
    for cat in _CATEGORIES:
        if cat == "ai":
            output[cat] = await _get_ai_settings(db)
        elif cat in stored:
            output[cat] = _merge_defaults(cat, stored[cat])
        else:
            cat_def = _CATEGORIES[cat]
            output[cat] = {k: f["default"] for k, f in cat_def["fields"].items()}
        output[cat] = _strip_sensitive(output[cat], cat)
    return output


async def _get_ai_settings(db: AsyncSession) -> dict:
    from app.models.ai_settings import AISettings
    result = await db.execute(select(AISettings).order_by(AISettings.id.desc()).limit(1))
    row = result.scalar_one_or_none()
    cat_def = _CATEGORIES["ai"]
    if row is None:
        settings = {k: f["default"] for k, f in cat_def["fields"].items()}
    else:
        settings = {
            "enabled": row.enabled,
            "provider": row.provider,
            "model": row.model,
            "temperature": row.temperature,
            "max_tokens": row.max_tokens,
            "system_prompt": row.system_prompt,
            "fallback_provider": "",
            "fallback_model": "",
        }
        from app.core.config import settings as cfg
        settings["fallback_provider"] = cfg.ai_backup_provider
        settings["fallback_model"] = cfg.ai_backup_model
    return settings


async def update_settings(db: AsyncSession, category: str, data: dict) -> dict:
    cat_def = _CATEGORIES.get(category)
    if cat_def is None:
        raise ValueError(f"Unknown category: {category}")

    field_defs = cat_def.get("fields", {})
    for key in data:
        if key not in field_defs:
            raise ValueError(f"Unknown setting: {key}")

    if category == "ai":
        return await _update_ai_settings(db, data, field_defs)
    elif category == "device":
        result = await _update_system_settings(db, category, data, field_defs)
        await apply_settings_to_config(db)
        return result

    return await _update_system_settings(db, category, data, field_defs)


async def _update_system_settings(db: AsyncSession, category: str, data: dict, field_defs: dict) -> dict:
    result = await db.execute(
        select(SystemSettings).where(SystemSettings.category == category)
    )
    row = result.scalar_one_or_none()

    if row is None:
        merged = _merge_defaults(category, data)
        row = SystemSettings(category=category, settings=merged)
        db.add(row)
    else:
        current = dict(row.settings)
        for key, value in data.items():
            field_def = field_defs.get(key, {})
            if field_def.get("sensitive") and not value:
                continue
            current[key] = value
        row.settings = current

    await db.commit()
    await db.refresh(row)
    return row.settings


async def _update_ai_settings(db: AsyncSession, data: dict, field_defs: dict) -> dict:
    from app.models.ai_settings import AISettings
    from app.core.config import settings as cfg

    result = await db.execute(select(AISettings).order_by(AISettings.id.desc()).limit(1))
    row = result.scalar_one_or_none()

    if row is None:
        row = AISettings(
            provider=data.get("provider", "openrouter"),
            model=data.get("model", ""),
            temperature=data.get("temperature", 0.7),
            max_tokens=data.get("max_tokens", 1024),
            system_prompt=data.get("system_prompt", ""),
            enabled=data.get("enabled", False),
        )
        db.add(row)
    else:
        if "provider" in data:
            row.provider = data["provider"]
        if "model" in data:
            row.model = data["model"]
        if "temperature" in data:
            row.temperature = data["temperature"]
        if "max_tokens" in data:
            row.max_tokens = data["max_tokens"]
        if "system_prompt" in data:
            row.system_prompt = data["system_prompt"]
        if "enabled" in data:
            row.enabled = data["enabled"]

    await db.commit()
    await db.refresh(row)

    ai_settings = await _get_ai_settings(db)
    return _strip_sensitive(ai_settings, "ai")


async def export_settings(db: AsyncSession) -> str:
    settings = await get_all_settings(db)
    safe = {}
    for cat, values in settings.items():
        safe[cat] = {}
        field_defs = _CATEGORIES.get(cat, {}).get("fields", {})
        for key, value in values.items():
            if key.startswith("_"):
                continue
            if key in _SENSITIVE_KEYS:
                safe[cat][key] = ""
            elif key in field_defs and field_defs[key].get("sensitive"):
                safe[cat][key] = ""
            else:
                safe[cat][key] = value
    return json.dumps(safe, indent=2, ensure_ascii=False, default=str)


async def import_settings(db: AsyncSession, raw: str) -> int:
    data = json.loads(raw)
    count = 0
    for cat, values in data.items():
        if cat not in _CATEGORIES:
            continue
        safe_values = {}
        field_defs = _CATEGORIES[cat].get("fields", {})
        for key, value in values.items():
            if key in field_defs and not key.startswith("_"):
                safe_values[key] = value
        if safe_values:
            await update_settings(db, cat, safe_values)
            count += 1
    await db.commit()
    return count


async def apply_settings_to_config(db: AsyncSession):
    from app.core.config import settings as cfg

    att = await get_settings(db, "attendance", strip_sensitive=False)
    if att:
        try:
            late_hr, late_min = map(int, att.get("late_threshold_time", "09:00").split(":"))
            cfg.late_threshold_hour = late_hr
            cfg.late_threshold_minute = late_min
        except (ValueError, AttributeError):
            pass
        try:
            cross_hr = int(att.get("cross_midnight_threshold", "06:00").split(":")[0])
            cfg.cross_midnight_threshold_hour = cross_hr
        except (ValueError, AttributeError):
            pass
    dev = await get_settings(db, "device", strip_sensitive=False)
    if dev:
        cfg.device_host = dev.get("device_host", cfg.device_host)
        cfg.device_port = dev.get("device_port", cfg.device_port)
        cfg.device_username = dev.get("device_username", cfg.device_username)
        if dev.get("device_password") and dev["device_password"] != _MASK:
            cfg.device_password = dev["device_password"]
        cfg.device_use_https = dev.get("device_use_https", cfg.device_use_https)


# ── Full backup / restore ────────────────────────────────────────────────

async def create_full_backup(db: AsyncSession) -> str:
    from app.models.employee import Employee
    from app.models.holiday import Holiday
    from app.models.attendance_record import AttendanceRecord
    from app.models.access_event import AccessEvent

    settings = await get_all_settings(db)

    emp_result = await db.execute(select(Employee))
    employees = []
    for e in emp_result.scalars().all():
        employees.append({
            "employee_number": e.employee_number,
            "full_name": e.full_name,
            "department": e.department,
            "email": e.email,
            "status": e.status,
            "card_number": e.card_number,
            "access_permissions": e.access_permissions,
            "attendance_tracking": e.attendance_tracking,
            "face_image_path": e.face_image_path,
        })

    hol_result = await db.execute(select(Holiday))
    holidays = [{"holiday_date": h.holiday_date.isoformat(), "name": h.name} for h in hol_result.scalars().all()]

    backup = {
        "version": "1.0",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "settings": settings,
        "employees": employees,
        "holidays": holidays,
    }
    return json.dumps(backup, indent=2, ensure_ascii=False, default=str)


async def restore_full_backup(db: AsyncSession, raw: str) -> dict:
    from app.models.employee import Employee
    from app.models.holiday import Holiday
    from app.services.employee_service import create as create_employee, get_by_number
    from app.services.holiday_service import create as create_holiday, get_all as get_all_holidays

    data = json.loads(raw)
    result = {"settings_restored": 0, "employees_restored": 0, "holidays_restored": 0}

    if "settings" in data and isinstance(data["settings"], dict):
        for cat, values in data["settings"].items():
            if cat in _CATEGORIES:
                safe_values = {}
                field_defs = _CATEGORIES[cat].get("fields", {})
                for key, value in values.items():
                    if key in field_defs and not key.startswith("_") and value != _MASK:
                        safe_values[key] = value
                if safe_values:
                    try:
                        await update_settings(db, cat, safe_values)
                        result["settings_restored"] += 1
                    except (ValueError, Exception):
                        pass

    if "employees" in data and isinstance(data["employees"], list):
        for emp_data in data["employees"]:
            existing = await get_by_number(db, emp_data.get("employee_number", ""))
            if existing is None:
                try:
                    await create_employee(db, emp_data)
                    result["employees_restored"] += 1
                except Exception:
                    pass

    if "holidays" in data and isinstance(data["holidays"], list):
        existing_dates = set()
        try:
            existing_holidays = await get_all_holidays(db)
            existing_dates = {h.holiday_date.isoformat() for h in existing_holidays}
        except Exception:
            pass
        for h_data in data["holidays"]:
            if h_data.get("holiday_date") not in existing_dates:
                try:
                    from datetime import date
                    await create_holiday(db, date.fromisoformat(h_data["holiday_date"]), h_data.get("name", ""))
                    result["holidays_restored"] += 1
                except Exception:
                    pass

    await db.commit()
    return result


# ── Connection tests ────────────────────────────────────────────────────

async def test_database_connection(db: AsyncSession) -> dict:
    try:
        await db.execute(text("SELECT 1"))
        return {"status": "ok", "message": "Database connection successful"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


async def test_device_connection() -> dict:
    from app.services.device_service import check_device_health
    try:
        result = await check_device_health()
        return {"status": "ok" if result.get("online") else "error", "message": result.get("message", "")}
    except Exception as e:
        return {"status": "error", "message": str(e)}


async def test_ai_connection(provider: str | None = None, model: str | None = None) -> dict:
    from app.services.ai_service import _get_db_settings, _build_provider_for
    from app.core.database import async_session_factory
    from app.services.ai_providers import Message

    async with async_session_factory() as db:
        db_settings = await _get_db_settings(db)
    prov = await _build_provider_for(db_settings, provider_name=provider, model_override=model)
    if prov is None:
        return {"status": "error", "message": "AI provider not configured (check API key in .env)"}
    try:
        resp = await prov.chat(
            messages=[Message(role="user", content="Say 'ok' in one word.")],
            tools=[],
            temperature=0.7,
            max_tokens=50,
        )
        return {"status": "ok", "message": resp.content, "tokens_in": resp.tokens_in, "tokens_out": resp.tokens_out}
    except Exception as e:
        return {"status": "error", "message": str(e)}


async def test_teams_connection() -> dict:
    from app.core.config import settings as cfg
    if not cfg.bot_enabled if hasattr(cfg, "bot_enabled") else False:
        # Check db settings
        from app.core.database import async_session_factory
        async with async_session_factory() as db:
            teams = await get_settings(db, "teams", strip_sensitive=False)
        if teams and teams.get("enabled") and teams.get("bot_app_id"):
            return {"status": "ok", "message": "Teams configured (connection requires deployed bot endpoint)"}
        return {"status": "error", "message": "Teams not configured"}
    return {"status": "ok", "message": "Teams configured"}
