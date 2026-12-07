from fastapi.testclient import TestClient

from tidy_desktop import __version__
from tidy_desktop.app import app

client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__}
