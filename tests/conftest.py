import pytest

from stationhouse_jarvis import app


@pytest.fixture(autouse=True)
def nothing_of_this_computer(monkeypatch, tmp_path):
    """The tests load no model, so the free memory of the computer they run on must not matter.
    Nor may a key that its owner saved."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setattr(app, "memory_left", lambda: None)
