"""Embeds texts with a local Ollama model, for free caption scoring."""

from ollama import AsyncClient

from evals.extraction.types import Embedder


class OllamaEmbedder(Embedder):
    """Needs ollama serve running and the model pulled, e.g. ollama pull nomic-embed-text."""

    def __init__(self, client: AsyncClient, model: str) -> None:
        self.client = client
        self.model = model

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        response = await self.client.embed(model=self.model, input=texts)
        return [list(vector) for vector in response.embeddings]
