# 02 · Maintenance and technical assistance plan

The plan per contract has four parts: preventive tasks, corrective support,
software and configuration management, and reporting. Workload figures come
from [maintenance-plan.md](generated/maintenance-plan.md), computed from the
catalogue tasks and the installed base.

## Preventive

Tasks are defined per equipment type in [`data/catalogue.yaml`](../data/catalogue.yaml):
interval, duration, skill level and whether it can be done remotely.

| Principle | Why |
|---|---|
| Measure, record, compare with the last value | A track-circuit level 20 % lower than at commissioning tells more than "in range" |
| Remote first | Log review and checksum audits need no possession and no travel |
| Group tasks by possession, not by equipment | A night on site costs the same for one task or five |
| Condition-based where the data allow it | Point machines and track circuits trend well (see the companion project *Priori*); fans and capacitors are replaced by age |

Each task produces a record: value, instrument, technician, date. A preventive
visit that does not record values is not counted as done.

## Corrective

- Desk H24 with the severity and service levels of [01](01-service-concept.md).
- Guided troubleshooting for the frequent symptoms ([guides](generated/guides/)).
  The desk adds a guide when the same question has been answered three times on the phone.
- Spares: one pool per contract, sized with Poisson demand over the repair
  turnaround at 95 % fill rate ([tender costing](generated/tender-costing.md)
  shows the method). Spares sit where they cut restoration time the most: the
  QCD report shows that most S1 breaches are at sites more than 80 km from the base.
- Every removed unit goes to the repair centre with the ticket number, the
  symptom and the measurements. "Faulty" is not a symptom.

## Software and configuration

- The configuration database records, for each unit: type, hardware revision,
  software version, parameter checksum, serial, date. Upgrades update it in
  the same night ([04](04-software-upgrades.md)).
- Semester checksum audit from remote: a unit whose running configuration
  differs from the baseline is a ticket, and a security event until explained.

## Reporting

| Report | To | When |
|---|---|---|
| Ticket list and SLA | Customer maintenance manager | Monthly |
| QCD scorecard ([example](generated/qcd-report.md)) | Service management | Monthly |
| Problem reports and field feedback | Product engineering | When opened; reviewed monthly |
| Preventive plan completion | Customer | Quarterly |
