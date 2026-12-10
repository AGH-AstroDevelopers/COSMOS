import pytest
from fastapi.testclient import TestClient

from src.telemetry_server.communication.dispatcher import Dispatcher
from src.telemetry_server.communication.sources.server import create_sources_app
from tests.helpers import FakeSource


@pytest.fixture
def published():
    return []


@pytest.fixture
def client(published):
    dispatcher = Dispatcher("fake_source", FakeSource(), published.append)
    return TestClient(create_sources_app(dispatcher))


def test_health_shows_the_selected_source(client):
    response = client.get("/source_port_health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "source": "fake_source"}


def test_valid_packet_is_accepted_and_published(client, published):
    response = client.post("/telemetry_stream", json={"value": 20.0})

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "parameters": 1}
    assert len(published) == 1
    assert published[0]["data"]["thermal.temperature"]["value"] == 20.0


def test_rejected_packet_gets_422_with_the_reason_and_is_not_published(client, published):
    response = client.post("/telemetry_stream", json={"wrong": 1})

    assert response.status_code == 422
    assert "missing 'value'" in response.json()["detail"]
    assert published == []


def test_body_that_is_not_a_json_object_is_rejected(client, published):
    response = client.post("/telemetry_stream", json=[1, 2, 3])

    assert response.status_code == 422
    assert published == []


def test_server_keeps_working_after_a_rejected_packet(client, published):
    client.post("/telemetry_stream", json={"wrong": 1})
    response = client.post("/telemetry_stream", json={"value": 5})

    assert response.status_code == 200
    assert len(published) == 1
