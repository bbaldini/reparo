# 05 · Field feedback and maintainability requirements

The support team sees how the product behaves after commissioning. This
document turns that into input for product engineering in two forms: field
feedback on products in service, and maintainability requirements for products
being designed.

## Field feedback reports

| ID | Product | Observation (data) | Request |
|---|---|---|---|
| PR-001 | OC firmware 2.7.2 | 79 watchdog restarts at 49.7 days of uptime ([8D](problem-reports/PR-001.md)) | Fixed in 2.7.3; long-duration test in release plan |
| FF-002 | Track circuit | 16 failures in 9 months where 5.3 were expected (ratio 3.0, CI 1.9–4.6); 7 at RN03/RN04 | Repair-centre findings by component; check the ballast-resistance assumption used for section lengths on the regional line |
| FF-003 | 24 V power supply | 12 failures where 4.5 were expected (ratio 2.7, CI 1.5–4.3) | Component-level findings; cabinet temperature logging at two sites for one summer |
| FF-004 | Track circuit | Rx level check needs the cabinet open and a scope on rear terminals | Front test points (see MR-03) |
| FF-005 | Object controller | Event log does not record the cause of a restart (watchdog vs power vs command) | Restart cause in the log (MR-01) |

FF-005 would have saved weeks on PR-001: the first restarts looked like power dips.

## Maintainability requirements for the next generation

Written as requirements so they can enter the product's requirement baseline and be verified.

| ID | Requirement | Verification | Origin |
|---|---|---|---|
| MR-01 | The unit shall log the cause of every restart (power-on, watchdog with task id, commanded, exception) with a timestamp and the uptime at restart. | Test | PR-001, FF-005 |
| MR-02 | The unit shall expose software version, hardware revision and parameter checksum over the maintenance network. | Test | Upgrade campaigns, checksum audits |
| MR-03 | Analogue measurement points needed by the preventive plan shall be accessible from the front without disconnecting any cable. | Inspection | FF-004 |
| MR-04 | A board shall be replaceable by L1 staff in ≤ 15 minutes with no tool other than a screwdriver, and the replacement shall take its parameters from the rack, not from a laptop. | Demonstration | Restoration time on far sites |
| MR-05 | Software shall be installable on the spare in the depot, so that the field action is a swap. | Demonstration | Rollback by swap ([04](04-software-upgrades.md)) |
| MR-06 | All time arithmetic on free-running counters shall be wrap-safe; the release test shall include counter presets near every wrap point. | Analysis + test | PR-001 |
| MR-07 | The power supply shall report output voltage, ripple and internal temperature, not only a fail contact. | Test | FF-003 |

## How feedback is handled

1. The desk or the QCD report shows a pattern (a type above prediction, an NFF
   cluster, a repeat position).
2. Technical support writes the feedback with data: counts, intervals,
   repair findings, sites, versions. An opinion without data is not sent.
3. Product engineering answers with a decision: fix, design change, no action
   with reason. Open items are reviewed monthly.
