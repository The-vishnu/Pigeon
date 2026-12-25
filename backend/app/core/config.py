"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized backend settings for the monolith."""

    app_name: str = "AI Job Automation Platform"
    app_env: str = "development"
    debug: bool = True
    host: str = "127.0.0.1"
    port: int = 8000

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    database_url: str = "sqlite:///./job_platform.db"
    redis_url: str = "redis://127.0.0.1:6379/0"
    otp_ttl_seconds: int = 300
    otp_dev_return_code: bool = True

    fetch_timeout_seconds: float = 30.0
    max_jobs_per_source: int = 100

    ai_primary_provider: str = "gemini"
    ai_backup_providers: str = "openai,groq,anthropic"
    gemini_api_key: str = ""
    openai_api_key: str = ""
    groq_api_key: str = ""
    anthropic_api_key: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def ai_provider_chain(self) -> List[str]:
        """Ordered list of primary + backup AI providers."""
        chain = [self.ai_primary_provider.strip().lower()] if self.ai_primary_provider.strip() else []
        for item in self.ai_backup_providers.split(","):
            name = item.strip().lower()
            if name and name not in chain:
                chain.append(name)
        return chain


@lru_cache
def get_settings() -> Settings:
    return Settings()
