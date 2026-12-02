"""Warranty work package: claim decisions, cost and QCD (quality, cost, delivery) KPIs."""
from __future__ import annotations

import math
from collections import defaultdict
from datetime import datetime, timezone
from statistics import NormalDist, median

from .catalogue import DAY, HOUR, causes, costs, types
from .desk import compliance
from .fleet import CONTRACTS, WINDOW_START, contract, ts

TARGETS = dict(field_vs_predicted=1.0, nff_rate=0.15, s1_restore=0.95, s2_restore=0.95,
               rma_tat_days=20, spend_vs_provision=1.0)
DESK_H = {"S1": 1.0, "S2": 1.0, "S3": 0.5, "S4": 0.5}
NFF_TEST_EUR = 120


def warranty_end(c: dict) -> float:
    d = datetime.fromisoformat(c["commissioned"])
    m = d.month - 1 + c["warranty_months"]
    return datetime(d.year + m // 12, m % 12 + 1, d.day, tzinfo=timezone.utc).timestamp()


def decide(k: dict) -> tuple[str, str]:
    """(bucket, reason) for a corrective ticket. Buckets: warranty / chargeable / maintenance."""
    c = contract(k["contract"])
    if k["opened"] >= warranty_end(c):
        return "maintenance", f"warranty ended {datetime.fromtimestamp(warranty_end(c), timezone.utc):%Y-%m-%d}"
    cause = k["cause"]
    if k.get("pr"):
        return "warranty", "design defect (PR-001)"
    rule = causes()[cause]["warranty"]
    if rule == "covered":
        return "warranty", cause.replace("_", " ")
    if rule == "covered_if_installed_by_supplier":
        if c["installed_by"] == "supplier":
            return "warranty", "installation by supplier"
        return "chargeable", f"installed by {c['installed_by']}"
    return "chargeable", f"excluded cause: {cause.replace('_', ' ')}"


def cost(k: dict) -> dict:
    cc, cat = costs(), types()
    labour = k["field_hours"] * cc["technician_eur_h"]
    desk = (0.75 if k.get("pr") else DESK_H[k["severity"]]) * cc["desk_eur_h"]
    travel = 2 * k["km"] * cc["travel_eur_km"] if k["field"] else 0.0
    part = logistics = 0.0
    if k["part"]:
        t = cat[k["kind"]]
        part = NFF_TEST_EUR if k["cause"] == "no_fault_found" else (t["repair_cost"] or t["spare_cost"])
        logistics = cc["logistics_eur"]
    tot = labour + desk + travel + part + logistics
    return dict(labour=labour, desk=desk, travel=travel, part=part, logistics=logistics, total=tot)


def claims(tickets: list[dict]) -> list[dict]:
    out = []
    for k in tickets:
        if k["cause"] in (None, "request"):
            continue
        bucket, why = decide(k)
        out.append({**k, "bucket": bucket, "why": why, "cost": cost(k)})
    return out


def _chi2(p: float, dof: float) -> float:
    """Chi-square quantile (Wilson–Hilferty), good to ~1 % for dof >= 2."""
    z = NormalDist().inv_cdf(p)
    return dof * (1 - 2 / (9 * dof) + z * math.sqrt(2 / (9 * dof))) ** 3


def rate_ratio(n: int, unit_hours: float, mtbf_h: float, conf: float = 0.90) -> dict:
    """Observed / predicted failure rate with a two-sided confidence interval."""
    pred = unit_hours / mtbf_h
    a = (1 - conf) / 2
    lo = _chi2(a, 2 * n) / 2 if n > 0 else 0.0
    hi = _chi2(1 - a, 2 * n + 2) / 2
    return dict(n=n, expected=pred, ratio=n / pred, lo=lo / pred, hi=hi / pred,
                mtbf_obs_h=unit_hours / n if n else None)


def qcd(ds) -> dict:
    now = ds.now
    cl = claims(ds.tickets)
    hw = [c for c in cl if not c.get("pr")]
    cat = types()
    hours = (now - WINDOW_START) / HOUR
    count = defaultdict(int)
    for u in ds.units:
        count[u.kind] += 1
    # ---- Quality
    quality = {}
    for kind, t in cat.items():
        n = sum(1 for c in hw if c["kind"] == kind)
        r = rate_ratio(n, count[kind] * hours, t["mtbf_h"])
        r["flag"] = "worse" if r["lo"] > 1 else ("better" if r["hi"] < 1 else "in line")
        quality[kind] = r
    returned = [r for r in ds.rma if r["finding"]]
    nff = sum(1 for r in returned if r["finding"] == "no fault found")
    # ---- Cost
    frac = (now - WINDOW_START) / (365 * DAY)
    spend = {}
    for c in CONTRACTS:
        mine = [x for x in cl if x["contract"] == c["id"]]
        w = sum(x["cost"]["total"] for x in mine if x["bucket"] == "warranty")
        spend[c["id"]] = dict(name=c["name"], warranty_eur=w, provision_eur=c["provision_eur"] * frac,
                              ratio=w / (c["provision_eur"] * frac),
                              chargeable_eur=sum(x["cost"]["total"] for x in mine if x["bucket"] == "chargeable"),
                              maintenance_eur=sum(x["cost"]["total"] for x in mine if x["bucket"] == "maintenance"),
                              warranty_end=warranty_end(c))
    pareto = defaultdict(float)
    for x in cl:
        if x["bucket"] == "warranty":
            key = "OC · firmware defect PR-001" if x.get("pr") else f"{x['kind']} · {x['cause'].replace('_', ' ')}"
            pareto[key] += x["cost"]["total"]
    pareto = sorted(pareto.items(), key=lambda kv: -kv[1])
    # ---- Delivery
    sla = compliance(ds.tickets, now)
    tat = [(r["returned"] - r["shipped"]) / DAY for r in ds.rma if r["returned"] and r["shipped"]]
    open_rma = [r for r in ds.rma if not r["returned"]]
    ftf = [k for k in hw if k["field"]]
    tot_w = sum(s["warranty_eur"] for s in spend.values())
    tot_p = sum(s["provision_eur"] for s in spend.values())
    kpis = [
        dict(area="Q", kpi="Units with field failure rate significantly above prediction",
             value=sum(1 for q in quality.values() if q["flag"] == "worse"), target=0, unit="types",
             ok=all(q["flag"] != "worse" for q in quality.values())),
        dict(area="Q", kpi="No-fault-found rate on returned units", value=nff / len(returned) if returned else 0,
             target=TARGETS["nff_rate"], unit="%", ok=(nff / len(returned) if returned else 0) <= TARGETS["nff_rate"]),
        dict(area="C", kpi="Warranty spend / provision (pro rata)", value=tot_w / tot_p, target=1.0, unit="ratio",
             ok=tot_w <= tot_p),
        dict(area="C", kpi="Cost recoverable from customers (excluded causes)",
             value=sum(s["chargeable_eur"] for s in spend.values()), target=None, unit="EUR", ok=True),
        dict(area="D", kpi="S1 restored within 4 h", value=sla["S1"]["restore"], target=TARGETS["s1_restore"],
             unit="%", ok=(sla["S1"]["restore"] or 0) >= TARGETS["s1_restore"]),
        dict(area="D", kpi="S2 restored within 24 h", value=sla["S2"]["restore"], target=TARGETS["s2_restore"],
             unit="%", ok=(sla["S2"]["restore"] or 0) >= TARGETS["s2_restore"]),
        dict(area="D", kpi="RMA turnaround, median", value=median(tat) if tat else None,
             target=TARGETS["rma_tat_days"], unit="days", ok=(median(tat) if tat else 0) <= TARGETS["rma_tat_days"]),
    ]
    return dict(window_start=WINDOW_START, now=now, quality=quality, nff=dict(returned=len(returned), nff=nff),
                spend=spend, pareto=pareto, sla=sla, rma_tat_median=median(tat) if tat else None,
                rma_open=len(open_rma), field_interventions=len(ftf), claims=cl, kpis=kpis,
                warranty_total=tot_w, provision_total=tot_p)


def field_factors(q: dict) -> dict[str, float]:
    """Correction to apply to catalogue MTBF when pricing: only where the evidence is significant."""
    return {k: (v["ratio"] if v["flag"] == "worse" else 1.0) for k, v in q["quality"].items()}
