import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path):
    application = create_app(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    with TestClient(application) as instance:
        yield instance


@pytest.fixture
def areas(client):
    return {area["name"]: area["id"] for area in client.get('/api/areas').json()}


def create(client, **overrides):
    payload = {"title": "A research entry", **overrides}
    response = client.post('/api/entries', json=payload)
    assert response.status_code == 201, response.text
    return response.json()
