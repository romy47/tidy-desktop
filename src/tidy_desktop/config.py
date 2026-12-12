"""App settings, read once from environment variables and the .env file."""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """App config, loaded automatically because it inherits BaseSettings.

    Each field is filled from the env var or .env entry with the same name, case-insensitive
    (llm_provider <- LLM_PROVIDER), and validated by its type. Values passed to Settings(...)
    win over env vars, which win over .env, which wins over the defaults below.
    """

    # Reserved Pydantic name (not a field): tells BaseSettings where to look. Renaming it breaks it.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Which backend get_llm_client() returns.
    llm_provider: Literal["anthropic", "ollama"] = "anthropic"
    llm_timeout_seconds: float = 60.0

    # Anthropic-specific settings
    llm_max_retries: int = 2
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-haiku-5-5"

    # Ollama-specific settings
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "gemma4:e4b"

    # Langfuse-specific settings
    langfuse_public_key: str | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_base_url: str | None = None


@lru_cache
def get_settings() -> Settings:
    """Build Settings once and reuse it; works as a FastAPI dependency."""
    return Settings()
