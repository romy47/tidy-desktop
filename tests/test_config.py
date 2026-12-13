from pathlib import Path

import pytest

from tidy_desktop.config import Settings


def test_defaults_without_env_file(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.llm_provider == "anthropic"
    assert settings.anthropic_api_key is None


def test_reads_env_vars(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.llm_provider == "ollama"
    assert settings.anthropic_api_key is not None
    assert settings.anthropic_api_key.get_secret_value() == "test-key"
    assert "test-key" not in repr(settings)


def test_rejects_unknown_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "gpt")

    with pytest.raises(ValueError):
        Settings(_env_file=None)  # type: ignore[call-arg]


def test_watch_folders_default_to_downloads(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WATCH_FOLDERS", raising=False)
    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.watch_folders == [(Path.home() / "Downloads").resolve()]


def test_watch_folders_read_a_json_list_and_expand_home(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WATCH_FOLDERS", '["~/Downloads", "~/Desktop"]')

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.watch_folders == [
        (Path.home() / "Downloads").resolve(),
        (Path.home() / "Desktop").resolve(),
    ]


def test_rejects_heartbeat_slower_than_visibility_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WORKER_HEARTBEAT_SECONDS", "600")
    monkeypatch.setenv("WORKER_VISIBILITY_TIMEOUT_SECONDS", "600")

    with pytest.raises(ValueError, match="WORKER_HEARTBEAT_SECONDS"):
        Settings(_env_file=None)  # type: ignore[call-arg]
