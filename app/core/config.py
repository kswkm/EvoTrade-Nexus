import json
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ALPACA_PAPER_BASE_URL = "https://paper-api.alpaca.markets"


class Settings(BaseSettings):
    app_name: str = "EvoTradeAI"
    app_env: Literal["development", "production", "testing"] = "development"
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"])
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/evotrade"
    postgres_db: str = "evotrade"
    postgres_user: str = "postgres"
    postgres_password: str = "postgres"
    alpaca_api_key: str = ""
    alpaca_secret_key: str = ""
    alpaca_mode: Literal["paper"] = "paper"
    alpaca_base_url: str = ALPACA_PAPER_BASE_URL
    sec_user_agent: str = ""
    sec_request_timeout: float = Field(default=10.0, gt=0, le=120)
    sec_max_retries: int = Field(default=3, ge=0, le=8)
    sec_max_response_bytes: int = Field(default=10_485_760, ge=1024, le=104_857_600)
    sec_retry_after_max_seconds: float = Field(default=60.0, gt=0, le=3600)
    sec_approved_ciks: str = ""
    sec_raw_payload_root: str = ""
    sec_raw_payload_max_bytes: int = Field(
        default=10 * 1024 * 1024 * 1024,
        ge=1,
        le=1024 * 1024 * 1024 * 1024,
    )
    risk_max_position_value: float = 100000.0
    risk_max_daily_loss_pct: float = 0.05
    risk_max_order_value_pct: float = 0.20

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value):
        if value is None or value == "":
            return []
        if isinstance(value, str):
            value = value.strip()
            if not value:
                return []
            if value.startswith("["):
                return json.loads(value)
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("alpaca_base_url")
    @classmethod
    def enforce_paper_url(cls, value: str) -> str:
        normalized = value.rstrip("/")
        if normalized != ALPACA_PAPER_BASE_URL:
            raise ValueError("Only the Alpaca Paper Trading API URL is allowed")
        return normalized


@lru_cache
def get_settings() -> Settings:
    return Settings()
