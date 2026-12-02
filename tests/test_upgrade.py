from presidio import upgrade
from presidio.catalogue import DAY
from presidio.fleet import Unit, ts


def oc(ci, site="M201", hw="B", sw="2.7.2", contract="C2"):
    return Unit(ci=ci, kind="OC", site=site, contract=contract, hw=hw, sw=sw, serial="x", installed=0)


def ixl(site="M201", sw="4.2.3", contract="C2"):
    return Unit(ci=site + "-IXL01", kind="IXL", site=site, contract=contract, hw="C", sw=sw, serial="x", installed=0)


def test_compatibility_rules():
    assert upgrade.compatible(oc("a"), "2.7.3", "4.2.3").ok
    assert not upgrade.compatible(oc("a", hw="A"), "2.8.0", "4.3.0").ok          # hardware rev
    assert "4.3.0" in upgrade.compatible(oc("a"), "2.8.0", "4.2.3").reason          # IXL prerequisite
    assert not upgrade.compatible(oc("a"), "2.7.2", "4.2.3").ok                     # withdrawn


def test_schedule_respects_possession_window():
    units = [ixl()] + [oc(f"M201-OC{i:02d}") for i in range(1, 8)]
    p = upgrade.plan(units, "2.7.3", {"2.7.2"}, "2026-12-09")
    assert len(p["slots"]) == 7
    for n in p["nights"]:
        for s in n["sites"]:
            assert s["used_h"] <= s["length_h"]
    assert len(p["nights"]) == 3          # 3 units per 3-hour metro window


def test_unit_with_reset_before_slot_is_flagged():
    units = [ixl()] + [oc(f"M201-OC{i:02d}") for i in range(1, 5)]
    soon = ts("2026-12-10T12:00:00")
    p = upgrade.plan(units, "2.7.3", {"2.7.2"}, "2026-12-09", {"M201-OC04": soon})
    flagged = [s["ci"] for s in p["restart_needed"]]
    assert flagged == ["M201-OC04"] or "M201-OC04" in flagged


def test_fleet_campaign_covers_all_affected_units(ds):
    from presidio.server import campaign
    from presidio import diagnose
    c = campaign(ds, diagnose.analyse(ds.events))
    affected = {u.ci for u in ds.units if u.sw == "2.7.2"}
    assert {s["ci"] for s in c["slots"]} == affected and not c["blocked"]
