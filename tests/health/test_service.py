from tidy_desktop import __version__
from tidy_desktop.health.service import HealthService


def test_check_reports_ok_and_version() -> None:
    result = HealthService().check()

    assert result.status == "ok"
    assert result.version == __version__
