import asyncio

import pytest

from tidy_desktop.config import get_settings
from tidy_desktop.llm.clients.types import Message
from tidy_desktop.llm.factory import get_llm_client


@pytest.mark.live
def test_configured_provider_answers() -> None:
    """Real call to whatever LLM_PROVIDER is set in .env."""
    client = get_llm_client(get_settings())

    response = asyncio.run(
        client.complete([Message(role="user", content="Reply with the word ok.")], max_tokens=200)
    )

    assert response.text.strip()
    assert response.input_tokens > 0
    assert response.output_tokens > 0
