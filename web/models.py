"""Pydantic request/response models for the HTTP layer (S174 Phase 1)."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


Gender = Literal["male", "female", "other"]


class BirthDetails(BaseModel):
    name: str
    dob: str          # 'YYYY-MM-DD' or '6 April 1988' (calculate_chart formats)
    tob: str          # 'HH:MM' or 'HH:MM:SS', local to `place`
    place: str
    birth_time_confident: bool = True
    # REQUIRED native metadata (stated by the user). NEVER part of chart_id; it
    # reaches the interpreter only as a plain fact line. 422 if missing/invalid.
    gender: Gender


class AskRequest(BaseModel):
    birth: BirthDetails
    question: str
    history: list[Any] = Field(default_factory=list)


class AskResponse(BaseModel):
    answer: str
    run_id: str
    chart_id: Optional[str] = None
    refused: bool = False
    declined: list[Any] = Field(default_factory=list)
    cost_usd: Optional[float] = None          # real cost of this answer (internal)
    balance: Optional[dict[str, Any]] = None  # credit balance AFTER this answer


class MeResponse(BaseModel):
    """Auth + credit state for the SPA (GET /api/me)."""
    authenticated: bool = False
    user_id: Optional[str] = None
    google_enabled: bool = False
    dev_login_enabled: bool = False
    balance: Optional[dict[str, Any]] = None
    profile: Optional[dict[str, Any]] = None  # the user's own saved birth details


class ChartRequest(BirthDetails):
    pass


class ChartResponse(BaseModel):
    chart_id: Optional[str] = None
    kundali: str


class TeaserRequest(BirthDetails):
    pass


class TeaserResponse(BaseModel):
    """Free, pre-login 'nature & behaviour' reveal (S178). Deterministic, no LLM."""
    chart_id: Optional[str] = None
    kundali: str
    headline: Optional[str] = None
    summary: Optional[str] = None  # plain 1-line read (layman)
    anchors: list[dict[str, Any]] = Field(default_factory=list)  # [{term, meaning}] glosses
    nakshatra_gloss: Optional[str] = None  # one-line nakshatra meaning (share card)
    signature: dict[str, Any] = Field(default_factory=dict)
    sections: list[dict[str, Any]] = Field(default_factory=list)  # [{title, body}]
    dasha_line: Optional[str] = None
    dasha: dict[str, Any] = Field(default_factory=dict)
    disclaimer: str = ""


class TodayRequest(BirthDetails):
    as_of: Optional[str] = None  # client's LOCAL date 'YYYY-MM-DD'; default server today


class TodayResponse(BaseModel):
    """Deterministic daily 'weather for your chart' (S178). No LLM, no forecast."""
    chart_id: Optional[str] = None
    date: str
    card: dict[str, Any] = Field(default_factory=dict)
    days_ahead: list[dict[str, Any]] = Field(default_factory=list)
    events: list[dict[str, Any]] = Field(default_factory=list)
    disclaimer: str = ""


class YearAheadRequest(BirthDetails):
    as_of: Optional[str] = None  # client's LOCAL date 'YYYY-MM-DD'; default server today


class YearAheadResponse(BaseModel):
    """Varshaphal 'Year Ahead': a plain, jargon-free annual view (the governing
    theme, the life area in focus, and the timeline through the year) plus an
    optional plain-English reading. No score by design (see
    agent.astro.year_ahead_facts.build_year_ahead_view)."""
    chart_id: Optional[str] = None
    year: Optional[int] = None
    window: dict[str, Any] = Field(default_factory=dict)       # {start, end}
    theme: dict[str, Any] = Field(default_factory=dict)        # {lord, gloss}
    focus_area: dict[str, Any] = Field(default_factory=dict)   # {house, sign, gloss}
    periods: list[dict[str, Any]] = Field(default_factory=list)  # [{lord,start,end,phase,gloss}]
    disclaimer: str = ""
    # reading: the plain-English translation of the view, ON for the pilot via the
    # single readings switch (features.llm_readings_enabled); else null and the
    # deterministic view stands alone. Shape: {sections:[{title,body}], model}.
    reading: Optional[dict] = None
    run_id: str


class FeedbackRequest(BaseModel):
    run_id: str
    rating: str       # "up" | "down"
    reason: Optional[str] = None


class PlaceCandidate(BaseModel):
    """One standardized location suggestion (from geocode_place_candidates)."""
    display_name: str
    lat: float
    lon: float


class FriendCompatRequest(BaseModel):
    """Two births for a platonic friendship reading (S175)."""
    you: BirthDetails
    friend: BirthDetails


class MarriageCompatRequest(BaseModel):
    """Two births for a Marriage Compatibility (Guna Milan) reading.
    you_role = which classical slot "you" fill (the koota tables are
    directional); default groom."""
    you: BirthDetails
    partner: BirthDetails
    you_role: Literal["groom", "bride"] = "groom"


class MarriageCompatResponse(BaseModel):
    """36-point Ashtakoot score + per-koota breakdown, framed as tendencies
    (see agent.astro.marriage_facts.render_marriage_compatibility)."""
    headline: str
    one_line: str
    total_score: float
    max_score: int
    band: str
    kootas: list[Any] = Field(default_factory=list)
    mindful_areas: list[Any] = Field(default_factory=list)
    mangal: list[Any] = Field(default_factory=list)
    mangal_note: Optional[str] = None
    # Plain-language "what Mangal means" explainer for lay/non-Indian readers;
    # null when neither partner has the pattern (marriage_facts.MANGAL_EXPLAINER).
    mangal_explainer: Optional[str] = None
    caveats: list[str] = Field(default_factory=list)
    people: dict[str, Any] = Field(default_factory=dict)
    # reading (S182 #4): the grounded per-koota LLM reading, ON for the pilot via
    # the single readings switch (features.llm_readings_enabled); else null and
    # the deterministic breakdown above stands alone. Shape:
    # {sections:[{title,body}], cited_units:[...], model:str}.
    reading: Optional[dict] = None
    run_id: str


class FriendCompatResponse(BaseModel):
    """A number-free, qualitative friendship read (see
    agent.astro.friend_compatibility.render_friend_compatibility). Signals are
    loosely typed dicts to mirror the renderer's parameter shape; there is no
    score field by design."""
    headline: str
    one_line: str
    core_signals: list[Any] = Field(default_factory=list)
    secondary_signals: list[Any] = Field(default_factory=list)
    overlay_signals: list[Any] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    people: dict[str, Any] = Field(default_factory=dict)
    # reading (S183 #3): a warm, number-free plain-English translation of the
    # signals above, ON for the pilot via the single readings switch
    # (features.llm_readings_enabled); else null and the deterministic signals
    # stand alone. Shape: {sections:[{title,body}], model}.
    reading: Optional[dict] = None
    run_id: str
