from pathlib import Path

import pytest

from tidy_desktop.config import Settings
from tidy_desktop.processing_pipeline.engines.image_caption.types import ImageCaptionPdfPages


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


def test_image_captions_default_to_ollama_and_the_first_pdf_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in ("IMAGE_CAPTION_PROVIDER", "IMAGE_CAPTION_MODEL", "IMAGE_CAPTION_PDF_PAGES"):
        monkeypatch.delenv(name, raising=False)
    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.image_caption_provider == "ollama"
    assert settings.image_caption_model is None
    assert settings.image_caption_pdf_pages == ImageCaptionPdfPages.FIRST
    assert settings.image_caption_pdf_max_pages == 10


def test_reads_image_caption_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("IMAGE_CAPTION_PROVIDER", "anthropic")
    monkeypatch.setenv("IMAGE_CAPTION_PDF_PAGES", "all")

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.image_caption_provider == "anthropic"
    assert settings.image_caption_pdf_pages == ImageCaptionPdfPages.ALL


def test_rejects_an_image_caption_pdf_max_pages_below_one(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("IMAGE_CAPTION_PDF_MAX_PAGES", "0")

    with pytest.raises(ValueError):
        Settings(_env_file=None)  # type: ignore[call-arg]
