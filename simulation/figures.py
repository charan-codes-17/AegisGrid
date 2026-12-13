"""Figures for the results section (SPEC section 6, Outputs 1-2)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless - no display needed
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

import config  # noqa: E402

FIG_DIR = Path(__file__).resolve().parent.parent / "results" / "figures"


def _ensure_dir() -> Path:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    return FIG_DIR


def plot_risk_score_histogram(risk: np.ndarray, y_true: np.ndarray, threshold: float = config.RISK_THRESHOLD) -> Path:
    out = _ensure_dir() / "risk_score_histogram.png"
    fig, ax = plt.subplots(figsize=(8, 5))
    bins = np.linspace(0, 100, 41)
    ax.hist(risk[y_true == 0], bins=bins, alpha=0.6, label="normal sessions", color="#2b6cb0")
    ax.hist(risk[y_true == 1], bins=bins, alpha=0.6, label="attack sessions", color="#c53030")
    ax.axvline(threshold, color="black", linestyle="--", linewidth=1.2, label=f"flag threshold ({threshold:.0f})")
    ax.set_xlabel("Random Forest risk score (0-100)")
    ax.set_ylabel("sessions")
    ax.set_title("Risk score distribution (synthetic held-out test set)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)
    return out


def plot_confusion_and_importance(cm: dict, importance: dict) -> Path:
    out = _ensure_dir() / "confusion_matrix_feature_importance.png"
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))

    matrix = np.array([[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]])
    im = ax1.imshow(matrix, cmap="Blues")
    ax1.set_xticks([0, 1], ["pred normal", "pred attack"])
    ax1.set_yticks([0, 1], ["true normal", "true attack"])
    for i in range(2):
        for j in range(2):
            ax1.text(j, i, str(matrix[i, j]), ha="center", va="center",
                     color="white" if matrix[i, j] > matrix.max() / 2 else "black", fontsize=13)
    ax1.set_title("Confusion matrix (threshold 70)")
    fig.colorbar(im, ax=ax1, fraction=0.046, pad=0.04)

    feats = list(importance.keys())
    vals = [importance[f] * 100 for f in feats]
    order = np.argsort(vals)
    ax2.barh([feats[i] for i in order], [vals[i] for i in order], color="#2f855a")
    ax2.set_xlabel("impurity-based importance (%)")
    ax2.set_title("Random Forest feature importance")
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)
    return out


def plot_array_day(day) -> Path:
    out = _ensure_dir() / "array_day_residual.png"
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True)

    ax1.plot(day["step"], day["p_expected_mw"], label="expected power", color="#2b6cb0")
    ax1.plot(day["step"], day["p_reported_mw"], label="reported power", color="#c53030", alpha=0.8)
    ax1.axvspan(config.DROP_WINDOW[0], config.DROP_WINDOW[1], color="orange", alpha=0.15, label="hidden drop")
    ax1.axvspan(config.SURGE_WINDOW[0], config.SURGE_WINDOW[1], color="purple", alpha=0.12, label="fabricated surge")
    ax1.set_ylabel("power (MW)")
    ax1.set_title("Simulated array day: expected vs reported power (1.65 MW array)")
    ax1.legend(fontsize=8)

    ax2.plot(day["step"], day["rho"] * 100, color="#553c9a", label="residual rho (%)")
    ax2.axhline(config.RHO_THRESHOLD * 100, color="black", linestyle="--", linewidth=1.2,
                label=f"threshold ({config.RHO_THRESHOLD * 100:.0f}%)")
    ax2.set_xlabel("10-minute step (06:00 to 18:00)")
    ax2.set_ylabel("residual rho (%)")
    ax2.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)
    return out


def plot_detection_vs_spoofing(sweep: dict) -> Path:
    out = _ensure_dir() / "detection_vs_spoofing.png"
    levels = sorted(float(k) for k in sweep)
    rates = [sweep[f"{d:.2f}"] * 100 for d in levels]

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot([d * 100 for d in levels], rates, marker="o", color="#c05621")
    ax.set_xlabel("spoofing magnitude (% of expected power)")
    ax.set_ylabel("detection rate (%)")
    ax.set_title("Physics check: detection rate vs spoofing size")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)
    return out
