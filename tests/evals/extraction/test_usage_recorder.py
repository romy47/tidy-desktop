from uuid import uuid4

import pytest

from evals.extraction.types import Usage
from evals.extraction.usage_recorder import UsageRecorder
from tidy_desktop.llm.clients.types import LLMResponse


def response(input_tokens: int, output_tokens: int, cost_usd: float | None) -> LLMResponse:
    return LLMResponse(
        text="",
        provider="fake",
        model="fake-1",
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=cost_usd,
        latency_ms=0.0,
        stop_reason="stop",
        started_at=0.0,
        finished_at=0.0,
    )


def test_adds_up_calls_until_taken() -> None:
    recorder = UsageRecorder()
    recorder.on_complete(uuid4(), [], None, response(100, 10, 0.001))
    recorder.on_complete(uuid4(), [], None, response(200, 20, 0.002))
    usage = recorder.take()
    assert usage.calls == 2
    assert usage.input_tokens == 300
    assert usage.output_tokens == 30
    assert usage.cost_usd == pytest.approx(0.003)


def test_take_starts_again_from_zero() -> None:
    recorder = UsageRecorder()
    recorder.on_complete(uuid4(), [], None, response(100, 10, 0.001))
    recorder.take()
    assert recorder.take() == Usage()


def test_an_unpriced_call_makes_the_cost_unknown() -> None:
    recorder = UsageRecorder()
    recorder.on_complete(uuid4(), [], None, response(100, 10, 0.001))
    recorder.on_complete(uuid4(), [], None, response(100, 10, None))
    assert recorder.take().cost_usd is None
