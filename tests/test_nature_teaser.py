"""Offline unit tests for the deterministic nature teaser (S178, Phase 1.1).

Guards the honesty posture: composed ONLY from computed chart fields + the
sourced gana table; anchored to the person's own placements (not Barnum);
deterministic; graceful on missing fields; never emits a number.
"""
from agent.astro.nature_teaser import build_nature_teaser

# A synthetic chart dict shaped like calculate_chart output (the fields the
# teaser reads). Ashwini -> Deva in the Muhurtha-Chinthamani GANA table.
CHART = {
    "birth_details": {"name": "Ravi Kumar"},
    "lagna_chart": {"ascendant": "Leo", "ascendant_lord": "Sun",
                    "rasi": "Aries", "nakshatra": "Ashwini",
                    "nakshatra_pada": 1, "nakshatra_lord": "Ketu"},
    "planetary_positions": {"Sun": {"house": 10, "sign": "Taurus"},
                            "Mars": {"house": 3, "sign": "Libra"}},
    "dasha": {"current_mahadasha": {"lord": "Saturn", "end": "2030"},
              "current_antardasha": {"lord": "Mercury", "end": "Mar 2027"}},
}


def test_headline_is_the_identity_token():
    t = build_nature_teaser(CHART)
    assert t["headline"] == "Ashwini Moon · Leo rising"


def test_gana_from_sourced_table():
    # Ashwini (index 0) -> Deva per GANA_BY_NAKSHATRA (Muhurtha-Chinthamani).
    assert build_nature_teaser(CHART)["signature"]["gana"] == "Deva"


def test_sections_anchored_personalised_not_barnum():
    """Titled sections, each anchored to the person's OWN placements (specificity
    is the Barnum defence), and personalised with the first name (AstroSage-style)."""
    t = build_nature_teaser(CHART)
    titles = [s["title"] for s in t["sections"]]
    assert "Character" in titles and "Right now" in titles
    assert "Drive & energy" in titles  # Mars is placed -> its section appears
    body = " ".join(s["body"] for s in t["sections"])
    assert "Ashwini" in body and "Aries" in body and "Leo rising" in body and "Ketu" in body
    # Character section leads with the first name, like AstroSage ("Ravi, ...").
    char = next(s for s in t["sections"] if s["title"] == "Character")
    assert char["body"].startswith("Ravi,")


def test_dasha_line_uses_real_periods():
    t = build_nature_teaser(CHART)
    assert "Saturn–Mercury" in t["dasha_line"]
    assert t["dasha"]["mahadasha"]["lord"] == "Saturn"
    assert t["dasha"]["antardasha"]["lord"] == "Mercury"


def test_deterministic():
    assert build_nature_teaser(CHART) == build_nature_teaser(CHART)


def test_graceful_on_empty_chart():
    t = build_nature_teaser({})
    assert t["sections"] == [] and t["headline"] is None
    assert t["dasha"] == {} and t["dasha_line"] is None
    assert t["disclaimer"]  # the honest line is always present


def test_never_emits_a_number():
    t = build_nature_teaser(CHART)
    assert "score" not in t and "total" not in t and "rating" not in t


def test_honest_disclaimer_present():
    d = build_nature_teaser(CHART)["disclaimer"].lower()
    assert "not a fixed fate" in d and ("ai" in d)
