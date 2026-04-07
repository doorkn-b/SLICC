"""
Configuration settings for the Narrative Ledger backend.
"""

from functools import lru_cache
from typing import Optional
from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    app_name: str = "Narrative Ledger"
    debug: bool = False
    api_version: str = "v1"

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Database
    postgres_url: Optional[str] = None
    mongodb_url: Optional[str] = None
    redis_url: Optional[str] = None

    # AI Model API Keys (Paid)
    anthropic_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None

    # AI Model API Keys (Free Tiers)
    google_api_key: Optional[str] = None  # Gemini - 1500 req/day free
    groq_api_key: Optional[str] = None    # Llama 3.3 70B - 14,400 req/day free
    ollama_base_url: Optional[str] = "http://localhost:11434"  # Local, fully free

    # External APIs
    congress_api_key: Optional[str] = None  # Congress.gov
    news_api_key: Optional[str] = None      # NewsAPI.org
    propublica_api_key: Optional[str] = None

    # Analysis Settings - Default to free models
    default_models: list[str] = ["groq-llama-3.3-70b", "gemini-1.5-pro", "ollama-llama3.2"]
    max_models: int = 6
    agent_timeout_seconds: int = 60
    analysis_timeout_seconds: int = 300

    # Evidence Quality Thresholds
    min_credibility_score: int = 20
    min_cross_references: int = 2

    # File Storage
    evidence_bundle_path: str = "./bundles"
    max_bundle_size_mb: int = 100

    @field_validator("debug", mode="before")
    @classmethod
    def parse_debug_bool(cls, value):
        """Allow common string env values such as 'release' and 'production'."""
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"1", "true", "yes", "on", "debug"}:
                return True
            if normalized in {"0", "false", "no", "off", "release", "prod", "production"}:
                return False
        return False

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
