import pytest

from stationhouse_jarvis import app


@pytest.fixture(autouse=True)
def enough_memory(monkeypatch):
    """The tests load no model, so the free memory of the computer they run on must not matter."""
    monkeypatch.setattr(app, "memory_left", lambda: None)
