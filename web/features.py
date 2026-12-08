"""Single product-config switch for the web layer's optional LLM readings.

The marriage + friendship tabs each add a real LLM call on top of their always-on
deterministic view. For the pilot these readings are ON. ONE switch governs ALL
of them -- never a per-feature env flag (that pattern does not scale: a new
reading feature would mean a new flag). Set ASTRO_READINGS_OFF=1 to fall back to
the deterministic-only views for an emergency revert without a redeploy; adding a
future reading reuses this same switch.

Python 3.11. No LLM, no network -- a pure env read.
"""
from __future__ import annotations

import os

# The SINGLE global kill-switch for every LLM narrative reading (marriage,
# friendship, and any future one). Default: readings ON.
READINGS_KILL_SWITCH = "ASTRO_READINGS_OFF"


def llm_readings_enabled() -> bool:
    """True unless the kill-switch is set. Governs all LLM narrative readings."""
    return os.environ.get(READINGS_KILL_SWITCH, "0") != "1"
