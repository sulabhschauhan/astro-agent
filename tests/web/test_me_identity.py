"""S180: /api/me exposes the stored Google display name + email. Offline."""
import pytest
from fastapi.testclient import TestClient

from agent.astro import accounts
from web.main import app


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.setenv("ASTRO_DEV_LOGIN", "1")
    monkeypatch.setenv("ASTRO_ACCOUNTS_DB", str(tmp_path / "accounts.sqlite"))


def test_me_returns_name_and_email():
    c = TestClient(app)
    c.post("/api/auth/dev", json={"subject": "named"})
    uid = c.get("/api/me").json()["user_id"]
    accounts.get_or_create_user("dev", "named", email="n@x.com",
                                display_name="Nina")
    me = c.get("/api/me").json()
    assert me["user_id"] == uid
    assert me["name"] == "Nina" and me["email"] == "n@x.com"
    assert TestClient(app).get("/api/me").json()["authenticated"] is False
