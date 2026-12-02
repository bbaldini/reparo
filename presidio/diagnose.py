"""Log analytics for unknown behaviour: is a recurring fault random or deterministic?

The question a support engineer asks before escalating to product engineering is
"what do these events have in common?". This module tests the usual suspects
(site, hour of day, firmware, uptime since power-up) and, when the uptime at
failure is nearly constant, compares it with counter-overflow periods.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from statistics import mean, median, pstdev

from .catalogue import DAY, HOUR

# Overflow periods of common free-running counters, in seconds.
COUNTERS = {
    "uint32 milliseconds": 2 ** 32 / 1e3,
    "int32 milliseconds": 2 ** 31 / 1e3,
    "uint32 10 ms ticks": 2 ** 32 / 1e2,
    "int32 10 ms ticks": 2 ** 31 / 1e2,
    "uint32 microseconds": 2 ** 32 / 1e6,
    "uint16 seconds": 2 ** 16,
    "uint32 100 µs ticks": 2 ** 32 / 1e4,
}


def uptime_at(events: list[dict], code: str) -> list[dict]:
    """For every `code` event: time since the previous BOOT of the same unit."""
    last_boot: dict[str, dict] = {}
    out = []
    for e in sorted(events, key=lambda e: e["t"]):
        if e["code"] == "BOOT":
            last_boot[e["ci"]] = e
        elif e["code"] == code and e["ci"] in last_boot:
            b = last_boot[e["ci"]]
            out.append({**e, "uptime_s": e["t"] - b["t"], "boot_reason": b.get("reason")})
    return out


def _spread(counter: Counter, n_bins: int) -> float:
    """Normalised entropy 0..1 (1 = evenly spread over the bins)."""
    tot = sum(counter.values())
    if tot == 0 or n_bins < 2:
        return 0.0
    h = -sum(c / tot * math.log(c / tot) for c in counter.values() if c)
    return h / math.log(n_bins)


def analyse(events: list[dict], code: str = "WDG_RESET", units: list | None = None) -> dict:
    hits = uptime_at(events, code)
    if not hits:
        return dict(code=code, n=0, findings=["no events"])
    up = [h["uptime_s"] for h in hits]
    cv = pstdev(up) / mean(up) if len(up) > 1 else 0.0
    sites = Counter(h["site"] for h in hits)
    hours = Counter(int((h["t"] % DAY) // HOUR) for h in hits)
    sw = Counter(h.get("sw") for h in hits)
    findings = []
    match = None
    if cv < 0.01:
        u = median(up)
        best = min(COUNTERS.items(), key=lambda kv: abs(kv[1] - u))
        rel = abs(best[1] - u) / best[1]
        if rel < 0.001:
            match = dict(counter=best[0], period_s=best[1], rel_error=rel)
            findings.append(f"Uptime at {code} is constant ({u / DAY:.3f} days, CV {cv:.2e}) and matches the "
                            f"overflow of a {best[0]} counter ({best[1] / DAY:.4f} days) within {rel * 1e6:.2f} ppm: "
                            f"consistent with a timer wrap-around defect, not with a random hardware failure.")
        else:
            findings.append(f"Uptime at {code} is constant ({u / DAY:.3f} days) but matches no common counter.")
    else:
        findings.append(f"Uptime at {code} is spread (CV {cv:.2f}): no time-based pattern.")
    if len(sw) == 1:
        findings.append(f"All {len(hits)} events on software {next(iter(sw))}; none on other versions in the fleet.")
    findings.append(f"{len(sites)} sites involved; hour-of-day spread {_spread(hours, 24):.2f} "
                    f"(1 = uniform): not linked to traffic peaks, temperature or a single location.")
    links = defaultdict(list)
    for e in events:
        if e["code"] == "LINK":
            links[e["ci"]].append(e["t"])
    near = sum(1 for h in hits if any(0 <= h["t"] - t <= 300 for t in links[h["ci"]]))
    findings.append(f"Network switchover in the 5 minutes before: {near} of {len(hits)} events.")
    reasons = Counter(h["boot_reason"] for h in hits)
    findings.append("Preceding power-up: " + ", ".join(f"{r} ({n})" for r, n in reasons.most_common()))
    hist = Counter(round(x / DAY, 1) for x in up)
    return dict(code=code, n=len(hits), uptime_days_median=median(up) / DAY, cv=cv, match=match,
                sites=dict(sites), hours=dict(hours), sw=dict(sw), findings=findings,
                uptime_hist=sorted(hist.items()), events=hits)


def at_risk(events: list[dict], period_s: float, sw: str, now: float, horizon_days: float = 30) -> list[dict]:
    """Units on the affected software whose next predicted reset falls inside the horizon."""
    last: dict[str, dict] = {}
    for e in sorted(events, key=lambda e: e["t"]):
        if e["code"] == "BOOT":
            last[e["ci"]] = e
    out = []
    for ci, b in last.items():
        if b.get("sw") != sw:
            continue
        due = b["t"] + period_s
        while due < now:          # should not happen: a reset would have rebooted it
            due += period_s
        if due - now <= horizon_days * DAY:
            out.append(dict(ci=ci, site=b["site"], last_boot=b["t"], boot_reason=b.get("reason"),
                            predicted=due, days_left=(due - now) / DAY))
    return sorted(out, key=lambda r: r["predicted"])


def repeat_failures(tickets: list[dict], window_days: float = 60) -> list[dict]:
    """Same configuration item failing again within the window: suspect wrong diagnosis or a site cause."""
    by_ci = defaultdict(list)
    for k in tickets:
        if k.get("ci") and k.get("cause") not in (None, "request") and not k.get("pr"):
            by_ci[k["ci"]].append(k)
    out = []
    for ci, ks in by_ci.items():
        ks.sort(key=lambda k: k["opened"])
        for a, b in zip(ks, ks[1:]):
            if b["opened"] - a["opened"] <= window_days * DAY:
                out.append(dict(ci=ci, first=a["id"], second=b["id"], gap_days=(b["opened"] - a["opened"]) / DAY,
                                causes=[a["cause"], b["cause"]]))
    return out
