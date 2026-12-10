"""The whole chain with the real simulator adapter: packet from the simulator -> source server -> dashboard."""
from src.sources.python_telemetry_simulator.simulator import generate_data
from src.telemetry_server import config, main
from src.telemetry_server.communication.dashboards.hub import DashboardHub
from src.telemetry_server.communication.dashboards.server import create_dashboard_app
from src.telemetry_server.communication.dispatcher import Dispatcher
from src.telemetry_server.communication.sources.server import create_sources_app
from tests.helpers import NO_DASHBOARD_BUILD
from tests.live_server import Dashboard, post_json, run_app

SIMULATOR_KEYS = {
    "thermal.temperature", "power.voltage", "power.current",
    "adcs.roll", "adcs.pitch", "adcs.yaw",
}


def make_app():
    """Both apps in one app (one event loop), so the test can use them like two ports of the real server."""
    source = main.build_source(config.DEFAULT_SOURCE_ID)
    hub = DashboardHub()
    dispatcher = Dispatcher(source.id, source, hub.enqueue_for_all_clients)
    app = create_dashboard_app(dispatcher, hub, build_dir=NO_DASHBOARD_BUILD)
    app.mount("/sources", create_sources_app(dispatcher))
    return app


def test_simulator_packet_reaches_the_dashboard_in_catalog_format():
    with run_app(make_app()) as address:
        with Dashboard(address, "/ws/connect") as dashboard:
            assert dashboard.receive() == {"type": "status", "source": config.DEFAULT_SOURCE_ID}

            assert post_json(f"http://{address}/sources/telemetry_stream", generate_data()) == 200

            message = dashboard.receive()
            assert message["type"] == "telemetry"
            assert message["source"] == config.DEFAULT_SOURCE_ID
            assert set(message["data"]) == SIMULATOR_KEYS
            for entry in message["data"].values():
                assert set(entry) == {"value", "unit", "status", "timestamp"}
                assert entry["status"] in {"ok", "warning", "critical", "unknown"}


def test_broken_packet_is_rejected_and_the_dashboard_keeps_working():
    with run_app(make_app()) as address:
        with Dashboard(address, "/ws/connect") as dashboard:
            dashboard.receive()  # status

            assert post_json(f"http://{address}/sources/telemetry_stream", {"thermal": "nonsense"}) == 422
            assert post_json(f"http://{address}/sources/telemetry_stream", generate_data()) == 200
            assert dashboard.receive()["type"] == "telemetry"