import asyncio
import base64
import io
import json
from typing import Any

import httpx2
import pytest
from anthropic import AsyncAnthropic
from PIL import Image

from tidy_desktop.llm.clients.anthropic_client import AnthropicClient
from tidy_desktop.llm.clients.types import LLMClient, Message

API_RESPONSE: dict[str, Any] = {
    "id": "msg_test",
    "type": "message",
    "role": "assistant",
    "model": "claude-haiku-5-5",
    "content": [
        {"type": "thinking", "thinking": "", "signature": "sig"},
        {"type": "text", "text": "Hello"},
        {"type": "text", "text": " there"},
    ],
    "stop_reason": "end_turn",
    "stop_sequence": None,
    "usage": {"input_tokens": 12, "output_tokens": 5},
}


def make_client(requests: list[dict[str, Any]]) -> AnthropicClient:
    """AnthropicClient backed by a fake HTTP transport."""

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(json.loads(request.content))
        return httpx2.Response(200, json=API_RESPONSE)

    sdk = AsyncAnthropic(
        api_key="test-key",
        max_retries=0,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )
    return AnthropicClient(sdk, model="claude-haiku-5-5")


def test_maps_the_api_response() -> None:
    client: LLMClient = make_client([])

    response = asyncio.run(client.complete([Message(role="user", content="hi")]))

    assert response.text == "Hello there"
    assert response.provider == "anthropic"
    assert response.model == "claude-haiku-5-5"
    assert response.input_tokens == 12
    assert response.output_tokens == 5
    assert response.stop_reason == "end_turn"
    assert response.latency_ms >= 0
    # haiku: 12 * $0.10 + 5 * $0.50 per million tokens
    assert response.cost_usd == pytest.approx(0.0000037)


def test_sends_model_messages_and_system() -> None:
    requests: list[dict[str, Any]] = []
    client = make_client(requests)

    asyncio.run(
        client.complete([Message(role="user", content="hi")], system="Be brief.", max_tokens=50)
    )

    assert requests == [
        {
            "model": "claude-haiku-5-5",
            "max_tokens": 50,
            "messages": [{"role": "user", "content": "hi"}],
            "system": "Be brief.",
        }
    ]


def test_omits_system_when_not_given() -> None:
    requests: list[dict[str, Any]] = []
    client = make_client(requests)

    asyncio.run(client.complete([Message(role="user", content="hi")]))

    assert "system" not in requests[0]


def test_sends_images_as_base64_blocks_before_the_text() -> None:
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4)).save(buffer, format="JPEG")
    image = buffer.getvalue()
    requests: list[dict[str, Any]] = []
    client = make_client(requests)

    asyncio.run(client.complete([Message(role="user", content="Describe this.", images=(image,))]))

    image_block = {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": "image/jpeg",
            "data": base64.b64encode(image).decode(),
        },
    }
    assert requests[0]["messages"] == [
        {"role": "user", "content": [image_block, {"type": "text", "text": "Describe this."}]}
    ]
