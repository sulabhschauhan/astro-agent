"""
tests/interpretive/test_palm_reading_rules_engine.py
Covers the feature-flagged DETERMINISTIC rule-engine path added to
palm_reading.prepare_palm_reading() -- the flag itself, the OFF-path
no-op guarantee, the wired ON path, and its fail-closed boundary.

Lives in its OWN file rather than in test_palm_reading.py (1970 lines,
already carrying a "monolith split" carry-forward in CLAUDE.md): the
shared fakes are imported from that module rather than re-rolled, so
there is exactly one _FakeSearch/_FakeClient definition in the suite.

NO live LLM call anywhere here: observation_extractor's single call is
answered by the same `client` seam fake test_palm_reading.py already
uses for Stage 1/Stage 2.

CONFOUND, stated up front because it shapes the test below it names:
whenever a rule is genuinely unverified, palm_rules_table.match() skips it
outright, so "the rule did not fire" would be true for TWO independent
reasons (unverified AND missing token) and asserting only the pipeline
outcome would prove nothing about tokens specifically.
test_l001_does_not_fire_without_narrow_token_verified_confound_removed
isolates the token reason with a SYNTHETIC unverified rule built entirely
in-test (not tied to any production rule_id or file) -- so this test's
validity never depends on which production rules happen to be verified on
any given day. (Earlier version of this test pinned the real L_001's
verified flag directly; that anchor went stale the day L_001 was marked
verified=true -- data/palm_rules/palm_rules_life_line_v1.json, 2026-08-04 --
while the test's actual intent, proving match() enforces the token
independent of the verified flag, was never invalidated. Rebuilt on a
synthetic fixture so a future verified-flag edit can never re-break it.)
"""

from __future__ import annotations

import copy
import dataclasses
import json
from pathlib import Path

import pytest

from agent.interpretive import claim_extraction, palm_reading
from agent.interpretive import observation_extractor, palm_rules_table
from agent.interpretive.palm_reading import generate_palm_reading
from agent.prompt_builder import DISCLAIMER
from tests.interpretive.test_palm_reading import (
    _CLEAN_STUB_TEXT,
    _FakeClient,
    _FakeSearch,
    _chunk,
    _single_feature_client,
)


# ─── S177: pin this module to the ChromaDB retrieval revert path ────────────
# These tests mock `search` and run the pipeline; the S177 default is now
# deterministic tagged selection (no search() call). Force the preserved
# flag-off revert path so the mocked-search contract holds. See
# tests/interpretive/test_palm_deterministic_retrieval.py for the new default.
@pytest.fixture(autouse=True)
def _s177_pin_chromadb_retrieval_path(monkeypatch):
    monkeypatch.setenv("ASTRO_PALM_DETERMINISTIC", "0")


# ─── Fixtures: the captured LEFT life-line prose ────────────────────────
#
# Shape and wording taken from the real dogfood LIFE LINE field
# (diagnostics/dogfood_capture.md's own phrasing, the same
# "no breaks, chains, forks, or islands visible" clause CLAUDE.md's F-B
# entry quotes verbatim). Deliberately NOT absence-phrased overall, so
# _is_absence leaves it alone and retrieval/the gate behave normally.
_CAPTURED_LEFT_LIFE_LINE = (
    "LIFE LINE: Present, deep, and long, curving around the base of the "
    "thumb. No breaks, chains, forks, or islands visible."
)


def _observation_response(observations: dict, unmapped: dict | None = None) -> str:
    """observation_extractor's contracted response shape. `unmapped` is
    the SECOND half of that contract (qualities the model saw but could
    not tokenize) -- omitted entirely when None, which the extractor
    tolerates by design (its docstring point 7)."""
    body: dict = {"observations": observations}
    if unmapped is not None:
        body["unmapped"] = unmapped
    return json.dumps(body)


def _engine_diag(result) -> dict:
    """The engine block as it reaches PalmReadingResult -- proves the
    diagnostics actually survive the prep -> complete hand-off rather
    than only existing on the prep."""
    return result.stage1_feature_diagnostics["_rules_engine"]


def _record_diag(result) -> dict:
    """The full ObservationRecord projection, as it reaches
    PalmReadingResult (same channel as suppression_log)."""
    return _engine_diag(result)["observation_record"]


@pytest.fixture
def rules_engine_on(monkeypatch):
    monkeypatch.setattr(palm_reading, "_DETERMINISTIC_RULES_ENABLED", True)


@pytest.fixture
def no_llm_extraction(monkeypatch):
    """Hard proof that the ON path never reaches the LLM extractor: the
    real extract_claims is replaced by a detonator, so any fallback --
    silent or otherwise -- fails the test loudly."""
    def _explode(*args, **kwargs):
        raise AssertionError(
            "claim_extraction.extract_claims must not be called on the "
            "deterministic path"
        )

    monkeypatch.setattr(claim_extraction, "extract_claims", _explode)


# ─── The flag itself ────────────────────────────────────────────────────


def test_flag_defaults_off():
    """Pins the SHIPPED value. A flag that silently ships ON is the whole
    risk this branch was gated to avoid."""
    assert palm_reading._DETERMINISTIC_RULES_ENABLED is False
    assert palm_reading._deterministic_rules_enabled() is False


def test_env_override_turns_flag_on_without_code_edit(monkeypatch):
    monkeypatch.setenv("PALM_RULES_ENGINE", "1")
    assert palm_reading._deterministic_rules_enabled() is True


@pytest.mark.parametrize("value", ["0", "true", "", "yes"])
def test_env_override_only_literal_1_enables(monkeypatch, value):
    """Boundary: any value other than the literal "1" leaves the flag
    alone -- same `== "1"` comparison _DOGFOOD_CAPTURE already uses."""
    monkeypatch.setenv("PALM_RULES_ENGINE", value)
    assert palm_reading._deterministic_rules_enabled() is False


def test_module_constant_honored_when_env_unset(monkeypatch):
    monkeypatch.delenv("PALM_RULES_ENGINE", raising=False)
    monkeypatch.setattr(palm_reading, "_DETERMINISTIC_RULES_ENABLED", True)
    assert palm_reading._deterministic_rules_enabled() is True


# ─── Flag OFF: zero behavioural change ──────────────────────────────────


def test_flag_off_full_pipeline_never_touches_the_rule_engine(monkeypatch):
    """The OFF-path no-op proof. `_prepare_claims_from_rules` is replaced
    by a detonator; a standard full-pipeline run must complete normally,
    which it can only do by never entering the branch.

    (The suite-wide proof is stronger and is the one that actually
    matters: all 195 pre-existing tests in tests/interpretive/ pass
    unchanged with the flag defaulted OFF.)"""
    def _explode(*args, **kwargs):
        raise AssertionError("rule engine must not run with the flag OFF")

    monkeypatch.setattr(palm_reading, "_prepare_claims_from_rules", _explode)

    chunk = _chunk()
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([chunk]))
    client = _single_feature_client("life line", chunk, _CLEAN_STUB_TEXT)

    result = generate_palm_reading(
        palm_left="LIFE LINE: A long, unbroken life line.", palm_right=None, client=client
    )

    assert result.validation.passed is True
    assert "_rules_engine" not in result.stage1_feature_diagnostics
    assert result.claims  # LLM Stage 1 produced the claims, as before


# ─── Flag ON: the captured life-line prose (the honest-stricter case) ───


def test_l001_does_not_fire_on_captured_life_line_prose(rules_engine_on, no_llm_extraction, monkeypatch):
    """INTENDED CONTRAST, wired end to end: the live LLM path reads this
    same field as "long, narrow, deep" and lets L_001's ideal-life-line
    claim through. The engine only ever sees tokens the prose actually
    states -- "narrow" is nowhere in it -- so L_001's third antecedent is
    unsatisfied and the rule stays silent. The engine is honestly
    STRICTER than the live path here, and the user gets a decline rather
    than an unearned promise of vitality."""
    chunk = _chunk()
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([chunk]))

    # The extractor emits only what the prose states: long + deep.
    client = _FakeClient(responses=[(
        _observation_response({
            "Line of Life": {
                "Length": {"value": "long"},
                "Depth": {"value": "deep"},
            }
        }),
        None,
    )])

    result = generate_palm_reading(
        palm_left=_CAPTURED_LEFT_LIFE_LINE, palm_right=None, client=client
    )

    diag = _engine_diag(result)
    assert diag["failed"] is False
    observed = diag["observation"]["Line of Life"]
    assert observed == {"Length": "long", "Depth": "deep"}
    assert "Width" not in observed  # the missing token, stated explicitly
    assert "L_001" not in diag["fired_rule_ids"]
    assert diag["fired_rule_ids"] == []

    # Honest decline, not silence, and no claim invented to fill the gap.
    assert result.claims == ()
    assert "life line" in result.reading_text
    assert result.reading_text.endswith(DISCLAIMER)

    # Exactly one LLM call on this whole run: the observation extractor.
    # Stage 2 is never called because the inventory is empty.
    assert len(client.completions.calls) == 1


def _make_synthetic_unverified_rule() -> palm_rules_table.PalmRule:
    """Test-only fixture, never persisted to any rule file and never
    loaded via load_rule_set() -- rule_id is deliberately NOT a real
    production id, so this test's validity can never depend on which
    production rules happen to be verified on any given day (see the
    module docstring's CONFOUND note). Same 3-antecedent shape as the
    real L_001 (Length=long, Width=narrow, Depth=deep) purely because
    that shape is what this test needs to exercise -- not because it is
    meant to represent L_001 specifically."""
    antecedents = (
        palm_rules_table.Antecedent(
            feature="Line of Life", attribute="Length", value="long",
            condition_type="standard", comparator=None, comparator_feature=None,
        ),
        palm_rules_table.Antecedent(
            feature="Line of Life", attribute="Width", value="narrow",
            condition_type="standard", comparator=None, comparator_feature=None,
        ),
        palm_rules_table.Antecedent(
            feature="Line of Life", attribute="Depth", value="deep",
            condition_type="standard", comparator=None, comparator_feature=None,
        ),
    )
    return palm_rules_table.PalmRule(
        rule_id="L_SYNTH_UNVERIFIED_TEST",
        source_page=0,
        topic_group="test_synthetic",
        is_compound=True,
        antecedents=antecedents,
        claim="synthetic test fixture -- never voiced, never loaded from a rule file",
        source_quote="synthetic test fixture -- not real classical text",
        verified=False,
        verifier=None,
        verified_date=None,
        source_fidelity=None,
        schema_flags=(),
        baseline=False,
    )


def test_l001_does_not_fire_without_narrow_token_verified_confound_removed():
    """De-confounded companion to the test above, at engine level.

    Uses a SYNTHETIC unverified rule (see module docstring CONFOUND note
    and _make_synthetic_unverified_rule) rather than the real L_001, so
    this test can never go stale again when a production rule's verified
    flag changes. This test force-verifies a COPY of the synthetic rule
    (dataclasses.replace, the synthetic fixture itself is untouched) and
    runs match, so the only remaining reason it cannot fire is the absent
    "narrow" Width token. Control arm included: adding Width=narrow to the
    same observation DOES fire the force-verified rule, which is what
    proves the negative arm is about the token and nothing else."""
    synthetic_rule = _make_synthetic_unverified_rule()
    assert synthetic_rule.verified is False  # the confound, by construction
    verified_rule = dataclasses.replace(synthetic_rule, verified=True)

    required = {(a.attribute, a.value) for a in verified_rule.antecedents}
    assert ("Width", "narrow") in required

    observed = {"Line of Life": {"Length": "long", "Depth": "deep"}}
    magnitudes: dict = {}
    assert palm_rules_table.match(observed, magnitudes, [verified_rule]) == []

    with_narrow = {"Line of Life": {"Length": "long", "Depth": "deep", "Width": "narrow"}}
    fired = palm_rules_table.match(with_narrow, magnitudes, [verified_rule])
    assert [r.rule_id for r in fired] == ["L_SYNTH_UNVERIFIED_TEST"]


# ─── Flag ON: hardest case -- prose yields zero valid tokens ────────────


def test_zero_valid_tokens_declines_honestly_without_raising(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """HARDEST CASE: the extractor emits something, but nothing in it
    survives the closed-vocabulary gate ("shimmery" is absent from the
    full 214-value registry pool -- observation_extractor's own test
    fixture uses the same token for the same reason).

    Required outcome: an honest no-claim result. No exception, no
    fabricated claim, no fallback to the LLM extraction path, and no
    Stage-2 call to compose prose out of nothing."""
    chunk = _chunk()
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([chunk]))

    client = _FakeClient(responses=[(
        _observation_response({
            "Line of Life": {"Depth": {"value": "shimmery"}}
        }),
        None,
    )])

    result = generate_palm_reading(
        palm_left=_CAPTURED_LEFT_LIFE_LINE, palm_right=None, client=client
    )

    diag = _engine_diag(result)
    assert diag["failed"] is False
    assert diag["observation"] == {}
    # MEASURED, worth knowing: the token is dropped by the EXTRACTOR's own
    # closed-vocabulary filter, one layer above to_tokens, so the payload
    # handed to to_tokens is already {} and magnitudes["_dropped"] comes
    # back empty. Two independent gates reject it and the "dropped_tokens"
    # diagnostic only ever records the second one -- so an empty
    # dropped_tokens is NOT evidence that nothing was rejected on this run.
    assert diag["dropped_tokens"] == []
    assert diag["fired_rule_ids"] == []
    assert diag["surviving_rule_ids"] == []
    # ... and the rejected token is now TRACEABLE rather than gone: the
    # extractor folds its own out-of-vocabulary rejects into unmapped
    # (its docstring point 2), and that survives to the result.
    assert _record_diag(result)["features"]["Line of Life"]["unmapped"] == [
        {"quality": "shimmery", "attribute_guess": "Depth"}
    ]

    assert result.claims == ()
    assert result.reading_text_tagged == ""
    assert "life line" in result.reading_text
    assert result.reading_text.endswith(DISCLAIMER)
    # One call total (the extractor). Stage 2 never fires on an empty
    # inventory -- the no_llm_extraction fixture covers the other half.
    assert len(client.completions.calls) == 1


def test_no_mappable_features_makes_zero_llm_calls_at_all(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """Boundary below the case above: "fingers" has no ontology
    counterpart at all, so the extractor short-circuits to {} without
    calling the LLM even once. Still a non-raising honest decline."""
    chunk = _chunk()
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([chunk]))
    client = _FakeClient(exception=AssertionError("no LLM call expected"))

    result = generate_palm_reading(
        palm_left="FINGERS: Long and smooth, with slightly knotty joints.",
        palm_right=None,
        client=client,
    )

    assert client.completions.calls == []
    assert result.claims == ()
    assert _engine_diag(result)["failed"] is False
    assert result.reading_text.endswith(DISCLAIMER)

    # Not a silent nothing: the prose IS captured, under the category that
    # says WHY it never became a token -- no ontology counterpart at all,
    # so it was never sent to the LLM (distinct from dropped_disabled).
    record = _record_diag(result)
    assert record["features"] == {}
    assert record["dropped_disabled"] == []
    assert [u["prose_feature"] for u in record["unmappable_prose_features"]] == ["fingers"]
    assert "knotty" in record["unmappable_prose_features"][0]["raw_prose"]


# ─── Flag ON: a rule that actually fires ────────────────────────────────


def _head_line_chunk() -> dict:
    """A retrieved chunk whose text actually supports the head line.

    NOT incidental: the retrieval support gate still runs on the
    deterministic path and still drives `unsupported_features`, which
    drives `_check_banned_feature_mentions`. A run whose rules fire for a
    feature the GATE would otherwise call unsupported is now jurisdiction-
    excluded from both gate tuples instead -- see
    test_gate_jurisdiction_fix_head_line_no_longer_fails_display_check
    (formerly test_gate_unsupported_feature_with_fired_rules_fails_
    display_check, before the support-gate jurisdiction fix)."""
    return _chunk(
        text="The line of head, when short, indicates a material nature.",
        page_ref=147,
    )


def _short_head_line_client(voice_text: str) -> _FakeClient:
    """Head line Length=short fires H_005 and H_006 (both single-
    antecedent, same topic_group, equal set size -> benign siblings, both
    survive) -> claims C1 and C2."""
    return _FakeClient(responses=[
        (_observation_response({"Line of Head": {"Length": {"value": "short"}}}), None),
        (voice_text, None),
    ])


def test_fired_rules_become_claims_and_reach_stage_two(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_head_line_chunk()]))
    voice_text = (
        "This is a hand that meets the practical world squarely, with a "
        "steady, grounded confidence that shows in everything it "
        "undertakes.[FLOW] "
        "A thoroughly material nature, lacking imaginative faculties.[C1] "
        "It foreshadows a nature little given to mental strain.[C2]"
    )
    client = _short_head_line_client(voice_text)

    result = generate_palm_reading(
        palm_left="HEAD LINE: Short and clearly marked.", palm_right=None, client=client
    )

    diag = _engine_diag(result)
    assert diag["fired_rule_ids"] == ["H_005", "H_006"]
    assert diag["surviving_rule_ids"] == ["H_005", "H_006"]
    assert [c.claim_id for c in result.claims] == ["C1", "C2"]
    # CHANGED BY S119 STEP 2. Was:
    #   assert all(c.chunk_id.startswith("cheiroslanguageo00chei_1_p147")
    #              for c in result.claims)
    # That assertion pinned the re-derived-chunk citation this step
    # removes. H_005/H_006 both cite p147 in the RULE FILE; the old
    # assertion happened to agree because resolve_chunk_id landed on a
    # p147 chunk -- it was pinning the mechanism, not the provenance.
    # The provenance itself is now asserted directly, off the rule.
    assert all(c.chunk_id is None for c in result.claims)
    assert [c.citation_ref for c in result.claims] == [
        "rule:H_005@p147", "rule:H_006@p147",
    ]
    assert result.validation.passed is True
    assert len(client.completions.calls) == 2  # extractor + one voice call


def test_source_quote_stays_out_of_the_voicer_prompt(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """No new source_quote leakage: the 19th-century book prose that
    justifies each rule must reach diagnostics["citations"] and NOTHING
    that goes into the Stage-2 prompt. Checked against the real quote
    text of the rules that actually fired, not a proxy."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_head_line_chunk()]))
    client = _short_head_line_client(
        "A thoroughly material nature, lacking imaginative faculties.[C1] "
        "It foreshadows a nature little given to mental strain.[C2]"
    )

    result = generate_palm_reading(
        palm_left="HEAD LINE: Short and clearly marked.", palm_right=None, client=client
    )

    citations = _engine_diag(result)["citations"]
    assert {c["rule_id"] for c in citations.values()} == {"H_005", "H_006"}
    quotes = [c["source_quote"] for c in citations.values()]
    assert all(q.strip() for q in quotes)

    voice_call = client.completions.calls[1]
    voice_prompt = json.dumps(voice_call["messages"])
    for quote in quotes:
        assert quote not in voice_prompt
    # REWORDED at S119 Step 2 (flagged in Step 1's report). The old
    # comment read "the Claim objects themselves carry no quote-bearing
    # field", which stopped being true in spirit once a rule claim's
    # CitationByRule started carrying its own source_quote. The dataclass
    # FIELD set is genuinely unchanged (the citation is not a field), and
    # that is still worth pinning -- but the property that actually
    # matters is CONTAINMENT: no voicer-facing attribute exposes the
    # quote, so claim_voicing's prompt cannot see it. Both are asserted
    # here, the containment one directly rather than by proxy.
    assert not hasattr(result.claims[0], "source_quote")
    assert {f.name for f in dataclasses.fields(result.claims[0])} == {
        "claim_id", "feature", "chunk_id", "claim_text", "valence",
        "condition_text", "observation_basis", "excluded_from_voice",
        "exclusion_reason",
    }
    # CONTAINMENT, asserted directly: the quote IS reachable off the
    # claim's citation (that is the point of Step 2) and is absent from
    # every field claim_voicing reads.
    for claim in result.claims:
        assert claim.citation.source_quote.strip()
        for voicer_field in ("claim_id", "claim_text", "valence", "observation_basis"):
            assert claim.citation.source_quote not in str(getattr(claim, voicer_field))


def test_gate_jurisdiction_fix_head_line_no_longer_fails_display_check(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """GENERALITY (was: CHARACTERIZATION of the structural tension this
    test used to pin -- test_gate_unsupported_feature_with_fired_rules_
    fails_display_check, renamed here now that the tension is resolved).
    Deliberately a NON-mount feature (head line): the jurisdiction fix
    was designed against the general "rule-sourced feature is outside
    the retrieval gate's authority" decision, not a mount-only patch --
    this is the anti-mount-patch proof the ratified decision required.

    Setup unchanged from the original characterization: retrieval returns
    only unrelated life-line text, so the gate would otherwise call "head
    line" UNSUPPORTED, while the rule engine -- grounded on the rule
    table, not this run's retrieval -- fires H_005/H_006 for it anyway.

    Post-fix: a feature with a SURVIVING rule claim is removed from BOTH
    gate tuples (self-grounded by its own rule citation, needs no
    retrieval chunk to voice) -- so "head line" is in NEITHER supported_
    features nor unsupported_features, `_check_banned_feature_mentions`
    no longer fires on it, it is not added to the decline block, and the
    reading passes clean."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))  # life-line text
    client = _short_head_line_client(
        "Your head line speaks of a thoroughly material nature, lacking "
        "imaginative faculties.[C1] "
        "It foreshadows a nature little given to mental strain.[C2]"
    )

    result = generate_palm_reading(
        palm_left="HEAD LINE: Short and clearly marked.", palm_right=None, client=client
    )

    assert _engine_diag(result)["fired_rule_ids"] == ["H_005", "H_006"]
    assert "head line" not in result.unsupported_features
    assert "head line" not in result.supported_features
    assert result.validation.passed is True
    assert not any("unsupported feature mentioned: head line" in f for f in result.validation.failures)
    # decline block is Python-owned and only ever names a feature selected
    # into decline_features (_compute_decline_features) -- head line is in
    # neither gate tuple, so it can never be selected. Called directly
    # (not string-matched against reading_text) because the voiced claim
    # text legitimately contains "head line" itself, which would make a
    # substring check against the whole reading meaningless.
    decline_features = palm_reading._compute_decline_features(
        result.supported_features, result.unsupported_features, (), result.claims,
    )
    assert "head line" not in decline_features


def test_rule_sourced_feature_with_real_retrieval_support_removed_from_both_tuples(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """MIXED FEATURE: head line has BOTH a surviving rule claim (H_005/
    H_006) AND genuine retrieval support this time (the search fixture
    returns a real head-line-supporting chunk, unlike the collision test
    above, which used unrelated life-line text). Per the ratified
    decision this is NOT "rule beats retrieval in a conflict" -- rule-
    sourced jurisdiction wins outright, so the feature is removed from
    BOTH tuples, never left sitting in supported_features. Confirms the
    fix is symmetric, not merely a rescue for the unsupported case."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_head_line_chunk()]))
    client = _short_head_line_client(
        "This is a hand that meets the practical world squarely, with a "
        "steady, grounded confidence.[FLOW] "
        "A thoroughly material nature, lacking imaginative faculties.[C1] "
        "It foreshadows a nature little given to mental strain.[C2]"
    )

    result = generate_palm_reading(
        palm_left="HEAD LINE: Short and clearly marked.", palm_right=None, client=client
    )

    assert _engine_diag(result)["surviving_rule_ids"] == ["H_005", "H_006"]
    assert "head line" not in result.supported_features
    assert "head line" not in result.unsupported_features
    assert result.validation.passed is True


def test_m023_mars_mount_collision_deterministic_reconstruction(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """THE ORIGINAL TRIGGER, reconstructed deterministically (no live
    call): S117 Step 6 surfaced this exact collision live on the Mount of
    Mars (M_023 fires from a DEVELOPMENT line while retrieval genuinely
    finds nothing for it, since the fixed _FakeSearch chunk here is
    unrelated life-line text). Same structural shape as the head-line
    collision test above, reproduced against the concrete mount feature
    the jurisdiction fix exists to serve. Development is captured by
    extract_mount_development's own deterministic string parse (not the
    LLM), so the observation_extractor stub can return zero observations
    -- nothing about Mars needs to come through the LLM call at all."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))  # life-line text
    client = _FakeClient(responses=[
        # "Upper Mount of Mars" gets substantive (non-trivial) MOUNTS
        # prose below (needed for retrieval), so the extractor's own
        # omitted-feature retry requires SOME extraction result for it --
        # an "unmapped" entry satisfies that in one call without giving
        # it any token (Development, the attribute that actually drives
        # M_023, is merged in deterministically AFTER this call, per
        # prepare_palm_reading's own P/Development merge-after-to_tokens
        # comment -- nothing about Mars needs to come through the LLM).
        (_observation_response(
            {},
            unmapped={"Upper Mount of Mars": [{"quality": "prominent and well-formed", "attribute_guess": None}]},
        ), None),
        (
            # [FLOW] sentence reused verbatim from
            # test_fired_rules_become_claims_and_reach_stage_two -- already
            # proven clean of every display check (no feature-noun leak).
            "This is a hand that meets the practical world squarely, with a "
            "steady, grounded confidence that shows in everything it "
            "undertakes.[FLOW] "
            "The Mount of Mars gives active courage and the martial "
            "spirit.[C1]",
            None,
        ),
    ])

    result = generate_palm_reading(
        palm_left=(
            # Lower Mount of Mars gets its own absence-phrased clause,
            # comma-separated so _extract_needle_clause isolates it from
            # Upper's clause -- otherwise BOTH share the single "mars"
            # support-gate needle (accepted imprecision, documented at
            # M_021's schema_flags) and Lower would land in the raw
            # unsupported set too, tripping a banned-mention failure on
            # "mars" that has nothing to do with the jurisdiction fix
            # under test. Genuinely absent Lower is honest here (no
            # DEVELOPMENT line for it, no rule authored to fire on it in
            # this test) and keeps the test isolated to M_023 alone.
            "MOUNTS: Upper Mount of Mars appears prominent and well-formed, "
            "Lower Mount of Mars not clearly visible.\n"
            "DEVELOPMENT (Upper Mount of Mars): present\n"
        ),
        palm_right=None,
        client=client,
    )

    assert _engine_diag(result)["fired_rule_ids"] == ["M_023"]
    assert _engine_diag(result)["surviving_rule_ids"] == ["M_023"]
    assert {c.feature for c in result.claims} == {"mount of mars positive"}
    assert "mount of mars positive" not in result.unsupported_features
    assert "mount of mars positive" not in result.supported_features
    assert result.validation.passed is True
    assert not any("mars" in f for f in result.validation.failures)
    decline_features = palm_reading._compute_decline_features(
        result.supported_features, result.unsupported_features, (), result.claims,
    )
    assert "mount of mars positive" not in decline_features


def test_jurisdiction_narrowing_leaves_unclaimed_and_absence_features_untouched(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """NO REGRESSION + genuine-negative-absence preserved, in one prep-
    level pass across three features:
      - "head line" fires H_005/H_006 -> jurisdiction-excluded from BOTH
        tuples (same collision shape as the tests above).
      - "fate line" has real (non-absence) raw text but no rule claim and
        no retrieval support -> STILL unsupported, exactly as before the
        fix -- the gate's per-retrieval-feature scoring for a feature
        with no surviving rule claim is untouched.
      - "heart line" is ALL-absence raw text ("Not clearly visible.", one
        of the Tier-1 generic _ABSENCE_PHRASES, feature-noun-agnostic by
        design) and fires no rule -> was already in NEITHER tuple via
        _is_genuine_negative_absence BEFORE this fix exists; confirms the
        new narrowing step (which only ever REMOVES features already
        present in a tuple) cannot disturb a feature that was never in
        either tuple to begin with.
    Uses prepare_palm_reading directly (not generate_palm_reading) since
    this is purely about the gate tuples, no Stage-2 voicing needed."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))  # life-line text
    client = _FakeClient(responses=[
        # "Line of Fate" gets substantive (non-trivial) prose below, so
        # the extractor's own omitted-feature retry requires SOME
        # extraction result for it -- an "unmapped" entry (not a fired
        # token, so no fate-line rule risks firing) satisfies that
        # without giving fate line any rule claim. "Line of Heart"'s
        # prose ("Not clearly visible.") is one of the extractor's own
        # _TRIVIAL_PROSE_MARKERS, so it is never requested at all and
        # needs no entry.
        (_observation_response(
            {"Line of Head": {"Length": {"value": "short"}}},
            unmapped={"Line of Fate": [{"quality": "straight", "attribute_guess": None}]},
        ), None),
    ])

    prep = palm_reading.prepare_palm_reading(
        palm_left=(
            "HEAD LINE: Short and clearly marked.\n"
            "HEART LINE: Not clearly visible.\n"
            "FATE LINE: Present, straight, and clearly marked.\n"
        ),
        palm_right=None,
        client=client,
    )

    diag = prep.diagnostics["rules_engine"]
    assert diag["fired_rule_ids"] == ["H_005", "H_006"]
    assert {c.feature for c in prep.claims} == {"head line"}

    assert "head line" not in prep.supported_features
    assert "head line" not in prep.unsupported_features

    assert "fate line" in prep.unsupported_features
    assert "fate line" not in prep.supported_features

    assert "heart line" not in prep.unsupported_features
    assert "heart line" not in prep.supported_features

    assert len(client.completions.calls) == 1  # only the extract_observation call


def test_claim_features_outside_registry_is_recorded(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """REGRESSION GUARD (was: FLAGGED CONSEQUENCE pinning a since-fixed
    bug -- rule-derived Claim.feature used to be the rule's raw
    topic_group, "line_head", not a _FEATURE_REGISTRY label, "head
    line"). rule_to_claim.claims_from_rules now maps topic_group ->
    registry feature before it ever reaches Claim.feature (see
    rule_to_claim._TOPIC_GROUP_TO_FEATURE), so claim_features_outside_
    registry stays empty and downstream consumers keyed on the registry
    token (_compute_decline_features, _build_sources_from_claims) see a
    real match instead of silently mismatching."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_head_line_chunk()]))
    client = _short_head_line_client(
        "A thoroughly material nature, lacking imaginative faculties.[C1] "
        "It foreshadows a nature little given to mental strain.[C2]"
    )

    result = generate_palm_reading(
        palm_left="HEAD LINE: Short and clearly marked.", palm_right=None, client=client
    )

    assert _engine_diag(result)["claim_features_outside_registry"] == []
    assert {c.feature for c in result.claims} == {"head line"}
    # ... and the decline block no longer wrongly names head line, since
    # it now has real fired-rule claims matched to it by registry key.
    assert "head line" not in result.reading_text


def test_suppression_log_is_captured_not_dropped(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """HL_004 (Starting_Point, now relation_target=Mount of Saturn -- S123
    Heart migration) is a proper antecedent-subset of HL_005 (that +
    Position=high), so an observation/targets pair satisfying both
    suppresses HL_004. The suppression must be visible on the result, not
    silently swallowed.

    UPDATED for the S123 Heart migration: HL_004/HL_005's Starting_Point
    antecedent now reads through the STRUCTURED `targets` channel
    (extract_relations' ORIGIN sub-line), not the flat Stage-1 LLM
    extraction response -- palm_left carries an explicit "  ORIGIN: Mount
    of Saturn" sub-line for exactly this reason. Position=high is
    UNTOUCHED by the migration (the height sense, never structured) and
    still arrives via the flat Stage-1 LLM mock below, same as before."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))
    client = _FakeClient(responses=[
        (_observation_response({
            "Line of Heart": {
                "Position": {"value": "high"},
            }
        }), None),
        ("The heart line begins high beneath Saturn.[C1]", None),
    ])

    result = generate_palm_reading(
        palm_left=(
            "HEART LINE: Rising high from beneath the mount of Saturn.\n"
            "  ORIGIN: Mount of Saturn\n"
        ),
        palm_right=None,
        client=client,
    )

    diag = _engine_diag(result)
    assert diag["targets"]["Line of Heart"]["Starting_Point"] == "Mount of Saturn"
    suppression_log = diag["suppression_log"]
    assert ("HL_005", "HL_004") in [tuple(pair) for pair in suppression_log]
    assert "HL_004" in diag["fired_rule_ids"]
    assert "HL_004" not in diag["surviving_rule_ids"]
    assert "HL_005" in diag["surviving_rule_ids"]


# ─── Flag ON: fail-closed ───────────────────────────────────────────────


@pytest.mark.parametrize(
    "target, exception",
    [
        ("load_rule_set", ValueError("rules dir missing")),
        ("match", RuntimeError("engine exploded")),
        ("resolve_priority", KeyError("topic_group")),
    ],
)
def test_engine_failure_fails_closed_never_falls_back_to_llm_path(
    rules_engine_on, no_llm_extraction, monkeypatch, target, exception
):
    """Any failure anywhere in the chain -> honest empty result. The
    no_llm_extraction fixture is what makes "never falls back silently"
    an assertion rather than a claim: a fallback would raise
    AssertionError here instead of returning."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))

    def _raise(*args, **kwargs):
        raise exception

    monkeypatch.setattr(palm_rules_table, target, _raise)
    client = _FakeClient(responses=[(
        _observation_response({"Line of Head": {"Length": {"value": "short"}}}), None,
    )])

    result = generate_palm_reading(
        palm_left="HEAD LINE: Short and clearly marked.", palm_right=None, client=client
    )

    diag = _engine_diag(result)
    assert diag["failed"] is True
    assert type(exception).__name__ in diag["error"]
    assert diag["suppression_log"] == []  # key present even on failure
    assert result.claims == ()
    assert result.reading_text.endswith(DISCLAIMER)
    assert "head line" in result.reading_text  # declined, not silently dropped


def test_engine_failure_final_outcome_trips_the_s83_capture_net(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """frontend/app.py's _run_had_failure tags a run "all_rejected" when
    any stage1 diagnostics entry's final_outcome contains "failed". The
    engine block rides that same channel deliberately, so a broken engine
    earns a dogfood capture with no frontend edit."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))

    def _raise(*args, **kwargs):
        raise RuntimeError("engine exploded")

    monkeypatch.setattr(palm_rules_table, "match", _raise)
    client = _FakeClient(responses=[(
        _observation_response({"Line of Head": {"Length": {"value": "short"}}}), None,
    )])

    result = generate_palm_reading(
        palm_left="HEAD LINE: Short and clearly marked.", palm_right=None, client=client
    )

    assert "failed" in _engine_diag(result)["final_outcome"]


def test_extractor_failure_also_fails_closed(rules_engine_on, no_llm_extraction, monkeypatch):
    """The LLM half of the chain gets the same treatment: an API error
    inside observation_extractor is a RuntimeError, caught at the same
    boundary -- it must not surface as an exception to the caller and
    must not be retried through the LLM extraction path."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))
    client = _FakeClient(exception=RuntimeError("simulated API failure"))

    result = generate_palm_reading(
        palm_left="HEAD LINE: Short and clearly marked.", palm_right=None, client=client
    )

    assert _engine_diag(result)["failed"] is True
    assert result.claims == ()
    assert result.reading_text.endswith(DISCLAIMER)


# ─── Flag ON: retrieval-side records survive the substitution ──────────


def test_s83_candidate_records_survive_on_the_deterministic_path(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """Retrieval still runs on this path, so the S83 near-miss margin log
    must still be recorded -- dropping it would be a silent loss of the
    capture net's evidence."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))
    client = _FakeClient(responses=[(_observation_response({}), None)])

    result = generate_palm_reading(
        palm_left=_CAPTURED_LEFT_LIFE_LINE, palm_right=None, client=client
    )

    assert "candidates" in result.stage1_feature_diagnostics["life line"]


# ─── enabled_features: rule-derivation still exists standalone ──────────


def test_enabled_features_derived_from_the_loaded_rule_set():
    """Pins the DERIVATION, not a literal list: `_enabled_features_from_
    rules`/`rule_engine_enabled_features()` still compute the antecedent-
    feature set of whatever rules are loaded -- unchanged by the
    ALL-FEATURES UNBLOCK below, which stopped FEEDING this set into the
    extraction seam but did not remove the function itself (still useful
    standalone: "what can the rule engine actually consume"). The literal
    set is asserted too, as a canary -- if a new chapter changes it, this
    assertion is the intended place to notice."""
    rules = palm_rules_table.load_rule_set()
    expected = {a.feature for r in rules for a in r.antecedents}
    expected |= {a.comparator_feature for r in rules for a in r.antecedents if a.comparator_feature}

    derived = palm_reading._enabled_features_from_rules(rules)
    assert derived == expected
    assert palm_reading.rule_engine_enabled_features() == derived

    assert derived == frozenset({
        "Hand", "Line of Fate", "Line of Head", "Line of Heart",
        "Line of Life", "Mount of Venus", "Quadrangle",
        # S117 mounts chapter addition (palm_rules_mounts_v1.json).
        # "Mount of Saturn" removed at S119 Defect 2 close: M_015/M_016
        # (its only two live rules) were retired as head-line
        # back-references, not Mounts-chapter Saturn doctrine -- Saturn
        # now has no live rule and is fully silent.
        "Mount of Jupiter", "Mount of the Sun",
        "Upper Mount of Mars",
    })
    # Real ontology features with no rule behind them are STILL excluded
    # from this rule-derived set -- that hasn't changed. What changed is
    # that the extraction seam no longer uses this set as its allow-list
    # (see the tests below). "Line of Fate" moved OUT of this unruled list
    # (S97 Fate-line chapter gave it real antecedent/comparator_feature
    # behavior, confirmed above); "Mount of Jupiter" moved OUT of this
    # unruled list too (S117 mounts chapter, M_014, gave it real antecedent
    # behavior, same pattern as "Line of Fate"'s S97 move); "Palm"/"Square"
    # are absent from `derived` too, but for a different reason -- their
    # rules (L_003/L_020/L_021) were retired (S96), not merely "never
    # ruled" like this list's members.
    for unruled in ("Line of Sun", "Thumb"):
        assert unruled not in derived


# ─── ALL-FEATURES UNBLOCK: the extraction seam's real allow-list ────────


def test_enabled_features_at_the_seam_is_all_aliased_features(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """Pins the UNBLOCK itself: the allow-list actually passed to
    extract_observation/to_vision_payload is observation_extractor.
    all_aliased_features() (every ontology feature the LLM call can ever
    produce), NOT the narrower rule-derived set pinned above -- those two
    sets are byte-different (the rule-derived set includes non-LLM-
    producible tokens like "Hand"/"Palm" and excludes 4 real LLM
    features). Spied directly on the extract_observation call so this
    proves what was PASSED, not just a downstream consequence."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))
    real_extract = observation_extractor.extract_observation
    captured: dict = {}

    def _spy(*args, **kwargs):
        captured["enabled_features"] = kwargs.get("enabled_features")
        return real_extract(*args, **kwargs)

    monkeypatch.setattr(observation_extractor, "extract_observation", _spy)
    client = _FakeClient(responses=[(_observation_response({}), None)])

    result = generate_palm_reading(
        palm_left=_CAPTURED_LEFT_LIFE_LINE, palm_right=None, client=client
    )

    assert captured["enabled_features"] == observation_extractor.all_aliased_features()
    # And the record's own "enabled_features" diagnostic (built from the
    # SAME variable, also fed to to_vision_payload) agrees.
    record = _record_diag(result)
    assert set(record["enabled_features"]) == observation_extractor.all_aliased_features()
    assert record["dropped_disabled"] == []


def test_thumb_now_reaches_observation_and_record_but_fires_no_rules(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """"Thumb" has no rule anywhere in the loaded set (pinned as one of the
    4 unruled features above). Before the ALL-FEATURES UNBLOCK it would
    have been silently withheld at to_vision_payload (dropped_disabled);
    now it reaches `observation` in full, same as any ruled feature, and
    produces zero claims only because no rule exists for it -- an honest
    decline visible end to end, not a silent drop before the engine ever
    saw it."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))
    client = _FakeClient(responses=[(
        _observation_response({
            "Thumb": {"Suppleness": {"value": "stiff"}},
        }),
        None,
    )])

    result = generate_palm_reading(
        palm_left="THUMB: Notably stiff and set low on the hand.",
        palm_right=None,
        client=client,
    )

    diag = _engine_diag(result)
    assert diag["failed"] is False
    assert diag["observation"].get("Thumb") == {"Suppleness": "stiff"}
    assert diag["fired_rule_ids"] == []

    record = _record_diag(result)
    assert "Thumb" in record["enabled_features"]
    assert record["dropped_disabled"] == []
    assert record["features"]["Thumb"]["tokens"] == {
        "Suppleness": {"value": "stiff", "confidence": 1.0}
    }
    assert result.claims == ()


def test_unmappable_prose_features_unaffected_by_the_unblock(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """The ALL-FEATURES UNBLOCK widens `enabled_features`, but "fingers"
    and "markings/other features" still have NO ontology counterpart at
    all (_FEATURE_ALIAS -> None) -- no allow-list, however wide, can
    unblock a feature the extractor never sends to the LLM in the first
    place. Still routed to `unmappable_prose_features`, not `observation`,
    same as before this task."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))
    client = _FakeClient(exception=AssertionError("no LLM call expected"))

    result = generate_palm_reading(
        palm_left="FINGERS: Long and smooth, with slightly knotty joints.",
        palm_right=None,
        client=client,
    )

    record = _record_diag(result)
    assert record["dropped_disabled"] == []
    assert [u["prose_feature"] for u in record["unmappable_prose_features"]] == ["fingers"]


# ─── HARDEST CASE: real prose with no ontology token for what it says ──


def test_life_line_thumb_clause_is_visible_in_unmapped_end_to_end(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """HARDEST CASE, and the whole reason for the record contract.

    "curves around the base of the thumb" is a genuine, correctly-observed
    life-line quality with NO ontology token to hold it (CLAUDE.md's F-A
    entry uses this exact clause as its landmark-exclusion example). Under
    the old dict contract it vanished: the payload only ever carried
    tokens, so the caller could not tell this apart from "the LLM saw
    nothing about the life line".

    Required: the clause reaches the RESULT's diagnostics, under the life
    line's own `unmapped[]`, on the same run where it produces no life
    line claim. Both facts asserted together -- the silence has to be
    explained, not merely present."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))
    client = _FakeClient(responses=[(
        _observation_response(
            {"Line of Life": {"Length": {"value": "long"}, "Depth": {"value": "deep"}}},
            unmapped={"Line of Life": [
                {"quality": "curves around the base of the thumb",
                 "attribute_guess": "Curve"},
            ]},
        ),
        None,
    )])

    result = generate_palm_reading(
        palm_left=_CAPTURED_LEFT_LIFE_LINE, palm_right=None, client=client
    )

    life_line = _record_diag(result)["features"]["Line of Life"]
    assert life_line["unmapped"] == [
        {"quality": "curves around the base of the thumb", "attribute_guess": "Curve"}
    ]
    # Same run, the other half of the story: what DID tokenize, and the
    # raw prose the LLM was actually given.
    assert life_line["tokens"] == {
        "Length": {"value": "long", "confidence": 1.0},
        "Depth": {"value": "deep", "confidence": 1.0},
    }
    # raw_prose is the field VALUE, label already stripped by _parse_fields
    # -- pinned literally so a future parser change is visible here.
    assert life_line["raw_prose"] == _CAPTURED_LEFT_LIFE_LINE.split(": ", 1)[1]
    assert "curving around the base of the thumb" in life_line["raw_prose"]

    # No life-line claim, and now that is a TRACEABLE outcome rather than
    # an undiagnosable silence.
    assert _engine_diag(result)["fired_rule_ids"] == []
    assert result.claims == ()


# ─── Fail-closed is now SCOPED: contract breaks must not be masked ─────


def test_contract_break_at_the_adapter_seam_propagates_and_is_not_masked(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """REGRESSION GUARD for the bug this rewire fixes.

    The old blanket `except Exception` turned the extractor's return-type
    change into "engine produced zero claims" -- an honest-looking decline
    on every single ON-path run, with nothing but a log line to show for
    it. The record -> payload -> tokens seam is now OUTSIDE the fail-closed
    boundary: a TypeError there is a code defect, and it must reach the
    caller (and the test suite) as one."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))

    def _wrong_contract(*args, **kwargs):
        raise TypeError("to_vision_payload: contract mismatch")

    monkeypatch.setattr(observation_extractor, "to_vision_payload", _wrong_contract)
    client = _FakeClient(responses=[(
        _observation_response({"Line of Head": {"Length": {"value": "short"}}}), None,
    )])

    with pytest.raises(TypeError, match="contract mismatch"):
        generate_palm_reading(
            palm_left="HEAD LINE: Short and clearly marked.", palm_right=None, client=client
        )


def test_failed_stage_is_recorded_so_a_broad_catch_cannot_hide_where_it_broke(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """The two remaining broad catches stay broad (a rule-file or engine
    failure IS an operational decline), but they can no longer be
    anonymous: `failed_stage` says which boundary caught it."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))

    def _raise(*args, **kwargs):
        raise RuntimeError("engine exploded")

    monkeypatch.setattr(palm_rules_table, "match", _raise)
    client = _FakeClient(responses=[(
        _observation_response({"Line of Head": {"Length": {"value": "short"}}}), None,
    )])

    result = generate_palm_reading(
        palm_left="HEAD LINE: Short and clearly marked.", palm_right=None, client=client
    )

    diag = _engine_diag(result)
    assert diag["failed_stage"] == "rule_matching"
    # Extraction succeeded before the engine broke, so the record it
    # produced is still reported rather than blanked out.
    assert diag["observation_record"]["features"]["Line of Head"]["tokens"] == {
        "Length": {"value": "short", "confidence": 1.0}
    }


def test_extractor_api_failure_records_its_stage_and_an_empty_record(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """The narrow boundary: a RuntimeError out of the LLM call is an
    operational failure and still declines honestly -- but it is labelled,
    and the allow-list it got as far as deriving is still reported."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))
    client = _FakeClient(exception=RuntimeError("simulated API failure"))

    result = generate_palm_reading(
        palm_left="HEAD LINE: Short and clearly marked.", palm_right=None, client=client
    )

    diag = _engine_diag(result)
    assert diag["failed"] is True
    assert diag["failed_stage"] == "observation_extraction"
    assert diag["observation_record"]["features"] == {}
    assert "Line of Head" in diag["observation_record"]["enabled_features"]


def test_engine_diagnostics_stay_json_serializable(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """The record projection rides the dogfood-capture channel, which
    writes JSON. A dataclass leaking into the diagnostics would break the
    capture at write time, not here -- so it is asserted here."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_head_line_chunk()]))
    client = _short_head_line_client(
        "A thoroughly material nature, lacking imaginative faculties.[C1] "
        "It foreshadows a nature little given to mental strain.[C2]"
    )

    result = generate_palm_reading(
        palm_left="HEAD LINE: Short and clearly marked.", palm_right=None, client=client
    )

    json.dumps(_engine_diag(result))  # raises TypeError if anything leaks


# ─── 5c step 1: proximity-degree (P) wiring, inert-and-isolated ─────────


def test_proximity_degree_reaches_flat_observation_through_p_wiring(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """Proves the 5c step-1 P-wiring is live end to end (inline PROXIMITY
    subfield -> extract_relations()'s proximity path -> _flatten_proximity_degrees
    -> merged into the flat `observation` dict) using an EMPTY LLM
    observation response as the isolation lever: with nothing coming from
    the LLM, any "Proximity" token reaching `observation` can only have
    arrived via the deterministic P-merge, never via to_tokens."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_head_line_chunk()]))
    client = _FakeClient(responses=[(_observation_response({}), None)])

    result = generate_palm_reading(
        palm_left=(
            "HEAD LINE: present, deep.\n"
            "ORIGIN: Mount of Jupiter\n"
            "PROXIMITY: touching to Line of Life"
        ),
        palm_right=None,
        client=client,
    )

    diag = _engine_diag(result)
    assert diag["proximity_observations"]["Line of Head"]["Proximity"] == "touching"
    assert diag["observation"]["Line of Head"]["Proximity"] == "touching"  # P is sole source
    assert diag["targets"]["Line of Head"]["Proximity"] == "Line of Life"  # landmark half unaffected

    # Inert by design: H_027 (the only loaded rule with a Proximity
    # antecedent) still keys on its pre-migration compound value
    # "touching_Line_of_Life", not the plain degree token this step wires
    # in -- so the signal is live but nothing reads it yet (step 3's job).
    assert "H_027" not in diag["fired_rule_ids"]


def test_proximity_degree_wins_over_llm_emitted_proximity(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """Proves P-wins precedence: the LLM's own pool-valid 'medium' survives
    to_tokens into `observation` first, then the deterministic PROXIMITY
    parse overwrites it with 'touching'. A pool-valid (not dropped) LLM
    value is the isolation lever here -- if to_tokens had discarded it
    instead, the overwrite would prove nothing about precedence."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_head_line_chunk()]))
    client = _FakeClient(responses=[(
        _observation_response({"Line of Head": {"Proximity": {"value": "medium"}}}),
        None,
    )])

    result = generate_palm_reading(
        palm_left=(
            "HEAD LINE: present, deep.\n"
            "PROXIMITY: touching to Line of Life"
        ),
        palm_right=None,
        client=client,
    )

    diag = _engine_diag(result)
    assert diag["observation"]["Line of Head"]["Proximity"] == "touching"  # P overwrote the LLM's 'medium'


# ─── Pattern D: n-way convergence rule firing (L_026, S98/S99/S107) ─────
# Definition-of-done for the Generalization/Pattern D arc: the 3-way
# life+head+heart join rule (data/palm_rules/palm_rules_life_line_v1.json,
# L_026) must actually FIRE from a real vision string, through the real
# chain (extract_relations -> palm_reading._assemble_relational_targets ->
# merge_relational_targets -> load_rule_set -> match()) -- no LLM stub
# needed, since the joins_at_origin signal is 100% deterministic (the
# targets channel), same as FT_016's own mechanism. S99 Step 5c migrated
# the rule's own wording from untyped Convergence to the typed
# joins_at_origin token (see the rule's own schema_flags). S107 cut the
# rule over again -- from the typed RELATIONSHIP field (retired) to the
# free-verb CONTACTS field, mapped through contact_mapper.map_contact
# (S106-inflection-aware) via palm_reading._assemble_relational_targets --
# the tests below were updated to emit CONTACTS wording and route through
# that bridge accordingly.


def test_l_026_three_way_convergence_fires_end_to_end_from_vision_string():
    """Positive: a HEAD LINE block emitting two CONTACTS lines (joins Heart
    at start, joins Life at start) and a HEART LINE block emitting one
    (joins Life at start) -- the S107 cutover of this rule's signal source
    from typed RELATIONSHIP to free-verb CONTACTS, mirroring the exact
    real-image methodology Steps 5b/5c already used for the typed wording
    (H_028's own "Line of Head" block reporting its own joins_at_origin,
    S99 Step 5a). Unlike the old CONVERGENCE mechanism, neither the typed
    RELATIONSHIP parser nor its CONTACTS successor canonicalize by
    alphabetical owner -- a relation is filed under whichever feature's
    block reports it, so the synthetic text below reports each pairwise
    join from the same side the rule's own antecedents key on (Head
    reports both its joins, Heart reports its remaining one to Life).
    Proves the rule fires and its claim is directly readable off the fired
    PalmRule object -- no claim_extraction/LLM path involved, matching how
    palm_reading._prepare_claims_from_rules itself builds `targets`."""
    text = (
        "HEAD LINE: present\n"
        "  CONTACTS: Line of Heart | joins | at start | clear\n"
        "  CONTACTS: Line of Life | joins | at start | clear\n"
        "\n"
        "HEART LINE: present\n"
        "  CONTACTS: Line of Life | joins | at start | clear\n"
    )
    result = observation_extractor.extract_relations(text)
    targets = palm_reading._assemble_relational_targets(result["contacts"])

    # Each pairwise join is filed under the feature whose block reported it
    # (no canonicalization, same as the retired typed-RELATIONSHIP path):
    # Head reports both its own joins (Heart, Life); Heart reports its
    # remaining one (Life).
    assert targets == {
        "Line of Head": {"joins_at_origin": {"Line of Heart", "Line of Life"}},
        "Line of Heart": {"joins_at_origin": {"Line of Life"}},
    }

    rules = palm_rules_table.load_rule_set()
    fired = palm_rules_table.match({}, {}, rules, targets=targets)
    fired_ids = [r.rule_id for r in fired]
    assert "L_026" in fired_ids

    l_026 = next(r for r in fired if r.rule_id == "L_026")
    assert l_026.claim == (
        "When the lines of life, head, and heart are all joined together at "
        "their commencement, it is regarded as a very unfortunate sign, "
        "indicating a reckless temperament that rushes blindly into danger."
    )


def test_l_026_does_not_fire_with_only_two_of_three_pairwise_crossings():
    """Negative: HEAD<->HEART only (the Life crossings entirely absent) --
    L_026 requires all three pairwise antecedents (AND-of-all), so it must
    NOT fire on a partial join."""
    text = "HEAD LINE: present\n  CONTACTS: Line of Heart | joins | at start | clear\n"
    result = observation_extractor.extract_relations(text)
    targets = palm_reading._assemble_relational_targets(result["contacts"])
    assert targets == {"Line of Head": {"joins_at_origin": {"Line of Heart"}}}

    rules = palm_rules_table.load_rule_set()
    fired = palm_rules_table.match({}, {}, rules, targets=targets)
    assert "L_026" not in [r.rule_id for r in fired]


# ─── H_028 single-antecedent typed-relationship rule firing (S107) ──────
# H_028 (data/palm_rules/palm_rules_head_heart_v1.json) is the other of the
# two rules the S107 cutover migrated -- a single joins_at_origin
# antecedent (Head -> Life), unlike L_026's 3-way AND. Kept as its own
# minimal fixture (Stage 0's "old-only" reference analogue) rather than
# folded into the L_026 tests above, since it exercises the single-
# antecedent, single-hand-block path the 3-way fixture doesn't cover.


def test_h_028_fires_end_to_end_from_contacts_vision_string():
    """Positive: a HEAD LINE block emitting one CONTACTS line (joins Life
    at start) fires H_028 via the same extract_relations ->
    palm_reading._assemble_relational_targets -> match() chain L_026 uses
    above."""
    text = "HEAD LINE: present\n  CONTACTS: Line of Life | joins | at start | clear\n"
    result = observation_extractor.extract_relations(text)
    targets = palm_reading._assemble_relational_targets(result["contacts"])
    assert targets == {"Line of Head": {"joins_at_origin": {"Line of Life"}}}

    rules = palm_rules_table.load_rule_set()
    fired = palm_rules_table.match({}, {}, rules, targets=targets)
    fired_ids = [r.rule_id for r in fired]
    assert "H_028" in fired_ids

    h_028 = next(r for r in fired if r.rule_id == "H_028")
    assert h_028.claim == (
        "A head line rising from the commencement of the life line, and "
        "connected with it, indicates a sensitive and more nervous "
        "temperament, with an excess of caution that leads even clever "
        "people to hold themselves back too tightly."
    )


def test_h_028_does_not_fire_without_a_life_line_contact():
    """Negative: a HEAD LINE block reporting a contact to a DIFFERENT line
    (Heart, not Life) must not fire H_028, whose sole antecedent keys on
    Line of Life specifically."""
    text = "HEAD LINE: present\n  CONTACTS: Line of Heart | joins | at start | clear\n"
    result = observation_extractor.extract_relations(text)
    targets = palm_reading._assemble_relational_targets(result["contacts"])
    assert targets == {"Line of Head": {"joins_at_origin": {"Line of Heart"}}}

    rules = palm_rules_table.load_rule_set()
    fired = palm_rules_table.match({}, {}, rules, targets=targets)
    assert "H_028" not in [r.rule_id for r in fired]


def test_h_028_fires_from_inflected_joined_via_s106_normalization():
    """S106/S107 integration proof: the CONTACTS line uses the PAST-TENSE
    "joined" (the exact verb-form that aborted the first S104 5b attempt)
    -- must still resolve through contact_mapper's inflection map and fire
    H_028 identically to the base-form "joins" case above."""
    text = "HEAD LINE: present\n  CONTACTS: Line of Life | joined | at start | clear\n"
    result = observation_extractor.extract_relations(text)
    targets = palm_reading._assemble_relational_targets(result["contacts"])
    assert targets == {"Line of Head": {"joins_at_origin": {"Line of Life"}}}

    rules = palm_rules_table.load_rule_set()
    fired = palm_rules_table.match({}, {}, rules, targets=targets)
    assert "H_028" in [r.rule_id for r in fired]


# ─── FT_007/FT_008: migrated to typed stopped_by, false-positive-fix (S112) ─
# FT_007 (Fate stopped-by Heart, F025a) and FT_008 (Fate stopped-by Head,
# F026) were migrated IN PLACE from the ambiguous TERMINATION-landmark
# antecedent (attribute "Position" + relation_target, S97) to the typed
# stopped_by verb token (via free-verb CONTACTS + contact_mapper) -- see
# each rule's own S112 MIGRATION schema_flag in
# data/palm_rules/palm_rules_fate_line_v1.json. Rule_ids, claims,
# source_quotes, doctrine_sentence_ids, and verified status are all
# UNCHANGED; only the antecedent's detection mechanism moved. The tests
# below prove BOTH that the new mechanism fires correctly AND that the
# false-positive the migration closes (a bare TERMINATION landmark, which
# is ambiguous between "stopped" and "joined-and-continued") no longer
# fires -- the false-positive-fix proof is the point of this section, not
# just a firing smoke test.


def _fired_ids_for_fate_contacts(text: str) -> tuple[dict, list[str]]:
    """Shared helper: routes raw Fate-line text through the SAME
    extract_relations -> merge_relational_targets(directional +
    CONTACTS-bridge) chain prepare_palm_reading itself uses, and returns
    (targets, fired_ids)."""
    result = observation_extractor.extract_relations(text)
    ct = palm_reading._assemble_relational_targets(result["contacts"])
    targets = observation_extractor.merge_relational_targets(result["targets"], ct)
    rules = palm_rules_table.load_rule_set()
    fired = sorted(r.rule_id for r in palm_rules_table.match({}, {}, rules, targets=targets))
    return targets, fired


def test_ft007_fires_on_stopped_by_heart_ft008_does_not():
    """Positive: an explicit "stopped by" CONTACTS report on Line of
    Heart fires FT_007 (Fate stopped-by Heart) and NOT FT_008 (Head)."""
    text = "FATE LINE: present\n  CONTACTS: Line of Heart | stopped by | at end | clear\n"
    targets, fired = _fired_ids_for_fate_contacts(text)
    assert targets == {"Line of Fate": {"stopped_by": "Line of Heart"}}
    assert "FT_007" in fired
    assert "FT_008" not in fired


def test_ft008_fires_on_stopped_by_head_ft007_does_not():
    """Positive: an explicit "stopped by" CONTACTS report on Line of
    Head fires FT_008 (Fate stopped-by Head) and NOT FT_007 (Heart)."""
    text = "FATE LINE: present\n  CONTACTS: Line of Head | stopped by | at end | clear\n"
    targets, fired = _fired_ids_for_fate_contacts(text)
    assert targets == {"Line of Fate": {"stopped_by": "Line of Head"}}
    assert "FT_008" in fired
    assert "FT_007" not in fired


def test_ft007_false_positive_fix_landmark_only_stays_silent():
    """THE REGRESSION-FIX PROOF (S112's whole point). A Fate line whose
    TERMINATION lands on Line of Heart, with NO stopped_by CONTACTS
    report -- the ambiguous "landmark only" case that could equally mean
    "abruptly halted" (this rule's bad-omen doctrine) or "joined and
    continued to Jupiter" (FT_016's opposite, good-omen doctrine). Under
    the OLD (pre-S112) antecedent shape (`attribute: "Position", value:
    null, relation_target: "Line of Heart"`), this exact `targets` dict
    -- {"Line of Fate": {"Position": "Line of Heart"}} -- WOULD have
    satisfied FT_007's single antecedent and fired the false "success
    ruined" claim on what might genuinely be a good-omen hand. Under the
    migrated `stopped_by` antecedent, this landmark-only signal does not
    satisfy it -- FT_007 stays honestly silent instead of guessing."""
    text = "FATE LINE: present\n  ORIGIN: Wrist\n  TERMINATION: Line of Heart\n  PROXIMITY: n/a to none\n  BRANCHES_TO: none\n  CONTACTS: none\n"
    targets, fired = _fired_ids_for_fate_contacts(text)
    # The OLD antecedent's exact trigger shape IS present in targets --
    # proving this fixture genuinely exercises the ambiguous case, not a
    # vacuously-different one.
    assert targets["Line of Fate"]["Position"] == "Line of Heart"
    assert "stopped_by" not in targets["Line of Fate"]
    assert "FT_007" not in fired  # the false positive this migration closes
    assert "FT_016" not in fired  # nor does the (unrelated) good-omen rule fire on a bare landmark


def test_ft016_join_continue_scenario_does_not_trigger_ft007_bad_omen():
    """DOCTRINAL-INTEGRITY PROOF: on the SAME Fate<->Heart interaction
    that satisfies FT_016's positive "joins Heart and ascends to Jupiter"
    doctrine (good omen), FT_007's migrated stopped_by antecedent must
    NOT also fire the negative "success ruined" claim -- no bad-omen
    claim on a good-omen hand. FT_016 itself requires a `location`
    ("Mount of Jupiter") that free-verb CONTACTS structurally cannot
    supply (S104/S107 finding: CONTACTS has no location/mount channel,
    which is why FT_016 stays parked/unreachable from live CONTACTS text
    -- unchanged by this migration). This constructs the targets dict
    directly via observation_extractor._store_relationship, the SAME
    filing primitive _assemble_relational_targets itself calls, rather
    than routing through CONTACTS text (which cannot express this case)."""
    targets: dict = {}
    observation_extractor._store_relationship(
        targets, "Line of Fate", "meets", "Line of Heart", "Mount of Jupiter",
    )
    assert targets == {
        "Line of Fate": {
            "meets": {"Line of Heart"},
            "meets__location": {"Line of Heart": "Mount of Jupiter"},
        }
    }

    rules = palm_rules_table.load_rule_set()
    fired = sorted(r.rule_id for r in palm_rules_table.match({}, {}, rules, targets=targets))
    assert "FT_016" in fired
    assert "FT_007" not in fired


def test_david_right_shape_neither_stopped_by_rule_fires():
    """The real hand from S110's probe (David_right): Fate terminates at
    Mount of Saturn, crosses Head mid-course -- the inert `cuts` signal
    (no rule consumes it, per S110's own finding) must not trip either
    stopped-by rule. Correct silence, not a pipeline gap."""
    text = (
        "FATE LINE: present\n"
        "  ORIGIN: Wrist\n"
        "  TERMINATION: Mount of Saturn\n"
        "  PROXIMITY: medium to Line of Head\n"
        "  BRANCHES_TO: none\n"
        "  CONTACTS: Line of Head | crosses | mid-course | clear\n"
    )
    targets, fired = _fired_ids_for_fate_contacts(text)
    assert targets["Line of Fate"]["cuts"] == {"Line of Head"}
    assert "FT_007" not in fired
    assert "FT_008" not in fired


# ─── S117 mount-development wiring: fires end to end from real text ─────
#
# All 5 tests use a MINIMAL palm_left containing ONLY a "  DEVELOPMENT
# (<mount>): <value>" line (no HAND SHAPE/LIFE LINE/etc. fields at all,
# same minimal-fixture precedent as _CAPTURED_LEFT_LIFE_LINE above) --
# _parse_fields produces an empty fields dict for text shaped this way
# (no preceding top-level field header for the bare DEVELOPMENT line to
# attach to), so raw_texts_by_feature is empty for every feature and
# extract_observation's `entries` list stays empty -- ZERO LLM calls are
# ever attempted (verified directly, not assumed: `client.completions.
# calls == []` on every test below). extract_mount_development itself
# works directly off the raw palm_left/palm_right text regardless (it
# never goes through _gather_feature_texts at all), so mount-development
# behavior is fully exercised with no client response queued.
#
# Tested via `prepare_palm_reading` (not `generate_palm_reading`), per
# the instructing prompt's own framing -- Stage 2 voicing is a separate
# concern this wiring step does not touch.


def test_mount_development_per_mount_menu_survives_full_path_no_cross_mount_leak(
    rules_engine_on, monkeypatch,
):
    """HARDEST CASE first (project convention): proves the GLOBAL
    attribute_value_binding.Development union (bound so the SEPARATE
    LLM-mediated extract_observation path has a narrower-than-full-pool
    guard -- see ontology_registry.json's 1.13.0 change_log entry) did
    NOT loosen the REAL per-mount enforcement, which lives entirely in
    extract_mount_development's own local _MOUNT_DEVELOPMENT_MENUS and
    never reads that registry binding at all. 'full and large' is
    Venus-legal but NOT Jupiter-legal; emitted under Jupiter's own
    DEVELOPMENT line, it must be dropped before it ever reaches
    `observation`, and fire nothing."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([]))
    client = _FakeClient(responses=[])

    prep = palm_reading.prepare_palm_reading(
        palm_left="  DEVELOPMENT (Jupiter): full and large\n", palm_right=None, client=client,
    )

    diag = prep.diagnostics["rules_engine"]
    assert diag["failed"] is False
    assert diag["mount_development"] == {}
    assert "Mount of Jupiter" not in diag["observation"]
    assert diag["fired_rule_ids"] == []
    assert prep.claims == ()
    assert client.completions.calls == []


def test_mount_development_fires_end_to_end_definition_of_done(rules_engine_on, monkeypatch):
    """DEFINITION-OF-DONE test (per the instructing prompt): a synthetic
    hand-description text containing a DEVELOPMENT line flows through
    prepare_palm_reading and a real mount rule FIRES end to end -- proving
    the whole S117 chain (vision emission -> extract_mount_development ->
    translate_mount_development -> merge into observation ->
    palm_rules_table.match) is connected, not just unit-tested in
    isolation.

    CHANGED BY S119 STEP 5 (ratified). This test used to also assert that
    M_009 (the Venus BASE-meaning row, baseline=true) raw-matched
    alongside M_001 and was then dropped by resolve_priority's Tier-0
    baseline-suppression pass. M_009 no longer exists to co-fire: the
    ratified mount model retired every base-meaning row, because the
    "generic Venus-trait claim only ever surfaces when NO graded rule
    fires" behavior the old docstring described as useful is exactly the
    Barnum case the ratification removes -- a line true of essentially
    every hand, surfacing precisely when nothing discriminating was
    observed.

    The DEFINITION OF DONE this test exists for is untouched and still
    asserted in full: a synthetic DEVELOPMENT line flows through
    prepare_palm_reading and a real mount rule FIRES end to end (vision
    emission -> extract_mount_development -> translate_mount_development
    -> merge into observation -> palm_rules_table.match). The user-visible
    outcome is identical to before -- M_001 survives alone and its
    specific health claim is the one voiced; only the suppressed
    co-firing row is gone. resolve_priority's baseline-suppression
    mechanism itself is untouched and still covered by the Life-line
    baseline tests."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([]))
    client = _FakeClient(responses=[])

    prep = palm_reading.prepare_palm_reading(
        palm_left="  DEVELOPMENT (Venus): well developed\n", palm_right=None, client=client,
    )

    diag = prep.diagnostics["rules_engine"]
    assert diag["failed"] is False
    assert diag["mount_development"] == {"Mount of Venus": {"Development": "well developed"}}
    assert diag["observation"]["Mount of Venus"] == {"Development": "well developed"}
    assert diag["fired_rule_ids"] == ["M_001"]
    assert diag["surviving_rule_ids"] == ["M_001"]
    assert len(prep.claims) == 1
    assert "strong" in prep.claims[0].claim_text.lower()  # M_001's claim, not M_009's
    assert client.completions.calls == []


def test_mount_development_deficiency_gates_off_base_meaning_live(rules_engine_on, monkeypatch):
    """Proves base gating works LIVE, not just in extract_mount_
    development's own unit tests: a deficient Venus grade ('small') must
    fire M_002 (the deficiency-specific rule) and must NOT fire any of
    M_009-M_013 (the base-meaning siblings), since 'small' is in Venus's
    OFF-set.

    S119 STEP 5 NOTE (test left as-is, prose corrected): M_009-M_013 are
    now RETIRED, so the disjointness assertion below holds trivially
    rather than by the OFF-set gating it was written to prove. Kept
    because its primary assertion -- 'small' fires M_002 and nothing else
    -- is still a real, useful property, and because it documents what
    the base-meaning rows used to do."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([]))
    client = _FakeClient(responses=[])

    prep = palm_reading.prepare_palm_reading(
        palm_left="  DEVELOPMENT (Venus): small\n", palm_right=None, client=client,
    )

    diag = prep.diagnostics["rules_engine"]
    assert diag["failed"] is False
    assert diag["fired_rule_ids"] == ["M_002"]
    base_rows = {"M_009", "M_010", "M_011", "M_012", "M_013"}
    assert base_rows.isdisjoint(diag["fired_rule_ids"])
    assert client.completions.calls == []


def test_mount_development_cannot_tell_and_absent_fire_nothing_break_nothing(
    rules_engine_on, monkeypatch,
):
    """cannot-tell (measurement failure) and absent (no DEVELOPMENT line
    at all) both fire NO RULE and break nothing. Not the same
    `mount_development`/`observation` shape, though, and both are
    asserted precisely rather than conflated: cannot-tell IS a legal
    extract_mount_development value (part of every mount's menu) and
    DOES get captured into `observation` -- it simply matches no rule's
    antecedent value in this file (no rule triggers on "cannot-tell"),
    unlike absent, where there is no observation captured at all because
    no DEVELOPMENT line existed to parse."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([]))

    client_a = _FakeClient(responses=[])
    prep_a = palm_reading.prepare_palm_reading(
        palm_left="  DEVELOPMENT (Venus): cannot-tell\n", palm_right=None, client=client_a,
    )
    diag_a = prep_a.diagnostics["rules_engine"]
    assert diag_a["failed"] is False
    assert diag_a["mount_development"] == {"Mount of Venus": {"Development": "cannot-tell"}}
    assert diag_a["observation"]["Mount of Venus"] == {"Development": "cannot-tell"}
    assert diag_a["fired_rule_ids"] == []  # captured, but no rule triggers on "cannot-tell"

    client_b = _FakeClient(responses=[])
    prep_b = palm_reading.prepare_palm_reading(
        palm_left="HAND SHAPE: square palm\n", palm_right=None, client=client_b,
    )
    diag_b = prep_b.diagnostics["rules_engine"]
    assert diag_b["failed"] is False
    assert diag_b["mount_development"] == {}
    assert diag_b["fired_rule_ids"] == []


def test_mount_development_extractor_raising_degrades_no_crash_no_mount_claims(
    rules_engine_on, monkeypatch,
):
    """Degrade path: extract_mount_development raising must not break the
    reading -- it must degrade to no mount-development signal, same
    posture as the pre-existing proximity-degree-parse failure path
    immediately above it in prepare_palm_reading. Uses a text that WOULD
    otherwise fire M_001/M_009 (proving the raise is what suppressed
    them, not merely that nothing was offered)."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([]))

    def _explode(*args, **kwargs):
        raise RuntimeError("simulated extract_mount_development failure")

    monkeypatch.setattr(observation_extractor, "extract_mount_development", _explode)
    client = _FakeClient(responses=[])

    prep = palm_reading.prepare_palm_reading(
        palm_left="  DEVELOPMENT (Venus): well developed\n", palm_right=None, client=client,
    )

    diag = prep.diagnostics["rules_engine"]
    assert diag["failed"] is False  # degraded, not fail-closed -- the engine itself still ran
    assert diag["mount_development"] == {}
    assert "M_001" not in diag["fired_rule_ids"]
    assert "M_009" not in diag["fired_rule_ids"]
    assert prep.claims == ()  # completed normally with zero claims, no exception propagated
    assert client.completions.calls == []


# ─── S123 Step 4: flat-subfield merge (SLOPE/SLOPE MAGNITUDE/BREAK TYPE/
# LENGTH EXTENT) -- write_policy-aware, unlike Proximity/Development's
# unconditional overwrite. `_merge_flat_subfields` is called directly
# below (real production code, factored out of `_prepare_claims_from_
# rules` for exactly this reason) rather than re-implemented in-test.


def _load_s120_fixture() -> dict:
    """tests/interpretive/fixtures/s120_engine_state.json -- the
    post-extraction deterministic state (observation, targets,
    magnitudes, proximity_observations, mount_development,
    fired_rule_ids, surviving_rule_ids) from the s120 live dogfood
    capture (diagnostics/s120_live_palm_run_raw.json's own rules_engine
    block, hand=right -- that JSON file itself is NOT tracked in git, so
    this fixture is a tracked, verified copy, portable to a fresh clone
    or CI). `magnitudes` was not itself a captured diagnostics key on
    that run (only magnitudes["_dropped"], which survived as the empty
    `dropped_tokens` list) -- reconstructed as confidence=1.0 for every
    (feature, attribute) already in `observation`, per observation_to_
    tokens.to_tokens's own documented default, justified by the empty
    dropped_tokens list proving no information was lost in that
    reconstruction."""
    fixture_path = (
        Path(__file__).resolve().parent / "fixtures" / "s120_engine_state.json"
    )
    return json.loads(fixture_path.read_text(encoding="utf-8"))


def test_s120_fixture_h026_falls_silent_after_slope_magnitude_repoint():
    """S123 Step 5 DELIBERATE RE-BASELINE (not silent) of this test, which
    used to be named test_s120_fixture_flat_subfield_merge_leaves_fired_
    set_byte_identical.

    OLD EXPECTATION (Step 4, H_026 single-antecedent -- Line of Head
    Slope=downward alone): the flat-subfield merge left the fired set
    BYTE-IDENTICAL to the fixture's own captured six --
    ["H_026", "H_028", "L_001", "M_001", "M_014", "M_023"].

    NEW EXPECTATION (Step 5, H_026 re-pointed to require a SECOND
    antecedent -- Line of Head Slope_Magnitude=slight, closing the
    over-firing bug where H_026's slight-slope claim fired on ANY
    downward slope, accentuated included): the fired set now DROPS TO
    FIVE, losing ONLY H_026 -- ["H_028", "L_001", "M_001", "M_014",
    "M_023"].

    WHY H_026 correctly falls silent on this capture: the s120 hand
    predates the Step 3 SLOPE MAGNITUDE vision field entirely --
    tests/interpretive/fixtures/s120_vision_description_raw.txt has a
    "SLOPE: downward" line under HEAD LINE but NO "SLOPE MAGNITUDE:" line
    at all, so extract_flat_subfields never produces a Slope_Magnitude
    entry for Line of Head on this hand, the Step-4 merge never writes
    one, and H_026's new second antecedent is honestly unsatisfied. This
    is the FAIL-SAFE half of the fix working as intended -- the hand
    where the magnitude was simply never measured must not have H_026
    guess in its favor. (The other half -- H_026 actually firing when the
    magnitude IS present -- is proved by the two tests immediately below,
    which this test alone cannot demonstrate: this fixture has no
    Slope_Magnitude signal to inject via the real merge.)

    H_026 is asserted to be the ONLY H_026-related difference between the
    old and new expectations. UPDATED for the S123 Heart migration
    (separate task, same fixture): HL_001's Starting_Point antecedent now
    reads relation_target=Mount of Jupiter against this fixture's own
    `targets["Line of Heart"]["Starting_Point"] == "Mount of Jupiter"`, so
    HL_001 ALSO joins the fired set here -- an orthogonal, independently
    explained gain, not a precedence interaction with H_026's own drop.
    Any OTHER rule moving beyond these two named, explained differences
    would need its own STOP."""
    fixture = _load_s120_fixture()
    raw_text = (
        Path(__file__).resolve().parent
        / "fixtures" / "s120_vision_description_raw.txt"
    ).read_text(encoding="utf-8")

    rules = palm_rules_table.load_rule_set()
    targets = fixture["targets"]
    magnitudes = fixture["magnitudes"]

    old_expectation = sorted(fixture["fired_rule_ids"])
    assert old_expectation == ["H_026", "H_028", "L_001", "M_001", "M_014", "M_023"]

    # Apply the REAL flat-subfield merge (Step 4, unchanged by this step)
    # -- production behavior, not switched off for this test.
    flat_subfields = observation_extractor.extract_flat_subfields(raw_text)
    assert flat_subfields == {
        "Line of Head": {"Slope": {"value": "downward", "write_policy": "authoritative"}},
        "Line of Heart": {"Slope": {"value": "upward", "write_policy": "authoritative"}},
        "Line of Fate": {"Slope": {"value": "upward", "write_policy": "authoritative"}},
    }
    # Confirms WHY H_026 falls silent: no Slope_Magnitude entry exists to merge.
    assert "Slope_Magnitude" not in flat_subfields.get("Line of Head", {})

    merged_observation = copy.deepcopy(fixture["observation"])
    palm_reading._merge_flat_subfields(merged_observation, flat_subfields)
    assert "Slope_Magnitude" not in merged_observation["Line of Head"]

    fired = palm_rules_table.match(merged_observation, magnitudes, rules, targets=targets)
    survivors, suppression_log = palm_rules_table.resolve_priority(fired)
    new_fired_ids = sorted(r.rule_id for r in fired)
    new_survivor_ids = sorted(r.rule_id for r in survivors)

    # No precedence interaction: nothing was suppressed either before H_026
    # left the fired set or after -- the fired and surviving sets are
    # identical, and dropping H_026 promoted nothing previously suppressed.
    assert suppression_log == []
    assert new_fired_ids == new_survivor_ids

    # UPDATED for the S123 Head migration (separate task, same fixture):
    # H_002's Starting_Point antecedent now reads relation_target=Line of
    # Life against this fixture's own targets["Line of Head"]["Starting_
    # Point"] == "Line of Life", so H_002 ALSO joins the fired set here --
    # another orthogonal, independently explained gain.
    assert new_fired_ids == ["HL_001", "H_002", "H_028", "L_001", "M_001", "M_014", "M_023"]

    # EXPLICIT assertion that H_026's drop and HL_001's/H_002's gains are
    # the ONLY differences between the two expectations.
    assert set(old_expectation) - set(new_fired_ids) == {"H_026"}
    assert set(new_fired_ids) - set(old_expectation) == {"HL_001", "H_002"}


def test_s120_fixture_h026_fires_when_slope_magnitude_slight_injected():
    """The REAL proof the Step 5 fix works -- the fail-safe test above
    only proves H_026 stays silent when the signal is absent; this proves
    it fires when the signal IS present. Same s120 fixture, but with Line
    of Head Slope_Magnitude='slight' injected directly into `observation`
    (simulating a hand where the vision model actually reported the SLOPE
    MAGNITUDE field as 'slight') -- both of H_026's antecedents
    (Slope=downward, Slope_Magnitude=slight) are now satisfied. UPDATED
    for the S123 Heart migration (separate task, same fixture): HL_001
    also fires here now (this fixture's Heart ORIGIN target is Mount of
    Jupiter), so the restored set is the old six PLUS HL_001, not
    byte-identical to the old six alone."""
    fixture = _load_s120_fixture()
    rules = palm_rules_table.load_rule_set()
    targets = fixture["targets"]
    magnitudes = fixture["magnitudes"]

    observation = copy.deepcopy(fixture["observation"])
    observation["Line of Head"]["Slope_Magnitude"] = "slight"

    fired = palm_rules_table.match(observation, magnitudes, rules, targets=targets)
    survivors, suppression_log = palm_rules_table.resolve_priority(fired)
    fired_ids = sorted(r.rule_id for r in fired)
    survivor_ids = sorted(r.rule_id for r in survivors)

    assert "H_026" in fired_ids
    # UPDATED for the S123 Head migration (separate task, same fixture):
    # H_002 also fires here now (Head ORIGIN target is Line of Life on
    # this fixture, unrelated to Head's slope magnitude).
    assert fired_ids == ["HL_001", "H_002", "H_026", "H_028", "L_001", "M_001", "M_014", "M_023"]
    assert survivor_ids == fired_ids
    assert suppression_log == []


def test_s120_fixture_h026_does_not_fire_when_slope_magnitude_very():
    """Complement to the 'slight' test above -- proves the fix
    DISCRIMINATES, not just that it can fire at all. Cheiro p146 states
    "very sloping" as a SEPARATE, doctrinally distinct consequent
    ("romance, idealism, imaginative work, and Bohemianism") from the
    "slight slope" one H_026's claim text actually asserts -- so
    Slope_Magnitude='very' must NOT satisfy H_026's antecedent. No rule is
    authored for the 'very' consequent here; that is an explicitly
    separate authoring task (S123 Step 5 instruction), not attempted in
    this test or this step. UPDATED for the S123 Heart migration (separate
    task, same fixture): HL_001 fires here too (Heart ORIGIN target is
    Mount of Jupiter on this fixture, unrelated to Head's slope
    magnitude)."""
    fixture = _load_s120_fixture()
    rules = palm_rules_table.load_rule_set()
    targets = fixture["targets"]
    magnitudes = fixture["magnitudes"]

    observation = copy.deepcopy(fixture["observation"])
    observation["Line of Head"]["Slope_Magnitude"] = "very"

    fired = palm_rules_table.match(observation, magnitudes, rules, targets=targets)
    fired_ids = sorted(r.rule_id for r in fired)

    assert "H_026" not in fired_ids
    # UPDATED for the S123 Head migration (separate task, same fixture):
    # H_002 also fires here now (Head ORIGIN target is Line of Life on
    # this fixture, unrelated to Head's slope magnitude).
    assert fired_ids == ["HL_001", "H_002", "H_028", "L_001", "M_001", "M_014", "M_023"]


# ─── S123 Heart migration: HL_001/HL_003/HL_004/HL_005/HL_010/HL_018's
# Starting_Point antecedent moves from a flat compound value to
# value=None + relation_target=<ORIGIN menu string>. Per the Heart channel
# audit (report-only task, this session): Heart's flat Starting_Point
# antecedents predate the structured ORIGIN channel by 11 days and were an
# authoring-order artifact, ruled by Sulabh for correction. The two
# connected subset components -- {HL_001, HL_010} and {HL_004, HL_005,
# HL_018} -- move together atomically (breaking one apart is the literal
# archive/S122-heart-rewire-wip failure mode: resolve_priority compares
# WHOLE antecedent tuples, so a partially-migrated rule silently stops
# being a subset of its unmigrated sibling). HL_003 is free-standing and
# moves as the same mechanical edit. HL_002 is untouched (its value,
# "Finger of Jupiter", has no ORIGIN-menu entry and is doctrinally
# distinct from "Mount of Jupiter" -- a separate task).
#
# Real captured data for two of the three replays below (the s120 fixture
# is already tracked; the two stress-probe draws are NOT -- diagnostics/
# slope_magnitude_stress_run_1.json and _run_2.json are untracked session
# artifacts, so their needed observation/targets/magnitudes are transcribed
# here verbatim as JSON literals rather than read from an untracked path,
# same portability reasoning that put s120_vision_description_raw.txt in
# tests/interpretive/fixtures/ instead of reading diagnostics/ directly).


def _stress_run_1_engine_state() -> dict:
    """Transcribed verbatim from diagnostics/slope_magnitude_stress_run_1.json's
    own `rules_engine` block (Heart Starting_Point=Mount of Jupiter draw).
    That file is an untracked session artifact from the S123 end-to-end
    stress-probe task; this is a portable, tracked-in-code copy of only
    the fields this test needs."""
    return json.loads("""
    {"observation": {"Line of Life": {"Depth": "deep", "Width": "medium", "Length": "long", "Curve": "curved", "Continuity": "unbroken", "Starting_Point": "at_base"}, "Line of Head": {"Depth": "deep", "Width": "medium", "Length": "long", "Slope": "straight", "Continuity": "unbroken", "Proximity": "touching"}, "Line of Heart": {"Depth": "deep", "Width": "medium", "Length": "long", "Curve": "curved", "Continuity": "unbroken", "Slope": "upward", "Slope_Magnitude": "slight", "Proximity": "medium"}, "Line of Fate": {"Depth": "deep", "Width": "medium", "Length": "long", "Slope": "straight", "Proximity": "medium"}, "Thumb": {"Proportion": "medium", "Setting": "low", "Angle": "wide"}, "Mount of Venus": {"Development": "well developed"}, "Mount of Jupiter": {"Development": "developed"}, "Mount of Saturn": {"Development": "not notably developed"}, "Mount of the Sun": {"Development": "not notably developed"}, "Upper Mount of Mars": {"Development": "present"}}, "targets": {"Line of Head": {"Starting_Point": "Line of Life", "Position": "Mount of Luna", "Proximity": "Line of Life", "joins_at_origin": ["Line of Life"]}, "Line of Heart": {"Starting_Point": "Mount of Jupiter", "Position": "Percussion", "Proximity": "Line of Head"}, "Line of Fate": {"Starting_Point": "Wrist", "Position": "Mount of Saturn", "Proximity": "Line of Head", "cuts": ["Line of Head"]}}, "magnitudes": {"Line of Life": {"Depth": 1.0, "Width": 1.0, "Length": 1.0, "Curve": 1.0, "Continuity": 1.0, "Starting_Point": 1.0}, "Line of Head": {"Depth": 1.0, "Width": 1.0, "Length": 1.0, "Slope": 1.0, "Continuity": 1.0}, "Line of Heart": {"Depth": 0.6, "Width": 0.6, "Length": 0.6, "Curve": 0.6, "Continuity": 0.6}, "Line of Fate": {"Depth": 1.0, "Width": 1.0, "Length": 1.0, "Slope": 1.0}, "Thumb": {"Proportion": 1.0, "Setting": 1.0, "Angle": 1.0}, "Mount of Venus": {"Development": 1.0}, "Mount of Jupiter": {"Development": 1.0}, "_dropped": [], "_canonicalized": []}, "fired_rule_ids": ["FT_003", "H_028", "M_001", "M_014", "M_023"]}
    """)


def _stress_run_2_engine_state() -> dict:
    """Transcribed verbatim from diagnostics/slope_magnitude_stress_run_2.json's
    own `rules_engine` block (Heart Starting_Point=Junction of First and
    Second Fingers draw). Same untracked-source rationale as
    `_stress_run_1_engine_state` above."""
    return json.loads("""
    {"observation": {"Line of Life": {"Depth": "deep", "Width": "medium", "Length": "long", "Curve": "curved", "Continuity": "unbroken"}, "Line of Head": {"Depth": "deep", "Width": "medium", "Length": "long", "Direction": "straight", "Continuity": "unbroken", "Slope": "straight", "Proximity": "touching"}, "Line of Heart": {"Depth": "deep", "Width": "medium", "Length": "long", "Curve": "curved", "Continuity": "unbroken", "Slope": "upward", "Slope_Magnitude": "slight", "Proximity": "medium"}, "Line of Fate": {"Depth": "deep", "Width": "medium", "Length": "long", "Direction": "straight", "Slope": "straight", "Proximity": "medium"}, "Thumb": {"Proportion": "medium", "Setting": "low", "Angle": "wide"}, "Mount of Venus": {"Development": "well developed"}, "Mount of Jupiter": {"Development": "developed"}, "Mount of Saturn": {"Development": "not notably developed"}, "Mount of the Sun": {"Development": "not notably developed"}, "Upper Mount of Mars": {"Development": "present"}}, "targets": {"Line of Head": {"Starting_Point": "Line of Life", "Position": "Percussion", "Proximity": "Line of Life", "joins_at_origin": ["Line of Life"]}, "Line of Heart": {"Starting_Point": "Junction of First and Second Fingers", "Position": "Percussion", "Proximity": "Line of Head"}, "Line of Fate": {"Starting_Point": "Wrist", "Position": "Mount of Saturn", "Proximity": "Line of Head", "cuts": ["Line of Head"]}}, "magnitudes": {"Line of Life": {"Depth": 1.0, "Width": 1.0, "Length": 1.0, "Curve": 1.0, "Continuity": 1.0}, "Line of Head": {"Depth": 1.0, "Width": 1.0, "Length": 1.0, "Direction": 1.0, "Continuity": 1.0}, "Line of Heart": {"Depth": 0.6, "Width": 0.6, "Length": 0.6, "Curve": 0.6, "Continuity": 0.6}, "Line of Fate": {"Depth": 1.0, "Width": 1.0, "Length": 1.0, "Direction": 1.0}, "Thumb": {"Proportion": 1.0, "Setting": 1.0, "Angle": 1.0}, "Mount of Venus": {"Development": 1.0}, "Mount of Jupiter": {"Development": 1.0}, "_dropped": [], "_canonicalized": []}, "fired_rule_ids": ["FT_003", "H_028", "M_001", "M_014", "M_023"]}
    """)


def test_heart_migration_s120_jupiter_draw_fires_hl_001_only():
    """s120 fixture (tests/interpretive/fixtures/s120_engine_state.json):
    Heart's Starting_Point target is Mount of Jupiter. Post-migration,
    HL_001 (single antecedent, now relation_target=Mount of Jupiter) fires;
    HL_010 does NOT, because its co-required Continuity=forked was never
    observed on this hand -- migrating HL_001/HL_010 together preserves
    the subset PAIR structurally (see test_hl_001_remains_proper_subset_
    of_hl_010_after_migration below) without both rules needing to fire
    together. The ONLY difference from the pre-migration fired set is
    HL_001 joining it.

    pre_migration_fired is HARDCODED to ['H_028', 'L_001', 'M_001',
    'M_014', 'M_023'], NOT read from the fixture's own `fired_rule_ids`
    field -- that field is STALE, captured at S123 Step 4 before H_026 was
    re-pointed to require Slope_Magnitude (Step 5) and still literally
    contains 'H_026', which no longer fires on this hand (this fixture's
    raw text has no SLOPE MAGNITUDE line for Head at all). Verified
    directly against the real engine at current HEAD, before this Heart
    migration's own edit, as part of this task's own pre/post replay."""
    fixture = _load_s120_fixture()
    rules = palm_rules_table.load_rule_set()
    targets = fixture["targets"]
    magnitudes = fixture["magnitudes"]
    pre_migration_fired = ["H_028", "L_001", "M_001", "M_014", "M_023"]

    fired = palm_rules_table.match(
        copy.deepcopy(fixture["observation"]), magnitudes, rules, targets=targets
    )
    survivors, suppression_log = palm_rules_table.resolve_priority(fired)
    fired_ids = sorted(r.rule_id for r in fired)
    survivor_ids = sorted(r.rule_id for r in survivors)

    assert "HL_001" in fired_ids
    assert "HL_010" not in fired_ids
    # UPDATED for the S123 Head migration (separate task, same fixture):
    # H_002 also fires here now (Head ORIGIN target is Line of Life on
    # this fixture) -- an orthogonal, independently explained gain, not a
    # precedence interaction with HL_001's own gain.
    assert fired_ids == sorted(pre_migration_fired + ["HL_001", "H_002"])
    assert set(fired_ids) - set(pre_migration_fired) == {"HL_001", "H_002"}
    assert survivor_ids == fired_ids
    assert suppression_log == []


def test_heart_migration_stress_run1_jupiter_draw_fires_hl_001_only():
    """diagnostics/slope_magnitude_stress_run_1.json (untracked; data
    transcribed above in _stress_run_1_engine_state): a SECOND, independent
    real Jupiter-origin draw. Same shape of proof as the s120 test above --
    HL_001 joins, HL_010 stays silent (Continuity=forked never observed on
    this hand either), nothing else moves relative to this draw's own
    pre-migration fired set."""
    state = _stress_run_1_engine_state()
    rules = palm_rules_table.load_rule_set()
    pre_migration_fired = sorted(state["fired_rule_ids"])

    fired = palm_rules_table.match(
        copy.deepcopy(state["observation"]), state["magnitudes"], rules, targets=state["targets"]
    )
    survivors, suppression_log = palm_rules_table.resolve_priority(fired)
    fired_ids = sorted(r.rule_id for r in fired)
    survivor_ids = sorted(r.rule_id for r in survivors)

    assert "HL_001" in fired_ids
    assert "HL_010" not in fired_ids
    # UPDATED for the S123 Head migration (separate task, same fixture):
    # H_002 also fires here now (Head ORIGIN target is Line of Life on
    # this fixture) -- an orthogonal, independently explained gain.
    assert fired_ids == sorted(pre_migration_fired + ["HL_001", "H_002"])
    assert set(fired_ids) - set(pre_migration_fired) == {"HL_001", "H_002"}
    assert survivor_ids == fired_ids
    assert suppression_log == []


def test_heart_migration_stress_run2_junction_draw_fires_hl_003_only():
    """diagnostics/slope_magnitude_stress_run_2.json (untracked; data
    transcribed above in _stress_run_2_engine_state): the Junction-of-
    First-and-Second-Fingers origin draw. Post-migration, HL_003 (single
    antecedent, now relation_target=Junction of First and Second Fingers)
    fires -- HL_003 has no subset partner at all (isolated in the
    precedence graph), so there is no companion rule to check for silence
    here, unlike HL_001/HL_010 above."""
    state = _stress_run_2_engine_state()
    rules = palm_rules_table.load_rule_set()
    pre_migration_fired = sorted(state["fired_rule_ids"])

    fired = palm_rules_table.match(
        copy.deepcopy(state["observation"]), state["magnitudes"], rules, targets=state["targets"]
    )
    survivors, suppression_log = palm_rules_table.resolve_priority(fired)
    fired_ids = sorted(r.rule_id for r in fired)
    survivor_ids = sorted(r.rule_id for r in survivors)

    assert "HL_003" in fired_ids
    # UPDATED for the S123 Head migration (separate task, same fixture):
    # H_002 also fires here now (Head ORIGIN target is Line of Life on
    # this fixture) -- an orthogonal, independently explained gain.
    assert fired_ids == sorted(pre_migration_fired + ["HL_003", "H_002"])
    assert set(fired_ids) - set(pre_migration_fired) == {"HL_003", "H_002"}
    assert survivor_ids == fired_ids
    assert suppression_log == []


def test_hl_001_remains_proper_subset_of_hl_010_after_migration():
    """THE S122 GUARD, expressed directly against the real loaded rules --
    not inferred from a fired-set replay. archive/S122-heart-rewire-wip
    broke test_suppression_log_is_captured_not_dropped by migrating a rule
    PARTIALLY: resolve_priority's most_specific_wins depends on
    PalmRule.antecedent_set() being a proper SUBSET relationship between a
    generic/specific pair, and that relationship is only preserved if both
    rules in a connected component move to the SAME relation_target tuple
    shape together. HL_001 (single antecedent, now Starting_Point
    value=None + relation_target=Mount of Jupiter) must still be a proper
    subset of HL_010 (same Starting_Point antecedent, plus Continuity=
    forked, unchanged) after this migration -- this is exactly what would
    have broken had HL_001 and HL_010 been migrated separately."""
    rules = palm_rules_table.load_rule_set()
    by_id = {r.rule_id: r for r in rules}

    hl_001, hl_010 = by_id["HL_001"], by_id["HL_010"]

    assert hl_001.antecedent_set() < hl_010.antecedent_set()  # proper subset


# ─── S123 Head migration: H_002/H_003/H_013/H_024 move from flat
# compound-value antecedents (dead since the 2026-08-07 reconciliation_
# head.md audit -- the extractor never emits a "Position" flat value, and
# H_002/H_003's own "rising_from_X" Starting_Point tokens were never
# emitted either) onto the structured relational channel already proven
# live by H_014/H_027/H_028. H_002/H_003: Starting_Point value=None +
# relation_target (Line of Life / Lower Mount of Mars). H_013/H_024:
# RESHAPED, not just swapped -- the old two-antecedent (Branching=branched
# AND Position=terminating_on_Mount_of_X) collapses to ONE antecedent
# (Branching value=None + relation_target=Mount of X), following the
# H_014 precedent exactly (dropping the flat Branching=branched
# co-antecedent, since real vision never supplies both the flat and
# relational Branching signal simultaneously).
#
# Of the three real hands replayed, only H_002 ever joins the fired set
# (Head ORIGIN reads Line of Life on every draw on record); H_003/H_013/
# H_024 fire on none of them (Lower Mount of Mars origin and any
# BRANCHES_TO value are both unobserved on every captured hand so far).
# pre_migration_fired lists below are hardcoded, NOT read from any
# fixture's own stale fired_rule_ids field -- verified directly against
# the real engine at current HEAD, before this Head migration's own edit,
# as part of this task's own pre/post replay (see diagnostics/latest_run.md).


def test_head_migration_s120_fires_h002_only():
    """tests/interpretive/fixtures/s120_engine_state.json: Head's
    Starting_Point target is Line of Life. Post-migration, H_002 (single
    antecedent, now relation_target=Line of Life) fires. The ONLY
    difference from the pre-migration fired set is H_002 joining it --
    H_003/H_013/H_024 stay silent (no Lower Mount of Mars origin, no
    Branching target observed on this hand)."""
    fixture = _load_s120_fixture()
    rules = palm_rules_table.load_rule_set()
    targets = fixture["targets"]
    magnitudes = fixture["magnitudes"]
    pre_migration_fired = ["HL_001", "H_028", "L_001", "M_001", "M_014", "M_023"]

    fired = palm_rules_table.match(
        copy.deepcopy(fixture["observation"]), magnitudes, rules, targets=targets
    )
    survivors, suppression_log = palm_rules_table.resolve_priority(fired)
    fired_ids = sorted(r.rule_id for r in fired)
    survivor_ids = sorted(r.rule_id for r in survivors)

    assert "H_002" in fired_ids
    assert "H_003" not in fired_ids
    assert "H_013" not in fired_ids
    assert "H_024" not in fired_ids
    assert fired_ids == sorted(pre_migration_fired + ["H_002"])
    assert set(fired_ids) - set(pre_migration_fired) == {"H_002"}  # the ONLY difference
    assert survivor_ids == fired_ids
    assert suppression_log == []


def test_head_migration_stress_run1_fires_h002_only():
    """diagnostics/slope_magnitude_stress_run_1.json (untracked; data
    transcribed above in _stress_run_1_engine_state): a second, independent
    real Line-of-Life-origin draw. Same shape of proof as the s120 test
    above -- H_002 joins, H_003/H_013/H_024 stay silent, nothing else
    moves relative to this draw's own pre-migration fired set."""
    state = _stress_run_1_engine_state()
    rules = palm_rules_table.load_rule_set()
    pre_migration_fired = ["FT_003", "HL_001", "H_028", "M_001", "M_014", "M_023"]

    fired = palm_rules_table.match(
        copy.deepcopy(state["observation"]), state["magnitudes"], rules, targets=state["targets"]
    )
    survivors, suppression_log = palm_rules_table.resolve_priority(fired)
    fired_ids = sorted(r.rule_id for r in fired)
    survivor_ids = sorted(r.rule_id for r in survivors)

    assert "H_002" in fired_ids
    assert "H_003" not in fired_ids
    assert "H_013" not in fired_ids
    assert "H_024" not in fired_ids
    assert fired_ids == sorted(pre_migration_fired + ["H_002"])
    assert set(fired_ids) - set(pre_migration_fired) == {"H_002"}
    assert survivor_ids == fired_ids
    assert suppression_log == []


def test_head_migration_stress_run2_fires_h002_only():
    """diagnostics/slope_magnitude_stress_run_2.json (untracked; data
    transcribed above in _stress_run_2_engine_state): a third, independent
    real Line-of-Life-origin draw (also the Heart Junction-of-Fingers
    draw, hence HL_003 rather than HL_001 in the pre-migration set). Same
    shape of proof -- H_002 joins, H_003/H_013/H_024 stay silent."""
    state = _stress_run_2_engine_state()
    rules = palm_rules_table.load_rule_set()
    pre_migration_fired = ["FT_003", "HL_003", "H_028", "M_001", "M_014", "M_023"]

    fired = palm_rules_table.match(
        copy.deepcopy(state["observation"]), state["magnitudes"], rules, targets=state["targets"]
    )
    survivors, suppression_log = palm_rules_table.resolve_priority(fired)
    fired_ids = sorted(r.rule_id for r in fired)
    survivor_ids = sorted(r.rule_id for r in survivors)

    assert "H_002" in fired_ids
    assert "H_003" not in fired_ids
    assert "H_013" not in fired_ids
    assert "H_024" not in fired_ids
    assert fired_ids == sorted(pre_migration_fired + ["H_002"])
    assert set(fired_ids) - set(pre_migration_fired) == {"H_002"}
    assert survivor_ids == fired_ids
    assert suppression_log == []


def test_h002_and_h028_remain_independent_after_migration():
    """H_002 (Starting_Point value=None + relation_target=Line of Life)
    and H_028 (joins_at_origin value=None + relation_target=Line of Life)
    both target Line of Life via the SAME source doctrine (Cheiro p146,
    head line from the commencement of the life line) but through
    DIFFERENT attributes (Starting_Point vs. the typed joins_at_origin
    relation) -- their antecedent signatures are therefore never equal
    and neither is a subset of the other. This is the pairwise-subset-
    graph guard for the one pair this migration could plausibly have
    collided with (both single-antecedent rules pointing at the same
    relation_target)."""
    rules = palm_rules_table.load_rule_set()
    by_id = {r.rule_id: r for r in rules}

    h_002, h_028 = by_id["H_002"], by_id["H_028"]

    assert not (h_002.antecedent_set() < h_028.antecedent_set())
    assert not (h_028.antecedent_set() < h_002.antecedent_set())
    assert h_002.antecedent_set() != h_028.antecedent_set()


def test_flat_subfield_fill_only_cannot_clobber_ft_013_protection():
    """FT_013 protection: a fill_only BREAK TYPE=broken must NEVER
    overwrite a Continuity value the plain-sentence channel already
    supplied -- unconditional overwrite here would silently kill FT_013
    while fixing FT_012, trading one dead rule for another (see
    ontology_registry.json's vision_flat_subfields "_note", which is
    explicit about this exact failure mode)."""
    observation = {"Line of Fate": {"Continuity": "double"}}
    flat_subfields = {
        "Line of Fate": {
            "Continuity": {"value": "broken", "write_policy": "fill_only"},
        },
    }

    log = palm_reading._merge_flat_subfields(observation, flat_subfields)

    assert observation["Line of Fate"]["Continuity"] == "double"  # unclobbered
    assert log == [{
        "feature": "Line of Fate", "attribute": "Continuity",
        "incoming_value": "broken", "existing_value": "double",
        "policy": "fill_only", "decision": "skipped_fill_only_occupied",
    }]  # the skip is LOGGED -- a normal outcome, not a silent no-op


def test_flat_subfield_fill_only_writes_when_slot_is_empty():
    """Complements the clobber-guard test above: fill_only DOES write when
    the slot was never occupied by another channel (the whole point of
    LENGTH EXTENT/BREAK TYPE existing at all)."""
    observation = {"Line of Fate": {}}
    flat_subfields = {
        "Line of Fate": {
            "Continuity": {"value": "broken", "write_policy": "fill_only"},
        },
    }

    log = palm_reading._merge_flat_subfields(observation, flat_subfields)

    assert observation["Line of Fate"]["Continuity"] == "broken"
    assert log == [{
        "feature": "Line of Fate", "attribute": "Continuity",
        "incoming_value": "broken", "existing_value": None,
        "policy": "fill_only", "decision": "written_fill_only",
    }]


def test_flat_subfield_authoritative_overwrites_existing_value():
    """authoritative SLOPE wins over any LLM-emitted Slope, mirroring the
    P-wins/Development-wins precedent exactly -- proves the OTHER half of
    write_policy, complementing the fill_only tests above."""
    observation = {"Line of Head": {"Slope": "straight"}}
    flat_subfields = {
        "Line of Head": {
            "Slope": {"value": "downward", "write_policy": "authoritative"},
        },
    }

    log = palm_reading._merge_flat_subfields(observation, flat_subfields)

    assert observation["Line of Head"]["Slope"] == "downward"  # overwritten
    assert log == [{
        "feature": "Line of Head", "attribute": "Slope",
        "incoming_value": "downward", "existing_value": "straight",
        "policy": "authoritative", "decision": "written_authoritative",
    }]


def test_flat_subfield_illegal_pair_dropped_and_logged():
    """Defensive legality gate: a (feature, attribute) pair not declared
    for that feature in the registry's attribute_feature_mapping is
    dropped and logged, never written -- proven with a synthetic pair
    extract_flat_subfields itself could never actually produce (its own
    per-feature vision_flat_subfields menu already ties each label to a
    legal feature), so this exercises the defensive check in isolation."""
    observation = {}
    flat_subfields = {
        "Thumb": {
            "Slope": {"value": "downward", "write_policy": "authoritative"},
        },
    }

    log = palm_reading._merge_flat_subfields(observation, flat_subfields)

    assert observation == {}  # nothing written
    assert log == [{
        "feature": "Thumb", "attribute": "Slope",
        "incoming_value": "downward", "existing_value": None,
        "policy": "authoritative", "decision": "skipped_illegal_pair",
    }]


# ─── S118: censor jurisdiction (the ratified principle, generalized) ────
#
# 3a3d625 applied "a rule-fired feature is outside the retrieval support-
# gate's authority" to the two gate TUPLES. The tests below cover the
# SAME principle applied to the banned-mention censor: a mention
# attributable to a feature that fired a rule is never a hallucination,
# whichever feature's needle happened to match it.
#
# WHY EVERY BEHAVIOUR-CHANGING CASE HERE INVOLVES A SHARED NEEDLE (stated
# so this section does not read as a mount-only patch): after 3a3d625 a
# claimed feature is already absent from unsupported_features, so the
# censor can never flag it for naming ITSELF. The only mentions the
# censor could still wrongly flag are ones where some OTHER, genuinely
# unsupported feature shares or overlaps the matched needle. The
# predicate is general over any such collision; the two that exist in
# today's _SUPPORT_NEEDLES are {mars positive, mars negative} on "mars"
# and {mount of apollo, sun line} on "sun". Both are exercised below, in
# both directions.


def _censor(text: str, unsupported: tuple[str, ...], claimed: set[str]) -> list[str]:
    """The censor as complete_palm_reading actually wires it: the allowed
    needles are DERIVED from the claimed feature set, never handed in
    directly, so these tests exercise the real derivation too."""
    return palm_reading._check_banned_feature_mentions(
        text,
        unsupported,
        palm_reading._allowed_needles_for_claimed_features(claimed),
    )


def test_censor_allows_overlapping_needle_when_apollo_holds_the_claim():
    """GENERALITY 1/2 (the sun/apollo overlap, forward direction). The
    reading names the Mount of the Sun because "mount of apollo" fired a
    rule; "sun line" is genuinely unsupported and shares the "sun"
    needle. The mention is attributable to the claim, so it must not
    fail -- and nothing about this case is Mars-specific."""
    text = "The Mount of the Sun is generously formed in your hand."

    assert _censor(text, ("sun line",), {"mount of apollo"}) == []
    # ... and the SAME text with no claim behind it is still caught.
    assert _censor(text, ("sun line",), set()) == [
        "unsupported feature mentioned: sun line"
    ]


def test_censor_allows_overlapping_needle_when_a_non_mount_line_holds_the_claim():
    """GENERALITY 2/2, and the case that PINS THE PREDICATE'S SHAPE.

    The claimed feature is the SUN LINE -- a line, not a mount -- so this
    is the anti-mount-patch proof. The unsupported feature is "mount of
    apollo", whose needles ("apollo", "sun") are a strict SUPERSET of the
    claimed sun line's ("sun",).

    This distinguishes the shipped per-MATCHED-NEEDLE predicate from the
    coarser whole-feature-subset alternative recorded as REJECTED in
    _check_banned_feature_mentions' docstring. Under the subset form,
    needles(mount of apollo) is not a subset of allowed={"sun"}, so this
    sentence would still fail -- even though the only word it actually
    matched on, "sun", is fully accounted for by the claim. Under the
    shipped form it passes, which is the correct outcome."""
    assert _censor(
        "Your sun line runs clear and unbroken.",
        ("mount of apollo",),
        {"sun line"},
    ) == []


def test_censor_still_fails_the_unsupported_feature_named_by_its_own_word():
    """GUARD INTACT, hardest shape: the SAME claimed/unsupported pairing
    as the test above, but the text now names the unsupported feature by
    a word no claimed feature can account for ("apollo" belongs to no
    claim here). Proves the exemption is per-matched-word, not a blanket
    pass for any feature that merely overlaps a claim somewhere."""
    assert _censor(
        "The Mount of Apollo is generously formed.",
        ("mount of apollo",),
        {"sun line"},
    ) == ["unsupported feature mentioned: mount of apollo"]


def test_censor_still_fails_a_genuinely_unsupported_unclaimed_feature():
    """GUARD INTACT, the plain hallucination case this check exists for:
    unsupported features named in the text, with claims present but none
    sharing their needles. Must fail exactly as it did before S118."""
    assert _censor(
        "Your sun line runs clear, and a star sits above it.",
        ("sun line", "markings/other features"),
        {"head line", "life line"},
    ) == [
        "unsupported feature mentioned: sun line",
        "unsupported feature mentioned: markings/other features",
    ]


@pytest.mark.parametrize(
    "text, unsupported, expected",
    [
        (
            "The Upper Mount of Mars gives you active courage.",
            ("mount of mars negative",),
            ["unsupported feature mentioned: mount of mars negative"],
        ),
        (
            "Your sun line runs clear and unbroken.",
            ("sun line", "mount of apollo"),
            [
                "unsupported feature mentioned: sun line",
                "unsupported feature mentioned: mount of apollo",
            ],
        ),
        # Word-boundary matching is untouched by S118: "sunny" is not
        # "sun" and "remarkable" is not "mark", claims or no claims.
        (
            "A sunny disposition and a remarkable steadiness.",
            ("sun line", "markings/other features"),
            [],
        ),
    ],
)
def test_censor_with_no_claims_at_all_is_unchanged(text, unsupported, expected):
    """NO CLAIMS: the degenerate case. An empty allowed-needle set must
    reproduce the pre-S118 behaviour exactly -- which is also the LLM
    Stage-1 path's permanent state (PalmReadingPrep.rule_claim_features
    defaults empty there), so this doubles as the no-regression proof for
    every reading that never runs the rule engine."""
    assert _censor(text, unsupported, set()) == expected
    # The same call through the DEFAULT argument -- i.e. every
    # pre-existing caller, including the retired _run_ring1_checks path.
    assert palm_reading._check_banned_feature_mentions(text, unsupported) == expected


def test_llm_stage_one_prep_grants_no_censor_exemption():
    """The jurisdiction boundary itself: retrieval-sourced (LLM Stage-1)
    claims are INSIDE the support gate's authority and must not widen the
    allowed set. Pinned on the dataclass default, since that default is
    the only thing separating the two paths."""
    prep = palm_reading.PalmReadingPrep(
        gated_results={}, supported_features=(), unsupported_features=(),
        claims=(), texts_by_feature={},
    )
    assert prep.rule_claim_features == frozenset()
    assert palm_reading._allowed_needles_for_claimed_features(
        prep.rule_claim_features
    ) == frozenset()


# ─── S118: the Mars live failure, reproduced deterministically ──────────

_UPPER_MARS_ONLY = "MOUNTS:\n  DEVELOPMENT (Upper Mount of Mars): present\n"

# The extraction call the fixture above provokes. observation_extractor's
# incompleteness guard RETRIES the whole batch whenever a feature with
# substantive prose comes back empty, so answering it is what keeps these
# tests at ONE extractor call. The value is the same one the deterministic
# DEVELOPMENT parse merges in regardless, so the observation the engine
# finally matches on is identical either way.
_UPPER_MARS_OBSERVATION = _observation_response(
    {"Upper Mount of Mars": {"Development": {"value": "present"}}}
)

# The real voiced C6 sentence from the live run
# (diagnostics/s117_live_confirmation_raw.json), verbatim.
_C6_SENTENCE = (
    "The Upper Mount of Mars gives you active courage and a martial spirit."
)


def test_upper_mars_claim_survives_the_censor_end_to_end(
    rules_engine_on, no_llm_extraction, monkeypatch,
):
    """THE LIVE FAILURE, reproduced deterministically (no live call).

    Live shape exactly: M_023 fires for "mount of mars positive"
    (jurisdiction-excluded from both gate tuples by 3a3d625), while its
    sibling "mount of mars negative" is genuinely unsupported and shares
    the single "mars" needle. Before S118 this failed the whole reading
    twice over -- once at the Stage-2 retry seam and once at the
    fail-closed backstop -- with "unsupported feature mentioned: mount of
    mars negative" (live evidence: that exact string, twice, in
    validation_failures).

    Falls out of the general predicate; nothing here is Mars-specific.
    The call count is part of the assertion: 2 calls means the
    extra-validator seam saw no failure and Stage 2 never needed its
    retry."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))  # life-line text
    client = _FakeClient(responses=[
        (_UPPER_MARS_OBSERVATION, None),
        (_C6_SENTENCE + "[C1]", None),
    ])

    result = generate_palm_reading(
        palm_left=_UPPER_MARS_ONLY, palm_right=None, client=client
    )

    assert _engine_diag(result)["fired_rule_ids"] == ["M_023"]
    assert [c.feature for c in result.claims] == ["mount of mars positive"]
    # The sentence reaches the delivered text, and the reading is clean.
    assert _C6_SENTENCE in result.reading_text
    assert result.validation.failures == ()
    assert result.validation.passed is True
    assert len(client.completions.calls) == 2  # extractor + ONE voice call, no retry


def test_unclaimed_mars_sibling_is_still_declined_not_promoted(
    rules_engine_on, no_llm_extraction, monkeypatch,
):
    """DECLINE UNCHANGED. S118 touches the CENSOR only: the unclaimed
    sibling must stay honestly unsupported and stay named in the decline
    block. A censor exemption that silently promoted it to supported
    would be a fidelity regression, so it is asserted on the same run
    shape as the test above."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))
    client = _FakeClient(responses=[
        (_UPPER_MARS_OBSERVATION, None),
        (_C6_SENTENCE + "[C1]", None),
    ])

    result = generate_palm_reading(
        palm_left=_UPPER_MARS_ONLY, palm_right=None, client=client
    )

    # Claimed sibling: in NEITHER tuple (3a3d625). Unclaimed sibling:
    # still unsupported, exactly as before S118.
    assert "mount of mars positive" not in result.supported_features
    assert "mount of mars positive" not in result.unsupported_features
    assert "mount of mars negative" in result.unsupported_features
    assert "mount of mars negative" not in result.supported_features

    decline_features = palm_reading._compute_decline_features(
        result.supported_features, result.unsupported_features, (), result.claims,
    )
    assert "mount of mars negative" in decline_features
    assert "mount of mars positive" not in decline_features
    assert "mount of mars negative" in result.reading_text  # named in the decline block


def test_censor_still_fails_end_to_end_when_the_text_names_an_unclaimed_feature(
    rules_engine_on, no_llm_extraction, monkeypatch,
):
    """GUARD INTACT, end to end on the same wiring as the Mars test: the
    Upper Mars claim is present and legitimate, but the draft ALSO names
    the sun line, which no rule claimed and no chunk supported. The
    reading must still fail -- the exemption covers only words a claim
    accounts for, and "sun" is not one of them here."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_chunk()]))
    draft = _C6_SENTENCE + "[C1] A clear sun line marks you for renown.[C1]"
    client = _FakeClient(responses=[
        (_UPPER_MARS_OBSERVATION, None),
        (draft, None),
        (draft, None),  # Stage-2 retry returns the same offending draft
    ])

    result = generate_palm_reading(
        palm_left=_UPPER_MARS_ONLY, palm_right=None, client=client
    )

    assert result.validation.passed is False
    assert "unsupported feature mentioned: sun line" in result.validation.failures
    assert not any("mount of mars negative" in f for f in result.validation.failures)


# ═══ S119 STEP 3: jurisdiction/decline sourced from SURVIVORS ════════════
#
# The set that exempts a feature from the retrieval support gate (and
# therefore from the decline block) is built from the SURVIVING RULES, not
# from the claims those rules produce. See _prepare_deterministic_prep's
# own comment for the invariant. The bug this closes: pre-Step-2 a rule
# could fire, survive resolve_priority, then lose its claim to chunk
# resolution -- and its feature was then declined as "not addressed by the
# texts" while that feature's doctrine had in fact fired.


def _broken_fate_line_client() -> _FakeClient:
    """Line of Fate Continuity=broken fires FT_011 (single-antecedent) ->
    one surviving fate-line rule. Deliberately a FATE rule: the fate file
    is where the Step-0 audit found every one of its rules unresolvable
    (source_page 103-105, no non-empty chunk on any of them), so fate line
    is the feature the false decline was actually observed on."""
    return _FakeClient(responses=[
        (_observation_response({"Line of Fate": {"Continuity": {"value": "broken"}}}), None),
    ])


_BROKEN_FATE_PROSE = "FATE LINE: Present but broken in the middle of the palm.\n"


# ─── (1) THE FALSE DECLINE, FIXED ───────────────────────────────────────


def test_fired_and_surviving_fate_rule_is_not_falsely_declined(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """HARDEST CASE -- the exact production shape of the bug, reconstructed
    deterministically (no live call).

    Retrieval is fed ONLY head-line text, so the support gate has nothing
    for the fate line and would classify it UNSUPPORTED -> declined ("the
    texts do not clearly address your fate line"). But a fate rule fired
    and survived, so the fate line is self-grounded on that rule's own
    citation and the gate has no jurisdiction over it. It must appear in
    NEITHER tuple, and must NOT be declined."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_head_line_chunk()]))

    prep = palm_reading.prepare_palm_reading(
        palm_left=_BROKEN_FATE_PROSE, palm_right=None,
        client=_broken_fate_line_client(),
    )

    diag = prep.diagnostics["rules_engine"]
    assert diag["fired_rule_ids"] == ["FT_011"]
    assert diag["surviving_rule_ids"] == ["FT_011"]
    assert diag["surviving_rule_features"] == ["fate line"]

    # THE FIX: not unsupported, not supported -- outside the gate entirely.
    assert "fate line" not in prep.unsupported_features
    assert "fate line" not in prep.supported_features
    assert prep.rule_claim_features == frozenset({"fate line"})

    # ...and therefore never selected into the decline block.
    decline_features = palm_reading._compute_decline_features(
        prep.supported_features, prep.unsupported_features, (), prep.claims,
    )
    assert "fate line" not in decline_features


# ─── (2) REGRESSION: no surviving rule -> still declined ────────────────


def test_feature_with_no_surviving_rule_is_still_declined(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """The guard this step must not weaken. Same run shape as above, but
    the fate line contributes only an UNMAPPED quality -- nothing fires for
    it -- so the gate keeps jurisdiction and declines it exactly as before.
    A genuinely-unaddressed feature is still honestly declined."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_head_line_chunk()]))
    client = _FakeClient(responses=[
        (_observation_response(
            {"Line of Head": {"Length": {"value": "short"}}},
            unmapped={"Line of Fate": [{"quality": "straight", "attribute_guess": None}]},
        ), None),
    ])

    prep = palm_reading.prepare_palm_reading(
        palm_left=(
            "HEAD LINE: Short and clearly marked.\n"
            "FATE LINE: Present, straight, and clearly marked.\n"
        ),
        palm_right=None, client=client,
    )

    diag = prep.diagnostics["rules_engine"]
    assert diag["surviving_rule_features"] == ["head line"]
    assert "fate line" not in diag["surviving_rule_features"]

    assert "fate line" in prep.unsupported_features
    decline_features = palm_reading._compute_decline_features(
        prep.supported_features, prep.unsupported_features, (), prep.claims,
    )
    assert "fate line" in decline_features
    # ...while the head line, which DID fire, stays exempt.
    assert "head line" not in decline_features


# ─── (3) INVARIANT: survivor-sourced == claim-sourced, today ────────────


def test_survivor_sourced_set_equals_claim_sourced_set_on_a_multi_feature_run(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """BEHAVIOR-PRESERVING PROOF. Step 2 guarantees every survivor yields a
    claim, so the two derivations must agree exactly -- across MORE THAN
    ONE feature, so the check is not trivially satisfied by a single-rule
    run."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_head_line_chunk()]))
    client = _FakeClient(responses=[
        (_observation_response({
            "Line of Head": {"Length": {"value": "short"}},
            "Line of Fate": {"Continuity": {"value": "broken"}},
        }), None),
    ])

    prep = palm_reading.prepare_palm_reading(
        palm_left="HEAD LINE: Short and clearly marked.\n" + _BROKEN_FATE_PROSE,
        palm_right=None, client=client,
    )

    diag = prep.diagnostics["rules_engine"]
    survivor_sourced = set(diag["surviving_rule_features"])
    claim_sourced = {c.feature for c in prep.claims}

    assert len(survivor_sourced) > 1, "single-feature run proves nothing here"
    assert survivor_sourced == claim_sourced == {"head line", "fate line"}
    assert prep.rule_claim_features == frozenset(survivor_sourced)


# ─── (4) ROBUSTNESS: the whole point of sourcing from survivors ─────────


def test_survivor_with_no_claim_is_still_exempt_from_decline(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """THE REASON THIS STEP EXISTS, not a hypothetical. This simulates
    exactly what the pre-Step-2 code did for 13 of 99 live rules: a rule
    fires, survives resolve_priority, and then produces NO claim.

    Under the old claim-sourced set the feature fell straight back into
    `unsupported_features` and was declined as unaddressed. Sourced from
    survivors, it stays exempt: the reading may lose the claim, but it can
    no longer assert that the texts do not address a feature whose
    doctrine demonstrably fired."""
    from agent.interpretive import rule_to_claim

    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_head_line_chunk()]))

    real_claims_from_rules = rule_to_claim.claims_from_rules
    seen_survivors: list = []

    def _claimless(surfaced_rules, *args, **kwargs):
        # Prove the survivors really did reach the bridge before we drop
        # their claims -- otherwise this test would pass on an empty
        # survivor list and prove nothing.
        seen_survivors.extend(r.rule_id for r in surfaced_rules)
        _claims, diagnostics = real_claims_from_rules(surfaced_rules, *args, **kwargs)
        return (), diagnostics

    monkeypatch.setattr(rule_to_claim, "claims_from_rules", _claimless)

    prep = palm_reading.prepare_palm_reading(
        palm_left=_BROKEN_FATE_PROSE, palm_right=None,
        client=_broken_fate_line_client(),
    )

    assert seen_survivors == ["FT_011"]
    assert prep.claims == ()  # the claim really is gone
    diag = prep.diagnostics["rules_engine"]
    assert diag["surviving_rule_ids"] == ["FT_011"]
    assert diag["surviving_rule_features"] == ["fate line"]

    # ...and the feature is STILL out of the gate's jurisdiction.
    assert "fate line" not in prep.unsupported_features
    assert "fate line" not in prep.supported_features
    assert prep.rule_claim_features == frozenset({"fate line"})
    decline_features = palm_reading._compute_decline_features(
        prep.supported_features, prep.unsupported_features, (), prep.claims,
    )
    assert "fate line" not in decline_features


def test_engine_failure_reports_an_empty_surviving_feature_set(
    rules_engine_on, no_llm_extraction, monkeypatch
):
    """The key is present on EVERY return path, fail-closed included -- its
    consumer indexes it directly rather than .get()-defaulting, so a path
    that omitted it would raise rather than silently re-enable the false
    decline."""
    monkeypatch.setattr(palm_reading, "search", _FakeSearch([_head_line_chunk()]))
    monkeypatch.setattr(
        palm_rules_table, "load_rule_set",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("rule dir gone")),
    )

    prep = palm_reading.prepare_palm_reading(
        palm_left=_BROKEN_FATE_PROSE, palm_right=None,
        client=_broken_fate_line_client(),
    )

    diag = prep.diagnostics["rules_engine"]
    assert diag["failed"] is True
    assert diag["surviving_rule_features"] == []
    assert prep.rule_claim_features == frozenset()


# ══ S119 Step 6: the needle-table split (pure rename, no behaviour) ════
#
# _SUPPORT_NEEDLES served two jobs with different requirements -- corpus
# support-gate matching (job A, permissive substring against OCR'd book
# text) and output-feature identification (job B, word-boundary against
# the model's fluent English / the S118 censor above). Step 6 split it
# into _RETRIEVAL_NEEDLES and _OUTPUT_FEATURE_IDENTIFIERS with IDENTICAL
# values. These tests exist to prove that split changed NOTHING, and to
# make any future divergence a conscious, tested edit rather than a
# silent one.

# The needle values EXACTLY as they stood before the split, transcribed
# from the pre-Step-6 _SUPPORT_NEEDLES literal. An independent oracle on
# purpose: comparing the two split tables to each other alone would pass
# even if BOTH had drifted together.
_STEP6_PRE_SPLIT_NEEDLES: dict[str, tuple[str, ...]] = {
    "life line": ("life",),
    "head line": ("head",),
    "heart line": ("heart",),
    "fate line": ("fate",),
    "sun line": ("sun",),
    "thumb": ("thumb",),
    "fingers": ("finger",),
    "mount of venus": ("venus",),
    "mount of jupiter": ("jupiter",),
    "mount of saturn": ("saturn",),
    "mount of apollo": ("apollo", "sun"),
    "mount of mercury": ("mercury",),
    "mount of mars positive": ("mars",),
    "mount of mars negative": ("mars",),
    "mount of luna": ("luna", "moon"),
    "markings/other features": (
        "mark", "star", "cross", "island", "square", "circle", "hair",
    ),
}


def test_step6_both_tables_equal_the_pre_split_values():
    """REQUIREMENT 1: value-identity, pinned against the transcribed
    pre-split oracle. A future INTENTIONAL divergence has to edit one of
    these two assertions, which is the whole point of splitting."""
    assert palm_reading._RETRIEVAL_NEEDLES == _STEP6_PRE_SPLIT_NEEDLES
    assert palm_reading._OUTPUT_FEATURE_IDENTIFIERS == _STEP6_PRE_SPLIT_NEEDLES
    # ... and to each other, so a partial edit is caught too.
    assert palm_reading._RETRIEVAL_NEEDLES == palm_reading._OUTPUT_FEATURE_IDENTIFIERS
    assert palm_reading._FEATURE_NEEDLES_BASE == _STEP6_PRE_SPLIT_NEEDLES


def test_step6_tables_are_separately_addressable_objects():
    """The split has to be REAL: three distinct dict objects, not one
    object under three names. Otherwise a future per-job value edit would
    silently reach the other job -- exactly what Step 6 removes."""
    tables = (
        palm_reading._FEATURE_NEEDLES_BASE,
        palm_reading._RETRIEVAL_NEEDLES,
        palm_reading._OUTPUT_FEATURE_IDENTIFIERS,
    )
    assert len({id(t) for t in tables}) == 3


def test_step6_leaves_no_support_needles_alias_behind():
    """Full repointing, no deprecated alias -- so nothing can keep
    reading the conflated table by its old name."""
    assert not hasattr(palm_reading, "_SUPPORT_NEEDLES")


@pytest.mark.parametrize(
    "feature, text, score, expected",
    [
        # Plain-substring permissiveness is job A's defining property and
        # is UNCHANGED: "lifeline" (no word boundary) still supports.
        ("life line", "the lifeline of the subject", 0.55, True),
        # The 0.30 noise floor still gates, needle or no needle.
        ("life line", "the line of life is deep", 0.29, False),
        ("life line", "the line of life is deep", 0.30, True),
        # Wrong-topic chunk above the floor is still rejected.
        ("heart line", "the line of fate rises from the wrist", 0.90, False),
        # Dual-needle features: either needle supports.
        ("mount of apollo", "also called the Mount of Apollo", 0.50, True),
        ("mount of apollo", "THE MOUNT OF THE SUN", 0.50, True),
        ("mount of luna", "the Mount of the Moon", 0.50, True),
        # The documented shared-needle imprecision is PRESERVED, not
        # quietly fixed: one "mars" chunk supports both Mars mounts.
        ("mount of mars positive", "the Mount of Mars", 0.50, True),
        ("mount of mars negative", "the Mount of Mars", 0.50, True),
        # Unknown feature contributes no needles and never supports.
        ("no such feature", "mars venus jupiter saturn", 0.99, False),
    ],
)
def test_step6_job_a_support_gate_behaviour_unchanged(feature, text, score, expected):
    """REQUIREMENT 2: _chunk_supports_feature, now reading
    _RETRIEVAL_NEEDLES, behaves exactly as it did off _SUPPORT_NEEDLES."""
    chunk = {"text": text, "score": score}
    assert palm_reading._chunk_supports_feature(chunk, feature) is expected


def test_step6_job_b_shared_and_overlapping_needle_cases_unchanged():
    """REQUIREMENT 3: the S118 censor cases, re-run against the repointed
    _OUTPUT_FEATURE_IDENTIFIERS. Same `_censor` helper, same expectations
    as the S118 block above -- both shared-needle families ("mars" across
    the two Mars mounts, "sun" across apollo/sun line) in both
    directions, plus the word-boundary guard."""
    # "sun" overlap, forward: apollo holds the claim, sun line unsupported.
    assert _censor(
        "The Mount of the Sun is generously formed in your hand.",
        ("sun line",),
        {"mount of apollo"},
    ) == []
    # "sun" overlap, reverse: the sun line holds the claim.
    assert _censor(
        "Your sun line runs clear and unbroken.",
        ("mount of apollo",),
        {"sun line"},
    ) == []
    # "mars" shared needle: Upper claimed, Lower unsupported -- allowed.
    assert _censor(
        "The Upper Mount of Mars gives you active courage.",
        ("mount of mars negative",),
        {"mount of mars positive"},
    ) == []
    # ... and the same sentence with no claim behind it is still caught.
    assert _censor(
        "The Upper Mount of Mars gives you active courage.",
        ("mount of mars negative",),
        set(),
    ) == ["unsupported feature mentioned: mount of mars negative"]
    # Guard intact: a word no claim can account for still fails.
    assert _censor(
        "The Mount of Apollo is generously formed.",
        ("mount of apollo",),
        {"sun line"},
    ) == ["unsupported feature mentioned: mount of apollo"]
    # Word-boundary matching (job B's defining property) is untouched.
    assert _censor(
        "A sunny disposition and a remarkable steadiness.",
        ("sun line", "markings/other features"),
        set(),
    ) == []


def test_step6_absence_patterns_by_feature_unchanged():
    """REQUIREMENT 4: the TIER 2 absence patterns, built off the
    repointed _RETRIEVAL_NEEDLES, are unchanged. Asserted against the
    TIER 2 patterns DIRECTLY rather than through _is_absence, so TIER 1's
    feature-agnostic phrase list cannot mask a TIER 2 regression."""
    patterns = palm_reading._ABSENCE_PATTERNS_BY_FEATURE
    assert set(patterns) == set(_STEP6_PRE_SPLIT_NEEDLES)

    # F-B's own real-production case: names the feature, genuine absence.
    assert patterns["markings/other features"].search("No marks clearly visible")
    # F-E's comma-list case (S70, the pass-4 phrasing that defeated the
    # pre-F-E filler groups).
    assert patterns["markings/other features"].search(
        "No crosses, stars, grilles, squares, or moles clearly visible"
    )
    # Conservative-by-construction: line-QUALITY detail containing the
    # markings feature's own "island" needle must still NOT read as an
    # absence of the life/head/heart line, because none of those three
    # features' own nouns appear in it.
    quality = "no breaks, chains, forks, or islands visible"
    for feature in ("life line", "head line", "heart line"):
        assert not patterns[feature].search(quality)
        assert not palm_reading._is_absence(quality, feature)
