"""Configuration for the audit consumer service."""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Audit consumer settings loaded from environment variables."""

    database_url: str
    consumer_name: str = "audit-consumer"
    app_port: int = 8001

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
