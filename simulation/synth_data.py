"""Synthetic cyber-session generator (SPEC section 2).

1,000 labelled sessions: 600 normal, 400 attack (four attack types). 25% of the
attacks are *low-and-slow*: their features deliberately overlap with normal
operator behaviour. The exact distributions are not published in the PDF, so
they are defined in ``config.GENERATION`` and documented in
``docs/REPRODUCIBILITY.md``.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

import config

_META_COLS = ["label", "attack_type", "low_and_slow"]


def _sample_feature(rng: np.random.Generator, spec, n: int) -> np.ndarray:
    kind = spec[0]
    if kind == "lognormal":
        return rng.lognormal(mean=spec[1], sigma=spec[2], size=n)
    if kind == "poisson":
        return rng.poisson(lam=spec[1], size=n).astype(float)
    raise ValueError(f"unknown distribution spec: {spec!r}")


def _sample_block(rng: np.random.Generator, dist: dict, n: int) -> dict:
    return {feat: _sample_feature(rng, dist[feat], n) for feat in config.FEATURES}


def generate_sessions(seed: int = config.SEED, attack_order_seed: int | None = None) -> pd.DataFrame:
    """Return the full 1,000-session synthetic dataset.

    ``attack_order_seed`` fixes the row order of the attack block. It only
    affects *which* sessions land in the held-out test set (the class split is
    stratified), not the distributions; it is used to reproduce the report's
    held-out composition (86 overt / 34 low-and-slow). See docs/REPRODUCIBILITY.md.
    """
    rng = np.random.default_rng(seed)
    alpha = config.GENERATION["low_and_slow_alpha"]
    alpha_ctrl = config.GENERATION["low_and_slow_ctrl_cmds_alpha"]

    # --- normal sessions -------------------------------------------------- #
    normal = _sample_block(rng, config.GENERATION["normal"], config.N_NORMAL)

    # --- attack sessions -------------------------------------------------- #
    types = config.ATTACK_TYPES
    per_type = config.N_ATTACK // len(types)                 # 100 each
    n_slow_per_type = round(per_type * config.LOW_AND_SLOW_FRACTION)  # 25 each
    n_overt_per_type = per_type - n_slow_per_type            # 75 each

    attack_rows: list[dict] = []
    for atype in types:
        dist = config.GENERATION["attack"][atype]

        # overt attacks: straight draw from the type signature
        overt = _sample_block(rng, dist, n_overt_per_type)
        for i in range(n_overt_per_type):
            attack_rows.append({
                **{f: float(overt[f][i]) for f in config.FEATURES},
                "attack_type": atype,
                "low_and_slow": 0,
            })

        # low-and-slow attacks: blend the overt signature into the normal one
        slow_sig = _sample_block(rng, dist, n_slow_per_type)
        slow_norm = _sample_block(rng, config.GENERATION["normal"], n_slow_per_type)
        for i in range(n_slow_per_type):
            row = {}
            for feat in config.FEATURES:
                a = alpha_ctrl if feat == "ctrl_cmds" else alpha
                value = a * slow_sig[feat][i] + (1.0 - a) * slow_norm[feat][i]
                if feat in config.GENERATION["count_features"]:
                    value = float(int(round(value)))
                row[feat] = float(value)
            row["attack_type"] = atype
            row["low_and_slow"] = 1
            attack_rows.append(row)

    attack = pd.DataFrame(attack_rows)
    if attack_order_seed is not None:
        attack = attack.sample(frac=1.0, random_state=attack_order_seed).reset_index(drop=True)

    normal_df = pd.DataFrame(normal)
    normal_df["attack_type"] = "normal"
    normal_df["low_and_slow"] = 0

    df = pd.concat([normal_df, attack], ignore_index=True)
    df["label"] = (df["attack_type"] != "normal").astype(int)
    return df[config.FEATURES + _META_COLS]


def split_train_test(df: pd.DataFrame, seed: int = config.SEED):
    """Stratified 700 / 300 split (test = 180 normal + 120 attack)."""
    train_df, test_df = train_test_split(
        df,
        test_size=config.TEST_FRACTION,
        stratify=df["label"],
        random_state=seed,
    )
    return train_df.reset_index(drop=True), test_df.reset_index(drop=True)
