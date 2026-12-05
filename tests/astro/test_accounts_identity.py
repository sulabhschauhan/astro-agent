"""S180: Google identity capture in the accounts store. Offline."""
import sqlite3

import pytest

from agent.astro import accounts


@pytest.fixture(autouse=True)
def _db(monkeypatch, tmp_path):
    monkeypatch.setenv("ASTRO_ACCOUNTS_DB", str(tmp_path / "accounts.sqlite"))
    accounts.init_db()


def test_identity_stored_on_create_and_refreshed_on_login():
    uid = accounts.get_or_create_user(
        "google", "sub1", email="a@x.com", email_verified=True,
        display_name="Ann", picture_url="http://p/1", locale="en")
    ident = accounts.get_identity(uid)
    assert ident["email"] == "a@x.com" and ident["email_verified"] is True
    assert ident["display_name"] == "Ann" and ident["locale"] == "en"
    uid2 = accounts.get_or_create_user(
        "google", "sub1", email="b@x.com", display_name="Ann B")
    assert uid2 == uid
    ident = accounts.get_identity(uid)
    assert ident["email"] == "b@x.com" and ident["display_name"] == "Ann B"
    assert ident["picture_url"] == "http://p/1"       # missing claim keeps value
    assert (accounts.get_balance(uid)["granted_credits"]
            == accounts.FREE_GRANT_CREDITS)           # never re-granted


def test_identity_missing_claims_are_fail_open():
    uid = accounts.get_or_create_user("google", "sub2")
    assert accounts.get_identity(uid)["email"] is None


def test_init_db_migrates_old_schema_idempotently(monkeypatch, tmp_path):
    db = tmp_path / "old.sqlite"
    monkeypatch.setenv("ASTRO_ACCOUNTS_DB", str(db))
    c = sqlite3.connect(db)
    c.executescript(
        "CREATE TABLE users(user_id TEXT PRIMARY KEY, created_at TEXT NOT NULL,"
        " status TEXT NOT NULL, auth_kind TEXT NOT NULL) STRICT;"
        "CREATE TABLE user_identifiers(user_id TEXT NOT NULL, provider TEXT NOT NULL,"
        " subject TEXT NOT NULL, created_at TEXT NOT NULL,"
        " PRIMARY KEY(provider, subject)) STRICT;"
        "INSERT INTO users VALUES('u1','t','active','google');"
        "INSERT INTO user_identifiers VALUES('u1','google','s','t');")
    c.commit()
    c.close()
    accounts.init_db()
    accounts.init_db()   # idempotent
    c = sqlite3.connect(db)
    cols = {r[1] for r in c.execute("PRAGMA table_info(user_identifiers)")}
    assert {"email", "email_verified", "display_name", "picture_url",
            "locale", "updated_at"} <= cols
    assert c.execute("SELECT user_id FROM user_identifiers").fetchone()[0] == "u1"
    c.close()
    assert accounts.get_or_create_user("google", "s", email="e@x.com") == "u1"
