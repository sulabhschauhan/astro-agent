"""Stamp content-ROLE tags onto data/domain_tags_mc.json (S182 Phase 2a).

DECISION THIS SERVES: materialise the compatibility/muhurta role split for MC
as reviewable, overridable DATA (not loader logic), so a tag-coverage audit and
a future per-unit human override are possible. BPHS is NOT stamped: it is
single-role (`reading`) by book, so corpus_registry.BPHS.default_roles supplies
it uniformly with nothing per-segment to audit.

THE RULE (grounded in the MC ingest pilot, 20261206T153707Z_mc_ingest_pilot.md):
  - MC is primarily an electional (muhurta) text. Its ONE body of compatibility
    doctrine is the Marriage Sanskaras material (Guna Milan / the 8 Ashtakoot
    kootas), which the pilot captured as the `marriage`-DOMAIN segments.
  - So: a UNIT carrying any `marriage`-domain segment -> role `compatibility`
    (this captures all 8 koota Notes, the Phase 2b validation target); every
    other MC unit -> role `muhurta`. Each segment inherits its unit's role.

This ties role (a book-level axis) to the pilot's own established content map,
rather than guessing a page boundary. It errs toward making koota content
reachable for a compatibility query (over-inclusion into `compatibility` is
safe; a wedding-muhurta paragraph mis-labelled compatibility is not a false
silence). Re-runnable and idempotent: it rewrites `roles` from scratch each
time, so fixing the rule here and re-running is the way to correct a mis-label.

Pretty-printed (indent=2, ensure_ascii=False) per the S166 corpus-hygiene lock.
TOKEN CEILING: trivial (one small JSON rewrite). Python 3.11, -I safe.
"""
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MC_TAGS = os.path.join(REPO_ROOT, "data", "domain_tags_mc.json")

COMPATIBILITY = ["compatibility"]
MUHURTA = ["muhurta"]


def main() -> int:
    with open(MC_TAGS, encoding="utf-8") as fh:
        data = json.load(fh)

    # 1. Decide each unit's role from its aggregated domains.
    unit_role: dict[str, list[str]] = {}
    for u in data.get("units", []):
        uid = u["unit_id"]
        role = COMPATIBILITY if "marriage" in (u.get("domains") or []) else MUHURTA
        unit_role[uid] = role
        u["roles"] = list(role)

    # 2. Each segment inherits its owning unit's role (fail-safe: muhurta, MC's
    #    baseline electional role, if a segment's unit is somehow unknown).
    compat_segs = muhurta_segs = 0
    for s in data.get("segments", []):
        role = unit_role.get(s.get("unit_id"), MUHURTA)
        s["roles"] = list(role)
        if role is COMPATIBILITY:
            compat_segs += 1
        else:
            muhurta_segs += 1

    data["role_vocabulary"] = ["compatibility", "muhurta"]
    data["roles_stamped_by"] = "scripts/add_mc_corpus_roles.py"

    with open(MC_TAGS, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    compat_units = sum(1 for r in unit_role.values() if r is COMPATIBILITY)
    muhurta_units = len(unit_role) - compat_units
    print(f"stamped {MC_TAGS}")
    print(f"  units:    compatibility={compat_units}  muhurta={muhurta_units}")
    print(f"  segments: compatibility={compat_segs}  muhurta={muhurta_segs}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
