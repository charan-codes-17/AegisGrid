# AegisGrid AI

AI-driven cyber-physical security for critical energy infrastructure — a
reproducible **simulation study** of behaviour scoring, physics-based spoofing
detection and rule-based containment decisions.

Team **Sentinels** · HackZ'26 Round 1 · Track: Critical Infrastructure, Energy &
Grid Security.

This repository contains a **design proposal backed by a simulation study on
synthetic data**. It is not a deployed system.

## Status

| Component | Status |
|---|---|
| Synthetic cyber-session data generator (1,000 sessions, 4 attack types) | Implemented (simulation) |
| Random Forest risk score `R = P(attack) × 100`, flag at 70 | Implemented (simulation) |
| Isolation Forest anomaly flag | Implemented (simulation, **diagnostic only**) |
| Physics residual / spoofing check | Implemented (simulation) |
| Decision labels `ALLOW / WATCH / DECEIVE / ISOLATE` (Table 1) | Implemented (simulation, **labels only**) |
| Gateway (`proxy_brain`), production app, decoy honeypot, dashboard | Planned — not implemented |
| IP banning, read-only lockdown, 60 s countdown, Telegram alerts | Planned — not implemented |
| Any real actions by `decide()` | Not implemented (assigns labels only) |
| Field validation | None |

## Quick start

```bash
git clone <repo-url>
cd AegisGrid
pip install -r requirements.txt

python simulation/aegisgrid_sim.py     # runs everything end to end, prints a results table
python -m pytest tests -q              # 9 verification tests
```

Requirements: Python 3, NumPy, pandas, scikit-learn, matplotlib, pytest (pinned
in `requirements.txt`). The global seed is `42`; the run is deterministic.

Outputs:

- `results/metrics.json` — every metric
- `results/figures/` — risk-score histogram, confusion matrix + feature
  importance, simulated array day with residual, detection-vs-spoofing curve

## Headline results

All numbers below are from the **synthetic held-out test set (300 sessions:
180 normal, 120 attack)** — they are **not field measurements**.

| Metric | Value |
|---|---|
| Accuracy | 92.7% |
| Precision | 98.0% |
| Recall | 83.3% (100 / 120) |
| F1 | 0.901 |
| AUC | 0.987 |
| Confusion matrix | TN 178 · FP 2 · FN 20 · TP 100 |
| Overt attacks caught | 95.3% (82 / 86) |
| Low-and-slow attacks caught | 52.9% (18 / 34) |
| Isolation Forest (diagnostic) | recall 77.5% · false alarms 1.7% · precision 96.9% |
| Physics: honest false alarms | 0.015% (3 / 20,000) at the 8% threshold |
| Physics: spoofing detected | 10% → 84.4% · 15% → 99.99% |
| Random Forest scoring latency | about 7–56 ms per session, depending on the machine |

These match the current Round 1 report
(`docs/AegisGrid_AI_Round1_Submission.pdf`). The generator settings and the
synthetic-data disclosure are documented in
[`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md).

## Repository layout

```
AegisGrid/
├── LICENSE
├── README.md
├── requirements.txt
├── docs/
│   ├── AegisGrid_AI_Round1_Submission.pdf   # the Round 1 report (source of truth)
│   ├── architecture.md                      # planned services (NOT implemented)
│   └── REPRODUCIBILITY.md                   # generator choices + provenance
├── simulation/
│   ├── aegisgrid_sim.py      # entry point: runs the whole study
│   ├── config.py             # every constant + the chosen data distributions
│   ├── synth_data.py         # synthetic session generation + split
│   ├── models.py             # Random Forest, Isolation Forest, evaluation
│   ├── physics.py            # expected-power model, residual, spoofing tests
│   ├── decisions.py          # Table 1 label rules (labels only)
│   └── figures.py            # result figures
├── results/
│   ├── metrics.json
│   └── figures/*.png
└── tests/
    ├── conftest.py
    └── test_simulation.py
```

## How it works

1. **Synthetic sessions.** 1,000 labelled sessions (600 normal, 400 attack)
   across four attack types — brute force, injection, bot reconnaissance,
   control-command abuse — with 25% of attacks "low-and-slow" (their features
   deliberately overlap normal users). Five features: `inter_click_s`,
   `req_per_min`, `failed_logins`, `special_chars`, `ctrl_cmds`. A stratified
   split gives 700 train / 300 test.
2. **Risk scoring.** `RandomForestClassifier(n_estimators=200, max_depth=8)`
   produces `R = P(attack) × 100`; a session is flagged at `R ≥ 70`.
3. **Anomaly flag (diagnostic).** An `IsolationForest` trained on **normal
   sessions only** reports an anomaly flag. It does **not** feed the decisions.
4. **Physics check.** For each array we compute the expected power from
   irradiance and ambient temperature:

   ```
   T_cell = T_amb + (NOCT − 20) / 800 × G
   P_exp  = P_rated × (G / 1000) × [1 − 0.004 × (T_cell − 25)] × (1 − L_soil)
   rho    = |P_reported − P_exp| / P_exp          alert if rho > 0.08
   ```

   with `P_rated = 1.65 MW`, `NOCT = 45 °C`, `L_soil = 4%`, a −0.4 %/°C
   temperature coefficient and 2% Gaussian meter noise. The check runs only when
   `G > 50 W/m²`. The 8% threshold is 4× the noise level.
5. **Decision labels (Table 1).** `decide()` maps the risk score to
   `ALLOW / WATCH / DECEIVE / ISOLATE`. It only assigns a label — no action is
   taken. The planned consequences of each label are described in
   [`docs/architecture.md`](docs/architecture.md).

## Known limitations

1. **All data is synthetic**, so metrics are optimistic; real traffic will score
   lower.
2. **Low-and-slow attacks are the hard case** — only ~53% are caught (small
   sample: 18 of 34).
3. The **physics check is unreliable below ~15% deviation**; a deviation near 8%
   blends into meter noise, and an attacker who also falsifies irradiance could
   evade it. A pilot would cross-check neighbouring arrays.
4. The physics detector **shares the generator's model and noise**, so the
   0.015% false-alarm rate is a best case.
5. The **cyber and physics models are evaluated separately**; the combined
   control-command + physics rule is defined but untested.
6. The **Isolation Forest does not drive decisions**.
7. **No field validation exists.**

## Roadmap

1. Design and simulation study — **completed** (this submission)
2. Software prototype (gateway, production portal, honeypot, dashboard) — planned
3. Hardware test bench (ESP32 / Raspberry Pi sensor node with a Modbus simulator) — planned
4. Calibration (retrain on public ICS/SCADA intrusion datasets and real solar
   telemetry; tune the 8% threshold per site) — planned
5. Field pilot (campus or small solar installation) — planned

## Claims boundary

AegisGrid AI claims physics-based consistency checks, machine-learning behaviour
scoring evaluated on synthetic data, and rule-based containment decisions, all
demonstrated in simulation. It does **not** claim a deployed system,
field-measured detection rates, protection against attacks that stay inside
normal meter noise, or validated detection of real zero-day exploits.

## Team

- Saicharan P (Team Leader) — Thiagarajar College of Engineering
- Ponsanthosh D — Thiagarajar College of Engineering
- Lakshmanan S — Thiagarajar College of Engineering
- Ahmed Sameer K — B. S. Abdur Rahman Crescent Institute of Science and Technology

## License

MIT — see [LICENSE](LICENSE). © 2026 Team Sentinels.
