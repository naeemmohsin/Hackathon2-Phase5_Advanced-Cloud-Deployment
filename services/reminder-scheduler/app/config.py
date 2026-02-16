"""Configuration for the reminder-scheduler service."""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Reminder scheduler settings loaded from environment variables."""

    # Database
    database_url: str

    # Dapr Pub/Sub Configuration
    dapr_http_port: int = 3500
    dapr_pubsub_name: str = "todo-pubsub"

    # Polling Configuration
    poll_interval_seconds: int = 30

    # Service
    app_port: int = 8003

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
