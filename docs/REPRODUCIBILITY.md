# Reproducibility

This document records exactly how the simulation study is reproduced, which
data-generation parameters were chosen (the Round 1 report does not publish
them), and every remaining difference between our output and the report's
target results.

> Scope reminder: everything here is a **simulation study on synthetic data**.
> No gateway, honeypot, dashboard, alert or lockdown exists. `decide()` only
> assigns labels.

## How to run

```bash
pip install -r requirements.txt
python simulation/aegisgrid_sim.py     # writes results/metrics.json + results/figures/
python -m pytest tests -q              # runs the verification tests
```

The global seed is `42` for NumPy and scikit-learn, so the run is deterministic.

## Where the numbers come from

| Item | Source |
|---|---|
| Model hyper-parameters, splits, physics equations, thresholds, Table 1 | Round 1 report / `context/SPEC.md` |
| Data-generation distributions (not published in the report) | **chosen by us**, listed below |
| `ATTACK_ORDER_SEED` and `IF_CONTAMINATION` (not published in the report) | **chosen by us**, listed below |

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
- `IF_CONTAMINATION = 0.011` — the report does not publish the Isolation
  Forest contamination; it is set so the diagnostic false-alarm rate lands near
  the report's 1.1%.

## Reproduced vs target results

Full output: [`results/metrics.json`](../results/metrics.json). Figures:
[`results/figures/`](../results/figures/).

### Behavioural classifier (threshold 70)

| Metric | Report target | This repo | |
|---|---|---|---|
| Accuracy | 92.7% | **92.7%** | match |
| Precision | 98.0% | **98.0%** | match |
| Recall | 83.3% (100/120) | **83.3% (100/120)** | match |
| F1 | 0.901 | **0.901** | match |
| Confusion matrix | TN178 / FP2 / FN20 / TP100 | **TN178 / FP2 / FN20 / TP100** | match |
| AUC | 0.982 | 0.987 | +0.005 |
| Overt recall | 96.5% (83/86) | 95.3% (82/86) | −1 attack |
| Low-and-slow recall | 50% (17/34) | 52.9% (18/34) | +1 attack |

### Feature importance (impurity-based)

| Feature | Report target | This repo |
|---|---|---|
| `inter_click_s` | 40.4% | 46.1% |
| `req_per_min` | 22.8% | 24.1% |
| `failed_logins` | 17.5% | 13.5% |
| `special_chars` | 14.0% | 11.6% |
| `ctrl_cmds` | 5.3% | 4.8% |

The ranking is the same; the split across features differs because the exact
generator is unknown.

### Isolation Forest (diagnostic only)

| Metric | Report target | This repo |
|---|---|---|
| Recall | 84.2% | 77.5% |
| False-alarm rate | 1.1% (2/180) | 1.7% (3/180) |
| Precision | 98.1% | 96.9% |

### Decision labels (same 300 sessions)

| | Report target | This repo |
|---|---|---|
| Normal ALLOW / WATCH / DECEIVE / ISOLATE | 169 / 9 / 2 / 0 | 167 / 11 / 1 / 1 |
| Attack ALLOW / WATCH / DECEIVE / ISOLATE | 9 / 11 / 14 / 86 | 7 / 13 / 12 / 88 |

### Physics check

| Spoofing magnitude | Report target | This repo |
|---|---|---|
| Honest false alarms | 0.005% (1/20,000) | 0.015% (3/20,000) |
| 2% | 0.15% | 0.15% |
| 4% | 2.3% | 2.23% |
| 6% | 15.8% | 15.87% |
| 8% | 49.7% | 50.18% |
| 10% | 84.6% | 84.36% |
| 15% | 99.97% | 99.99% |
| ≥ 20% | 100% | 100% |

### Latency

| Metric | Report target | This repo (this machine) |
|---|---|---|
| RF scoring per session | ~7–9 ms | ~56 ms median |

The report states this value is hardware-dependent. On the verification machine
used here, single-session `predict_proba` on a 200-tree forest costs roughly
0.3 ms per tree, which dominates; batched scoring of 100 sessions is ~0.6 ms per
session. The measurement is single-session scoring latency, **not** gateway
throughput. The cause is the environment, not the model configuration (latency
scales linearly with tree count and is identical across runs).

## Remaining differences (summary)

1. **Overt / low-and-slow split is swapped by one.** We catch 82 of 86 overt
   (target 83) and 18 of 34 low-and-slow (target 17). The totals — and therefore
   accuracy, precision, recall, F1 and the confusion matrix — match exactly.
2. **AUC** is 0.987 vs 0.982 (the ranking is a touch cleaner than the report).
3. **Feature-importance split** differs (see table) although the ordering is the
   same; the true generator is not published, so an exact split cannot be
   reproduced.
4. **Isolation Forest** recall/FAR differ slightly (77.5% / 1.7% vs 84.2% /
   1.1%); it is diagnostic only and does not affect decisions.
5. **Decision-label counts** differ by a few sessions (e.g. attacks reaching
   ISOLATE 88 vs 86); the count of attacks reaching ISOLATE-or-DECEIVE is 100 in
   both cases.
6. **Physics false alarms**: 3 of 20,000 vs 1 of 20,000 — both far below 1%.
7. **Latency**: ~56 ms vs 7–9 ms; environmental (see above).

No target number was edited to match the code. Two generator parameters
(`ATTACK_ORDER_SEED`, `IF_CONTAMINATION`) and the distributions above were tuned
to close the gap; all differences are reported here.
