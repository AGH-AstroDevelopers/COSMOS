"""Small fakes shared by the server tests."""
from pathlib import Path

from src.telemetry_server.data_processing.telemetry_source import TelemetrySource

# These tests add their own routes AFTER the app is created, which only works when the app does not serve
# the built dashboard (its catch-all "/" would swallow them). A folder that does not exist means "no dashboard build".
NO_DASHBOARD_BUILD = Path("no-dashboard-build-in-tests")


class FakeSource(TelemetrySource):
    """A source that needs no files: decode() accepts {"value": <number>} and rejects anything else."""

    id = "fake_source"
    name = "Fake source"

    def decode(self, raw: dict) -> dict:
        if "value" not in raw:
            raise ValueError("missing 'value'")
        return {"thermal.temperature": {"value": raw["value"], "unit": "°C", "status": "ok",
                                        "timestamp": "2026-01-01T00:00:00+00:00"}}

    def get_limits(self) -> dict:
        return {}