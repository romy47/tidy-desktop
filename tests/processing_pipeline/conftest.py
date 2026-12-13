"""Fixtures for the processing pipeline tests."""

import pytest
from pillow_heif import register_heif_opener


@pytest.fixture(scope="session", autouse=True)
def heif_opener() -> None:
    """Lets Pillow open and save HEIC images, as the worker does at startup."""
    register_heif_opener()
