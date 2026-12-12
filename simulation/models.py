"""Models and evaluation (SPEC sections 3 and 7).

Random Forest  : drives every decision (risk R = P(attack) * 100, flag at 70).
IsolationForest: anomaly flag, trained on normal sessions only, *diagnostic only*
                 (it does not feed the decision function).
"""
from __future__ import annotations

import time

import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

import config


def train_random_forest(x_train: np.ndarray, y_train: np.ndarray, seed: int = config.SEED) -> RandomForestClassifier:
    model = RandomForestClassifier(
        n_estimators=config.RF_N_ESTIMATORS,
        max_depth=config.RF_MAX_DEPTH,
        random_state=seed,
    )
    model.fit(x_train, y_train)
    return model


def train_isolation_forest(x_train_normal: np.ndarray, seed: int = config.SEED) -> IsolationForest:
    model = IsolationForest(
        random_state=seed,
        contamination=config.IF_CONTAMINATION,
    )
    model.fit(x_train_normal)
    return model


def risk_scores(model: RandomForestClassifier, x: np.ndarray) -> np.ndarray:
    """Risk score R = P(attack) * 100."""
    return model.predict_proba(x)[:, 1] * 100.0


def feature_importance(model: RandomForestClassifier) -> dict:
    return {f: float(v) for f, v in zip(config.FEATURES, model.feature_importances_)}


def evaluate_classifier(y_true: np.ndarray, risk: np.ndarray, threshold: float = config.RISK_THRESHOLD) -> dict:
    pred = (risk >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, pred, labels=[0, 1]).ravel()
    return {
        "threshold": threshold,
        "n": int(len(y_true)),
        "accuracy": float(accuracy_score(y_true, pred)),
        "precision": float(precision_score(y_true, pred, zero_division=0)),
        "recall": float(recall_score(y_true, pred, zero_division=0)),
        "f1": float(f1_score(y_true, pred, zero_division=0)),
        "auc": float(roc_auc_score(y_true, risk)),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def recall_by_group(y_true: np.ndarray, risk: np.ndarray, low_and_slow: np.ndarray, threshold: float = config.RISK_THRESHOLD) -> dict:
    pred = (risk >= threshold).astype(int)
    attack = y_true == 1
    out = {}
    for name, mask in (
        ("overt", attack & (low_and_slow == 0)),
        ("low_and_slow", attack & (low_and_slow == 1)),
    ):
        n = int(mask.sum())
        caught = int(pred[mask].sum())
        out[name] = {"n": n, "caught": caught, "recall": (caught / n) if n else 0.0}
    return out


def evaluate_isolation_forest(model: IsolationForest, x_test: np.ndarray, y_true: np.ndarray) -> dict:
    """Anomaly flag is diagnostic only and never used by `decide()`."""
    flagged = (model.predict(x_test) == -1).astype(int)
    attack = y_true == 1
    tp = int((flagged[attack] == 1).sum())
    fp = int((flagged[~attack] == 1).sum())
    n_attack = int(attack.sum())
    n_normal = int((~attack).sum())
    return {
        "note": "diagnostic only - not used in decisions",
        "recall": tp / n_attack if n_attack else 0.0,
        "false_alarm_rate": fp / n_normal if n_normal else 0.0,
        "precision": tp / (tp + fp) if (tp + fp) else 0.0,
        "caught": tp,
        "false_alarms": fp,
        "n_attack": n_attack,
        "n_normal": n_normal,
    }


def decision_label_counts(labels, y_true: np.ndarray) -> dict:
    from decisions import ALLOW, DECEIVE, ISOLATE, WATCH

    out = {}
    for name, mask in (("normal", y_true == 0), ("attack", y_true == 1)):
        subset = [lab for lab, m in zip(labels, mask) if m]
        out[name] = {lab: int(subset.count(lab)) for lab in (ALLOW, WATCH, DECEIVE, ISOLATE)}
        out[name]["total"] = len(subset)
    return out


def measure_rf_latency_ms(model: RandomForestClassifier, x: np.ndarray, warmup: int = 20) -> dict:
    """Single-session scoring latency (not gateway throughput)."""
    for i in range(min(warmup, len(x))):
        model.predict_proba(x[i:i + 1])

    n = len(x)
    timings = np.empty(n)
    for i in range(n):
        t0 = time.perf_counter()
        model.predict_proba(x[i:i + 1])
        timings[i] = (time.perf_counter() - t0) * 1000.0
    return {
        "note": "single-session scoring latency; varies by machine; not gateway throughput",
        "sessions": n,
        "mean_ms": float(timings.mean()),
        "median_ms": float(np.median(timings)),
    }
