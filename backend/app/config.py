from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./inkbox_operator.db"
    founder_full_name: str = "Inkbox Founder"
    founder_email: str = "founder@inkbox.local"
    telegram_chat_id: str = "founder-chat"
    default_timezone: str = "America/New_York"
    investor_calendar_link: str = "https://calendar.example/inkbox-investor"
    sales_calendar_link: str = "https://calendar.example/inkbox-sales"
    fallback_calendar_link: str = "https://calendar.example/inkbox"
    work_hours_start: str = "09:00"
    work_hours_end: str = "18:00"
    quiet_hours_enabled: bool = False
    emergency_stop_enabled: bool = False
    app_url: str = "http://localhost:8000"
    gemini_api_key: str = ""
    inkbox_api_key: str = ""
    inkbox_call_websocket_url: str = ""
    telegram_bot_token: str = ""
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = ""
    gmail_agent_client_id: str = ""
    gmail_agent_client_secret: str = ""
    gmail_agent_refresh_token: str = ""
    session_secret: str = "local-dev-session-secret"
    log_level: str = "INFO"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
