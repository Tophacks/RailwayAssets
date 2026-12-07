# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Generic four-aspect signal indications and the cascade rule (simplified, rulebook-independent)."""
from __future__ import annotations

from enum import IntEnum


class Aspect(IntEnum):
    STOP = 0               # red: do not pass
    RESTRICTING = 1        # diverging/restricted route: proceed at or below the route's speed limit
    APPROACH = 2           # yellow: next signal shows STOP; be prepared to stop at it
    ADVANCE_APPROACH = 3   # flashing yellow: next signal shows APPROACH; be prepared to stop at the signal after it
    CLEAR = 4              # green: proceed, next signals are not restrictive


#: documented rule set (also rendered into docs/TRACK_AND_SIGNALLING.md and checked by tests)
ASPECT_RULES = {
    "R1": "A signal shows STOP unless the section it protects is unoccupied and (if it is a controlled signal) a route "
          "from it is set and locked.",
    "R2": "Next signal STOP -> this signal APPROACH.  Next signal RESTRICTING or APPROACH -> ADVANCE_APPROACH.  "
          "Next signal ADVANCE_APPROACH or CLEAR -> CLEAR.  (Cascade: each signal reports one more block of margin.)",
    "R3": "A route that uses a switch in its reverse (diverging) position shows at most RESTRICTING, with the route's speed limit.",
    "R4": "A controlled signal returns to STOP as soon as any section of its route is occupied; the route stays locked until "
          "released with no occupied section.",
    "R5": "Switches in a locked route cannot move; a switch cannot move while any track section meeting at it is occupied.",
    "R6": "Two routes conflict if they need one switch in different positions, share a track section, or cross at a diamond; "
          "conflicting routes cannot be set at the same time.",
    "R7": "A signal whose next signal is unknown is treated as protecting a STOP (end of known track).",
}


def cascade(next_aspect: Aspect | None, diverging: bool = False) -> Aspect:
    """Aspect of a signal whose own section is clear and (if controlled) whose route is locked (rules R2, R3, R7)."""
    if next_aspect is None or next_aspect == Aspect.STOP:
        a = Aspect.APPROACH
    elif next_aspect in (Aspect.RESTRICTING, Aspect.APPROACH):
        a = Aspect.ADVANCE_APPROACH
    else:
        a = Aspect.CLEAR
    return min(a, Aspect.RESTRICTING) if diverging else a
