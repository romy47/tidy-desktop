import hashlib
from typing import Any

import pytest
from fastapi.testclient import TestClient

HASH = hashlib.sha256(b"hello").hexdigest()


def payload(**overrides: Any) -> dict[str, Any]:
    return {"path": "/Users/me/Desktop/notes.txt", "hash": HASH, "size": 5, **overrides}


def test_create_file_returns_201_and_the_file(client: TestClient) -> None:
    response = client.post("/files", json=payload())

    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["path"] == "/Users/me/Desktop/notes.txt"
    assert body["hash"] == HASH
    assert body["size"] == 5
    assert body["created_at"].endswith("Z") or body["created_at"].endswith("+00:00")


def test_create_file_with_existing_path_returns_409(client: TestClient) -> None:
    client.post("/files", json=payload())

    response = client.post("/files", json=payload())

    assert response.status_code == 409


@pytest.mark.parametrize(
    "bad_fields",
    [
        {"path": ""},
        {"hash": "not-a-hash"},
        {"hash": HASH.upper()},
        {"hash": HASH[:-1]},
        {"size": -1},
        {"size": "big"},
        {"unexpected": "field"},
    ],
)
def test_create_file_with_invalid_payload_returns_422(
    client: TestClient, bad_fields: dict[str, Any]
) -> None:
    response = client.post("/files", json=payload(**bad_fields))

    assert response.status_code == 422


def test_create_file_with_missing_field_returns_422(client: TestClient) -> None:
    body = payload()
    del body["hash"]

    response = client.post("/files", json=body)

    assert response.status_code == 422


def test_list_files(client: TestClient) -> None:
    client.post("/files", json=payload(path="/a.txt"))
    client.post("/files", json=payload(path="/b.txt"))

    response = client.get("/files")

    assert response.status_code == 200
    assert [file["path"] for file in response.json()] == ["/a.txt", "/b.txt"]


def test_get_file(client: TestClient) -> None:
    created = client.post("/files", json=payload()).json()

    response = client.get(f"/files/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_get_unknown_file_returns_404(client: TestClient) -> None:
    response = client.get("/files/999")

    assert response.status_code == 404
