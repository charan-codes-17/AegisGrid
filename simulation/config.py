"""Central configuration for the AegisGrid AI simulation.

Every constant here is taken from the Round 1 submission PDF (Section 6) and
``context/SPEC.md``. The one exception is the *data-generation distributions*
(Section 2 note: the PDF does not publish them); they are documented here so the
study is reproducible, and they are described in ``docs/REPRODUCIBILITY.md``.
"""
from __future__ import annotations

# --------------------------------------------------------------------------- #
# Global
# --------------------------------------------------------------------------- #
SEED = 42  # global random seed for NumPy and scikit-learn

# --------------------------------------------------------------------------- #
# Synthetic cyber sessions (SPEC section 2)
# --------------------------------------------------------------------------- #
N_SESSIONS = 1000
N_NORMAL = 600
N_ATTACK = 400
LOW_AND_SLOW_FRACTION = 0.25  # 100 of the 400 attacks
TEST_SIZE = 300               # held-out test set: 180 normal + 120 attack
TEST_FRACTION = TEST_SIZE / N_SESSIONS
# Fixes the attack-block row order so the held-out split reproduces the report's
# composition (86 overt / 34 low-and-slow). Affects the split only, not the
# distributions. See docs/REPRODUCIBILITY.md.
ATTACK_ORDER_SEED = 9

FEATURES = ["inter_click_s", "req_per_min", "failed_logins", "special_chars", "ctrl_cmds"]
ATTACK_TYPES = ["brute_force", "injection", "bot_recon", "control_command_abuse"]

# --------------------------------------------------------------------------- #
# Random Forest - drives every decision (SPEC section 3)
# --------------------------------------------------------------------------- #
RF_N_ESTIMATORS = 200
RF_MAX_DEPTH = 8
RISK_THRESHOLD = 70.0  # R >= 70 is flagged as an attack

# Isolation Forest is diagnostic only. Its contamination is set so its
# false-alarm rate on normal sessions is ~1% (the PDF does not publish this
# hyper-parameter); see docs/REPRODUCIBILITY.md.
IF_CONTAMINATION = 0.011

# --------------------------------------------------------------------------- #
# Decision rules - Table 1 (SPEC section 5)
# --------------------------------------------------------------------------- #
ISOLATE_AT = 90.0
DECEIVE_AT = 70.0
WATCH_AT = 40.0

# --------------------------------------------------------------------------- #
# Physics check (SPEC section 4)
# --------------------------------------------------------------------------- #
P_RATED_MW = 1.65            # one simulated array
NOCT_C = 45.0                # typical crystalline-silicon module
L_SOIL = 0.04                # 4% soiling loss
TEMP_COEFF_PER_C = 0.004     # -0.4 %/degC
RHO_THRESHOLD = 0.08         # alert if rho > 8%
G_MIN_WM2 = 50.0             # the check only runs when G > 50 W/m2
METER_NOISE = 0.02           # 2% Gaussian honest meter noise
N_PHYSICS_SAMPLES = 20000    # samples per false-alarm / sweep test
SPOOF_LEVELS = [0.02, 0.04, 0.06, 0.08, 0.10, 0.15, 0.20, 0.30, 0.50]

# --------------------------------------------------------------------------- #
# Simulated array day (SPEC section 4)
# --------------------------------------------------------------------------- #
DAY_STEPS = 72               # 72 x 10 min = 12 h (06:00 to 18:00)
DAY_STEP_MINUTES = 10
DAY_START_HOUR = 6.0
G_PEAK_WM2 = 950.0
T_AMB_BASE_C = 24.0
T_AMB_SWING_C = 6.0
DROP_WINDOW = (30, 47)       # hidden output drop (inclusive step range)
SURGE_WINDOW = (52, 59)      # fabricated surge (inclusive step range)
DROP_FACTOR = 0.60           # reported = 60% of expected during the drop
SURGE_FACTOR = 1.50          # reported = 150% of expected during the surge

# --------------------------------------------------------------------------- #
# Data-generation distributions (SPEC section 2 note - chosen by us, tuned)
# --------------------------------------------------------------------------- #
# Each feature is either ("lognormal", mu, sigma) or ("poisson", lam).
# Normals cluster around operator-like behaviour; each overt attack type has a
# distinct signature. Low-and-slow attacks are a per-feature blend between the
# overt signature and the normal distribution (`LOW_AND_SLOW_ALPHA`).
GENERATION = {
    "normal": {
        "inter_click_s": ("lognormal", 1.55, 0.38),   # ~4.7 s median
        "req_per_min":   ("lognormal", 1.26, 0.60),   # ~3.5 /min median
        "failed_logins": ("poisson", 0.5),
        "special_chars": ("poisson", 0.4),
        "ctrl_cmds":     ("poisson", 1.5),
    },
    "attack": {
        "brute_force": {
            "inter_click_s": ("lognormal", -1.25, 0.35),  # ~0.29 s
            "req_per_min":   ("lognormal", 2.30, 0.50),   # ~10 /min
            "failed_logins": ("poisson", 18.0),
            "special_chars": ("poisson", 0.6),
            "ctrl_cmds":     ("poisson", 1.0),
        },
        "injection": {
            "inter_click_s": ("lognormal", -0.62, 0.45),  # ~0.54 s
            "req_per_min":   ("lognormal", 2.20, 0.50),   # ~9 /min
            "failed_logins": ("poisson", 1.2),
            "special_chars": ("poisson", 18.0),
            "ctrl_cmds":     ("poisson", 1.2),
        },
        "bot_recon": {
            "inter_click_s": ("lognormal", -3.10, 0.40),  # ~0.045 s
            "req_per_min":   ("lognormal", 3.30, 0.55),   # ~27 /min
            "failed_logins": ("poisson", 2.0),
            "special_chars": ("poisson", 0.6),
            "ctrl_cmds":     ("poisson", 1.0),
        },
        "control_command_abuse": {
            "inter_click_s": ("lognormal", 0.65, 0.50),   # ~1.9 s
            "req_per_min":   ("lognormal", 2.20, 0.50),   # ~9 /min
            "failed_logins": ("poisson", 1.5),
            "special_chars": ("poisson", 1.2),
            "ctrl_cmds":     ("poisson", 8.0),
        },
    },
    # Low-and-slow blend weight toward the overt signature (0 = pure normal).
    "low_and_slow_alpha": 0.30,
    # Feature-level multiplier that further dampens low-and-slow control commands.
    "low_and_slow_ctrl_cmds_alpha": 0.20,
    # Count features are rounded to whole numbers after blending.
    "count_features": ["failed_logins", "special_chars", "ctrl_cmds"],
}
