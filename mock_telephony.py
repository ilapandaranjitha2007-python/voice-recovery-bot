"""
mock_telephony.py
--------------------
Stands in for a real voice/telephony + TTS provider (e.g. Exotel,
Knowlarity, Twilio Voice) so this project runs with no live calling
account or network access. Swap this module for a real provider's
call-placement API to point this at an actual voice channel.

Call outcomes are generated deterministically (hash-seeded per record)
so a batch run is reproducible — the same input data always produces the
same simulated outcomes, which is what makes the reported connect rate
and promise rate auditable rather than different every run.
"""

import hashlib
from dataclasses import dataclass

OUTCOMES = ["answered_promised", "answered_refused", "answered_callback_requested",
            "no_answer", "invalid_number", "busy"]
# Rough real-world-shaped distribution: most calls aren't answered at all,
# and of the ones that are, most don't end in an immediate promise.
OUTCOME_WEIGHTS = [0.16, 0.10, 0.09, 0.42, 0.03, 0.20]


@dataclass
class CallResult:
    outcome: str
    duration_seconds: int


def _deterministic_roll(seed: str) -> float:
    h = hashlib.sha256(seed.encode()).hexdigest()
    return int(h[:8], 16) / 0xFFFFFFFF


def place_call(record_id: str, attempt_number: int, phone_number_masked: str) -> CallResult:
    roll = _deterministic_roll(f"{record_id}:{attempt_number}:call")
    cumulative = 0.0
    outcome = OUTCOMES[-1]
    for o, w in zip(OUTCOMES, OUTCOME_WEIGHTS):
        cumulative += w
        if roll < cumulative:
            outcome = o
            break

    duration_seed = _deterministic_roll(f"{record_id}:{attempt_number}:duration")
    if outcome in ("no_answer", "invalid_number", "busy"):
        duration = 0
    elif outcome == "answered_refused":
        duration = int(15 + duration_seed * 30)
    else:
        duration = int(40 + duration_seed * 90)

    return CallResult(outcome=outcome, duration_seconds=duration)
