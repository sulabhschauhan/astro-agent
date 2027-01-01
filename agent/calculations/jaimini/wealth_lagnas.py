"""Sree Lagna + Indu Lagna -- two classical special points for WEALTH.

Sree Lagna (Sri Lagna), the "door of Lakshmi": the fraction of its nakshatra the
Moon has traversed, scaled across the whole zodiac (x360 deg) and added to the
Lagna's longitude. Narasimha Rao / Sanjay Rath tradition. VALIDATED against the
published worked example -- Moon 13 deg 06' Libra (Swati) + Lagna 25 deg 05'
Virgo -> 18 deg 47' Pisces (see test_wealth_lagnas.py).

Indu Lagna (Dhana Lagna), a wealth ascendant from Kalidasa's Uttara Kalamrita:
sum the "kalas" of the lords of the 9th from the Lagna and the 9th from the
Moon, take mod 12 (0 -> 12), and count that many signs from the Moon (Moon =
1st); the Moon's degree-in-sign carries over. VALIDATED against JHora's worked
example -- Dhanu Lagna, Moon 6 deg 51' Aquarius -> Cancer 6 deg 51'.

PARAMETERS ONLY: these emit the POINT (sign + degree). What a planet on or
aspecting the point MEANS for wealth is corpus doctrine, applied by the
interpreter -- never a coefficient here.

Python 3.11.
"""
from __future__ import annotations

_SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
          "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")

# Traditional (Parashari) 7-planet sign rulership -- Scorpio -> Mars, Aquarius
# -> Saturn (NO node co-lordship: the Indu kala scheme assigns no kala to
# Rahu/Ketu). Matches annual/panchavargeeya._SIGN_LORD; deliberately NOT the
# Jaimini co-lord map (arudha._CLASSICAL_SIGN_LORDS omits Scorpio/Aquarius on
# purpose for its own co-lord resolution step).
_SIGN_LORD = ("Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury", "Venus",
              "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter")

# Kalas per planet (Uttara Kalamrita). Rahu/Ketu excluded by doctrine.
_KALA = {"Sun": 30, "Moon": 16, "Mars": 6, "Mercury": 8,
         "Jupiter": 10, "Venus": 12, "Saturn": 1}

_NAK_ARC = 360.0 / 27.0  # one nakshatra = 13 deg 20'


def _point(lon: float) -> dict:
    lon %= 360.0
    return {"longitude": round(lon, 4),
            "sign": _SIGNS[int(lon // 30)],
            "degree_in_sign": round(lon % 30, 4)}


def compute_sree_lagna(lagna_lon: float, moon_lon: float) -> dict:
    """Sree Lagna point from the natal Lagna + Moon sidereal longitudes (deg)."""
    frac = (moon_lon % _NAK_ARC) / _NAK_ARC   # fraction of the Moon's nakshatra crossed
    return _point(lagna_lon + frac * 360.0)


def compute_indu_lagna(lagna_lon: float, moon_lon: float) -> dict:
    """Indu (Dhana) Lagna point from the natal Lagna + Moon sidereal longitudes."""
    lagna_sign = int(lagna_lon // 30) % 12
    moon_sign = int(moon_lon // 30) % 12
    ninth_from_lagna = (lagna_sign + 8) % 12
    ninth_from_moon = (moon_sign + 8) % 12
    total = _KALA[_SIGN_LORD[ninth_from_lagna]] + _KALA[_SIGN_LORD[ninth_from_moon]]
    r = total % 12 or 12
    indu_sign = (moon_sign + r - 1) % 12   # count from the Moon's sign as the 1st
    return _point(indu_sign * 30 + (moon_lon % 30))   # Moon's degree carries over
