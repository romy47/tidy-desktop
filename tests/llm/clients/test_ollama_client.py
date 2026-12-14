import asyncio
import base64
import io
import json
from typing import Any

import httpx
from ollama import AsyncClient
from PIL import Image

from tidy_desktop.llm.clients.ollama_client import OllamaClient
from tidy_desktop.llm.clients.types import LLMClient, Message

API_RESPONSE: dict[str, Any] = {
    "model": "gemma4:e4b",
    "created_at": "2026-12-09T04:00:00Z",
    "message": {"role": "assistant", "content": "Hello there"},
    "done": True,
    "done_reason": "stop",
    "prompt_eval_count": 12,
    "eval_count": 5,
}


def make_client(requests: list[dict[str, Any]], response: dict[str, Any]) -> OllamaClient:
    """OllamaClient backed by a fake HTTP transport."""

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        return httpx.Response(200, json=response)

    sdk = AsyncClient(host="http://ollama.test", transport=httpx.MockTransport(handler))
    return OllamaClient(sdk, model="gemma4:e4b")


def test_maps_the_api_response() -> None:
    client: LLMClient = make_client([], API_RESPONSE)

    response = asyncio.run(client.complete([Message(role="user", content="hi")]))

    assert response.text == "Hello there"
    assert response.provider == "ollama"
    assert response.model == "gemma4:e4b"
    assert response.input_tokens == 12
    assert response.output_tokens == 5
    assert response.cost_usd == 0.0
    assert response.stop_reason == "stop"


def test_sends_system_as_first_message_and_max_tokens_as_num_predict() -> None:
    requests: list[dict[str, Any]] = []
    client = make_client(requests, API_RESPONSE)

    asyncio.run(
        client.complete([Message(role="user", content="hi")], system="Be brief.", max_tokens=50)
    )

    sent = requests[0]
    assert sent["model"] == "gemma4:e4b"
    assert sent["messages"] == [
        {"role": "system", "content": "Be brief."},
        {"role": "user", "content": "hi"},
    ]
    assert sent["options"]["num_predict"] == 50


def test_turns_thinking_off_so_tokens_go_to_the_answer() -> None:
    requests: list[dict[str, Any]] = []
    client = make_client(requests, API_RESPONSE)

    asyncio.run(client.complete([Message(role="user", content="hi")], max_tokens=50))

    assert requests[0]["think"] is False


def test_counts_missing_prompt_tokens_as_zero() -> None:
    cached = {k: v for k, v in API_RESPONSE.items() if k != "prompt_eval_count"}
    client = make_client([], cached)

    response = asyncio.run(client.complete([Message(role="user", content="hi")]))

    assert response.input_tokens == 0


def test_sends_images_as_base64_on_the_message() -> None:
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4)).save(buffer, format="JPEG")
    image = buffer.getvalue()
    requests: list[dict[str, Any]] = []
    client = make_client(requests, API_RESPONSE)

    asyncio.run(client.complete([Message(role="user", content="Describe this.", images=(image,))]))

    assert requests[0]["messages"] == [
        {
            "role": "user",
            "content": "Describe this.",
            "images": [base64.b64encode(image).decode()],
        }
    ]
