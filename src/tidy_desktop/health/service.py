from tidy_desktop import __version__
from tidy_desktop.health.schemas import Health


class HealthService:
    def check(self) -> Health:
        return Health(status="ok", version=__version__)


def get_health_service() -> HealthService:
    return HealthService()
