"""Equipment catalogue: types, reliability, preventive tasks, causes, firmware matrix."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
HOUR = 3600.0
DAY = 86400.0


@lru_cache(maxsize=1)
def catalogue() -> dict:
    return yaml.safe_load((ROOT / "data" / "catalogue.yaml").read_text(encoding="utf-8"))


def types() -> dict:
    return catalogue()["types"]


def causes() -> dict:
    return catalogue()["causes"]


def costs() -> dict:
    return catalogue()["costs"]


def firmware(kind: str) -> list[dict]:
    return catalogue()["firmware"].get(kind, [])


def vtuple(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in str(v).split("."))
