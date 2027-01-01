"""Application settings, read from environment variables (or a local .env file)."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    # No default on purpose: the app must not start with a guessable signing key.
    jwt_secret: str = Field(min_length=32)
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    cookie_secure: bool = False  # set to true when served over HTTPS
    cors_origins: list[str] = ["http://localhost:5173"]
    login_attempts_per_minute: int = 10
    max_upload_mb: int = 10
    max_rows: int = 100_000
    max_columns: int = 100
    max_datasets_per_user: int = 20
    # Optional. Any OpenAI-compatible API. Without these the assistant runs in demo mode.
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
