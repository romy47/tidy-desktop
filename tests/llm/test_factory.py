from pydantic import SecretStr

from tidy_desktop.config import Settings
from tidy_desktop.llm.clients.anthropic_client import AnthropicClient
from tidy_desktop.llm.clients.ollama_client import OllamaClient
from tidy_desktop.llm.factory import _observers, get_llm_client
from tidy_desktop.llm.observers.langfuse_observer import LangfuseObserver
from tidy_desktop.llm.observers.logging_observer import LoggingObserver
from tidy_desktop.llm.observers.observed_client import ObservedLLMClient


def test_builds_anthropic_client() -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        llm_provider="anthropic",
        anthropic_api_key=SecretStr("test-key"),
    )

    client = get_llm_client(settings)

    assert isinstance(client, ObservedLLMClient)
    assert isinstance(client.wrapped, AnthropicClient)


def test_builds_ollama_client() -> None:
    settings = Settings(_env_file=None, llm_provider="ollama")  # type: ignore[call-arg]

    client = get_llm_client(settings)

    assert isinstance(client, ObservedLLMClient)
    assert isinstance(client.wrapped, OllamaClient)


def test_langfuse_tracing_only_when_keys_are_set() -> None:
    without_keys = Settings(_env_file=None)  # type: ignore[call-arg]
    with_keys = Settings(
        _env_file=None,  # type: ignore[call-arg]
        langfuse_public_key="pk-lf-test",
        langfuse_secret_key=SecretStr("sk-lf-test"),
    )

    assert [type(o) for o in _observers(without_keys)] == [LoggingObserver]
    assert [type(o) for o in _observers(with_keys)] == [LoggingObserver, LangfuseObserver]
