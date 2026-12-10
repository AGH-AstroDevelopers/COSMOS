from src.telemetry_server.communication.dashboards.hub import DashboardHub
from src.telemetry_server.communication.dashboards.server import create_dashboard_app
from src.telemetry_server.communication.dispatcher import Dispatcher
from tests.helpers import NO_DASHBOARD_BUILD, FakeSource
from tests.live_server import Dashboard, get_json, post_json, run_app, wait_until


def make_app():
    hub = DashboardHub()
    dispatcher = Dispatcher("fake_source", FakeSource(), hub.enqueue_for_all_clients)
    app = create_dashboard_app(dispatcher, hub, build_dir=NO_DASHBOARD_BUILD)

    # Injects a packet on the server's event loop, as the sources server does in the real tool.
    @app.post("/inject")
    async def inject(raw: dict) -> dict:
        dispatcher.handle_raw(raw)
        return {}

    return app, hub


def test_health_counts_dashboards():
    app, hub = make_app()
    with run_app(app) as address:
        assert get_json(f"http://{address}/dashboard_port_health") == {"status": "ok", "dashboards": 0}
        with Dashboard(address, "/ws/connect") as dashboard:
            dashboard.receive()
            assert get_json(f"http://{address}/dashboard_port_health")["dashboards"] == 1


def test_dashboard_is_told_which_source_is_selected_when_it_connects():
    app, _ = make_app()
    with run_app(app) as address:
        with Dashboard(address, "/ws/connect") as dashboard:
            assert dashboard.receive() == {"type": "status", "source": "fake_source"}


def test_dashboard_receives_telemetry_published_by_the_dispatcher():
    app, _ = make_app()
    with run_app(app) as address:
        with Dashboard(address, "/ws/connect") as dashboard:
            dashboard.receive()  # the status message: the dashboard is registered
            post_json(f"http://{address}/inject", {"value": 33.3})
            message = dashboard.receive()

            assert message["type"] == "telemetry"
            assert message["source"] == "fake_source"
            assert message["data"]["thermal.temperature"]["value"] == 33.3


def test_a_dashboard_connecting_later_does_not_get_old_data():
    app, _ = make_app()
    with run_app(app) as address:
        post_json(f"http://{address}/inject", {"value": 1})  # nobody is listening
        with Dashboard(address, "/ws/connect") as dashboard:
            assert dashboard.receive()["type"] == "status"
            post_json(f"http://{address}/inject", {"value": 2})
            assert dashboard.receive()["data"]["thermal.temperature"]["value"] == 2