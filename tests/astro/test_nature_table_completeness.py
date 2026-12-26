"""S196 guard: the nature-reveal gloss tables must stay COMPLETE against the
engine enums they translate.

Each of these tables maps an engine-produced value (a gana, a yoni animal, a
Pancha-Mahapurusha yoga name, a Jaimini chara-karaka planet) to plain-English
prose for the reveal. They are fail-SAFE (an unknown key is silently omitted,
never rendered wrong), so a mismatch does NOT crash -- it silently DROPS a real
character signal from the reading, invisible in production. These tests turn that
silent gap into a loud failure the moment the engine adds or renames a value and
a gloss table is not updated in the same change.
"""
from agent.astro.nature_teaser import (_AK_DRIVE, _GANA_HONEST,
                                        _MAHAPURUSHA_GLOSS, _YONI_EN)
from agent.calculations.compatibility._ashtakoot_tables import (GANA_BY_NAKSHATRA,
                                                                YONI_BY_NAKSHATRA)
from agent.calculations.core._panchanga_tables import NAKSHATRA_NAMES


def test_all_27_nakshatras_present_for_lookup():
    # _deep_signals / _gana_for resolve the gana+yoni by NAKSHATRA_NAMES.index();
    # both source tables must cover every nakshatra index or a chart silently
    # loses its temperament/instinct signal.
    assert len(NAKSHATRA_NAMES) == 27
    assert all(i in YONI_BY_NAKSHATRA for i in range(27))
    assert all(i in GANA_BY_NAKSHATRA for i in range(27))


def test_yoni_table_covers_every_engine_animal():
    missing = sorted(set(YONI_BY_NAKSHATRA.values()) - set(_YONI_EN))
    assert not missing, f"_YONI_EN is missing engine yoni animals: {missing}"


def test_gana_table_covers_every_engine_gana():
    missing = sorted(set(GANA_BY_NAKSHATRA.values()) - set(_GANA_HONEST))
    assert not missing, f"_GANA_HONEST is missing engine gana values: {missing}"


def test_mahapurusha_table_covers_every_yoga_name():
    # The detector's yoga_name values (one per eligible planet). If the engine
    # renames one (e.g. 'Shasha' -> 'Sasa'), this fires instead of silently
    # dropping that archetype from the reveal.
    from agent.calculations.yogas.catalog.pancha_mahapurusha import _YOGA_NAMES
    missing = sorted(set(_YOGA_NAMES.values()) - set(_MAHAPURUSHA_GLOSS))
    assert not missing, f"_MAHAPURUSHA_GLOSS is missing yoga names: {missing}"


def test_ak_drive_covers_every_chara_karaka_planet():
    # The Atmakaraka is always one of the chara-karaka planets (Ketu excluded by
    # PVR design). _AK_DRIVE must gloss every one of them.
    from agent.calculations.jaimini.karakas import _CHARA_PLANETS
    missing = sorted(set(_CHARA_PLANETS) - set(_AK_DRIVE))
    assert not missing, f"_AK_DRIVE is missing chara-karaka planets: {missing}"
