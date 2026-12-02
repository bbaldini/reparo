"""Technical assistance console: REST API over the simulated installed base + single-page UI."""
from __future__ import annotations

import os
from collections import Counter
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import desk, diagnose, guide, maintplan, upgrade, warranty
from .catalogue import DAY, types
from .fleet import CONTRACTS, SITE_LL, iso
from .sim import simulate

UI = Path(__file__).resolve().parent.parent / "dashboard" / "index.html"
CAMPAIGN_START = "2026-12-09"     # first possession granted by the customers for the 2.7.3 campaign
PORT = 8830


class Note(BaseModel):
    guide: str
    path: list[list[str]]
    outcome: str
    action: str


def campaign(ds, diag) -> dict:
    period = diag["match"]["period_s"] if diag.get("match") else None
    pred = {r["ci"]: r["predicted"] for r in diagnose.at_risk(ds.events, period, "2.7.2", ds.now, 365)} if period else {}
    return upgrade.plan(ds.units, "2.7.3", {"2.7.2"}, CAMPAIGN_START, pred)


def weekly(ds, weeks: int = 26) -> list[dict]:
    """Tickets opened per week (all, S1, of which PR-001) for the sparklines."""
    out = []
    start = ds.now - weeks * 7 * DAY
    for i in range(weeks):
        a, b = start + i * 7 * DAY, start + (i + 1) * 7 * DAY
        ks = [k for k in ds.tickets if a <= k["opened"] < b]
        out.append(dict(t=a, n=len(ks), s1=sum(1 for k in ks if k["severity"] == "S1"),
                        pr=sum(1 for k in ks if k.get("pr"))))
    return out


def create_app(seed: int = 7) -> FastAPI:
    app = FastAPI(title="Reparo — signalling maintenance technical assistance", version="1.0.0")
    ds = simulate(seed)
    diag = diagnose.analyse(ds.events)
    notes: dict[str, list] = {}
    app.state.ds = ds

    @app.get("/")
    def ui():
        return FileResponse(UI)

    @app.get("/api/summary")
    def summary():
        q = warranty.qcd(ds)
        return dict(now=ds.now, now_iso=iso(ds.now), units=len(ds.units), sites=len(ds.sites),
                    contracts=[dict(id=c["id"], name=c["name"]) for c in CONTRACTS],
                    open=len(desk.queue(ds.tickets, ds.now)), tickets=len(ds.tickets),
                    at_risk_30d=len(diagnose.at_risk(ds.events, diag["match"]["period_s"], "2.7.2", ds.now, 30))
                    if diag.get("match") else 0,
                    kpis=q["kpis"], weekly=weekly(ds))

    @app.get("/api/map")
    def network_map():
        """Lines and stations with their live status, for the network schematic."""
        q = desk.queue(ds.tickets, ds.now)
        risk = diagnose.at_risk(ds.events, diag["match"]["period_s"], "2.7.2", ds.now, 60) if diag.get("match") else []
        lines = []
        for c in CONTRACTS:
            st = []
            for code, name, km in c["sites"]:
                mine = [k for k in q if k["site"] == code]
                r = [x["days_left"] for x in risk if x["site"] == code]
                sev = min((k["severity"] for k in mine), default=None)
                status = "alarm" if sev == "S1" else "degraded" if sev == "S2" else "minor" if mine \
                    else "watch" if r else "ok"
                us = [u for u in ds.units if u.site == code]
                lat, lon = SITE_LL.get(code, (None, None))
                st.append(dict(code=code, name=name, km=km, lat=lat, lon=lon, status=status, open=[k["id"] for k in mine],
                               severity=sev, risk_days=min(r) if r else None, units=len(us),
                               oc_sw=sorted({u.sw for u in us if u.kind == "OC"}),
                               tickets_90d=sum(1 for k in ds.tickets if k["site"] == code and k["opened"] > ds.now - 90 * DAY)))
            lines.append(dict(id=c["id"], name=c["name"], kind=c["kind"], stations=st))
        return lines

    @app.get("/api/queue")
    def queue():
        return [{**k, "notes": notes.get(k["id"], [])} for k in desk.queue(ds.tickets, ds.now)]

    @app.get("/api/tickets")
    def tickets(limit: int = 60):
        cl = {c["id"]: c for c in warranty.claims(ds.tickets)}
        out = []
        for k in sorted(ds.tickets, key=lambda k: -k["opened"])[:limit]:
            c = cl.get(k["id"])
            out.append({**k, **desk.clocks(k, ds.now), "bucket": c and c["bucket"], "why": c and c["why"],
                        "cost": c and round(c["cost"]["total"])})
        return out

    @app.post("/api/tickets/{tid}/notes")
    def add_note(tid: str, n: Note):
        if not any(k["id"] == tid for k in ds.tickets):
            raise HTTPException(404, "no such ticket")
        notes.setdefault(tid, []).append(n.model_dump())
        return {"ok": True, "notes": notes[tid]}

    @app.get("/api/diagnostics")
    def diagnostics():
        d = {k: v for k, v in diag.items() if k != "events"}
        d["recent"] = [dict(ci=e["ci"], site=e["site"], t=e["t"], uptime_days=e["uptime_s"] / DAY,
                            boot_reason=e["boot_reason"]) for e in diag.get("events", [])[-12:]]
        d["at_risk"] = diagnose.at_risk(ds.events, diag["match"]["period_s"], "2.7.2", ds.now, 30) \
            if diag.get("match") else []
        d["repeat"] = diagnose.repeat_failures(ds.tickets)
        d["points"] = [dict(t=e["t"], ci=e["ci"], site=e["site"], uptime_days=e["uptime_s"] / DAY,
                            hour=(e["t"] % DAY) / 3600, boot_reason=e["boot_reason"]) for e in diag.get("events", [])]
        d["timeline"] = sorted(Counter(int(e["t"] // DAY) for e in diag.get("events", [])).items())
        return d

    @app.get("/api/guides")
    def guides():
        return [dict(id=g["id"], title=g["title"], applies_to=g["applies_to"], severity=g["severity"])
                for g in guide.load_all().values()]

    @app.get("/api/guides/{gid}")
    def one_guide(gid: str):
        g = guide.load_all().get(gid)
        if not g:
            raise HTTPException(404, "no such guide")
        return g

    @app.get("/api/campaign")
    def get_campaign():
        return campaign(ds, diag)

    @app.get("/api/warranty")
    def get_warranty():
        q = warranty.qcd(ds)
        q.pop("claims")
        return q

    @app.get("/api/fleet")
    def fleet():
        by_site = {}
        for s in ds.sites:
            us = [u for u in ds.units if u.site == s["code"]]
            by_site[s["code"]] = dict(**s, units=len(us), kinds=dict(Counter(u.kind for u in us)),
                                      oc_sw=dict(Counter(u.sw for u in us if u.kind == "OC")),
                                      oc_hw=dict(Counter(u.hw for u in us if u.kind == "OC")),
                                      ixl_sw=next((u.sw for u in us if u.kind == "IXL"), None))
        return dict(sites=list(by_site.values()), types={k: v["name"] for k, v in types().items()})

    @app.get("/api/plan")
    def get_plan():
        return maintplan.plan(ds.units)

    @app.get("/api/offer")
    def get_offer(field: bool = True):
        fleet = {"sites": 12, "km_avg": 45, "IXL": 12, "OC": 90, "AC": 30, "TC": 20, "PSU": 24, "NET": 24}
        observed = warranty.field_factors(warranty.qcd(ds))
        return maintplan.offer(fleet, rates={"field_factor": observed if field else {}})

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("reparo.server:app", host="127.0.0.1", port=int(os.environ.get("REPARO_PORT", PORT)))
