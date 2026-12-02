"""H24 technical assistance desk: severity model, SLA clocks and queue."""
from __future__ import annotations

from statistics import median

from .catalogue import HOUR

# Severity definitions agreed in the maintenance contract (see docs/01-service-concept.md).
SEVERITY = {
    "S1": dict(name="Service-affecting", meaning="Train movements stopped or running under degraded-mode "
               "procedures (points/section out of control, false occupancy).",
               response_min=15, restore_h=4, hours="H24"),
    "S2": dict(name="Redundancy lost", meaning="No impact on traffic yet, but a single further failure "
               "would cause one (one IXL channel, one PSU, ring open).",
               response_min=60, restore_h=24, hours="H24"),
    "S3": dict(name="Minor", meaning="No operational impact; diagnostic warning or cosmetic defect.",
               response_min=240, restore_h=120, hours="business days"),
    "S4": dict(name="Request", meaning="Information, documentation, training or quotation request.",
               response_min=1440, restore_h=240, hours="business days"),
}


def clocks(k: dict, now: float) -> dict:
    """Elapsed and remaining time against the response and restoration targets."""
    s = SEVERITY[k["severity"]]
    r_due = k["opened"] + s["response_min"] * 60
    f_due = k["opened"] + s["restore_h"] * HOUR
    resp_at = k["responded"] if k["responded"] is not None else None
    rest_at = k["restored"] if k["restored"] is not None else None
    return dict(
        response_due=r_due, restore_due=f_due,
        response_met=None if resp_at is None and now < r_due else (resp_at is not None and resp_at <= r_due),
        restore_met=None if rest_at is None and now < f_due else (rest_at is not None and rest_at <= f_due),
        response_left_min=None if resp_at is not None else (r_due - now) / 60,
        restore_left_h=None if rest_at is not None else (f_due - now) / HOUR,
    )


def queue(tickets: list[dict], now: float) -> list[dict]:
    """Open tickets, most urgent first (least restoration time left)."""
    out = []
    for k in tickets:
        if k["restored"] is None:
            out.append({**k, **clocks(k, now)})
    return sorted(out, key=lambda k: (k["restore_left_h"] if k["restore_left_h"] is not None else 1e9))


def compliance(tickets: list[dict], now: float, since: float | None = None) -> dict:
    """Share of tickets meeting response and restoration targets, per severity."""
    res = {}
    for sev in SEVERITY:
        ks = [k for k in tickets if k["severity"] == sev and (since is None or k["opened"] >= since)]
        cl = [clocks(k, now) for k in ks]
        resp = [c["response_met"] for c in cl if c["response_met"] is not None]
        rest = [c["restore_met"] for c in cl if c["restore_met"] is not None]
        rt = [(k["responded"] - k["opened"]) / 60 for k in ks if k["responded"] is not None]
        res[sev] = dict(
            n=len(ks),
            response=sum(resp) / len(resp) if resp else None,
            restore=sum(rest) / len(rest) if rest else None,
            response_median_min=median(rt) if rt else None,
            breaches=[k["id"] for k, c in zip(ks, cl) if c["response_met"] is False or c["restore_met"] is False],
        )
    return res
