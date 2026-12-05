import pytest


@pytest.fixture(autouse=True)
def _isolated_telemetry_db(monkeypatch, tmp_path):
    """Keep T1/T2 sqlite writes out of the real data/ dir during web tests."""
    monkeypatch.setenv("ASTRO_TRACE_SQLITE_PATH", str(tmp_path / "telemetry.sqlite"))
