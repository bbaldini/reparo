"""Guided troubleshooting: decision trees the desk walks through with the field technician."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from .catalogue import ROOT

GUIDES = ROOT / "guides"
OUTCOMES = {"remote", "field", "escalate"}


@lru_cache(maxsize=1)
def load_all() -> dict[str, dict]:
    out = {}
    for p in sorted(GUIDES.glob("*.yaml")):
        g = yaml.safe_load(p.read_text(encoding="utf-8"))
        for n in g["nodes"].values():          # YAML 1.1 reads bare yes/no keys as booleans
            for b, name in ((True, "yes"), (False, "no")):
                if b in n:
                    n[name] = n.pop(b)
        out[g["id"]] = g
    return out


def validate(g: dict) -> list[str]:
    """A guide must be a tree that always ends in an action: no dangling links, no loops, no dead nodes."""
    errs = []
    nodes = g["nodes"]
    if g["start"] not in nodes:
        return [f"{g['id']}: start node {g['start']} missing"]
    for nid, n in nodes.items():
        if "ask" in n:
            for b in ("yes", "no"):
                if n.get(b) not in nodes:
                    errs.append(f"{g['id']}.{nid}: '{b}' points to missing node {n.get(b)}")
        elif "action" in n:
            if n.get("outcome") not in OUTCOMES:
                errs.append(f"{g['id']}.{nid}: outcome must be one of {sorted(OUTCOMES)}")
        else:
            errs.append(f"{g['id']}.{nid}: neither a question nor an action")
    if errs:
        return errs
    seen: set[str] = set()

    def walk(nid: str, path: tuple[str, ...]) -> None:
        if nid in path:
            errs.append(f"{g['id']}: loop through {' → '.join(path + (nid,))}")
            return
        seen.add(nid)
        n = nodes[nid]
        if "ask" in n:
            walk(n["yes"], path + (nid,))
            walk(n["no"], path + (nid,))

    walk(g["start"], ())
    for nid in nodes:
        if nid not in seen:
            errs.append(f"{g['id']}.{nid}: unreachable")
    return errs


def paths(g: dict) -> list[list[tuple[str, str]]]:
    """Every route from the start to an action, as [(node, answer), ...]."""
    out = []

    def walk(nid, acc):
        n = g["nodes"][nid]
        if "action" in n:
            out.append(acc + [(nid, "")])
            return
        walk(n["yes"], acc + [(nid, "yes")])
        walk(n["no"], acc + [(nid, "no")])

    walk(g["start"], [])
    return out


def to_markdown(g: dict) -> str:
    """Printable version for the field binder and for training."""
    lines = [f"# {g['title']}", "", f"Equipment: **{g['applies_to']}** · typical severity **{g['severity']}**", "",
             f"> **Safety.** {g['safety'].strip()}", ""]
    num = {}
    order = []

    def walk(nid):
        if nid in num:
            return
        num[nid] = len(num) + 1
        order.append(nid)
        n = g["nodes"][nid]
        if "ask" in n:
            walk(n["yes"])
            walk(n["no"])

    walk(g["start"])
    for nid in order:
        n = g["nodes"][nid]
        if "ask" in n:
            lines.append(f"**{num[nid]}. {n['ask']}**  ")
            if n.get("how"):
                lines.append(f"_{n['how']}_  ")
            lines.append(f"Yes → {num[n['yes']]} · No → {num[n['no']]}")
        else:
            lines.append(f"**{num[nid]}. Action ({n['outcome']}).** {n['action'].strip()}")
        lines.append("")
    tools = sorted({n["tool"] for n in g["nodes"].values() if n.get("tool")})
    if tools:
        lines.append("Instruments: " + ", ".join(tools) + ".")
    return "\n".join(lines) + "\n"
