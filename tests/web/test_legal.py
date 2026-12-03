"""Offline tests: the legal pages are served (S177)."""
from fastapi.testclient import TestClient

from web.main import app


def test_privacy_page():
    r = TestClient(app).get("/privacy")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "Privacy Policy" in r.text and "OpenAI" in r.text


def test_terms_page():
    r = TestClient(app).get("/terms")
    assert r.status_code == 200
    assert "Terms of Service" in r.text
