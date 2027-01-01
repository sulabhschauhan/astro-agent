"""Transit-to-natal and transit-to-transit aspect detection.

Purpose: aspects cast by transit planets onto natal placements.

LOCKED DECISIONS (Session 20):
- Reuses aspect math from agent.calculations.core.aspects -- specifically
  signs_aspected_by() / does_planet_aspect_sign() / aspects_between(). Do
  NOT reimplement drishti rules; this module is wiring only.
- Sign-name bridging: the aspects API uses string sign names ("Aries"..
  "Pisces"), while TransitPlacement carries integer sign (1-12). This
  module owns the int->string conversion at the call boundary. A single
  SIGN_NAMES tuple is defined here as the conversion source; do NOT add
  yet-another canonical sign list elsewhere.
- ASPECTING_PLANETS (9 planets, nodes included) from core.aspects is the
  authoritative aspect-source set. Rahu/Ketu casting 5/7/9 graha drishti is
  the locked P1.3 decision -- do not re-debate.
- Aspect targets: natal planets (P2.2.3 primary scope). Natal house cusps
  via whole-sign are free derivations; expose as a secondary target type
  but mark with a TODO if specific fixture validation isn't planned yet.
"""

from dataclasses import dataclass

from agent.calculations.core.aspects import signs_aspected_by
from agent.calculations.transits.gochara import TransitSnapshot

# Exists ONLY to bridge TransitPlacement's integer-sign convention (1-12) to
# the string-sign convention used by agent.calculations.core.aspects. Do not
# import this elsewhere -- call sites that need sign names should pull from
# core.aspects directly.
SIGN_NAMES: tuple[str, ...] = (
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
)


@dataclass(frozen=True)
class TransitAspect:
    aspecting_planet: str        # transit planet name
    aspecting_sign: int          # 1-12, sign the transit planet occupies
    target_type: str             # "natal_planet" or "natal_house"
    target_label: str            # planet name or house number as string
    aspect_house_number: int     # 5/7/9/etc. -- which classical aspect position


def compute_transit_aspects(
    snapshot: TransitSnapshot, natal_placements: tuple
) -> tuple[TransitAspect, ...]:
    """Compute the graha drishti cast by each transit planet in `snapshot`
    onto each natal placement.

    natal_placements: a tuple of ``(target_type, target_label, sign_name)``
      triples, where target_type is ``"natal_planet"`` or ``"natal_house"``,
      target_label is the planet name or the house number (as str), and
      sign_name is the canonical rasi ("Aries".."Pisces") the target occupies.
      The CALLER (the composer) owns building this from the natal chart; this
      module only runs the drishti math and the int->sign-name bridge.

    Returns a tuple of TransitAspect in (transit-planet x natal-placement)
    order. Occupancy/conjunction is NOT a drishti (a planet does not aspect
    its own sign, so a transit planet sitting ON a natal point never appears
    here) -- the caller surfaces same-sign occupancy separately (the S197-era
    recon's conjunction trap).

    Faithful to the Session-20 lock: all 9 grahas in `snapshot` cast (nodes
    included, Rahu/Ketu via the 5/7/9 rule baked into signs_aspected_by); the
    math is reused from core.aspects, never reimplemented here.
    """
    out: list[TransitAspect] = []
    for tp in snapshot.placements:
        tp_sign_name = SIGN_NAMES[tp.sign - 1]
        aspected = set(signs_aspected_by(tp.planet_name, tp_sign_name))
        tp_idx = tp.sign - 1
        for target_type, target_label, sign_name in natal_placements:
            if sign_name in aspected:
                t_idx = SIGN_NAMES.index(sign_name)
                out.append(TransitAspect(
                    aspecting_planet=tp.planet_name,
                    aspecting_sign=tp.sign,
                    target_type=target_type,
                    target_label=target_label,
                    aspect_house_number=((t_idx - tp_idx) % 12) + 1,
                ))
    return tuple(out)
