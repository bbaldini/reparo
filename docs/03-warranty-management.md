# 03 · Warranty work package

The warranty work package owner answers for three things on each project:
**quality** (the equipment fails no more than promised), **cost** (warranty
spend stays inside the provision) and **delivery** (contractual service levels
and repair turnaround are met). Current figures: [QCD report](generated/qcd-report.md).

## Claim decision

Every corrective ticket gets one of three buckets (`presidio/warranty.py: decide`):

| Bucket | When |
|---|---|
| **warranty** | In the warranty period and caused by component, manufacturing, design or software defect; installation defects when the supplier installed; no fault found (the supplier bears the cost of proving it) |
| **chargeable** | Excluded causes: overvoltage from lightning or traction faults, damage by third-party track works, vandalism; installation defects when the customer's contractor installed |
| **maintenance** | Warranty period over: covered by the maintenance fee, or quoted, depending on the contract |

The cause is assigned after the repair-centre finding, not at the phone call.
A chargeable decision must be backed by evidence the customer can check (photo
of the burnt input stage, track-works permit for that night, ...).

## KPIs and targets

| Area | KPI | Target | Why this one |
|---|---|---|---|
| Q | Field failure rate / predicted, per type, 90 % CI | interval not above 1 | Separates a real reliability problem from bad luck |
| Q | No-fault-found share of returned units | ≤ 15 % | High NFF = wrong diagnosis in the field, or an intermittent fault nobody has found |
| Q | Repeat failures on the same position within 60 days | tracked | Repeat after a swap = the cause is around the unit, not in it |
| C | Warranty spend / provision, pro rata | ≤ 1.0 | Provision is set at contract signature; spend above it hits the project margin |
| C | Recoverable cost (excluded causes) | invoiced | Unbilled exclusions are a silent cost |
| D | S1 / S2 restoration within target | ≥ 95 % | Contractual, often with penalties |
| D | RMA turnaround, median | ≤ 20 days | Drives the spare pool size |

## Current actions (from the report of 30 November 2026)

| # | Finding | Action | Owner | Due |
|---|---|---|---|---|
| 1 | Track circuits fail 3.0× the prediction (CI 1.9–4.6); 7 of 16 at RN03 and RN04 | Field feedback FF-002 with repair findings; check whether the ballast-resistance assumption of the regional line holds ([05](05-field-feedback.md)) | Technical support | 2026-12-18 |
| 2 | 24 V supplies fail 2.7× the prediction (CI 1.5–4.3) | Field feedback FF-003: ask the repair centre for component-level findings (electrolytic capacitors suspected) and correlate with cabinet temperature | Technical support + product engineering | 2026-12-18 |
| 3 | S1 restoration 94.2 %, below 95 %; half of the breaches > 80 km from the base | Move one TC and one OC spare to RN06 (Campodolce); re-measure in Q1 | Service manager | 2027-01-15 |
| 4 | S2 response 88 % within 1 h (2 of 17 late) | Review T-0081 and T-0139: check how S2 alarms reach the on-call engineer at night | Technical support | 2026-12-10 |
| 5 | PR-001 retrofit committed (€ 8.4 k) | Charge to C1/C2 provisions as design defect; report it to the product line as cost of non-quality | WP owner | 2026-12-31 |
| 6 | € 10.2 k of excluded-cause costs | Invoice with evidence pack | WP owner + contract manager | 2026-12-20 |
