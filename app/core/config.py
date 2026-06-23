from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}

    database_url: str = "sqlite+aiosqlite:///hikaccess.db"
    secret_key: str = "change-this-to-a-random-64-char-secret-key"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    late_threshold_hour: int = 9
    late_threshold_minute: int = 0
    timezone: str = "Asia/Riyadh"
    cross_midnight_threshold_hour: int = 6

    device_host: str = ""
    device_port: int = 443
    device_username: str = "admin"
    device_password: str = ""
    device_serial: str = ""
    device_secret: str = ""
    device_use_https: bool = True
    device_face_url_host: str = ""

    bootstrap_admin_password: str = ""

    # ── AI / LLM ───────────────────────────────────────────────────────────
    ai_enabled: bool = True
    ai_provider: str = "openrouter"
    ai_default_model: str = "deepseek/deepseek-v4-flash"
    ai_rate_limit_per_minute: int = 10
    ai_max_tokens_per_conversation: int = 32000
    ai_backup_provider: str = ""
    ai_backup_model: str = ""

    openrouter_api_key: str = ""
    openrouter_model: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    gemini_api_key: str = ""
    deepseek_api_key: str = ""
    local_llm_base_url: str = ""
    local_llm_model: str = ""

    # ── Azure OpenAI ───────────────────────────────────────────────────────
    azure_openai_api_key: str = ""
    azure_openai_endpoint: str = ""
    azure_openai_api_version: str = "2024-10-21"
    azure_openai_model: str = "gpt-4.1-mini"
    azure_openai_deployment_name: str = ""


settings = Settings()
