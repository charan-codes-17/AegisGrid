"""Table 1 - priority-based autonomous decision rules (SPEC section 5).

``decide()`` *only assigns a label*. It performs no real action: no gateway, no
honeypot rerouting, no IP ban, no lockdown. Those actions are planned and are
described in ``docs/architecture.md``.
"""
from __future__ import annotations

import config

ISOLATE = "ISOLATE"
DECEIVE = "DECEIVE"
WATCH = "WATCH"
ALLOW = "ALLOW"
LABELS = [ISOLATE, DECEIVE, WATCH, ALLOW]


def decide(
    risk_score: float,
    rho: float = 0.0,
    unauthorised_control_cmd: bool = False,
    rho_threshold: float = config.RHO_THRESHOLD,
) -> str:
    """Return the containment label for one session (first match wins).

    Priority order:
      1. ISOLATE : R >= 90, or an unauthorised control command with rho > 8%
      2. DECEIVE : 70 <= R < 90
      3. WATCH   : 40 <= R < 70
      4. ALLOW   : R < 40

    In the simulation every session is scored with ``rho = 0`` and
    ``unauthorised_control_cmd = False``, so only the Random Forest score drives
    the label and the combined control-command + physics branch is never
    exercised (SPEC sections 5 and 8).
    """
    if risk_score >= config.ISOLATE_AT:
        return ISOLATE
    if unauthorised_control_cmd and rho > rho_threshold:
        return ISOLATE
    if risk_score >= config.DECEIVE_AT:
        return DECEIVE
    if risk_score >= config.WATCH_AT:
        return WATCH
    return ALLOW
