"""Preview the Marriage per-koota reading on a real pair (S183 NEXT).

Each koota is described from its specific classical type-pairing (e.g. Vashya
Keeta x Manava, Yoni Tiger x Horse) + how those types relate + the score --
the AstroSage-scope ('parity') reading. (A 'beyond' mode that folded each
person's broader nature into every koota was tested and dropped: the koota
axes are self-contained, so the extra data did not fit -- S183 decision.)

Defaults to the validated AstroSage oracle pair (Sulabh x Surbhi, 27.5/36).

Usage:
  # OFFLINE (default): print the exact prompt fed to the model -- no LLM, free.
  python scripts/compare_marriage_readings.py

  # LIVE (one paid gpt-6-luna call): also run the reading and write the prose.
  python scripts/compare_marriage_readings.py --live

MC (the koota doctrine) is a permanent active book now, so no env flag is needed;
ASTRO_CORPUS_MINIMAL=1 would disable it (BPHS-only) and empty the reading.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent.astro import marriage_reading as MR
from agent.astro.marriage_facts import build_marriage_compatibility
from agent.chart_calculator import calculate_chart

# The AstroSage oracle-lock pair (tests/.../test_ashtakoot.py AC-1).
SULABH = ("Sulabh", "1988-04-06", "00:30", "Calcutta, India")
SURBHI = ("Surbhi", "1992-09-11", "10:30", "Patna, India")


def _render_sections(reading):
    out = []
    for s in reading["sections"]:
        head = s["title"]
        if s.get("score") is not None:
            head += f"  ({s['score']}/{s['max']})"
        out.append(f"### {head}\n{s['body']}")
    return "\n\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true",
                    help="make the paid LLM call and write the prose")
    args = ap.parse_args()

    you = calculate_chart(*SULABH)
    partner = calculate_chart(*SURBHI)
    facts = build_marriage_compatibility(you, partner, a_role="groom")
    doctrine = MR.collect_koota_doctrine()
    user, _ = MR._build_user_prompt(facts, doctrine)

    print(f"Pair: {SULABH[0]} x {SURBHI[0]}  total={facts['total_score']}/36  "
          f"doctrine_units={len(doctrine)}  MC={'on' if doctrine else 'OFF'}")
    print("\n" + "=" * 78 + "\nUSER PROMPT\n" + "=" * 78)
    print(user)

    if not args.live:
        print("\n[offline] prompt only. Re-run with --live for the prose (paid).")
        return

    print("\n[live] calling the model ...")
    reading = MR.llm_marriage_reading(facts, doctrine)
    ts = _dt.datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    path = os.path.join("diagnostics", "runs", f"{ts}_marriage_reading.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(f"# Marriage reading -- {SULABH[0]} x {SURBHI[0]} "
                 f"({facts['total_score']}/36)  model: {reading.get('model')}  "
                 f"doctrine_units: {len(doctrine)}\n\n")
        fh.write(_render_sections(reading) + "\n")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
