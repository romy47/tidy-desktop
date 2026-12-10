"""Builds the configured LLMClient from Settings."""

from typing import assert_never

from anthropic import AsyncAnthropic
from ollama import AsyncClient

from tidy_desktop.config import Settings
from tidy_desktop.llm.anthropic_client import AnthropicClient
from tidy_desktop.llm.observers import LoggingObserver, ObservedLLMClient
from tidy_desktop.llm.ollama_client import OllamaClient
from tidy_desktop.llm.types import LLMClient


def get_llm_client(settings: Settings) -> LLMClient:
    """LLMClient for the configured provider, with every call logged."""
    return ObservedLLMClient(_provider_client(settings), observers=[LoggingObserver()])


def _provider_client(settings: Settings) -> LLMClient:
    """LLMClient for the configured provider with timeout and retries applied."""
    match settings.llm_provider:
        case "anthropic":
            key = settings.anthropic_api_key
            anthropic_sdk = AsyncAnthropic(
                api_key=key.get_secret_value() if key else None,
                timeout=settings.llm_timeout_seconds,
                max_retries=settings.llm_max_retries,
            )
            return AnthropicClient(anthropic_sdk, model=settings.anthropic_model)
        case "ollama":
            ollama_sdk = AsyncClient(
                host=settings.ollama_host, timeout=settings.llm_timeout_seconds
            )
            return OllamaClient(ollama_sdk, model=settings.ollama_model)
        case _:
            # Throw exception for unsupported provider.
            assert_never(settings.llm_provider)
