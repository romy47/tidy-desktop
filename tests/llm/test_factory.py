from pydantic import SecretStr

from tidy_desktop.config import Settings
from tidy_desktop.llm.anthropic_client import AnthropicClient
from tidy_desktop.llm.factory import get_llm_client
from tidy_desktop.llm.observers import ObservedLLMClient
from tidy_desktop.llm.ollama_client import OllamaClient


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
