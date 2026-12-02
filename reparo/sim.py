"""Six months of field history for the installed base (deterministic, seeded).

Produces the three things a maintenance support desk actually works from:
the equipment event logs, the incident tickets and the RMA (repair return) records.

Hidden in the data is a firmware defect: object controllers on firmware 2.7.2
restart by watchdog exactly 2^32 ms (49.71 days) after power-up. Nothing in the
tickets says so; it has to be found by analysing the logs (see diagnose.py).
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .catalogue import DAY, HOUR, causes, types
from .fleet import CONTRACTS, NOW, UPGRADE_272, WINDOW_START, Unit, build, contract, ts

TICK_WRAP_S = 2 ** 32 / 1000.0          # the defect: 32-bit millisecond tick counter
BOOT_S = 95.0                           # OC restart time until points are back in control
PR001_WORKAROUND = ts("2026-10-26T02:00:00")   # planned restarts approved by the customers

# Observed field failure rate / catalogue prediction. The desk does not know
# these numbers: the warranty KPIs (warranty.py) have to estimate them.
FIELD_FACTOR = {"IXL": 1.1, "OC": 1.0, "AC": 0.9, "TC": 2.4, "PSU": 1.7, "NET": 0.8}

# Incidents still being worked on at NOW, so the desk has a live queue.
OPEN_AT_NOW = [  # (ci, hours before NOW, severity, cause)
    ("RN04-TC02", 2.6, "S1", "component"),
    ("M205-PSU01", 19.0, "S2", "component"),
    ("RN06-NET02", 5.5, "S3", "no_fault_found"),
]


@dataclass
class Dataset:
    sites: list[dict]
    units: list[Unit]
    events: list[dict]
    tickets: list[dict]
    rma: list[dict]
    now: float = NOW


def _night(rng: random.Random, day: float, start: str = "01:00") -> float:
    h, m = (int(x) for x in start.split(":"))
    return day + h * HOUR + m * 60 + rng.uniform(0.2, 2.2) * HOUR


def _pick(rng: random.Random, weights: dict) -> str:
    r, acc = rng.random() * sum(weights.values()), 0.0
    for k, w in weights.items():
        acc += w
        if r <= acc:
            return k
    return k


def _upgrade_nights(units: list[Unit]) -> dict[str, float]:
    """Night (03:00 UTC) on which each site got OC firmware 2.7.2."""
    nights = {}
    metro = [s for s, _, _ in contract("C2")["sites"]]
    for i, s in enumerate(metro):
        nights[s] = ts(UPGRADE_272["C2"] + "T00:00:00") + i * DAY
    for s in ("RN01", "RN02"):
        nights[s] = ts(UPGRADE_272[s] + "T00:00:00")
    return nights


def simulate(seed: int = 7) -> Dataset:
    rng = random.Random(seed)
    sites, units = build(seed)
    site_by = {s["code"]: s for s in sites}
    cat = types()
    events: list[dict] = []
    failures: list[dict] = []
    up_nights = _upgrade_nights(units)
    workaround_nights = {s: PR001_WORKAROUND + i * DAY for i, s in enumerate(sorted(up_nights))}

    def ev(t, u, code, text, **kw):
        events.append(dict(t=t, ci=u.ci, site=u.site, kind=u.kind, code=code, text=text, **kw))

    for u in units:
        for b in u.boots:
            ev(b, u, "BOOT", f"power-up, sw {u.sw}", sw=u.sw, reason="commissioning/restart")
        sched: list[tuple[float, str]] = []
        rate = FIELD_FACTOR[u.kind] / (cat[u.kind]["mtbf_h"] * HOUR)
        t = WINDOW_START
        while True:
            t += rng.expovariate(rate)
            if t >= NOW:
                break
            sched.append((t, "fail"))
        t = WINDOW_START
        while u.kind in ("OC", "IXL"):
            t += rng.expovariate(1 / (260 * DAY))
            if t >= NOW:
                break
            sched.append((t, "restart"))
        if u.kind == "OC" and u.site in up_nights:
            sched.append((_night(rng, up_nights[u.site]), "upgrade"))
            sched.append((_night(rng, workaround_nights[u.site]), "workaround"))
        sched.sort()

        last_boot = u.boots[-1]

        def wdg_until(limit: float) -> None:
            nonlocal last_boot
            while u.sw == "2.7.2" and last_boot + TICK_WRAP_S < min(limit, NOW):
                tr = last_boot + TICK_WRAP_S + rng.uniform(0.0, 0.4)
                ev(tr, u, "WDG_RESET", "watchdog expired in main loop, restarting", sw=u.sw)
                ev(tr + 1.5, u, "ALARM", "loss of control of all connected field objects")
                failures.append(dict(t=tr, unit=u, wdg=True))
                last_boot = tr + BOOT_S
                ev(last_boot, u, "BOOT", f"power-up, sw {u.sw}", sw=u.sw, reason="watchdog")

        for t, what in sched:
            wdg_until(t)
            if what == "upgrade":
                ev(t, u, "UPGRADE", f"firmware {u.sw} -> 2.7.2", sw_from=u.sw, sw_to="2.7.2")
                u.sw = "2.7.2"
                last_boot = t + 300
                ev(last_boot, u, "BOOT", "power-up, sw 2.7.2", sw="2.7.2", reason="upgrade")
            elif what == "workaround":
                if t < NOW and u.sw == "2.7.2":
                    last_boot = t
                    ev(t, u, "BOOT", "power-up, sw 2.7.2", sw="2.7.2", reason="planned restart (PR-001 workaround)")
            elif what == "restart":
                last_boot = t
                ev(t, u, "BOOT", f"power-up, sw {u.sw}", sw=u.sw, reason="maintenance power cycle")
            else:
                ev(t, u, "FAULT", f"{cat[u.kind]['name']}: hardware fault reported by self-test")
                failures.append(dict(t=t, unit=u, wdg=False))
                if u.kind in ("OC", "IXL"):
                    last_boot = t + 2.5 * HOUR       # replacement unit powered up after the swap
                    ev(last_boot, u, "BOOT", f"power-up, sw {u.sw}", sw=u.sw, reason="unit replaced")
        wdg_until(NOW)

    by_ci = {u.ci: u for u in units}
    for ci, h, sev, cause in OPEN_AT_NOW:
        u = by_ci[ci]
        ev(NOW - h * HOUR, u, "FAULT", f"{cat[u.kind]['name']}: hardware fault reported by self-test")
        failures.append(dict(t=NOW - h * HOUR, unit=u, wdg=False, sev=sev, cause=cause))

    # background noise a real log always has
    for u in units:
        if u.kind in ("NET", "OC", "IXL"):
            for _ in range(rng.randint(0, 6)):
                t = rng.uniform(WINDOW_START, NOW)
                ev(t, u, "LINK", "redundant link switchover (ring)", )
    events.sort(key=lambda e: e["t"])

    tickets, rma = _tickets(rng, failures, site_by)
    tickets += _requests(rng, sites)
    tickets.sort(key=lambda k: k["opened"])
    for i, k in enumerate(tickets, 1):
        k["id"] = f"T-{i:04d}"
    for r in rma:
        r["ticket"] = r.pop("_t")["id"]
    return Dataset(sites, units, events, tickets, rma)


SYMPTOM = {
    "IXL": "Interlocking running on two channels: one processing module out of service",
    "OC": "Point / signal out of control at the signaller's workstation",
    "AC": "Axle counter section disturbed (shows occupied)",
    "TC": "Track circuit shows occupied with no train (false occupancy)",
    "PSU": "Power supply alarm: one of the redundant 24 V supplies failed",
    "NET": "Network ring open: switch not responding",
}

SLA_RESPONSE_MIN = {"S1": 15, "S2": 60, "S3": 240, "S4": 1440}


def _tickets(rng: random.Random, failures: list[dict], site_by: dict) -> tuple[list[dict], list[dict]]:
    cat, cs = types(), causes()
    tickets, rma = [], []
    for f in sorted(failures, key=lambda x: x["t"]):
        u, t0 = f["unit"], f["t"]
        km = site_by[u.site]["km"]
        c = contract(u.contract)
        hour = (t0 % DAY) / HOUR
        night = hour < 6 or hour >= 22
        if f["wdg"]:
            sev = "S1"
            resp = rng.lognormvariate(math.log(5), 0.5) * (1.4 if night else 1.0)
            k = dict(opened=t0 + 60, site=u.site, ci=u.ci, kind=u.kind, contract=u.contract, severity=sev,
                     symptom="Points out of control at the signaller's workstation, recovered by themselves after ~1.5 min",
                     responded=t0 + 60 + resp * 60, restored=t0 + BOOT_S, field=False, field_hours=0.0, km=km,
                     part=None, cause=None, tier="L2", remote_fix=False, sw=u.sw)
            tickets.append(k)
            continue
        cause = f.get("cause") or _pick(rng, {n: v["share"] for n, v in cs.items()})
        sev = f.get("sev") or _pick(rng, cat[u.kind]["severity"])
        resp_med = {"S1": 5, "S2": 20, "S3": 70}[sev]
        resp = rng.lognormvariate(math.log(resp_med), 0.6) * (1.5 if night else 1.0)
        dispatch = rng.uniform(0.3, 0.8) + (1.0 if night else 0.0)
        travel = km / rng.uniform(45, 65)
        work = cat[u.kind]["swap_h"] * rng.uniform(0.8, 1.6)
        remote_fix = cause == "no_fault_found" and rng.random() < 0.35
        if remote_fix:     # cleared remotely with the troubleshooting guide (reset, re-tuning)
            restore_h = rng.uniform(0.3, 1.5)
            field_h, part = 0.0, None
        else:
            restore_h = dispatch + travel + work
            if sev == "S2":                          # redundancy covers: next possession window
                restore_h += rng.uniform(4, 20)
            if sev == "S3":
                restore_h += rng.uniform(8, 70)      # planned visit
            field_h = 2 * travel + work + 0.5
            part = u.kind
        k = dict(opened=t0 + rng.uniform(1, 6) * 60, site=u.site, ci=u.ci, kind=u.kind, contract=u.contract,
                 severity=sev, symptom=SYMPTOM[u.kind], responded=None, restored=None, field=not remote_fix,
                 field_hours=round(field_h, 2), km=km, part=part, cause=cause,
                 tier="L3" if rng.random() < 0.06 else "L2", remote_fix=remote_fix, sw=u.sw)
        k["responded"] = k["opened"] + resp * 60
        k["restored"] = k["opened"] + restore_h * HOUR
        tickets.append(k)
        if part:
            tat = rng.lognormvariate(math.log(16), 0.35) * DAY
            finding = "no fault found" if cause == "no_fault_found" else f"confirmed: {cause.replace('_', ' ')}"
            rma.append(dict(_t=k, kind=u.kind, ci=u.ci, shipped=k["restored"] + 2 * DAY,
                            returned=k["restored"] + 2 * DAY + tat, finding=finding,
                            repaired=cat[u.kind]["repair_cost"] > 0))
    # anything not finished by NOW is still open
    for k in tickets:
        if k["responded"] and k["responded"] > NOW:
            k["responded"] = None
        if k["restored"] and k["restored"] > NOW:
            k["restored"] = None
    for r in rma:
        if r["returned"] > NOW:
            r["returned"] = None
            r["finding"] = None
        if r["shipped"] > NOW:
            r["shipped"] = None
    # PR-001 linkage: the desk opened the problem report on 2026-09-15
    pr_open = ts("2026-09-15T09:00:00")
    for k in tickets:
        if k["symptom"].startswith("Points out of control") and k["sw"] == "2.7.2":
            k["cause"] = "firmware_defect" if k["opened"] >= pr_open else "under_investigation_then_PR-001"
            k["pr"] = "PR-001"
            k["tier"] = "L3" if k["opened"] >= pr_open else "L2"
    return tickets, rma


def _requests(rng: random.Random, sites: list[dict]) -> list[dict]:
    asks = [
        ("S4", "Request for a refresher training session for night-shift maintainers"),
        ("S4", "Request for current revision of the maintenance manual and wiring diagrams"),
        ("S3", "Question on axle counter reset procedure after track works"),
        ("S3", "Event log export needed for an incident investigation by the operator"),
        ("S4", "Quotation request for additional spare object controllers"),
        ("S3", "Intermittent 'fan speed low' warning on interlocking rack"),
    ]
    out = []
    t = WINDOW_START
    while True:
        t += rng.expovariate(1 / (6 * DAY))
        if t >= NOW:
            break
        if not 7 <= (t % DAY) / HOUR <= 18:
            continue
        sev, text = rng.choice(asks)
        s = rng.choice(sites)
        resp = rng.uniform(10, 200) * 60
        out.append(dict(opened=t, site=s["code"], ci=None, kind=None, contract=s["contract"], severity=sev,
                        symptom=text, responded=t + resp if t + resp < NOW else None,
                        restored=t + rng.uniform(4, 96) * HOUR if t + 96 * HOUR < NOW else None,
                        field=False, field_hours=0.0, km=s["km"], part=None, cause="request",
                        tier="L2", remote_fix=True, sw=None))
    return out
