import pytest

from src.telemetry_server.communication.dispatcher import Dispatcher
from tests.helpers import FakeSource


@pytest.fixture
def published():
    return []


@pytest.fixture
def dispatcher(published):
    return Dispatcher("fake_source", FakeSource(), published.append)


def test_valid_packet_is_published_in_the_telemetry_message_format(dispatcher, published):
    message = dispatcher.handle_raw({"value": 21.5})

    assert published == [message]
    assert message["type"] == "telemetry"
    assert message["source"] == "fake_source"
    assert message["data"]["thermal.temperature"]["value"] == 21.5


def test_rejected_packet_raises_and_publishes_nothing(dispatcher, published):
    with pytest.raises(ValueError):
        dispatcher.handle_raw({"wrong": 1})

    assert published == []


def test_status_message_tells_which_source_is_selected(dispatcher):
    assert dispatcher.status_message == {"type": "status", "source": "fake_source"}


def test_source_id_is_exposed(dispatcher):
    assert dispatcher.source_id == "fake_source"


def test_every_valid_packet_is_published(dispatcher, published):
    dispatcher.handle_raw({"value": 1})
    dispatcher.handle_raw({"value": 2})

    assert [m["data"]["thermal.temperature"]["value"] for m in published] == [1, 2]
