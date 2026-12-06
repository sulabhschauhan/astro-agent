"""Book registry for the multi-book astrology answer corpus (S182 Phase 2).

Phase 2 of the multi-book corpus arc (docs/CORPUS_ROLE_TAGGING_DESIGN.md,
ratified by Sulabh -- the S182 NEXT-SESSION decision #1 -- with ONE caveat: the
Mechanism-B per-domain token budget is DEFERRED (no hardcoded per-domain token
limit for now). This module therefore ships the ROLE AXIS (Mechanism A) ONLY.
The HARD_CONTEXT_CEILING in planner.py remains the single, existing backstop;
nothing here enforces a per-domain cap.)

ONE place names every book in the answer corpus and its content ROLE(s). The
role axis (reading / compatibility / muhurta / remedy / prashna) is a second
closed vocabulary ORTHOGONAL to the 16 domains: a corpus segment is a retrieval
candidate iff its role is among the query's roles AND its domain is among the
query's domains. The role layer is coarse SCOPE-ROUTING, never intra-book
relevance narrowing -- that stays the S124 relation filter's job (which this
does not touch). This extends, not breaks, S166 (still deterministic tagged
selection, now multi-book) and supersedes S126's single-axis lock for the
multi-book-load reason recorded in the design doc.

BOOKS
  - BPHS is the natal READING corpus and is ALWAYS registered.
  - MC (Muhurtha-Chinthamani) adds COMPATIBILITY (Guna Milan koota doctrine) and
    MUHURTA (electional) and is registered ONLY when ASTRO_CORPUS_MC=1
    (default OFF). With MC off, the merged corpus is BYTE-IDENTICAL to the
    BPHS-only corpus every earlier session shipped -- the whole Phase 2
    mechanism is INERT until the flag is flipped, exactly as the MC pilot
    (3aa1e3d) shipped inert. Flipping it on is a deliberate, measured step
    (Phase 2b), not this module's default.

ROLE <-> GATE MAP (design decision #4, ratified):
  reading, compatibility, muhurta -> ON (loadable).
  remedy, prashna                 -> OFF by construction. A query's roles NEVER
                                     include an OFF role (strip_gated_roles), so
                                     even a future `remedy`/`prashna` book,
                                     once registered, can never be retrieved
                                     until that gate is deliberately opened.
                                     This is the same control that powers the
                                     S182 principled remedy decline, unified.

FAIL-SAFE (S124, load-bearing): a segment/unit with no stored `roles` takes its
book's `default_roles`; a query with no explicit roles includes `reading` (see
planner.derive_query_roles). The role layer never DROPS the primary reading
corpus -- it only ADDS specialist book-slices when a query asks for them. A
book that genuinely cannot classify a segment should give it default_roles
covering EVERY role that book serves, so an unclassified segment is
over-included (safe) rather than silently dropped (the deepest failure).

IDs are book-namespaced at the source (`ch24_s001` for BPHS after the
`bphs\\d+_` unit-prefix strip, `mc_p150_c0_s001` for MC), so merging two books'
units/segments can never collide -- verified in the MC pilot and pinned by a
test here.

Python 3.11. No LLM, no network. Reads only the on-disk corpus JSON.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_DATA = os.path.join(REPO_ROOT, "data")

# Closed role vocabulary (design §2). Fixed and small, like the 16 domains.
ROLES: tuple[str, ...] = ("reading", "compatibility", "muhurta", "remedy", "prashna")
# Roles that are OFF by construction (design decision #4): never loadable, so a
# query's resolved roles are stripped of these before selection.
GATED_OFF_ROLES: frozenset[str] = frozenset({"remedy", "prashna"})

# The env flag that admits MC into the registry. Default OFF -> BPHS-only ->
# byte-identical to every pre-Phase-2 answer. See module docstring.
MC_ENV_FLAG = "ASTRO_CORPUS_MC"


class CorpusError(Exception):
    """Raised when a registered book's corpus files cannot be read or parsed."""


@dataclass(frozen=True)
class Book:
    book_id: str                       # stable namespace ("bphs", "mc")
    label: str                         # human source name for citations
    chapter_index_path: str            # data/chapter_index_<book>.json
    domain_tags_path: str              # data/domain_tags_<book>.json
    default_roles: tuple[str, ...]     # fail-safe roles for an unclassified seg


BPHS = Book(
    book_id="bphs",
    label="Brihat Parashara Hora Shastra",
    chapter_index_path=os.path.join(_DATA, "chapter_index_bphs.json"),
    domain_tags_path=os.path.join(_DATA, "domain_tags_bphs.json"),
    # BPHS is single-role by book: the natal reading corpus. Every BPHS segment
    # is `reading`; the file carries no per-segment role, so the default applies
    # uniformly (nothing to audit per-segment -- the whole book is reading).
    default_roles=("reading",),
)

MC = Book(
    book_id="mc",
    label="Muhurtha-Chinthamani",
    chapter_index_path=os.path.join(_DATA, "chapter_index_mc.json"),
    domain_tags_path=os.path.join(_DATA, "domain_tags_mc.json"),
    # MC is multi-role, so its tag file stores per-unit/segment roles
    # (scripts/add_mc_corpus_roles.py). The default is the UNION of the roles MC
    # serves, so an unclassified MC segment is over-included (safe), never
    # dropped. See scripts/add_mc_corpus_roles.py for the compatibility/muhurta
    # split rule.
    default_roles=("compatibility", "muhurta"),
)

# Every book the registry KNOWS, keyed by id. Which are ACTIVE is decided by
# registered_books() (env-gated for MC).
_ALL_BOOKS: dict[str, Book] = {b.book_id: b for b in (BPHS, MC)}


def registered_books() -> list[Book]:
    """The ACTIVE books, in corpus order (BPHS first). MC only when its flag is
    on. Re-read on every call so a test (or a deploy) toggling the env flag
    takes effect without a process restart."""
    books = [BPHS]
    if os.environ.get(MC_ENV_FLAG, "0") == "1":
        books.append(MC)
    return books


def registered_book_ids() -> tuple[str, ...]:
    return tuple(b.book_id for b in registered_books())


# --- file-level cache (raw JSON by path; cheap to re-merge from these) --------
_FILE_CACHE: dict[str, dict] = {}
# merged-view cache, keyed by the active-book signature so a flag toggle misses.
_MERGED_INDEX_CACHE: dict[tuple[str, ...], list[dict]] = {}
_MERGED_TAGS_CACHE: dict[tuple[str, ...], dict] = {}


def _load_json(path: str) -> dict:
    if path not in _FILE_CACHE:
        try:
            with open(path, encoding="utf-8") as fh:
                _FILE_CACHE[path] = json.load(fh)
        except OSError as e:
            raise CorpusError(f"cannot read corpus file {path}: {e}") from e
        except json.JSONDecodeError as e:
            raise CorpusError(f"corpus file {path} is not valid JSON: {e}") from e
    return _FILE_CACHE[path]


def _stamp_roles(item: dict, book: Book) -> dict:
    """Return a shallow copy of a tag unit/segment with `roles` and `book_id`
    guaranteed. FAIL-SAFE: no stored roles -> the book's default_roles. Never
    mutates the cached source dict."""
    out = dict(item)
    stored = out.get("roles")
    out["roles"] = list(stored) if stored else list(book.default_roles)
    out["book_id"] = book.book_id
    return out


def load_merged_chapter_index() -> list[dict]:
    """All registered books' chapter-index units, concatenated in book order,
    each stamped with `book_id`. Units keep their namespaced `unit_id`."""
    sig = registered_book_ids()
    cached = _MERGED_INDEX_CACHE.get(sig)
    if cached is not None:
        return cached
    merged: list[dict] = []
    for book in registered_books():
        data = _load_json(book.chapter_index_path)
        units = data.get("units")
        if not isinstance(units, list) or not units:
            raise CorpusError(
                f"chapter index {book.chapter_index_path} has no non-empty 'units' list")
        for u in units:
            uu = dict(u)
            uu.setdefault("book_id", book.book_id)
            merged.append(uu)
    _MERGED_INDEX_CACHE[sig] = merged
    return merged


def load_merged_domain_tags() -> dict:
    """All registered books' domain tags, merged into ONE
    {segments, units, domain_vocabulary, books} view with `roles`+`book_id`
    stamped on every segment and unit (fail-safe default per book). The shape
    planner.select_units / filter_segments_by_domain / split_payload_by_domain
    already consume -- they just read `units`/`segments`, now role-bearing."""
    sig = registered_book_ids()
    cached = _MERGED_TAGS_CACHE.get(sig)
    if cached is not None:
        return cached

    segments: list[dict] = []
    units: list[dict] = []
    vocab: list[str] = []
    for book in registered_books():
        data = _load_json(book.domain_tags_path)
        for s in data.get("segments", []):
            segments.append(_stamp_roles(s, book))
        for u in data.get("units", []):
            units.append(_stamp_roles(u, book))
        for term in data.get("domain_vocabulary", []) or []:
            if term not in vocab:
                vocab.append(term)

    merged = {
        "segments": segments,
        "units": units,
        "domain_vocabulary": vocab,
        "books": list(sig),
    }
    _MERGED_TAGS_CACHE[sig] = merged
    return merged


def book_label(book_id: str) -> str:
    """Human source label for a book_id, for citations. Falls back to the id."""
    b = _ALL_BOOKS.get(book_id)
    return b.label if b else (book_id or "")


def strip_gated_roles(roles) -> list[str]:
    """Drop the OFF-by-construction roles (design decision #4). Applied to a
    query's resolved roles so remedy/prashna content is never retrievable."""
    return [r for r in roles if r not in GATED_OFF_ROLES]


def _reset_caches() -> None:
    """Test hook: drop every cache so a changed env flag or a rewritten corpus
    file is re-read. Not used in production."""
    _FILE_CACHE.clear()
    _MERGED_INDEX_CACHE.clear()
    _MERGED_TAGS_CACHE.clear()
