import asyncio
from unittest.mock import AsyncMock, create_autospec

from ollama import AsyncClient, EmbedResponse

from evals.extraction.ollama_embedder import OllamaEmbedder
from evals.extraction.types import Embedder


def test_embeds_every_text_in_one_call() -> None:
    client = create_autospec(AsyncClient, instance=True)
    client.embed = AsyncMock(return_value=EmbedResponse(embeddings=[[0.1, 0.2], [0.3, 0.4]]))
    embedder: Embedder = OllamaEmbedder(client, model="nomic-embed-text")

    vectors = asyncio.run(embedder.embed(["a receipt", "a boarding pass"]))

    assert vectors == [[0.1, 0.2], [0.3, 0.4]]
    client.embed.assert_awaited_once_with(
        model="nomic-embed-text", input=["a receipt", "a boarding pass"]
    )


def test_embeds_nothing_without_a_call() -> None:
    client = create_autospec(AsyncClient, instance=True)
    client.embed = AsyncMock()
    assert asyncio.run(OllamaEmbedder(client, model="m").embed([])) == []
    client.embed.assert_not_awaited()
