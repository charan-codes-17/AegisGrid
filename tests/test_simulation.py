"""Tests for the AegisGrid AI simulation study.

They cover the three things SPEC asks to be verifiable:
  * the physics residual is ~0 on honest data,
  * ``decide()`` returns the correct Table 1 label at each threshold,
  * the whole study is deterministic under the global seed 42.
"""
from __future__ import annotations

import numpy as np

import config
import decisions
import models
import physics
import synth_data


# --------------------------------------------------------------------------- #
# Physics check
# --------------------------------------------------------------------------- #
def test_residual_is_zero_for_noiseless_honest_data():
    g = np.linspace(60.0, 1100.0, 500)
    t_amb = np.full_like(g, 25.0)
    p_exp = physics.expected_power_mw(g, t_amb)
    assert np.allclose(physics.residual(p_exp, p_exp), 0.0)


def test_residual_is_small_for_honest_meter_noise():
    rng = np.random.default_rng(config.SEED)
    honest = physics.honest_false_alarm_test(rng, n=config.N_PHYSICS_SAMPLES)
    # 8% threshold is 4x the 2% noise -> very few false alarms.
    assert honest["false_alarm_rate"] < 0.01


def test_spoofing_sweep_is_monotonic_and_bounded():
    rng = np.random.default_rng(config.SEED)
    sweep = physics.spoofing_sweep(rng, levels=[0.05, 0.10, 0.50], n=config.N_PHYSICS_SAMPLES)
    assert sweep["0.05"] < sweep["0.10"] < sweep["0.50"]
    assert sweep["0.50"] == 1.0  # a 50% deviation is always caught


def test_residual_handles_zero_generation_without_warning():
    # Night steps have zero expected power; residual must not divide by zero.
    rho = physics.residual(np.array([0.0, 1.2]), np.array([0.0, 1.0]))
    assert rho[0] == 0.0
    assert np.isfinite(rho).all()


# --------------------------------------------------------------------------- #
# Decision rules - Table 1
# --------------------------------------------------------------------------- #
def test_decide_table1_thresholds():
    assert decisions.decide(95.0) == decisions.ISOLATE
    assert decisions.decide(90.0) == decisions.ISOLATE   # >= 90
    assert decisions.decide(85.0) == decisions.DECEIVE
    assert decisions.decide(70.0) == decisions.DECEIVE   # >= 70
    assert decisions.decide(50.0) == decisions.WATCH
    assert decisions.decide(40.0) == decisions.WATCH     # >= 40
    assert decisions.decide(39.9) == decisions.ALLOW
    assert decisions.decide(10.0) == decisions.ALLOW


def test_decide_control_command_branch_has_priority():
    # Unauthorised control command with rho > 8% isolates even at a low risk score.
    assert decisions.decide(10.0, rho=0.12, unauthorised_control_cmd=True) == decisions.ISOLATE
    # rho at or below the threshold does not trigger the branch.
    assert decisions.decide(10.0, rho=0.08, unauthorised_control_cmd=True) == decisions.ALLOW
    assert decisions.decide(10.0, rho=0.12, unauthorised_control_cmd=False) == decisions.ALLOW


# --------------------------------------------------------------------------- #
# Determinism under seed 42
# --------------------------------------------------------------------------- #
def test_data_generation_is_deterministic():
    a = synth_data.generate_sessions(config.SEED, attack_order_seed=config.ATTACK_ORDER_SEED)
    b = synth_data.generate_sessions(config.SEED, attack_order_seed=config.ATTACK_ORDER_SEED)
    assert a.equals(b)
    assert int((a["label"] == 0).sum()) == config.N_NORMAL
    assert int((a["label"] == 1).sum()) == config.N_ATTACK


def test_pipeline_is_deterministic():
    def risk_scores():
        df = synth_data.generate_sessions(config.SEED, attack_order_seed=config.ATTACK_ORDER_SEED)
        train, test = synth_data.split_train_test(df, config.SEED)
        rf = models.train_random_forest(train[config.FEATURES].to_numpy(), train["label"].to_numpy())
        return models.risk_scores(rf, test[config.FEATURES].to_numpy())

    assert np.array_equal(risk_scores(), risk_scores())


def test_held_out_metrics_reproduce_the_report():
    """Regression guard: the tuned generator reproduces the Round 1 numbers."""
    df = synth_data.generate_sessions(config.SEED, attack_order_seed=config.ATTACK_ORDER_SEED)
    train, test = synth_data.split_train_test(df, config.SEED)

    rf = models.train_random_forest(train[config.FEATURES].to_numpy(), train["label"].to_numpy())
    risk = models.risk_scores(rf, test[config.FEATURES].to_numpy())
    clf = models.evaluate_classifier(test["label"].to_numpy(), risk)

    assert clf["confusion_matrix"] == {"tn": 178, "fp": 2, "fn": 20, "tp": 100}
    assert abs(clf["accuracy"] - 0.927) < 0.001
    assert abs(clf["recall"] - 0.833) < 0.001
    assert abs(clf["precision"] - 0.980) < 0.001
    assert abs(clf["auc"] - 0.982) < 0.01
