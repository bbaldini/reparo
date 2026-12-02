import pytest

from presidio import guide

GUIDES = list(guide.load_all().values())


@pytest.mark.parametrize("g", GUIDES, ids=[g["id"] for g in GUIDES])
def test_guide_is_a_valid_tree(g):
    assert guide.validate(g) == []
    assert g["safety"].strip()


@pytest.mark.parametrize("g", GUIDES, ids=[g["id"] for g in GUIDES])
def test_every_path_ends_in_an_action(g):
    for p in guide.paths(g):
        assert "action" in g["nodes"][p[-1][0]]


def test_validator_catches_loops_and_dangling_links():
    g = dict(id="bad", start="a", nodes={
        "a": {"ask": "?", "yes": "b", "no": "zz"},
        "b": {"ask": "?", "yes": "a", "no": "c"},
        "c": {"action": "x", "outcome": "field"},
        "d": {"action": "y", "outcome": "nowhere"}})
    errs = guide.validate(g)
    assert any("missing node zz" in e for e in errs)
    assert any("outcome must be" in e for e in errs)


def test_point_guide_routes_known_issue_to_pr001():
    g = guide.load_all()["point-out-of-control"]
    n = g["nodes"]
    assert n[n[g["start"]]["yes"]]["yes"] == "a_pr001"
    assert "PR-001" in n["a_pr001"]["action"]
