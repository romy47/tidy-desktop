import pytest

todo = pytest.mark.skip(reason="TODO")


@todo
def test_runs_stages_in_order_with_a_shared_context() -> None: ...


@todo
def test_a_stage_error_stops_the_run_and_propagates() -> None: ...
