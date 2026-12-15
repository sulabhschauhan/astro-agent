"""
diagnostics/adb/adb_ingest.py
Astro-Databank EXPORT -> normalized ground-truth entries for the timing diagnostic.

DIAGNOSTIC-ONLY. Lives under diagnostics/, imports production READ-ONLY, writes no
production code. Built from the ADB export schema `adb_export_260911.xsd` (format
260911). Parses either the XML export or its JSON rendering (the free sample uses the
"$t" text-node convention) into one flat `AdbEntry` per person.

WHY (S188 -> Astro-Databank robustness): the timing back-test's bottleneck is
ground-truth volume (N=10). ADB supplies AA-rated (birth-certificate) charts WITH
dated life events, birth lat/lon, a precomputed jd_ut, and ADB's own Sun/Moon/Asc --
everything the diagnostic needs, and two independent cross-check oracles for our math.

CHART BUILD (Sulabh's ruling): a chart is built from LOCAL birth date/time at the
place, exactly the production path. ADB gives lat/lon, so the ONLY thing bypassed is
geocoding (monkeypatch `geocode_place`); `to_julian_day` resolves the timezone from
lat/lon just as for a real user. ADB's `jd_ut` and `positions` are NOT injected --
they are kept as CROSS-CHECKS (compare ours vs ADB's; flag disagreement -- that is
where a historical-tz / local-mean-time edge case surfaces).

LICENSE: an ADB export is copyright-restricted ("distribution requires permission").
So the DATA file stays local/gitignored (diagnostics/adb/_local/, *.local.*); only
THIS adapter code + a synthetic fixture are committed.

Python 3.11.
"""
from __future__ import annotations

import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)


# ─── domain house-sets + sevcode mapping ──────────────────────────────────────
# "houses under consideration" per matter = the ranker's target_houses. Marriage/
# career/death match probe_timing_backtest_adb.KIND_HOUSES; the rest are classical
# BPHS/KP convention. VERIFIABILITY: a domain is in only if its event can be
# objectively DATED from public record (wealth is EXCLUDED, S186 -- dates
# unverifiable; property/vehicles excluded -- rarely datable).
DOMAIN_HOUSES: dict[str, list[int]] = {
    "marriage":   [2, 7, 11],
    "career":     [2, 6, 10, 11],
    "children":   [2, 5, 11],
    "education":  [4, 5, 9],
    "death":      [2, 7, 8],
    # divorce/separation (S189): KP's explicit separation houses = 6 (discord/
    # temporary separation) + 12 (separation/loss of partner), the pair every KP
    # source agrees on ("Separation of husband and wife 6-12", KP Pt1 l.8606;
    # "significators of 6 or 12 give separation", Pt5 l.8412). 8 is CONTESTED
    # (death-of-spouse / quarrel-while-together, Progeny-Romance l.8951 excludes it)
    # and 1,10 are the trigger-negation houses -- both tested as sourced variants in
    # divorce_rank_ab.py, not baked into the base set.
    "divorce":    [6, 12],
    # opportunistic (only where ADB carries a dated event):
    "health":     [6, 8, 12],
    "relocation": [3, 9, 12],
    "legal":      [6, 8, 12],
}

# sevcode (ADB event-type label) -> our domain kind. ADB's sevcode is a free-text
# attribute (e.g. "Death, Cause unspecified", "Work : New Job"); we do NOT have its
# full closed vocabulary from the XSD, so this is a PATTERN map with an UNMAPPED
# escape hatch (map_sevcode returns None) and distinct_sevcodes() reports every code
# seen -- so when real data lands we see exactly which codes exist and refine here
# (the S124 "closed vocab + unfittable flag" discipline). Patterns are lowercased
# substring tests, FIRST match wins (order matters -- specific before generic).
_SEVCODE_PATTERNS: list[tuple[str, str]] = [
    ("death", "death"),
    ("marriage", "marriage"),
    ("married", "marriage"),
    ("wedding", "marriage"),
    ("divorce", "marriage"),          # a marriage-house event (7th) either way
    ("child", "children"),            # "Family : Child Born", "Birth of ... child"
    ("birth of", "children"),
    ("graduat", "education"),
    ("education", "education"),
    ("school", "education"),
    ("degree", "education"),
    ("diploma", "education"),
    ("illness", "health"),
    ("medical", "health"),
    ("surgery", "health"),
    ("disease", "health"),
    ("hospital", "health"),
    ("relocat", "relocation"),
    ("immigrat", "relocation"),
    ("emigrat", "relocation"),
    ("residence", "relocation"),
    ("crime", "legal"),
    ("prison", "legal"),
    ("arrest", "legal"),
    ("legal", "legal"),
    ("work", "career"),               # generic Work:* last (New Job/Promotion/etc.)
    ("career", "career"),
    ("business", "career"),
]


# Natural KARAKA (significator planet) per matter -- the "third pillar" (BPHS-1
# #~1228: offspring=Jupiter, spouse=Venus, death=Saturn; Phaladeepika Adh.X Sl.14:
# marriage times in Venus's dasa). Caller-supplied, keeping the ranker domain-neutral.
# Only the source-vetted matters carry a karaka; the rest stay OFF (no karaka) so
# the karaka term cannot perturb them.
# MEASURED on the 38-chart ADB scorecard (S188 A/B): Venus (marriage) and Saturn
# (death) raised disc@3 (+8pp / +10pp) with no regression elsewhere; Jupiter
# (children) REGRESSED children (strict#1 33->28%, med 0.57->0.67) and was DROPPED --
# "Jupiter's 16-yr dasa times childbirth" is weakly sourced and the data rejects it
# (Phaladeepika Adh.X Sl.14 grounds ONLY the marriage=Venus timer; death=Saturn is
# the maraka/ayu karaka). Evidence over assumption. Do NOT re-add children=Jupiter
# without a vetted timing source AND a positive measurement.
DOMAIN_KARAKA: dict[str, list[str]] = {
    "marriage": ["Venus"],      # kalatra karaka -- Phaladeepika Adh.X Sl.14 (Venus dasa)
    "death":    ["Saturn"],     # ayu karaka -- BPHS-1 ~#1228 (8th/12th from Saturn)
    "divorce":  ["Venus"],      # kalatra karaka -- spouse matters incl. loss (BPHS l.3832,
                                # l.1912 "Venus joining a malefic -> loss of wife"); TESTED
}


def map_sevcode(sevcode: str) -> str | None:
    """ADB sevcode -> domain kind, or None if unmapped (the escape hatch)."""
    s = (sevcode or "").lower()
    for pat, kind in _SEVCODE_PATTERNS:
        if pat in s:
            return kind
    return None


# ─── coordinate parsing (ADB "48n46" / "9e11" / "118w15" format) ───────────────
_COORD_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([nsewNSEW])\s*(\d+(?:\.\d+)?)?\s*(\d+)?\s*$")


def parse_coord(s: str) -> float:
    """ADB coordinate string -> signed decimal degrees.

    Format: <deg><hemi><min>[<sec>], hemi in N/S/E/W (N,E positive; S,W negative).
    e.g. "48n46" -> 48.7667, "9e11" -> 9.1833, "118w15" -> -118.25,
         "34s03" -> -34.05. Raises ValueError on an unparseable string (fail LOUD --
    a silently-wrong coordinate would corrupt the whole chart)."""
    m = _COORD_RE.match(str(s))
    if not m:
        raise ValueError(f"parse_coord: unrecognized ADB coordinate {s!r}")
    deg = float(m.group(1))
    hemi = m.group(2).lower()
    minutes = float(m.group(3)) if m.group(3) else 0.0
    sec = float(m.group(4)) if m.group(4) else 0.0
    val = deg + minutes / 60.0 + sec / 3600.0
    return -val if hemi in ("s", "w") else val


# ─── normalized entry ──────────────────────────────────────────────────────────
@dataclass
class AdbEvent:
    sevcode: str
    kind: str | None          # mapped domain, or None (unmapped)
    date_iso: str | None      # "YYYY-MM-DD" when a full date is present, else None
    year: int | None
    notes: str = ""


@dataclass
class AdbEntry:
    adb_id: str
    name: str
    rodden: str               # "AA", "A", "C", ...
    gender: str               # "M"/"F"/""
    dob_dmy: str              # "24 June 1822" (local)
    dob_iso: str | None       # "1822-06-24" if a complete date
    tob: str                  # "04:00" (local clock time)
    time_type: str            # stimetype, e.g. "local mean time" / "zone standard time"
    time_unknown: bool
    lat: float
    lon: float
    place: str
    country: str
    jd_ut_adb: float | None   # ADB's precomputed jd_ut (CROSS-CHECK, not injected)
    pos_adb: dict             # {"sun_sign","moon_sign","asc_sign",...} ADB's own calc
    events: list[AdbEvent] = field(default_factory=list)

    def dated_events(self) -> list[AdbEvent]:
        return [e for e in self.events if e.date_iso and e.kind in DOMAIN_HOUSES]


_MONTHS = ("", "January", "February", "March", "April", "May", "June",
           "July", "August", "September", "October", "November", "December")


def _iso_or_none(iyear, imonth, iday) -> str | None:
    try:
        y, m, d = int(iyear), int(imonth), int(iday)
    except (TypeError, ValueError):
        return None
    if y <= 0 or not (1 <= m <= 12) or not (1 <= d <= 31):
        return None  # ADB uses 0 for an unknown month/day -> not a usable full date
    return f"{y:04d}-{m:02d}-{d:02d}"


# ─── JSON parsing (the free-sample "$t" convention) ────────────────────────────
def _t(node, default=""):
    """Text of a JSON node that may be a bare scalar or an {"$t": ...} object."""
    if isinstance(node, dict):
        return node.get("$t", default)
    return node if node is not None else default


def _attr(node, key, default=""):
    """An attribute of a JSON node (siblings of "$t")."""
    if isinstance(node, dict):
        return node.get(key, default)
    return default


def _entry_from_json(e: dict) -> AdbEntry:
    pub = e.get("public_data", {})
    bd = pub.get("bdata", {})
    sbt = bd.get("sbtime", {})
    place = bd.get("place", {})
    pos = bd.get("positions", {})
    sbdate = bd.get("sbdate", {})

    jd = _attr(sbt, "jd_ut")
    try:
        jd_ut = float(jd) if jd not in ("", None) else None
    except (TypeError, ValueError):
        jd_ut = None

    events: list[AdbEvent] = []
    evroot = (e.get("research_data", {}) or {}).get("events", {}) or {}
    evlist = evroot.get("event", [])
    if isinstance(evlist, dict):
        evlist = [evlist]
    for ev in evlist or []:
        sev = _attr(ev, "sevcode") or ev.get("sevcode", "")
        ed = ev.get("event_data", {}) or {}
        edate = ed.get("sbdate", {})
        iso = _iso_or_none(_attr(edate, "iyear"), _attr(edate, "imonth"),
                           _attr(edate, "iday"))
        yr = None
        try:
            yr = int(_attr(edate, "iyear"))
        except (TypeError, ValueError):
            pass
        events.append(AdbEvent(sevcode=sev, kind=map_sevcode(sev),
                               date_iso=iso, year=yr,
                               notes=_attr(ev, "evnotes") or ev.get("evnotes", "")))

    return AdbEntry(
        adb_id=str(e.get("adb_id", "")),
        name=_t(pub.get("name"), ""),
        rodden=_t(pub.get("roddenrating"), ""),
        gender=_t(pub.get("gender"), ""),
        dob_dmy=_t(bd.get("sbdate_dmy"), ""),
        dob_iso=_iso_or_none(_attr(sbdate, "iyear"), _attr(sbdate, "imonth"),
                             _attr(sbdate, "iday")),
        tob=_t(sbt, ""),
        time_type=_attr(sbt, "stimetype"),
        time_unknown=str(_attr(sbt, "time_unknown")).lower() in ("y", "yes", "1", "true"),
        lat=parse_coord(_attr(place, "slati")) if _attr(place, "slati") else float("nan"),
        lon=parse_coord(_attr(place, "slong")) if _attr(place, "slong") else float("nan"),
        place=_t(place, ""),
        country=_t((bd.get("country") or {}), ""),
        jd_ut_adb=jd_ut,
        pos_adb={
            "sun_sign": _attr(pos, "sun_sign"), "sun_degmin": _attr(pos, "sun_degmin"),
            "moon_sign": _attr(pos, "moon_sign"), "moon_degmin": _attr(pos, "moon_degmin"),
            "asc_sign": _attr(pos, "asc_sign"), "asc_degmin": _attr(pos, "asc_degmin"),
        },
        events=events,
    )


def _entry_from_xml(e: ET.Element) -> AdbEntry:
    def find(parent, tag):
        return parent.find(tag) if parent is not None else None

    pub = find(e, "public_data")
    bd = find(pub, "bdata")
    sbt = find(bd, "sbtime")
    place = find(bd, "place")
    pos = find(bd, "positions")
    sbdate = find(bd, "sbdate")
    country = find(bd, "country")
    rr = find(pub, "roddenrating")
    gender = find(pub, "gender")

    def txt(el, default=""):
        return (el.text or default).strip() if el is not None else default

    def at(el, key, default=""):
        return el.get(key, default) if el is not None else default

    jd = at(sbt, "jd_ut")
    try:
        jd_ut = float(jd) if jd else None
    except ValueError:
        jd_ut = None

    events: list[AdbEvent] = []
    evroot = find(find(e, "research_data"), "events")
    if evroot is not None:
        for ev in evroot.findall("event"):
            sev = ev.get("sevcode", "")
            ed = find(ev, "event_data")
            edate = find(ed, "sbdate")
            iso = _iso_or_none(at(edate, "iyear"), at(edate, "imonth"), at(edate, "iday"))
            try:
                yr = int(at(edate, "iyear"))
            except (TypeError, ValueError):
                yr = None
            events.append(AdbEvent(sevcode=sev, kind=map_sevcode(sev),
                                   date_iso=iso, year=yr, notes=ev.get("evnotes", "")))

    return AdbEntry(
        adb_id=e.get("adb_id", ""),
        name=txt(find(pub, "name")),
        rodden=txt(rr),
        gender=txt(gender) or at(gender, "csex"),
        dob_dmy=txt(find(bd, "sbdate_dmy")),
        dob_iso=_iso_or_none(at(sbdate, "iyear"), at(sbdate, "imonth"), at(sbdate, "iday")),
        tob=txt(sbt),
        time_type=at(sbt, "stimetype"),
        time_unknown=at(sbt, "time_unknown").lower() in ("y", "yes", "1", "true"),
        lat=parse_coord(at(place, "slati")) if at(place, "slati") else float("nan"),
        lon=parse_coord(at(place, "slong")) if at(place, "slong") else float("nan"),
        place=txt(place),
        country=txt(country),
        jd_ut_adb=jd_ut,
        pos_adb={"sun_sign": at(pos, "sun_sign"), "sun_degmin": at(pos, "sun_degmin"),
                 "moon_sign": at(pos, "moon_sign"), "moon_degmin": at(pos, "moon_degmin"),
                 "asc_sign": at(pos, "asc_sign"), "asc_degmin": at(pos, "asc_degmin")},
        events=events,
    )


def load_entries(path: str) -> list[AdbEntry]:
    """Load an ADB export (.json or .xml per format 260911) -> [AdbEntry]."""
    if path.lower().endswith(".json"):
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        root = doc.get("astrodatabank_export", doc)
        raw = root.get("adb_entry", [])
        if isinstance(raw, dict):
            raw = [raw]
        return [_entry_from_json(x) for x in raw]
    tree = ET.parse(path)
    root = tree.getroot()
    return [_entry_from_xml(x) for x in root.findall("adb_entry")]


def _dmy(iso: str) -> str:
    try:
        y, m, d = (int(x) for x in iso.split("-"))
        return f"{d} {_MONTHS[m]} {y}"
    except (ValueError, IndexError, AttributeError):
        return iso or ""


def load_native(path: str) -> list[AdbEntry]:
    """Load a HAND-COMPILED public-figure file (our own schema, NOT ADB's) -> entries.

    Native record: {name, rodden, gender, dob(ISO), tob, time_source, place, lat, lon,
    pos{sun_sign, asc_sign, ...}, events:[{kind, date(ISO), desc, source}]}. Events
    carry `kind` directly (no sevcode map). `pos` signs are full names ("Leo"); they
    are stored as ADB's 3-letter lowercase abbr so cross_check's sign path works.
    Birth-time confidence lives in `rodden` + `time_source` (our Rodden equivalent).
    """
    with open(path, encoding="utf-8") as f:
        recs = json.load(f)
    if isinstance(recs, dict):                      # tolerate {"charts":[...]}
        recs = recs.get("charts") or recs.get("entries") or []
    out: list[AdbEntry] = []
    for i, r in enumerate(recs):
        pos = r.get("pos") or {}

        def _abbr(sign):
            return str(sign)[:3].lower() if sign else ""
        events = []
        for ev in r.get("events") or []:
            kind = str(ev.get("kind", "")).lower().strip()
            iso = ev.get("date") or None
            yr = None
            if iso and len(iso) >= 4 and iso[:4].isdigit():
                yr = int(iso[:4])
            events.append(AdbEvent(sevcode=ev.get("kind", ""),
                                   kind=kind if kind in DOMAIN_HOUSES else None,
                                   date_iso=iso if (iso and len(iso) == 10) else None,
                                   year=yr, notes=ev.get("desc", "")))
        try:
            lat = float(r.get("lat")) if r.get("lat") is not None else float("nan")
            lon = float(r.get("lon")) if r.get("lon") is not None else float("nan")
        except (TypeError, ValueError):
            lat = lon = float("nan")
        out.append(AdbEntry(
            adb_id=f"native:{i}", name=r.get("name", ""),
            rodden=str(r.get("rodden", "")).upper(), gender=str(r.get("gender", "")),
            dob_dmy=_dmy(r.get("dob", "")), dob_iso=r.get("dob") or None,
            tob=r.get("tob", ""), time_type=r.get("time_source", ""),
            time_unknown=not r.get("tob"), lat=lat, lon=lon,
            place=r.get("place", ""), country=r.get("place", ""),
            jd_ut_adb=None,
            pos_adb={"sun_sign": _abbr(pos.get("sun_sign")), "sun_degmin": "",
                     "moon_sign": _abbr(pos.get("moon_sign")), "moon_degmin": "",
                     "asc_sign": _abbr(pos.get("asc_sign")), "asc_degmin": ""},
            events=events,
        ))
    return out


def load_any(path: str) -> list[AdbEntry]:
    """Dispatch by content: an ADB export (wrapped in 'astrodatabank_export' or a
    .xml) vs our hand-compiled NATIVE array. Keeps run_adb_scorecard format-agnostic."""
    if path.lower().endswith(".xml"):
        return load_entries(path)
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        return load_entries(path)
    if isinstance(doc, dict) and "astrodatabank_export" in doc:
        return load_entries(path)
    return load_native(path)


def distinct_sevcodes(entries: list[AdbEntry]) -> dict[str, dict]:
    """{sevcode: {"count", "kind"}} over all events -- the escape-hatch report so we
    see every code ADB actually uses and which stayed UNMAPPED."""
    out: dict[str, dict] = {}
    for e in entries:
        for ev in e.events:
            row = out.setdefault(ev.sevcode, {"count": 0, "kind": ev.kind})
            row["count"] += 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]["count"]))
