# Reparo

**Technical assistance for signalling systems in service**: the H24 desk,
the analysis that turns "random" field failures into a root cause, the
night-by-night upgrade campaign that fixes it, and the warranty figures
(quality, cost, delivery) that show whether the service is working.

> Portfolio project. The installed base, its history and every figure are
> **simulated** (260 field units, nine months), placed on three real Swiss
> lines (Gotthard mountain line, Luzern – Stans, freight sidings at Root and
> Rotkreuz) so they can be shown on the real network map of
> [Protego](https://github.com/bbaldini/protego). Nothing here describes the
> real equipment, its suppliers or its operators; not affiliated with SBB or
> Zentralbahn. Prices,
> failure rates and measurement limits are illustrative. The point is the
> method: how a maintenance support engineer works from evidence.

![Desk](docs/img/desk.png)

## The case in the data

From late August, object controllers on the Luzern – Stans urban line and on two stations
of the Gotthard mountain line drop all their points for about 95 seconds and then recover by
themselves. Each event stops the trains. The tickets say "self-recovered, no
fault found". The events look random by date, site and hour.

`reparo/diagnose.py` measures, for each restart, the time since that unit's
previous power-up. It is always **49.710 days = 2³² ms**: a 32-bit millisecond
counter wrapping, introduced by firmware 2.7.2. From there:

| Step | Where |
|---|---|
| Evidence and 8D report for product engineering | [PR-001](docs/problem-reports/PR-001.md), [evidence](docs/generated/pr-001-evidence.md) |
| Prediction of each unit's next reset, planned restarts as workaround | console *Diagnostics* |
| Fix campaign: 48 units, 10 nights, ordered by predicted reset, compatibility-checked | [campaign plan](docs/generated/upgrade-campaign.md), console *Upgrade campaign* |
| Cost charged to the warranty, lessons in the release process | [QCD report](docs/generated/qcd-report.md), [04](docs/04-software-upgrades.md) |
| Maintainability requirements for the next product | [05](docs/05-field-feedback.md) |

The same data hide two more findings: track circuits and power supplies fail
about 3× more often than the catalogue predicts (statistically significant,
unlike the other types), and S1 restoration misses its target mostly at the far
end of the regional line.

![Diagnostics](docs/img/diag.png)

## What it does

| Console tab | What it does |
|---|---|
| **Desk** | Open queue with response and restoration clocks per severity (S1 15 min / 4 h, H24), recent tickets with warranty decision and cost |
| **Diagnostics** | Random or deterministic? Uptime at failure against common counter-overflow periods, site and hour-of-day spread, next predicted resets, repeat failures on the same position |
| **Guides** | Troubleshooting trees walked with the field technician (multimeter, clamp meter, oscilloscope, bond tester); the path is saved on the ticket |
| **Upgrade campaign** | Hardware/software compatibility matrix, possession-window scheduling, margin against predicted resets, pre/post checks, rollback by swap |
| **Warranty QCD** | Claim decision (warranty / chargeable / out of warranty), field vs predicted failure rate with 90 % confidence interval, spend vs provision, cost Pareto, SLA compliance, RMA turnaround |
| **Fleet & plan** | Configuration per site, preventive workload by skill, maintenance costing for a tender with catalogue vs field-observed rates |

## Run it

```bash
pip install -r requirements.txt
python -m reparo.server          # console on http://127.0.0.1:8830
```

Together with Protego: clone both side by side and start only the Protego
demo, it starts Reparo too and shows its stations, tickets and predicted
resets on the network map, with the digital twin on each.

```bash
git clone https://github.com/bbaldini/protego
git clone https://github.com/bbaldini/reparo
cd protego && python -m protego.demo
```

The simulation is seeded: every run shows the same history, "now" is
30 November 2026 22:00 UTC.

## Verify it

```bash
python -m pytest -q                # 26 tests: diagnostics, SLA clocks, guides, upgrade rules, warranty, spares
python tools/report.py             # regenerate docs/generated/ (CI fails if they are out of date)
```

The guides are checked as trees: every answer leads somewhere, every path
ends in an action, no loops, no unreachable steps.

## Documents

| | Document | Content |
|---|---|---|
| 01 | [Service concept](docs/01-service-concept.md) | L1/L2/L3, severity and service levels, H24 desk rules, interfaces |
| 02 | [Maintenance plan](docs/02-maintenance-plan.md) | preventive, corrective, configuration, reporting |
| 03 | [Warranty management](docs/03-warranty-management.md) | claim rules, QCD KPIs, current actions with owners |
| 04 | [Software upgrades](docs/04-software-upgrades.md) | applicability, night planning, on-site rules, release pilot |
| 05 | [Field feedback](docs/05-field-feedback.md) | feedback reports and maintainability requirements for design |
| 06 | [Training plan](docs/06-training-plan.md) | modules for customer maintainers, practical assessments |
| 07 | [Tender support](docs/07-tender-support.md) | maintenance cost build-up, the assumptions that decide it |
| — | [PR-001](docs/problem-reports/PR-001.md) | 8D of the 49.7-day watchdog reset |
| — | [Generated](docs/generated/) | QCD report, PR-001 evidence, campaign plan, preventive plan, tender costing, printable guides |

## Layout

```
reparo/   fleet.py (installed base) · sim.py (logs, tickets, RMA) · desk.py (severity, SLA)
            diagnose.py · guide.py · upgrade.py · warranty.py · maintplan.py · server.py
data/       equipment catalogue: reliability, preventive tasks, causes, firmware matrix
guides/     troubleshooting trees (YAML)
dashboard/  console (single HTML file, no external dependencies)
tools/      report.py (generated documents)
tests/      unit and fleet-level tests
```

Companion project: *Priori* (condition monitoring of the same kind of assets).

© 2026 Benedetta Baldini. All rights reserved.
