import asyncio
import socket

import pytest

from src.telemetry_server import config, main
from src.telemetry_server.data_processing.telemetry_source import TelemetrySource


# ---------- config ----------

def test_default_source_is_one_of_the_available_sources():
    assert config.DEFAULT_SOURCE_ID in config.AVAILABLE_SOURCES


def test_source_and_dashboard_ports_are_different():
    assert config.SOURCE_PORT != config.DASHBOARD_PORT


def test_every_available_source_is_registered_under_its_own_id():
    for source_id, source_class in config.AVAILABLE_SOURCES.items():
        assert source_class.id == source_id


# ---------- build_source ----------

def test_build_source_creates_the_chosen_source():
    source = main.build_source(config.DEFAULT_SOURCE_ID)

    assert isinstance(source, TelemetrySource)
    assert source.id == config.DEFAULT_SOURCE_ID


def test_build_source_rejects_an_unknown_id():
    with pytest.raises(ValueError, match="unknown source"):
        main.build_source("no_such_source")


def test_build_source_rejects_a_source_registered_under_the_wrong_id(monkeypatch):
    class WrongId(TelemetrySource):
        id = "real_id"
        name = "x"

        def decode(self, raw):
            return {}

        def get_limits(self):
            return {}

    monkeypatch.setitem(config.AVAILABLE_SOURCES, "other_id", WrongId)
    with pytest.raises(ValueError, match="different id"):
        main.build_source("other_id")


# ---------- port_is_free ----------

def test_port_is_free_for_an_unused_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    assert main.port_is_free("127.0.0.1", port) is True


def test_port_is_not_free_when_something_listens_on_it():
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = busy.getsockname()[1]
        assert main.port_is_free("127.0.0.1", port) is False


# ---------- serve / connect ----------

class FakeServer:
    """Stands in for uvicorn.Server."""

    def __init__(self, behaviour: str):
        self.behaviour = behaviour

    async def serve(self):
        if self.behaviour == "port_taken":
            raise SystemExit(3)  # what uvicorn does when it cannot open its port
        await asyncio.sleep(3600)  # "runs forever" until cancelled


def test_serve_turns_uvicorns_exit_into_a_clear_error():
    with pytest.raises(RuntimeError, match="Sources server could not start"):
        asyncio.run(main.serve(FakeServer("port_taken"), "Sources"))


def test_connect_fails_loudly_when_one_server_cannot_start(monkeypatch):
    servers = iter([FakeServer("runs"), FakeServer("port_taken")])  # sources first, dashboards second
    monkeypatch.setattr(main, "create_connection", lambda app, host, port: next(servers))
    source = main.build_source(config.DEFAULT_SOURCE_ID)

    with pytest.raises(RuntimeError, match="Dashboard server could not start"):
        asyncio.run(main.connect(source.id, source))
