from pydantic import SecretStr

from tidy_desktop.config import Settings
from tidy_desktop.llm.clients.anthropic_client import AnthropicClient
from tidy_desktop.llm.clients.observed_client import ObservedLLMClient
from tidy_desktop.llm.clients.ollama_client import OllamaClient
from tidy_desktop.llm.factory import _observers, get_llm_client
from tidy_desktop.llm.observers.langfuse_observer import LangfuseObserver
from tidy_desktop.llm.observers.logging_observer import LoggingObserver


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


def test_provider_and_model_replace_the_configured_ones() -> None:
    settings = Settings(_env_file=None, llm_provider="anthropic")  # type: ignore[call-arg]

    client = get_llm_client(settings, provider="ollama", model="llava:7b")

    assert isinstance(client, ObservedLLMClient)
    assert isinstance(client.wrapped, OllamaClient)
    assert client.wrapped._model == "llava:7b"


def test_provider_without_model_uses_that_provider_model() -> None:
    settings = Settings(_env_file=None, ollama_model="gemma4:e4b")  # type: ignore[call-arg]

    client = get_llm_client(settings, provider="ollama")

    assert isinstance(client, ObservedLLMClient)
    assert isinstance(client.wrapped, OllamaClient)
    assert client.wrapped._model == "gemma4:e4b"


def test_langfuse_tracing_only_when_keys_are_set() -> None:
    without_keys = Settings(_env_file=None)  # type: ignore[call-arg]
    with_keys = Settings(
        _env_file=None,  # type: ignore[call-arg]
        langfuse_public_key="pk-lf-test",
        langfuse_secret_key=SecretStr("sk-lf-test"),
    )

    assert [type(o) for o in _observers(without_keys)] == [LoggingObserver]
    assert [type(o) for o in _observers(with_keys)] == [LoggingObserver, LangfuseObserver]
