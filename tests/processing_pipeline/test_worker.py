import pytest

todo = pytest.mark.skip(reason="TODO")


@todo
def test_run_once_returns_false_when_nothing_is_due() -> None: ...


@todo
def test_run_once_completes_a_job_that_succeeds() -> None: ...


@todo
def test_run_once_fails_a_job_whose_stage_raises() -> None: ...


@todo
def test_run_stops_when_the_event_is_set() -> None: ...
