"""Builds the configured LLMClient from Settings."""

from typing import assert_never

from anthropic import AsyncAnthropic
from langfuse import Langfuse
from ollama import AsyncClient

from tidy_desktop.config import Settings
from tidy_desktop.llm.clients.anthropic_client import AnthropicClient
from tidy_desktop.llm.clients.ollama_client import OllamaClient
from tidy_desktop.llm.clients.types import LLMClient
from tidy_desktop.llm.observers.langfuse_observer import LangfuseObserver
from tidy_desktop.llm.observers.logging_observer import LoggingObserver
from tidy_desktop.llm.observers.observed_client import ObservedLLMClient
from tidy_desktop.llm.observers.types import LLMObserver


def _observers(settings: Settings) -> list[LLMObserver]:
    """Logging always, plus Langfuse tracing when both keys are set."""
    observers: list[LLMObserver] = [LoggingObserver()]
    if settings.langfuse_public_key and settings.langfuse_secret_key:
        langfuse = Langfuse(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key.get_secret_value(),
            base_url=settings.langfuse_base_url,
        )
        observers.append(LangfuseObserver(langfuse))
    return observers


def get_llm_client(settings: Settings) -> LLMClient:
    """LLMClient for the configured provider, logged and traced to Langfuse when keys are set."""
    observers = _observers(settings)
    return ObservedLLMClient(_provider_client(settings), observers=observers)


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
