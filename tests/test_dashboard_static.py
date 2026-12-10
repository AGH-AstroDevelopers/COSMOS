"""The dashboards server also serves the built dashboard page, so a browser only needs its address."""
from src.telemetry_server.communication.dashboards.hub import DashboardHub
from src.telemetry_server.communication.dashboards.server import create_dashboard_app
from src.telemetry_server.communication.dispatcher import Dispatcher
from tests.helpers import FakeSource
from tests.live_server import Dashboard, get_json, get_text, run_app


def make_app(build_dir):
    hub = DashboardHub()
    dispatcher = Dispatcher("fake_source", FakeSource(), hub.enqueue_for_all_clients)
    return create_dashboard_app(dispatcher, hub, build_dir=build_dir)


def make_build(tmp_path):
    """A tiny fake 'npm run build' result."""
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>COSMOS dashboard</html>")
    (tmp_path / "assets" / "app.js").write_text("console.log('app')")
    return tmp_path


def test_the_server_serves_the_dashboard_page_and_its_files(tmp_path):
    with run_app(make_app(make_build(tmp_path))) as address:
        status, body = get_text(f"http://{address}/")
        assert status == 200 and "COSMOS dashboard" in body

        status, body = get_text(f"http://{address}/assets/app.js")
        assert status == 200 and "console.log" in body


def test_health_and_websocket_still_work_next_to_the_page(tmp_path):
    with run_app(make_app(make_build(tmp_path))) as address:
        assert get_json(f"http://{address}/dashboard_port_health")["status"] == "ok"
        with Dashboard(address, "/ws/connect") as dashboard:
            assert dashboard.receive() == {"type": "status", "source": "fake_source"}


def test_without_a_build_the_server_still_works_but_has_no_page(tmp_path):
    with run_app(make_app(tmp_path / "missing")) as address:
        assert get_text(f"http://{address}/")[0] == 404
        assert get_json(f"http://{address}/dashboard_port_health")["status"] == "ok"
        with Dashboard(address, "/ws/connect") as dashboard:
            assert dashboard.receive()["type"] == "status"