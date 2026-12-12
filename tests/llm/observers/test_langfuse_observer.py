from unittest.mock import create_autospec
from uuid import uuid4

from langfuse import Langfuse

from tidy_desktop.llm.clients.types import LLMResponse, Message
from tidy_desktop.llm.observers.langfuse_observer import LangfuseObserver

RESPONSE = LLMResponse(
    text="travel",
    provider="anthropic",
    model="claude-haiku-5-5",
    input_tokens=12,
    output_tokens=5,
    cost_usd=0.0000037,
    latency_ms=420.0,
    stop_reason="end_turn",
    started_at=0.0,
    finished_at=0.42,
)


def test_start_opens_generation_with_system_prompt_first() -> None:
    langfuse = create_autospec(Langfuse, instance=True)
    observer = LangfuseObserver(langfuse)

    observer.on_start(uuid4(), [Message(role="user", content="boarding_pass.pdf")], "Sort files.")

    langfuse.start_observation.assert_called_once_with(
        name="llm_call",
        as_type="generation",
        input=[
            {"role": "system", "content": "Sort files."},
            {"role": "user", "content": "boarding_pass.pdf"},
        ],
    )


def test_complete_sends_usage_and_cost_then_ends() -> None:
    langfuse = create_autospec(Langfuse, instance=True)
    generation = langfuse.start_observation.return_value
    observer = LangfuseObserver(langfuse)
    call_id = uuid4()

    observer.on_start(call_id, [], None)
    observer.on_complete(call_id, [], None, RESPONSE)

    generation.update.assert_called_once_with(
        model="claude-haiku-5-5",
        output="travel",
        usage_details={"input": 12, "output": 5},
        cost_details={"total": 0.0000037},
        metadata={"provider": "anthropic", "stop_reason": "end_turn"},
    )
    generation.end.assert_called_once_with()


def test_unknown_cost_is_left_to_langfuse() -> None:
    langfuse = create_autospec(Langfuse, instance=True)
    generation = langfuse.start_observation.return_value
    observer = LangfuseObserver(langfuse)
    call_id = uuid4()

    observer.on_start(call_id, [], None)
    observer.on_complete(call_id, [], None, RESPONSE.model_copy(update={"cost_usd": None}))

    assert generation.update.call_args.kwargs["cost_details"] is None
