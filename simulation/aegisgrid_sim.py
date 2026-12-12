"""AegisGrid AI - end-to-end simulation entry point.

Run:

    python simulation/aegisgrid_sim.py

This reproduces every result in Section 6.7 of the Round 1 submission on
synthetic data (fixed seed 42). It writes ``results/metrics.json`` and four
figures to ``results/figures/``.

Scope reminder: this is a *simulation study*. `decide()` only assigns labels.
The gateway, honeypot, dashboard, alerts and lockdown are planned, not built.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Allow both `python simulation/aegisgrid_sim.py` and `python -m simulation...`.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402

import config  # noqa: E402
import decisions  # noqa: E402
import figures  # noqa: E402
import models  # noqa: E402
import physics  # noqa: E402
import synth_data  # noqa: E402

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"


def _fmt_pct(x: float) -> str:
    return f"{x * 100:6.1f}%"


def run() -> dict:
    rng = np.random.default_rng(config.SEED)

    # --- data ------------------------------------------------------------- #
    df = synth_data.generate_sessions(config.SEED, attack_order_seed=config.ATTACK_ORDER_SEED)
    train_df, test_df = synth_data.split_train_test(df, config.SEED)

    x_train = train_df[config.FEATURES].to_numpy()
    y_train = train_df["label"].to_numpy()
    x_test = test_df[config.FEATURES].to_numpy()
    y_test = test_df["label"].to_numpy()
    low_and_slow_test = test_df["low_and_slow"].to_numpy()

    # --- Random Forest (drives decisions) --------------------------------- #
    rf = models.train_random_forest(x_train, y_train, config.SEED)
    risk = models.risk_scores(rf, x_test)
    clf = models.evaluate_classifier(y_test, risk)
    by_group = models.recall_by_group(y_test, risk, low_and_slow_test)
    importance = models.feature_importance(rf)

    # --- Isolation Forest (diagnostic only) ------------------------------- #
    x_train_normal = train_df.loc[train_df["label"] == 0, config.FEATURES].to_numpy()
    iso = models.train_isolation_forest(x_train_normal, config.SEED)
    iso_metrics = models.evaluate_isolation_forest(iso, x_test, y_test)

    # --- decision labels (labels only) ------------------------------------ #
    labels = [decisions.decide(float(r)) for r in risk]
    decision_counts = models.decision_label_counts(labels, y_test)

    # --- physics ---------------------------------------------------------- #
    honest = physics.honest_false_alarm_test(rng)
    sweep = physics.spoofing_sweep(rng)
    day = physics.simulate_array_day()

    # --- latency ---------------------------------------------------------- #
    latency = models.measure_rf_latency_ms(rf, x_test)

    # --- figures ---------------------------------------------------------- #
    fig_paths = [
        figures.plot_risk_score_histogram(risk, y_test),
        figures.plot_confusion_and_importance(clf["confusion_matrix"], importance),
        figures.plot_array_day(day),
        figures.plot_detection_vs_spoofing(sweep),
    ]
    # Store repo-relative paths so metrics.json is portable.
    fig_paths = [str(p.relative_to(RESULTS_DIR.parent)).replace("\\", "/") for p in fig_paths]

    dataset = {
        "sessions": int(len(df)),
        "normal": int((df["label"] == 0).sum()),
        "attack": int((df["label"] == 1).sum()),
        "attack_types": config.ATTACK_TYPES,
        "low_and_slow_total": int(df["low_and_slow"].sum()),
        "train_sessions": int(len(train_df)),
        "test_sessions": int(len(test_df)),
        "test_normal": int((y_test == 0).sum()),
        "test_attack": int((y_test == 1).sum()),
        "test_low_and_slow": int(low_and_slow_test.sum()),
    }

    metrics = {
        "project": "AegisGrid AI",
        "team": "Sentinels",
        "note": "synthetic data, fixed seed 42; simulation study only - no deployed system",
        "seed": config.SEED,
        "dataset": dataset,
        "classifier": clf,
        "recall_by_group": by_group,
        "feature_importance": importance,
        "isolation_forest": iso_metrics,
        "decisions": decision_counts,
        "physics": {"honest": honest, "sweep": sweep},
        "latency": latency,
        "figures": fig_paths,
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def print_report(m: dict) -> None:
    ds, clf, cm = m["dataset"], m["classifier"], m["classifier"]["confusion_matrix"]
    iso, dec, phy = m["isolation_forest"], m["decisions"], m["physics"]

    print("=" * 68)
    print("AegisGrid AI - simulation study (synthetic data, seed 42)")
    print("=" * 68)
    print(f"Dataset : {ds['sessions']} sessions "
          f"({ds['normal']} normal, {ds['attack']} attack, "
          f"{ds['low_and_slow_total']} low-and-slow)")
    print(f"Split   : {ds['train_sessions']} train / {ds['test_sessions']} test "
          f"({ds['test_normal']} normal, {ds['test_attack']} attack, "
          f"{ds['test_low_and_slow']} low-and-slow)")
    print("-" * 68)
    print("Behavioural classifier (Random Forest), threshold 70")
    print(f"  accuracy  {_fmt_pct(clf['accuracy'])}   precision {_fmt_pct(clf['precision'])}")
    print(f"  recall    {_fmt_pct(clf['recall'])}   F1        {clf['f1']:.3f}   AUC {clf['auc']:.3f}")
    print(f"  confusion TN {cm['tn']}  FP {cm['fp']}  FN {cm['fn']}  TP {cm['tp']}")
    og, ls = m["recall_by_group"]["overt"], m["recall_by_group"]["low_and_slow"]
    print(f"  overt attacks      {og['caught']}/{og['n']} = {_fmt_pct(og['recall'])}")
    print(f"  low-and-slow       {ls['caught']}/{ls['n']} = {_fmt_pct(ls['recall'])}")
    print("-" * 68)
    print("Feature importance (impurity-based)")
    for f, v in m["feature_importance"].items():
        print(f"  {f:<15} {_fmt_pct(v)}")
    print("-" * 68)
    print("Isolation Forest (diagnostic only, normal-only training)")
    print(f"  recall {_fmt_pct(iso['recall'])}   false-alarm "
          f"{_fmt_pct(iso['false_alarm_rate'])}   precision {_fmt_pct(iso['precision'])}")
    print("-" * 68)
    print("Decision labels (labels only - no actions taken)")
    for cls in ("normal", "attack"):
        row = dec[cls]
        print(f"  {cls:<6} ALLOW {row['ALLOW']:>3}  WATCH {row['WATCH']:>3}  "
              f"DECEIVE {row['DECEIVE']:>3}  ISOLATE {row['ISOLATE']:>3}")
    print("-" * 68)
    print("Physics check")
    print(f"  honest false-alarm rate {phy['honest']['false_alarms']}/"
          f"{phy['honest']['samples']} = {_fmt_pct(phy['honest']['false_alarm_rate'])}")
    print("  spoofing detected by magnitude:")
    for d, r in phy["sweep"].items():
        print(f"    {float(d) * 100:5.0f}%  ->  {_fmt_pct(r)}")
    print("-" * 68)
    print(f"RF scoring latency: {m['latency']['median_ms']:.2f} ms median "
          f"({m['latency']['mean_ms']:.2f} ms mean) per session")
    print("=" * 68)
    print("Results written to results/metrics.json and results/figures/")


def main() -> None:
    metrics = run()
    print_report(metrics)


if __name__ == "__main__":
    main()
