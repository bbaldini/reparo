# 01 · Service concept: maintenance technical assistance

## Scope

Technical support to the maintenance of signalling systems in service at
customer sites: interlocking racks, object controllers, axle counters, track
circuits, power supplies and the signalling network. The customer's own
maintainers do first-line work. The supplier provides the H24 remote desk,
field specialists, repairs, software upgrades and the warranty.

## Support levels

| Level | Who | Does | Hands over when |
|---|---|---|---|
| L1 | Customer maintainers on site | Visual checks, board swap with a known spare, procedure-based resets, measurements guided by the desk | The guide ends in "field (specialist)" or "escalate", or the fault is not in a guide |
| L2 | Supplier H24 desk (remote) + field specialists | Log analysis, guided troubleshooting, diagnosis, dispatch, upgrade campaigns, RMA, warranty decision | Measurements are in range and the fault persists, or the behaviour is not documented |
| L3 | Product / application engineering | Root cause of unknown behaviour, software fixes, design changes | — |

The desk owns the ticket from opening to closure, including the time it spends
at L3. Product engineering gets a problem report with evidence (logs,
measurements, configuration, photos), never a forwarded phone call.

## Severity and service levels

| Sev | Meaning | Response | Restoration | Hours |
|---|---|---:|---:|---|
| S1 | Train movements stopped or under degraded-mode procedures | 15 min | 4 h | H24 |
| S2 | Redundancy lost: one more failure would stop traffic | 1 h | 24 h | H24 |
| S3 | No operational impact | 4 h | 5 days | business days |
| S4 | Information, documentation, training, quotation | 1 day | 10 days | business days |

*Restoration* is the return to normal operation, possibly with a workaround.
The ticket is *closed* only after the root cause is known and the removed unit
has a repair-centre finding.

Severity is set by the operational effect, not by the equipment: an object
controller fault is S1 when it leaves points without detection, S2 when the
redundant path is still controlling them.

## H24 desk

- One engineer on call outside office hours, one back-up, both able to reach
  the event logs of every site through the maintenance network.
- The on-call engineer starts with the event log, not with the phone: what
  changed, what failed first, is it already known (PR list, previous tickets
  on the same position)?
- Remote actions that change the state of the safety system (resets, releases)
  are never done by the desk. The desk advises; the operator's authorised staff
  act under their own rules.
- Every call ends with a written next step in the ticket, an owner and a time.

## Interfaces

| With | About |
|---|---|
| Customer maintenance teams | Tickets, guided troubleshooting, training, preventive plan |
| Customer infrastructure manager | Possessions for field work and upgrades, safety rules, incident reports |
| Product and application engineering | Problem reports, field feedback, maintainability requirements |
| Repair centre / supply chain | RMA, repair turnaround, spare pool levels |
| Installation | Defects traced to installation, as-built drawings |
| Service bid team | Maintenance strategy and cost in tenders (see [07](07-tender-support.md)) |

## Tools in this repository

| Need | Module |
|---|---|
| Queue with live SLA clocks | `presidio/desk.py`, console tab *Desk* |
| "Is this random or deterministic?" | `presidio/diagnose.py`, tab *Diagnostics* |
| Guided troubleshooting | `guides/*.yaml`, `presidio/guide.py`, tab *Guides* |
| Upgrade campaign | `presidio/upgrade.py`, tab *Upgrade campaign* |
| Warranty and QCD KPIs | `presidio/warranty.py`, tab *Warranty QCD* |
| Preventive plan, spares, tender costing | `presidio/maintplan.py`, tab *Fleet & plan* |
