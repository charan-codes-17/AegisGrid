# Architecture

> **Everything in this document is PLANNED — NOT IMPLEMENTED.**
> The repository contains a **simulation study only**. No gateway, decoy,
> dashboard, alerting, IP ban or lockdown is built or deployed. This page
> describes the design we propose to build next; it is here so reviewers can see
> where the simulation fits. The only code that exists is under
> [`simulation/`](../simulation/), and `decide()` only assigns labels.

## Service topology (planned)

| Service | Port | Role | Status |
|---|---|---|---|
| `proxy_brain` | 8000 | Single entry gateway (FastAPI): loads the model, scores every request, routes traffic, runs the fail-safe timer | **Planned — not implemented** |
| `real_app` | 8001 | Production grid-monitoring portal | **Planned — not implemented** |
| `fake_honeypot` | 8002 | Visually identical decoy serving synthetic data, with an action logger | **Planned — not implemented** |
| `admin_dashboard` | 8501 | Streamlit live threat view: scores, countdown, "Acknowledge & Mitigate", Telegram alerts | **Planned — not implemented** |

Planned stack: FastAPI, SQLite, Streamlit, Telegram Bot API, Docker.
*(None of these are added as dependencies yet; `requirements.txt` lists only what
the simulation uses.)*

## The six-step loop

```
Sense -> Estimate -> Diagnose -> Decide -> Act -> Verify
```

| Step | What it means | Status in this repo |
|---|---|---|
| Sense | Collect session features and meter/telemetry readings | Simulated (synthetic data) |
| Estimate | Random Forest risk score `R = P(attack) * 100`; physics expected power | Simulated |
| Diagnose | Isolation Forest anomaly flag (diagnostic); physics residual `rho` | Simulated |
| Decide | Table 1 rule set → label ALLOW / WATCH / DECEIVE / ISOLATE | Simulated (labels only) |
| Act | Ban IP, route to decoy, start countdown, alert operator | **Planned — not implemented** |
| Verify | Confirm containment, log outcome, retrain | **Planned — not implemented** |

## Decision rules (Table 1)

`decide()` implements these priority rules in
[`simulation/decisions.py`](../simulation/decisions.py):

| Priority | Label | Condition |
|---|---|---|
| 1 | ISOLATE | `R >= 90`, **or** unauthorised control command with `rho > 8%` |
| 2 | DECEIVE | `70 <= R < 90` |
| 3 | WATCH | `40 <= R < 70` |
| 4 | ALLOW | `R < 40` and `rho <= 8%` |

In the simulation, labels are assigned from the Random Forest score only. The
combined control-command + `rho > 8%` branch is **defined but never exercised**,
because the cyber and physics models are evaluated separately.

### Planned consequences of each label (NOT implemented)

- **ISOLATE** — ban the source IP, apply a strict rate limit, make endpoints
  read-only, alert the operator.
- **DECEIVE** — reroute the session to the decoy (`fake_honeypot`), log every
  click, alert the operator and start the 60 s countdown.
- **WATCH** — raise logging verbosity and re-score each request.

## Fail-safe design (planned)

DECEIVE sessions start a **60-second countdown** (a *design* value; real
deployments would set it by operator policy, e.g. 5–15 minutes). If no
acknowledgement arrives, the system automatically applies a read-only lockdown —
approximately 61 s from detection (design figure, **not measured**). `R >= 90` is
isolated immediately without a countdown. An operator can cancel and take over
with "Acknowledge & Mitigate".

No timer, dashboard or alerting code exists in this repository; the figure is a
design intent only.
