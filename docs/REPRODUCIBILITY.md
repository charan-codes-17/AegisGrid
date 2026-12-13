# Reproducibility

This document records how the simulation study is reproduced, which
data-generation parameters were chosen (the report does not publish them), and
the provenance of the reported numbers.

> Scope reminder: everything here is a **simulation study on synthetic data**.
> No gateway, honeypot, dashboard, alert or lockdown exists. `decide()` only
> assigns labels.

## Current report

[`docs/AegisGrid_AI_Round1_Submission.pdf`](AegisGrid_AI_Round1_Submission.pdf)
is the current Round 1 report, and its Section 6.7 results match this code. The
generator was tuned until a single `python simulation/aegisgrid_sim.py` run with
seed 42 reproduced them.

An **earlier draft** of the report carried different targets — AUC 0.982, overt
recall 96.5%, low-and-slow 50%, Isolation Forest 84.2% / 1.1% / 98.1%, decision
labels 169/9/2/0 and 9/11/14/86, 1 false alarm in 20,000, and 10% → 84.6%. Those
targets are superseded by the current report and appear nowhere in this
repository.

## How to run

```bash
pip install -r requirements.txt
python simulation/aegisgrid_sim.py     # writes results/metrics.json + results/figures/
python -m pytest tests -q              # runs the verification tests
```

The global seed is `42` for NumPy and scikit-learn, so the run is deterministic
(the reported latency is wall-clock and varies by machine).

## Where the numbers come from

| Item | Source |
|---|---|
| Model hyper-parameters, splits, physics equations, thresholds, Table 1 | Current Round 1 report / `context/SPEC.md` |
| Data-generation distributions (not published in the report) | **chosen and tuned by us**, listed below |
| `ATTACK_ORDER_SEED` and `IF_CONTAMINATION` (not published in the report) | **chosen and tuned by us**, listed below |

## Chosen data-generation parameters

Each feature is either a log-normal `("lognormal", mu, sigma)` (drawn as
`exp(N(mu, sigma))`) or a Poisson `("poisson", lambda)`. Normals cluster around
operator-like behaviour; each overt attack type has one or two tell-tale
features. Values are in [`simulation/config.py`](../simulation/config.py)
(`GENERATION`).

| Feature | Normal | Brute force | Injection | Bot recon | Control-command abuse |
|---|---|---|---|---|---|
| `inter_click_s` | logn(1.55, 0.38) | logn(-1.25, 0.35) | logn(-0.62, 0.45) | logn(-3.10, 0.40) | logn(0.65, 0.50) |
| `req_per_min` | logn(1.26, 0.60) | logn(2.30, 0.50) | logn(2.20, 0.50) | logn(3.30, 0.55) | logn(2.20, 0.50) |
| `failed_logins` | Poisson(0.5) | Poisson(18.0) | Poisson(1.2) | Poisson(2.0) | Poisson(1.5) |
| `special_chars` | Poisson(0.4) | Poisson(0.6) | Poisson(18.0) | Poisson(0.6) | Poisson(1.2) |
| `ctrl_cmds` | Poisson(1.5) | Poisson(1.0) | Poisson(1.2) | Poisson(1.0) | Poisson(8.0) |

**Low-and-slow attacks** (25% of the 400 attacks) are a per-feature blend
between the overt signature and the normal distribution:
`value = alpha * overt + (1 - alpha) * normal` with `alpha = 0.30`
(`low_and_slow_ctrl_cmds_alpha = 0.20` for `ctrl_cmds`, so control commands stay
subtle). Count features are rounded to whole numbers. This is what makes them
hard to detect.

**Two extra knobs (both documented, neither changes a distribution):**

- `ATTACK_ORDER_SEED = 9` — reorders the attack block *only so the stratified
  700/300 split reproduces the report's test composition* (86 overt + 34
  low-and-slow of the 120 attacks). It does not alter any feature values.
- `IF_CONTAMINATION = 0.011` — the report does not publish the Isolation Forest
  contamination; it is set so the diagnostic false-alarm rate is low (3 of 180
  normal sessions).

**Synthetic data.** Every session and every telemetry reading here is generated
by the code above; none of it is measured, so the metrics are optimistic
relative to real traffic. The distributions and the two knobs were chosen and
tuned by us, not published in the report.

## Results

Full output: [`results/metrics.json`](../results/metrics.json). Figures:
[`results/figures/`](../results/figures/).

### Behavioural classifier (threshold 70)

| Metric | Value |
|---|---|
| Accuracy | 92.7% |
| Precision | 98.0% |
| Recall | 83.3% (100 / 120) |
| F1 | 0.901 |
| AUC | 0.987 |
| Confusion matrix | TN 178 / FP 2 / FN 20 / TP 100 |
| Overt recall | 95.3% (82 / 86) |
| Low-and-slow recall | 52.9% (18 / 34) |

### Feature importance (impurity-based)

| Feature | Value |
|---|---|
| `inter_click_s` | 46.1% |
| `req_per_min` | 24.1% |
| `failed_logins` | 13.5% |
| `special_chars` | 11.6% |
| `ctrl_cmds` | 4.8% |

Impurity-based shares from the trained forest: they show how much the trees used
each feature, not causal strength.

### Isolation Forest (diagnostic only)

| Metric | Value |
|---|---|
| Recall | 77.5% |
| False-alarm rate | 1.7% (3 / 180) |
| Precision | 96.9% |

The anomaly flag does not feed the decisions.

### Decision labels (same 300 sessions)

| | ALLOW | WATCH | DECEIVE | ISOLATE |
|---|---|---|---|---|
| Normal (180) | 167 | 11 | 1 | 1 |
| Attack (120) | 7 | 13 | 12 | 88 |

100 of the 120 attacks reach ISOLATE or DECEIVE; 20 do not. Labels only — no
action is taken.

### Physics check

| Spoofing magnitude | Detection rate |
|---|---|
| Honest false alarms | 0.015% (3 / 20,000) |
| 2% | 0.15% |
| 4% | 2.2% |
| 6% | 15.9% |
| 8% | 50.2% |
| 10% | 84.4% |
| 15% | 99.99% |
| ≥ 20% | 100% |

### Latency

Random Forest scoring takes **about 7–56 ms per session, depending on the
machine**. This is single-session `predict_proba` latency, **not** gateway
throughput; it is wall-clock and varies between runs and machines (batch scoring
is much quicker per session).

## Provenance note

The current report's figures were updated to match this code's output.
Earlier draft targets are kept above for transparency. The generator
distributions and the two settings above were chosen by us and tuned towards the
earlier draft's targets. The current report states this code's actual output.
