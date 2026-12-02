from presidio import warranty
from presidio.fleet import ts
from presidio.maintplan import poisson_stock


def tk(contract, cause, opened="2026-09-01T10:00:00", **kw):
    return dict(id="T", contract=contract, cause=cause, opened=ts(opened), severity="S1", field=True,
                field_hours=3.0, km=50, part="OC", kind="OC", **kw)


def test_claim_decisions():
    assert warranty.decide(tk("C1", "component"))[0] == "warranty"
    assert warranty.decide(tk("C1", "overvoltage"))[0] == "chargeable"
    assert warranty.decide(tk("C1", "installation"))[0] == "warranty"            # installed by supplier
    assert warranty.decide(tk("C3", "component"))[0] == "maintenance"            # warranty ended June 2026
    assert warranty.decide(tk("C3", "installation", opened="2026-01-10T00:00:00"))[0] == "chargeable"
    assert warranty.decide(tk("C2", "under_investigation_then_PR-001", pr="PR-001"))[0] == "warranty"


def test_rate_ratio_interval():
    r = warranty.rate_ratio(16, 40 * 6500, 50000)
    assert r["lo"] < r["ratio"] < r["hi"]
    assert r["lo"] > 1                     # 16 failures where ~5 are expected is not chance
    r = warranty.rate_ratio(2, 30 * 6500, 70000)
    assert r["lo"] < 1 < r["hi"]           # 2 failures prove nothing either way


def test_qcd_finds_the_weak_types(ds):
    q = warranty.qcd(ds)
    worse = {k for k, v in q["quality"].items() if v["flag"] == "worse"}
    assert "TC" in worse and "OC" not in worse
    assert {k["area"] for k in q["kpis"]} == {"Q", "C", "D"}


def test_poisson_spares():
    assert poisson_stock(0.0, 0.95) == 0
    assert poisson_stock(0.5, 0.95) == 2           # P(<=1)=0.91, P(<=2)=0.986
    assert poisson_stock(3.0, 0.95) == 6
