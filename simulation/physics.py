"""Physics-based spoofing detection (SPEC section 4).

P_exp  = P_rated * (G/1000) * [1 - 0.004*(T_cell - 25)] * (1 - L_soil)
T_cell = T_amb + (NOCT - 20)/800 * G
rho    = |P_reported - P_exp| / P_exp        alert if rho > 0.08 (and G > 50)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import config


def expected_power_mw(
    g_wm2: np.ndarray,
    t_amb_c: np.ndarray,
    p_rated_mw: float = config.P_RATED_MW,
    noct_c: float = config.NOCT_C,
    l_soil: float = config.L_SOIL,
    temp_coeff_per_c: float = config.TEMP_COEFF_PER_C,
) -> np.ndarray:
    """Expected AC power (MW) for one array from irradiance and ambient temp."""
    g = np.asarray(g_wm2, dtype=float)
    t_amb = np.asarray(t_amb_c, dtype=float)
    t_cell = t_amb + (noct_c - 20.0) / 800.0 * g
    return p_rated_mw * (g / 1000.0) * (1.0 - temp_coeff_per_c * (t_cell - 25.0)) * (1.0 - l_soil)


def residual(p_reported: np.ndarray, p_expected: np.ndarray) -> np.ndarray:
    """Relative gap rho between reported and expected power.

    Where the expected power is zero (no generation, e.g. at night) the ratio is
    undefined, so rho is reported as 0. The alert test separately gates on
    ``G > 50 W/m2``, so those points can never raise an alert anyway.
    """
    p_rep = np.asarray(p_reported, dtype=float)
    p_exp = np.asarray(p_expected, dtype=float)
    rho = np.zeros_like(p_exp)
    np.divide(np.abs(p_rep - p_exp), p_exp, out=rho, where=p_exp > 0.0)
    return rho


def spoof_alert(
    p_reported: np.ndarray,
    p_expected: np.ndarray,
    g_wm2: np.ndarray,
    threshold: float = config.RHO_THRESHOLD,
    g_min: float = config.G_MIN_WM2,
) -> tuple[np.ndarray, np.ndarray]:
    """Return (alert_mask, rho). The check only runs when G > g_min."""
    rho = residual(p_reported, p_expected)
    mask = (np.asarray(g_wm2, dtype=float) > g_min) & (rho > threshold)
    return mask, rho


def _random_conditions(rng: np.random.Generator, n: int, g_range=(60.0, 1100.0)):
    g = rng.uniform(g_range[0], g_range[1], n)
    t_amb = rng.uniform(5.0, 42.0, n)
    return g, t_amb


def honest_false_alarm_test(
    rng: np.random.Generator, n: int = config.N_PHYSICS_SAMPLES
) -> dict:
    """20,000 honest samples (no spoofing); count false alarms at the threshold."""
    g, t_amb = _random_conditions(rng, n)
    p_exp = expected_power_mw(g, t_amb)
    p_rep = p_exp * (1.0 + rng.normal(0.0, config.METER_NOISE, n))
    mask, _ = spoof_alert(p_rep, p_exp, g)
    alarms = int(mask.sum())
    return {"samples": n, "false_alarms": alarms, "false_alarm_rate": alarms / n}


def spoofing_sweep(
    rng: np.random.Generator,
    levels=config.SPOOF_LEVELS,
    n: int = config.N_PHYSICS_SAMPLES,
) -> dict:
    """Detection rate for each spoofing magnitude (random sign), n samples each."""
    out: dict[str, float] = {}
    for d in levels:
        g, t_amb = _random_conditions(rng, n)
        p_exp = expected_power_mw(g, t_amb)
        sign = rng.choice([-1.0, 1.0], size=n)
        deviation = sign * d + rng.normal(0.0, config.METER_NOISE, n)
        p_rep = p_exp * (1.0 + deviation)
        mask, _ = spoof_alert(p_rep, p_exp, g)
        out[f"{d:.2f}"] = float(mask.sum()) / n
    return out


def simulate_array_day(rng: np.random.Generator | None = None) -> pd.DataFrame:
    """72 x 10 min day for one array with a hidden drop (30-47) and surge (52-59)."""
    if rng is None:
        rng = np.random.default_rng(config.SEED + 1)
    steps = np.arange(config.DAY_STEPS)
    hour = config.DAY_START_HOUR + steps * (config.DAY_STEP_MINUTES / 60.0)

    # clear-sky-ish bell between 06:00 and 18:00
    daylight = np.clip(np.sin(np.pi * (hour - 6.0) / 12.0), 0.0, None)
    g = config.G_PEAK_WM2 * daylight
    t_amb = config.T_AMB_BASE_C + config.T_AMB_SWING_C * daylight

    p_exp = expected_power_mw(g, t_amb)
    p_rep = p_exp * (1.0 + rng.normal(0.0, config.METER_NOISE, config.DAY_STEPS))

    lo, hi = config.DROP_WINDOW
    p_rep[lo:hi + 1] = p_exp[lo:hi + 1] * config.DROP_FACTOR
    lo, hi = config.SURGE_WINDOW
    p_rep[lo:hi + 1] = p_exp[lo:hi + 1] * config.SURGE_FACTOR

    rho = residual(p_rep, p_exp)
    mask, _ = spoof_alert(p_rep, p_exp, g)

    return pd.DataFrame({
        "step": steps,
        "hour": hour,
        "g_wm2": g,
        "t_amb_c": t_amb,
        "p_expected_mw": p_exp,
        "p_reported_mw": p_rep,
        "rho": rho,
        "alert": mask,
    })
