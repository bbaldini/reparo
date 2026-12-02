"""Installed base: maintenance contracts, sites and configuration items (one per field unit)."""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .catalogue import DAY


def ts(s: str) -> float:
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp()


def iso(t: float, minutes: bool = True) -> str:
    fmt = "%Y-%m-%d %H:%M" if minutes else "%Y-%m-%d"
    return datetime.fromtimestamp(t, timezone.utc).strftime(fmt)


# Customers' lines placed on real Swiss lines and stations, so the installed base
# can be shown on the real network map (Protego). The units, their history and
# every figure stay SIMULATED: nothing here describes the real equipment, its
# suppliers or its operators. `km` is the road distance from the service base.
CONTRACTS = [
    dict(id="C1", name="Gotthard mountain line", kind="regional", commissioned="2025-03-15",
         warranty_months=24, installed_by="supplier", possession=("01:00", "04:30"),
         provision_eur=36000, ixl_sw="4.2.3", oc_fw="2.7.0",
         sites=[("RN01", "Brunnen", 38), ("RN02", "Flüelen", 52), ("RN03", "Erstfeld", 67),
                ("RN04", "Göschenen", 81), ("RN05", "Airolo", 96), ("RN06", "Faido", 112),
                ("RN07", "Biasca", 128)]),
    dict(id="C2", name="Luzern – Stans urban line", kind="urban", commissioned="2025-10-01",
         warranty_months=24, installed_by="supplier", possession=("01:30", "04:30"),
         provision_eur=32000, ixl_sw="4.2.3", oc_fw="2.7.0",
         sites=[("M201", "Luzern", 6), ("M202", "Luzern Allmend/Messe", 7), ("M203", "Kriens Mattenhof", 8),
                ("M204", "Horw", 9), ("M205", "Hergiswil Matt", 11), ("M206", "Hergiswil NW", 12),
                ("M207", "Stansstad", 13), ("M208", "Stans", 15)]),
    dict(id="C3", name="Freight sidings Root – Rotkreuz", kind="freight", commissioned="2024-06-01",
         warranty_months=24, installed_by="customer contractor", possession=("22:00", "05:00"),
         provision_eur=8000, ixl_sw="4.1.0", oc_fw="2.6.4",
         sites=[("FT01", "Gisikon-Root", 24), ("FT02", "Rotkreuz", 31)]),
]

# Station coordinates (official Swiss timetable, opentransportdata.swiss).
SITE_LL = {
    "RN01": (46.99986, 8.61101), "RN02": (46.90039, 8.62451), "RN03": (46.81881, 8.65157),
    "RN04": (46.66572, 8.58864), "RN05": (46.52732, 8.60944), "RN06": (46.48297, 8.79052),
    "RN07": (46.34957, 8.97517),
    "M201": (47.04853, 8.31061), "M202": (47.03505, 8.30322), "M203": (47.02674, 8.30232),
    "M204": (47.01811, 8.30674), "M205": (46.99406, 8.31260), "M206": (46.98240, 8.30990),
    "M207": (46.97627, 8.33636), "M208": (46.95831, 8.36650),
    "FT01": (47.12066, 8.39404), "FT02": (47.14204, 8.43097),
}

# Field upgrade done in July 2026: OC firmware 2.7.2 on the whole urban line and
# on two pilot stations of the regional line, one site per night.
UPGRADE_272 = {"C2": "2026-07-06", "RN01": "2026-07-20", "RN02": "2026-07-21"}

WINDOW_START = ts("2026-03-01T00:00:00")
NOW = ts("2026-11-30T22:00:00")


@dataclass
class Unit:
    ci: str
    kind: str
    site: str
    contract: str
    hw: str
    sw: str
    serial: str
    installed: float
    boots: list[float] = field(default_factory=list)


def contract(cid: str) -> dict:
    return next(c for c in CONTRACTS if c["id"] == cid)


def build(seed: int = 7) -> tuple[list[dict], list[Unit]]:
    rng = random.Random(seed)
    sites, units = [], []
    for c in CONTRACTS:
        comm = ts(c["commissioned"] + "T03:00:00")
        for code, name, km in c["sites"]:
            sites.append(dict(code=code, name=name, contract=c["id"], km=km))
            if c["kind"] == "urban":
                mix = {"IXL": 1, "OC": rng.randint(3, 6), "AC": rng.randint(2, 4), "TC": 0, "PSU": 2, "NET": 2}
            elif c["kind"] == "regional":
                mix = {"IXL": 1, "OC": rng.randint(4, 8), "AC": rng.randint(1, 2), "TC": rng.randint(2, 5), "PSU": 2, "NET": 2}
            else:
                mix = {"IXL": 1, "OC": rng.randint(8, 12), "AC": 0, "TC": rng.randint(3, 6), "PSU": 2, "NET": 2}
            for kind, n in mix.items():
                for i in range(1, n + 1):
                    if kind == "OC":
                        hw = "A" if comm < ts("2025-06-01T00:00:00") else "B"
                        sw = c["oc_fw"]
                    elif kind == "IXL":
                        hw = "B" if c["kind"] != "urban" else "C"
                        sw = c["ixl_sw"]
                    else:
                        hw, sw = "A", "-"
                    serial = f"{kind[:2]}{rng.randint(100000, 999999)}"
                    u = Unit(ci=f"{code}-{kind}{i:02d}", kind=kind, site=code, contract=c["id"],
                             hw=hw, sw=sw, serial=serial, installed=comm)
                    # last power-up before the observation window: commissioning or a later restart
                    u.boots.append(comm + rng.uniform(0, 1) * DAY if rng.random() < 0.5
                                   else rng.uniform(comm, WINDOW_START - 10 * DAY))
                    units.append(u)
    return sites, units
