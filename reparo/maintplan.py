"""Maintenance and technical assistance plan, and maintenance costing for tenders.

- plan(): preventive workload per contract and skill, from the catalogue tasks.
- spares(): spare-pool size per type, Poisson demand over the repair turnaround.
- offer(): yearly cost of a maintenance service for a fleet that does not exist yet.
"""
from __future__ import annotations

import math
from collections import defaultdict

from .catalogue import types

HOURS_YEAR = 8760.0
FTE_HOURS = 1650.0           # productive hours per person and year


def plan(units) -> dict:
    cat = types()
    rows = defaultdict(lambda: defaultdict(float))
    tasks = []
    count = defaultdict(lambda: defaultdict(int))
    for u in units:
        count[u.contract][u.kind] += 1
    for cid, kinds in sorted(count.items()):
        for kind, n in sorted(kinds.items()):
            for t in cat[kind].get("preventive", []):
                per_year = 12 / t["every_months"]
                h = n * per_year * t["hours"]
                rows[cid][t["skill"]] += h
                tasks.append(dict(contract=cid, kind=kind, units=n, task=t["task"], every_months=t["every_months"],
                                  hours=t["hours"], skill=t["skill"], remote=t.get("remote", False),
                                  hours_year=h))
    return dict(tasks=tasks, by_contract={c: dict(v) for c, v in rows.items()})


def poisson_stock(mean: float, fill: float) -> int:
    """Smallest stock s with P(demand <= s) >= fill, demand ~ Poisson(mean)."""
    s, p, term = 0, math.exp(-mean), math.exp(-mean)
    while p < fill:
        s += 1
        term *= mean / s
        p += term
    return s


def spares(counts: dict[str, int], tat_days: float = 20, fill: float = 0.95, field_factor: dict | None = None) -> list[dict]:
    cat = types()
    out = []
    for kind, n in counts.items():
        if not n:
            continue
        ff = (field_factor or {}).get(kind, 1.0)
        rate_y = n * HOURS_YEAR / cat[kind]["mtbf_h"] * ff
        demand = rate_y * tat_days / 365
        s = poisson_stock(demand, fill)
        out.append(dict(kind=kind, units=n, failures_year=rate_y, demand_in_tat=demand, stock=s,
                        stock_eur=s * cat[kind]["spare_cost"]))
    return out


def offer(fleet: dict, years: int = 5, rates: dict | None = None) -> dict:
    """Maintenance service cost for a tender. `fleet` = {kind: count, ...} plus 'sites' and 'km_avg'."""
    from .catalogue import costs
    cat, cc = types(), costs()
    rates = rates or {}
    sites, km = fleet.get("sites", 1), fleet.get("km_avg", 40)
    counts = {k: v for k, v in fleet.items() if k in cat}
    prev_h = sum(n * 12 / t["every_months"] * t["hours"] for k, n in counts.items() for t in cat[k]["preventive"]
                 if not t.get("remote"))
    desk_prev_h = sum(n * 12 / t["every_months"] * t["hours"] for k, n in counts.items() for t in cat[k]["preventive"]
                      if t.get("remote"))
    ff = rates.get("field_factor", {})
    corr = {k: n * HOURS_YEAR / cat[k]["mtbf_h"] * ff.get(k, 1.0) for k, n in counts.items()}
    corr_n = sum(corr.values())
    corr_h = sum(c * (cat[k]["swap_h"] * 1.3 + 2 * km / 55 + 0.5) for k, c in corr.items())
    parts = sum(c * ((1 - cat[k]["nff_share"]) * (cat[k]["repair_cost"] or cat[k]["spare_cost"]) + cat[k]["nff_share"] * 120
                     + cc["logistics_eur"]) for k, c in corr.items())
    travel_prev = sites * 4 * 2 * km * cc["travel_eur_km"]          # ~4 preventive campaigns per site and year
    travel_corr = corr_n * 2 * km * cc["travel_eur_km"]
    # H24 desk: one engineer on call at any time, shared with other contracts. This contract pays
    # its share by expected desk hours, plus a fixed stand-by share.
    desk_h = corr_n * 1.0 + desk_prev_h + rates.get("requests_year", 30) * 0.5
    standby_share = rates.get("standby_share", 0.10)
    standby_eur = standby_share * HOURS_YEAR * 12.0      # 12 EUR/h stand-by allowance
    sp = spares(counts, field_factor=ff)
    pool = sum(s["stock_eur"] for s in sp)
    lines = [
        ("Preventive maintenance labour", prev_h * cc["technician_eur_h"]),
        ("Corrective interventions labour", corr_h * cc["technician_eur_h"]),
        ("Travel", travel_prev + travel_corr),
        ("Repairs, NFF tests and logistics", parts),
        ("H24 desk hours", desk_h * cc["desk_eur_h"]),
        ("H24 stand-by allowance (share)", standby_eur),
        ("Spare pool, yearly carrying cost (20 %)", pool * 0.20),
    ]
    year = sum(v for _, v in lines)
    return dict(years=years, counts=counts, preventive_h=prev_h, corrective_n=corr_n, corrective_h=corr_h,
                desk_h=desk_h, spares=sp, pool_eur=pool, lines=lines, year_eur=year,
                fte_field=(prev_h + corr_h) / FTE_HOURS, total_eur=year * years + pool)
