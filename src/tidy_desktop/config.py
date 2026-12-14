"""App settings, read once from environment variables and the .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from tidy_desktop.processing_pipeline.engines.image_caption.types import ImageCaptionPdfPages

LLMProvider = Literal["anthropic", "ollama"]


class Settings(BaseSettings):
    """App config, loaded automatically because it inherits BaseSettings.

    Each field is filled from the env var or .env entry with the same name, case-insensitive
    (llm_provider <- LLM_PROVIDER), and validated by its type. Values passed to Settings(...)
    win over env vars, which win over .env, which wins over the defaults below.
    """

    # Reserved Pydantic name (not a field): tells BaseSettings where to look. Renaming it breaks it.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Which backend get_llm_client() returns.
    llm_provider: LLMProvider = "anthropic"
    llm_timeout_seconds: float = 60.0

    # Anthropic-specific settings
    llm_max_retries: int = 2
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-haiku-5-5"

    # Ollama-specific settings
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "gemma4:e4b"

    # Image caption settings
    # Captions run on the local model unless set to anthropic.
    image_caption_provider: LLMProvider = "ollama"
    # Empty means the provider's model above (OLLAMA_MODEL or ANTHROPIC_MODEL).
    image_caption_model: str | None = None
    # Which pages of a scanned PDF get captioned: first, or all up to the max.
    image_caption_pdf_pages: ImageCaptionPdfPages = ImageCaptionPdfPages.FIRST
    image_caption_pdf_max_pages: int = Field(default=10, ge=1)

    # Langfuse-specific settings
    langfuse_public_key: str | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_base_url: str | None = None

    # Watcher settings. In .env a list is JSON: WATCH_FOLDERS=["~/Downloads","~/Desktop"]
    # validate_default=True runs expand_home on the default too (Pydantic skips defaults otherwise).
    watch_folders: list[Path] = Field(default=[Path("~/Downloads")], validate_default=True)
    # How long a file must stay quiet (no new events) before we hash and record it.
    watch_debounce_seconds: float = 2.0

    # Worker settings
    # How many times a file is tried before it ends as failed.
    worker_max_attempts: int = 5
    # A processing file claimed longer ago than this is treated as stuck and claimed again.
    worker_visibility_timeout_seconds: float = 600.0
    # While a file is being processed, its claim is renewed this often so it never times out.
    worker_heartbeat_seconds: float = 60.0
    # The first retry waits this long, and each later one waits twice as long as the one before.
    worker_backoff_base_seconds: float = 30.0
    # How long an idle worker sleeps before asking the queue again.
    worker_poll_interval_seconds: float = 1.0

    @field_validator("watch_folders")
    @classmethod
    def expand_home(cls, folders: list[Path]) -> list[Path]:
        """Turn ~/Downloads into /Users/<you>/Downloads, so every path we store is absolute."""
        return [folder.expanduser().resolve() for folder in folders]

    @model_validator(mode="after")
    def heartbeat_before_timeout(self) -> Self:
        """A claim must be renewed before it expires, or slow jobs get taken over."""
        if self.worker_heartbeat_seconds >= self.worker_visibility_timeout_seconds:
            raise ValueError(
                "WORKER_HEARTBEAT_SECONDS must be less than WORKER_VISIBILITY_TIMEOUT_SECONDS"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    """Build Settings once and reuse it; works as a FastAPI dependency."""
    return Settings()
