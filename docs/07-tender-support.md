# 07 · Maintenance strategy in tenders and offers

Support to the bid team: what the maintenance service of a new line costs,
and which assumptions decide it. Model in `presidio/maintplan.py: offer`,
example in [tender-costing.md](generated/tender-costing.md).

## Cost build-up

| Line | Driver |
|---|---|
| Preventive labour | Catalogue tasks × units × frequency |
| Corrective labour | Failures/year (units × 8760 / MTBF × field correction) × (swap + travel + dispatch) |
| Repairs, NFF tests, logistics | Failures/year × repair cost or spare cost, NFF share at test cost |
| Travel | Preventive campaigns and corrective visits × distance |
| H24 desk | Desk hours per ticket and remote preventive tasks, plus a share of the stand-by rota |
| Spare pool | Poisson stock for 95 % fill rate over the repair turnaround; purchase + 20 %/year carrying cost |

## The assumption that matters most

Pricing with catalogue MTBF assumes the field behaves like the prediction. Our
own installed base says it does not for two types: track circuits (×3.0) and
power supplies (×2.7). With those corrections the example offer goes from
€ 59 k to € 74 k per year (+25 %), almost all in the corrective lines.

The correction is applied only where the 90 % interval is entirely above 1.
For the other types the field data are compatible with the catalogue and
too few to replace it: using a point estimate of 1.8 from five failures would
price noise.

## Strategy choices to state in the offer

- **Who does L1**: customer staff trained by us (cheaper, needs [training](06-training-plan.md)
  and good guides) or our technicians on call (simpler, costs travel and stand-by).
- **Spare ownership**: our pool or the customer's. Their pool lowers our price, but
  restoration time then depends on stock we do not control: the restoration SLA must say so.
- **Remote access**: without remote log access the desk cannot work as described in
  [01](01-service-concept.md); the offer must make it a customer obligation, with the
  cybersecurity conditions the customer requires.
- **Upgrades**: included (a number of campaigns per year) or quoted case by case.
