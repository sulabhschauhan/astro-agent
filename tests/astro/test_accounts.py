"""Accounts + credits store (S176). Offline; throwaway DB under tmp_path."""
import pytest

from agent.astro import accounts


@pytest.fixture(autouse=True)
def _db(monkeypatch, tmp_path):
    monkeypatch.setenv("ASTRO_ACCOUNTS_DB", str(tmp_path / "accounts.sqlite"))
    accounts.init_db()


def test_new_user_gets_one_time_free_grant():
    uid = accounts.get_or_create_user("dev", "alice")
    b = accounts.get_balance(uid)
    assert b["granted_credits"] == accounts.FREE_GRANT_CREDITS
    assert b["used_credits"] == 0
    assert b["remaining_credits"] == accounts.FREE_GRANT_CREDITS
    assert b["free_cap_usd"] == accounts.FREE_CAP_USD == 1.0


def test_lookup_is_idempotent_and_never_regrants():
    uid1 = accounts.get_or_create_user("dev", "bob")
    accounts.charge(uid1, 0.50, run_id="r")           # spend 5 credits
    uid2 = accounts.get_or_create_user("dev", "bob")  # "log in" again
    assert uid1 == uid2
    assert accounts.get_balance(uid2)["used_credits"] == 5.0  # NOT reset


def test_charge_converts_real_cost_at_ten_to_one_and_logs():
    uid = accounts.get_or_create_user("dev", "carol")
    bal = accounts.charge(uid, 0.30, run_id="r1", model="gpt-6-luna",
                          prompt_tokens=1000, completion_tokens=50)
    assert bal["used_credits"] == 3.0            # $0.30 real -> 3 credits (1:10)
    assert bal["remaining_credits"] == 7.0
    assert bal["real_cost_usd_used"] == 0.30
    log = accounts.usage_log(uid)
    assert len(log) == 1 and log[0]["credits_charged"] == 3.0
    assert log[0]["model"] == "gpt-6-luna"


def test_has_credits_gate_flips_at_the_cap():
    uid = accounts.get_or_create_user("dev", "dave")
    assert accounts.has_credits(uid) is True
    accounts.charge(uid, accounts.FREE_CAP_USD, run_id="r")  # spend the whole $1
    assert accounts.has_credits(uid) is False
    assert accounts.get_balance(uid)["remaining_credits"] == 0.0  # clamped, not negative


def test_profile_save_and_get_roundtrip():
    uid = accounts.get_or_create_user("dev", "fred")
    assert accounts.get_profile(uid) is None
    accounts.save_profile(uid, "Fred", "1990-01-01", "10:00", "Delhi, India", True,
                          "male")
    p = accounts.get_profile(uid)
    assert p == {"name": "Fred", "dob": "1990-01-01", "tob": "10:00",
                 "place": "Delhi, India", "birth_time_confident": True,
                 "gender": "male"}
    # overwrite (last calculated chart wins)
    accounts.save_profile(uid, "Fred", "1991-02-02", "08:00", "Mumbai", False)
    assert accounts.get_profile(uid)["dob"] == "1991-02-02"
    assert accounts.get_profile(uid)["birth_time_confident"] is False


def test_claim_chart_is_idempotent():
    uid = accounts.get_or_create_user("dev", "erin")
    accounts.claim_chart(uid, "chart123", label="me")
    accounts.claim_chart(uid, "chart123", label="me")  # no error, no dup
    # a blank chart_id is a no-op (never raises)
    accounts.claim_chart(uid, "", label=None)
