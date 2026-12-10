"""Runs a FastAPI app on a REAL uvicorn server (own thread, free port) so tests talk to it like a real dashboard would.

Why not TestClient? Its fake WebSocket closes in a different order than a real one, which made
tests of connect/disconnect timing fail at random. A real server behaves like the real tool.
"""
import contextlib
import json
import socket
import threading
import time
import urllib.request

import uvicorn
from websockets.sync.client import connect


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextlib.contextmanager
def run_app(app):
    """Start `app` and yield its base address, e.g. '127.0.0.1:54321'. Stops the server afterwards."""
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_config=None, access_log=False))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    end = time.time() + 5
    while not server.started:
        if time.time() > end:
            raise RuntimeError("test server did not start")
        time.sleep(0.01)
    try:
        yield f"127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=5)


def post_json(url: str, payload: dict) -> int:
    """POST JSON, return the HTTP status code (4xx/5xx are returned, not raised)."""
    request = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


def get_text(url: str) -> tuple[int, str]:
    """GET a page, return (status code, body). 4xx/5xx are returned, not raised."""
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.load(response)


class Dashboard:
    """A fake dashboard: a real WebSocket client."""

    def __init__(self, address: str, path: str):
        self.ws = connect(f"ws://{address}{path}", open_timeout=5)

    def receive(self, timeout: float = 3.0) -> dict:
        return json.loads(self.ws.recv(timeout=timeout))

    def send_text(self, text: str) -> None:
        self.ws.send(text)

    def close(self) -> None:
        self.ws.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def wait_until(condition, timeout: float = 3.0) -> bool:
    """Cleanup in the server happens in the background, so give it a moment."""
    end = time.time() + timeout
    while time.time() < end:
        if condition():
            return True
        time.sleep(0.01)
    return condition()