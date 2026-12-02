"""Field software upgrade campaign: compatibility check, night-possession schedule, rollback.

Every unit gets a slot in a possession window (the night hours with no traffic,
granted by the infrastructure manager). Sites with the earliest predicted
PR-001 reset go first; a unit whose predicted reset falls before its slot is
flagged for one more planned restart.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .catalogue import DAY, HOUR, costs, firmware, vtuple
from .fleet import contract, ts

UNIT_H = 20 / 60 + 15 / 60        # flash + post-upgrade functional test (throw points both ways, aspects)
SITE_SETUP_H = 0.5                 # possession hand-over, safety briefing, IXL backup, config checksum
SITE_CLOSE_H = 0.25                # final IXL check with the signaller, possession hand-back
CREW = 2                           # one at the OC, one with the signaller / IXL diagnostics
MARGIN_H = 48                      # a slot can slip one night (possession cancelled): keep two days of margin

PRE_CHECKS = [
    "Possession granted and confirmed in writing by the infrastructure manager",
    "Release note, upgrade procedure and rollback image at the current approved revision",
    "Spare object controller on site, pre-loaded with the CURRENT firmware (rollback by swap)",
    "IXL configuration and OC parameter checksums recorded before the change",
    "Signaller informed; affected routes and points listed in the work order",
]
POST_CHECKS = [
    "OC reports the target version and the parameter checksum is unchanged",
    "Each point thrown normal → reverse → normal, detection obtained within the specified time",
    "Each signal aspect checked from the signaller's workstation",
    "No new alarms in the IXL event log for 10 minutes",
    "Configuration database updated (CI, version, date, technician)",
]
ROLLBACK = [
    "Any post-check fails and cannot be explained within 15 minutes",
    "Remaining possession time is shorter than the rollback time of the units still to upgrade",
    "Rollback = swap with the pre-loaded spare (8 min), never a re-flash under time pressure",
]


@dataclass
class Check:
    ok: bool
    reason: str


def compatible(unit, target: str, ixl_sw: str) -> Check:
    rel = {f["version"]: f for f in firmware(unit.kind)}
    if target not in rel:
        return Check(False, f"{target} is not a released {unit.kind} version")
    f = rel[target]
    if f["status"] not in ("released",):
        return Check(False, f"{target} is {f['status']}")
    if unit.hw not in f["hw"]:
        return Check(False, f"hardware rev {unit.hw} not supported by {target} (needs {'/'.join(f['hw'])})")
    if vtuple(ixl_sw) < vtuple(f["ixl_min"]):
        return Check(False, f"interlocking software {ixl_sw} < {f['ixl_min']} required by {target}")
    return Check(True, "ok")


def plan(units: list, target: str, from_sw: set[str], start: str, predicted: dict[str, float] | None = None,
         crews_per_night: int = 2) -> dict:
    predicted = predicted or {}
    ixl = {u.site: u.sw for u in units if u.kind == "IXL"}
    scope = [u for u in units if u.kind == "OC" and u.sw in from_sw]
    blocked, ok = [], defaultdict(list)
    for u in scope:
        c = compatible(u, target, ixl[u.site])
        (ok[u.site].append(u) if c.ok else blocked.append(dict(ci=u.ci, site=u.site, reason=c.reason)))
    # earliest predicted reset first, then bigger sites first
    order = sorted(ok, key=lambda s: (min(predicted.get(u.ci, 1e18) for u in ok[s]), -len(ok[s])))
    night = ts(start + "T00:00:00")
    slots, nights = [], []
    queue = [(s, list(ok[s])) for s in order]
    while queue:
        crews = 0
        tonight, carry = [], []
        while queue and crews < crews_per_night:
            site, us = queue[0]
            c = contract(us[0].contract)
            h0, m0 = (int(x) for x in c["possession"][0].split(":"))
            h1, m1 = (int(x) for x in c["possession"][1].split(":"))
            length = ((h1 * 60 + m1) - (h0 * 60 + m0)) % (24 * 60) / 60
            cap = int((length - SITE_SETUP_H - SITE_CLOSE_H) // UNIT_H)
            take, rest = us[:cap], us[cap:]
            begin = night + (h0 + m0 / 60) * HOUR + (DAY if h0 < 12 else 0)   # 01:00 belongs to the next date
            for i, u in enumerate(take):
                t = begin + (SITE_SETUP_H + i * UNIT_H) * HOUR
                p = predicted.get(u.ci)
                slots.append(dict(ci=u.ci, site=site, contract=u.contract, hw=u.hw, sw_from=u.sw, sw_to=target,
                                  slot=t, predicted_reset=p, restart_needed=bool(p and p < t + MARGIN_H * HOUR)))
            tonight.append(dict(site=site, units=len(take), possession=f"{c['possession'][0]}–{c['possession'][1]}",
                                start=begin, used_h=SITE_SETUP_H + len(take) * UNIT_H + SITE_CLOSE_H, length_h=length))
            crews += 1
            queue.pop(0)
            if rest:
                carry.append((site, rest))        # unfinished sites go first the next night
        queue = carry + queue
        nights.append(dict(night=night, sites=tonight))
        night += DAY
    cc = costs()
    crew_h = sum(s["used_h"] + 1.0 for n in nights for s in n["sites"]) * CREW      # +1 h access/egress
    km = {s: 0 for s in ok}
    from .fleet import CONTRACTS
    for c in CONTRACTS:
        for code, _, d in c["sites"]:
            if code in km:
                km[code] = d
    travel = sum(2 * km[s["site"]] * cc["travel_eur_km"] for n in nights for s in n["sites"])
    return dict(target=target, from_sw=sorted(from_sw), scope=len(scope), blocked=blocked, slots=slots,
                nights=nights, first=nights[0]["night"] if nights else None,
                last=nights[-1]["night"] if nights else None,
                restart_needed=[s for s in slots if s["restart_needed"]],
                cost_eur=crew_h * cc["technician_eur_h"] + travel, crew_hours=crew_h,
                pre_checks=PRE_CHECKS, post_checks=POST_CHECKS, rollback=ROLLBACK)
