from evals.extraction.engines import DEFAULT_ENGINES, ENGINES
from evals.extraction.types import EngineName


def test_every_engine_has_a_spec_under_its_name() -> None:
    assert set(ENGINES) == set(EngineName)
    for name, spec in ENGINES.items():
        assert spec.name == name


def test_only_claude_is_paid() -> None:
    assert [name for name, spec in ENGINES.items() if spec.is_paid] == [EngineName.HAIKU]


def test_defaults_are_free() -> None:
    assert EngineName.HAIKU not in DEFAULT_ENGINES
    assert all(not ENGINES[name].is_paid for name in DEFAULT_ENGINES)
