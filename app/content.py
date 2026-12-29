"""content.py - loads the lesson, quiz and example data from local JSON files."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"


@lru_cache(maxsize=None)
def _load(name: str) -> dict:
    with open(DATA_DIR / f"{name}.json", encoding="utf-8") as handle:
        return json.load(handle)


def lessons() -> dict:
    return _load("lessons")


def quiz() -> dict:
    return _load("quiz")


def examples() -> list[dict]:
    return _load("examples")["examples"]
