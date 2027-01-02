"""Static per-chart fact store + cache (V1.5, S147).

Compute-once-per-chart: on birth details (+ palm) the full STATIC fact set is
assembled and persisted, keyed by the chart's identity, so every later question
-- this session or a future one, this user or another with the same chart --
reads a ready store instead of recomputing.

The DYNAMIC, date-ranged facts (muhurta scans, transit-at-date) are NOT stored
here: they depend on dates the question supplies and are computed at question
time by the runtime dispatcher. The boundary is strict -- static if it is fixed
for the chart, runtime if it is parametrised by the question.

SUPERSEDES the S65 "no storage -- fresh upload every session" lock, reversed by
Sulabh (S147) for multi-user rollout. The cache is LOCAL and the directory is
gitignored -- real birth data is never committed.

KEY: a hash of (name, place, dob, tob, birth-time-exact) -> a short, filename-
safe id that leaks no PII in the path. The readable identity is kept INSIDE the
file for browsability. One file per distinct birth combination, as intended.

SCHEMA-VERSIONED: a file written under an older SCHEMA_VERSION is ignored and
rebuilt, so growing the static library never silently serves a stale, thin set.

This is a LEAF module (stdlib only) -- the swisseph-heavy assembly is INJECTED
as a `builder` callable, so the cache logic stays pure and testable and this
module never imports a calculator.

Python 3.11.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
from typing import Callable

logger = logging.getLogger(__name__)

__all__ = ["SCHEMA_VERSION", "DEFAULT_CACHE_DIR", "chart_cache_key",
           "chart_identity_key", "load_or_build", "READING_VERSION",
           "load_nature_reading", "store_nature_reading"]

# Bump whenever build_static_facts changes which fact classes it produces, so
# every pre-existing cached file is treated as stale and rebuilt on next use.
#   v1 -> v2 (S147): added "lucky_unlucky" fact class.
#   v2 -> v3 (S152): added "friendship" fact class (pancha-dha maitri).
#   v3 -> v4 (S152): added "yogini" fact class (Yogini Mahadasha).
#   v4 -> v5 (S157): REMOVED "varshaphal" -- it is a DATED fact, composed at
#       answer time (pipeline.answer_question), not part of this chart-FIXED
#       block; a pre-existing v4 file carrying it is rebuilt without it.
#   v5 -> v6 (S165): added "maraka" fact class (longevity / death-inflicting
#       lords + their dasa/antardasa risk windows), produced in build_chart_facts
#       and thus carried in the static block; a v5 file lacks it, so rebuild.
#   v6 -> v7 (S170): added "lal_kitab" fact class (Lal Kitab ancestral-debt
#       detection), composed in build_static_facts; a v6 file lacks it, rebuild.
#   v7 -> v8 (S170): WIDENED "lal_kitab" with dignities/states/father_debt
#       (Stage 1). A v7 file carries only the Stage-0 shape (debts,
#       father_debt_indicator, errors); served stale it would render computed-
#       looking negatives (dignity "none", "Pious: no") that were never derived
#       for that chart -- the render treats a missing key as a complete check.
#       Bump forces a rebuild so the full Stage-1 blob is present.
#   v8 -> v9 (S186): WIDENED "shadbala" with Ishta/Kashta Phala (ishta_phala,
#       kashta_phala, net) per planet -- the benefic/malefic QUALITY the timing
#       ranker reads to tag a window gainful/strained. A v8 file lacks `net`, so
#       the quality tag would silently never appear; bump forces a rebuild so the
#       tag is present. (The ranking's capacity weighting uses `ratio`, already in
#       v8, so that half works on a stale file; only the quality tag needs this.)
#   v9 -> v10 (A1): ADDED the "bhava_bala" fact class (six-fold HOUSE strength,
#       composed by agent.astro.bhava_bala_facts). A v9 file lacks the key, so
#       the House-strength section would silently never render; bump forces a
#       rebuild so the new block is present.
#   v10 -> v11 (A4a): ADDED the "special_lagnas" fact class (Sree + Indu wealth
#       points, composed by agent.astro.special_lagna_facts). A v10 file lacks
#       the key; bump forces a rebuild so the wealth-points section is present.
#   v11 -> v12 (S201): BUILT the Lal Kitab blind-chart ENMITY branch (def 27) --
#       states.is_blind now also fires on a mutual-enemy "blind combination" in
#       H10 (book's p.208 list) and its blind dict gained enemy_pairs_in_h10 /
#       enmity_branch_checked:True. A v11 file cached `blind` from the
#       debilitated-only branch, so a chart blind by enmity would read stale
#       False; bump forces a rebuild so the enmity branch is applied.
SCHEMA_VERSION = 12

# MUST be listed in .gitignore -- real birth data is never committed.
DEFAULT_CACHE_DIR = os.path.join("data", "fact_cache")


def chart_cache_key(name, place, dob, tob, *, exact: bool) -> str:
    """Filename-safe identity hash for a birth combination.

    Normalises name/place casing + whitespace and folds in the birth-time
    confidence (Exact vs Approximate changes the fact set -- KP inclusion,
    S145), so an Approximate and an Exact run of the same details never collide.
    """
    norm = "|".join([
        str(name or "").strip().lower(),
        str(place or "").strip().lower(),
        str(dob or "").strip(),
        str(tob or "").strip(),
        "exact" if exact else "approx",
    ])
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def chart_identity_key(jd_ut, asc_lon_sidereal, *, exact: bool) -> str:
    """Filename-safe identity hash from the chart's OWN computed identity.

    Used at answer time, where the birth-entry form fields are no longer in
    scope (a fresh Streamlit rerun) but the chart is. jd_ut fixes the exact UTC
    moment and asc_lon_sidereal the ascendant (which depends on both time and
    place), so the pair is a sound chart identity -- equivalent to "date-time +
    place" without needing the name (astrologically irrelevant, and PII). Folds
    in the birth-time confidence so Exact and Approximate never collide.

    Returns "" when the identity is unavailable (missing meta) -- the caller
    then skips caching and builds in memory.
    """
    try:
        norm = "|".join([
            f"{float(jd_ut):.6f}",
            f"{float(asc_lon_sidereal):.4f}",
            "exact" if exact else "approx",
        ])
    except (TypeError, ValueError):
        return ""
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def _decode_int_keys(obj):
    """Recursively restore int dict keys that JSON coerced to strings.

    JSON object keys are always strings, so a dict keyed by house number
    (1-12) round-trips as {"1": ..}. Readers expect int keys; before this,
    six call sites hand-patched the ambiguity with `.get(h) or .get(str(h))`
    and one (pipeline._fact_block, sav_by_house) did not -- a cache HIT fed it
    string keys and it KeyError'd (S150). Fixing it once here, at the load
    boundary, makes keys consistently int store-wide so a cache hit is
    key-identical to a fresh build.

    Rule: a dict ALL of whose keys are digit strings has its keys coerced to
    int; a mixed or non-digit-keyed dict (e.g. planet-name keys) is untouched.
    Applied only to cached data on read.

    Tuning note (THRESHOLD DISCIPLINE): digit-keys-only by design. A future
    fact class that legitimately wants string-digit keys (e.g. year labels)
    would be coerced -- none exists today, and every reader already assumes
    int-or-str keys. Revisit the rule if such a fact class is introduced.
    """
    if isinstance(obj, dict):
        keys = list(obj.keys())
        all_digit = bool(keys) and all(
            isinstance(k, str) and k.lstrip("-").isdigit() for k in keys)
        if all_digit:
            return {int(k): _decode_int_keys(v) for k, v in obj.items()}
        return {k: _decode_int_keys(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_decode_int_keys(v) for v in obj]
    return obj


def load_or_build(
    key: str,
    builder: Callable[[], dict],
    *,
    cache_dir: str = DEFAULT_CACHE_DIR,
    identity: dict | None = None,
) -> dict:
    """Return the static fact store for `key`.

    Loads a schema-current cached file if present; otherwise calls `builder()`
    (a no-arg callable returning the fact dict), persists it, and returns it.

    NEVER raises for a cache I/O or schema problem -- a bad or unreadable cache
    falls back to building in memory, so a cache fault can never block an answer.
    The write is atomic (tmp + os.replace) so a crash mid-write cannot leave a
    half-written file that later reads as valid.

    Args:
        key: chart_cache_key(...) output.
        builder: produces the static fact dict (JSON-serialisable). Called only
            on a miss or a schema mismatch.
        cache_dir: where files live (gitignored).
        identity: readable {name, place, dob, tob, exact} stored in the file for
            browsing; never used for lookup.
    """
    if not key:
        return builder()  # no identity -> cannot cache; build in memory
    path = os.path.join(cache_dir, f"{key}.json")
    try:
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                blob = json.load(f)
            if isinstance(blob, dict) and blob.get("schema_version") == SCHEMA_VERSION:
                return _decode_int_keys(blob.get("facts") or {})
            logger.info("fact_store: schema/shape mismatch for %s -> rebuilding", key)
    except Exception as exc:  # noqa: BLE001 -- a bad cache read must never block an answer
        logger.warning("fact_store: cache read failed (%s) -> rebuilding", exc)

    facts = builder()
    blob = {
        "schema_version": SCHEMA_VERSION,
        "key": key,
        "identity": identity or {},
        "facts": facts,
    }
    try:
        os.makedirs(cache_dir, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(blob, f, ensure_ascii=False)
        os.replace(tmp, path)  # atomic publish
    except Exception as exc:  # noqa: BLE001 -- persistence is best-effort
        logger.warning("fact_store: cache write failed (%s)", exc)
    return facts


# ---- cached LLM nature reading (S180) -------------------------------------
# Bump to regenerate every cached reading (e.g. after a prompt change).
# 2 (S196): NATURE_SYSTEM gained the balance rule -> old all-positive cached
# readings are now stale and recompute balanced on next view.
# 3 (S196): temperament now fed as an honest two-sided gana gloss (so the
# intensity/temper edge surfaces faithfully) -> invalidate v2 readings too.
# 4 (S196): core character set now fed (dignity, aspects on Lagna/Moon,
# planets-in-1st, Shadbala strongest/weakest) -> invalidate v3 readings too.
# 5 (S196): three-lever anti-generic rebuild (concrete scenes + yoni/Mahapurusha/
# Atmakaraka signals + a Strengths section) -> invalidate v4 readings too.
# 6 (S196): LLM 'In a line' hook added (deterministic summary demoted to fallback)
# -> cached readings need the hook section; invalidate v5 too.
READING_VERSION = 6


def _reading_path(key: str, cache_dir: str, gender: str | None = None) -> str:
    # The reading depends on the native's stated gender, so the gender is part of
    # the FILENAME: <chart_id>.<gender>.nature.json. chart_id itself is untouched.
    g = "".join(c for c in (gender or "").lower() if c.isalnum())
    return os.path.join(cache_dir, f"{key}.{g}.nature.json" if g
                        else f"{key}.nature.json")


def load_nature_reading(key: str, *, cache_dir: str | None = None,
                        gender: str | None = None):
    """Return the cached NAME-FREE reading sections for `key`, or None.

    A reading stored under a different READING_VERSION is ignored (stale).
    Stored in its own file beside the chart facts so a fact SCHEMA_VERSION bump
    never discards it. Never raises."""
    if not key:
        return None
    cache_dir = cache_dir or DEFAULT_CACHE_DIR
    try:
        path = _reading_path(key, cache_dir, gender)
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as f:
            blob = json.load(f)
        if (isinstance(blob, dict) and blob.get("reading_version") == READING_VERSION
                and isinstance(blob.get("sections"), list) and blob["sections"]):
            return blob["sections"]
    except Exception as exc:  # noqa: BLE001 -- a bad cache read must never block
        logger.warning("fact_store: nature reading read failed (%s)", exc)
    return None


def store_nature_reading(key: str, sections: list, *,
                         cache_dir: str | None = None,
                         gender: str | None = None) -> bool:
    """Persist name-free reading sections [{title, body}]. Best-effort; returns ok."""
    if not key or not sections:
        return False
    cache_dir = cache_dir or DEFAULT_CACHE_DIR
    try:
        os.makedirs(cache_dir, exist_ok=True)
        path = _reading_path(key, cache_dir, gender)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"reading_version": READING_VERSION, "key": key,
                       "gender": gender or None, "sections": sections}, f, ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except Exception as exc:  # noqa: BLE001 -- persistence is best-effort
        logger.warning("fact_store: nature reading write failed (%s)", exc)
        return False
