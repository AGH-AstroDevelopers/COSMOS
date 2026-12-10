from fastapi import FastAPI, WebSocket

from src.telemetry_server.communication.dashboards.hub import DashboardHub
from tests.live_server import Dashboard, post_json, run_app, wait_until


def make_app(hub: DashboardHub, initial_message: dict | None = None) -> FastAPI:
    """A tiny app with a dashboard endpoint and helper endpoints that run on the server's event loop."""
    app = FastAPI()

    @app.websocket("/ws")
    async def ws(websocket: WebSocket) -> None:
        await hub.handle(websocket, initial_message=initial_message)

    # `async def`: broadcast must run on the same event loop as the hub (like the real dispatcher).
    @app.post("/broadcast")
    async def broadcast(message: dict) -> dict:
        hub.enqueue_for_all_clients(message)
        return {}

    @app.post("/burst/{count}")
    async def burst(count: int) -> dict:
        for number in range(count):  # no await in between: the queues fill up before anything is sent
            hub.enqueue_for_all_clients({"n": number})
        return {}

    return app


def test_broadcast_with_no_dashboards_does_nothing():
    DashboardHub().enqueue_for_all_clients({"x": 1})  # must not raise


def test_dashboard_receives_a_broadcast_message():
    hub = DashboardHub()
    with run_app(make_app(hub)) as address:
        with Dashboard(address, "/ws") as dashboard:
            assert wait_until(lambda: hub.count_dashboards() == 1)  # registered, so it will get the message
            post_json(f"http://{address}/broadcast", {"hello": "world"})
            assert dashboard.receive() == {"hello": "world"}


def test_initial_message_is_sent_first():
    hub = DashboardHub()
    with run_app(make_app(hub, initial_message={"type": "status"})) as address:
        with Dashboard(address, "/ws") as dashboard:
            assert dashboard.receive() == {"type": "status"}


def test_every_dashboard_receives_the_message():
    hub = DashboardHub()
    with run_app(make_app(hub)) as address:
        with Dashboard(address, "/ws") as first, Dashboard(address, "/ws") as second:
            assert wait_until(lambda: hub.count_dashboards() == 2)
            post_json(f"http://{address}/broadcast", {"n": 1})
            assert first.receive() == {"n": 1}
            assert second.receive() == {"n": 1}


def test_dashboards_are_counted_and_removed_after_disconnect():
    hub = DashboardHub()
    with run_app(make_app(hub)) as address:
        assert hub.count_dashboards() == 0
        with Dashboard(address, "/ws"):
            assert wait_until(lambda: hub.count_dashboards() == 1)
        assert wait_until(lambda: hub.count_dashboards() == 0)


def test_a_full_queue_drops_the_oldest_messages_and_keeps_the_newest():
    hub = DashboardHub(queue_size=2)
    with run_app(make_app(hub)) as address:
        with Dashboard(address, "/ws") as dashboard:
            assert wait_until(lambda: hub.count_dashboards() == 1)
            post_json(f"http://{address}/burst/5", {})
            assert dashboard.receive() == {"n": 3}
            assert dashboard.receive() == {"n": 4}


def test_a_message_sent_by_the_dashboard_does_not_break_the_connection():
    hub = DashboardHub()
    with run_app(make_app(hub)) as address:
        with Dashboard(address, "/ws") as dashboard:
            assert wait_until(lambda: hub.count_dashboards() == 1)
            dashboard.send_text("some command nobody handles yet")
            post_json(f"http://{address}/broadcast", {"still": "alive"})
            assert dashboard.receive() == {"still": "alive"}
