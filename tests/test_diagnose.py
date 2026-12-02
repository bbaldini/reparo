from presidio import diagnose
from presidio.catalogue import DAY
from presidio.sim import TICK_WRAP_S


def test_finds_the_counter_wrap(ds):
    a = diagnose.analyse(ds.events)
    assert a["n"] > 20
    assert a["match"]["counter"] == "uint32 milliseconds"
    assert abs(a["uptime_days_median"] - 49.71) < 0.01
    assert a["sw"] == {"2.7.2": a["n"]}


def test_random_failures_show_no_pattern():
    ev, t = [], 0.0
    import random
    rng = random.Random(1)
    for i in range(40):
        ci = f"U{i % 8}"
        t += rng.uniform(1, 90) * DAY
        ev.append(dict(t=t, ci=ci, site="X", code="BOOT", sw="1.0"))
        ev.append(dict(t=t + rng.uniform(1, 200) * DAY, ci=ci, site="X", code="FAULT", sw="1.0"))
    a = diagnose.analyse(ev, "FAULT")
    assert a["match"] is None
    assert "no time-based pattern" in a["findings"][0]


def test_prediction_follows_last_boot(ds):
    risk = diagnose.at_risk(ds.events, TICK_WRAP_S, "2.7.2", ds.now, 400)
    assert risk and all(r["predicted"] > ds.now for r in risk)
    assert all(abs(r["predicted"] - r["last_boot"] - TICK_WRAP_S) < 1 for r in risk)
    # the planned restarts of the workaround moved every unit past the end of November
    assert min(r["days_left"] for r in risk) > 7


def test_repeat_failures_detected():
    k = lambda i, ci, d: dict(id=i, ci=ci, opened=d * DAY, cause="component")
    out = diagnose.repeat_failures([k("a", "X-TC01", 0), k("b", "X-TC01", 20), k("c", "Y-TC01", 0), k("d", "Y-TC01", 200)])
    assert [r["ci"] for r in out] == ["X-TC01"]
