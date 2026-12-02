from presidio import desk
from presidio.catalogue import HOUR


def tk(sev, opened=0.0, responded=None, restored=None):
    return dict(id="T", severity=sev, opened=opened, responded=responded, restored=restored)


def test_s1_clocks():
    c = desk.clocks(tk("S1", responded=10 * 60, restored=3 * HOUR), now=10 * HOUR)
    assert c["response_met"] and c["restore_met"]
    c = desk.clocks(tk("S1", responded=20 * 60, restored=5 * HOUR), now=10 * HOUR)
    assert c["response_met"] is False and c["restore_met"] is False


def test_open_ticket_not_judged_before_due():
    c = desk.clocks(tk("S2"), now=10 * 60)
    assert c["response_met"] is None and c["restore_met"] is None
    assert 49 < c["response_left_min"] < 51


def test_open_ticket_overdue():
    c = desk.clocks(tk("S1"), now=5 * HOUR)
    assert c["restore_met"] is False and c["restore_left_h"] < 0


def test_queue_sorted_by_urgency(ds):
    q = desk.queue(ds.tickets, ds.now)
    assert q, "the demo needs a live queue"
    left = [k["restore_left_h"] for k in q]
    assert left == sorted(left)
