"""Deterministic rules. Parameters live in versioned YAML files under `dibs/rules/data/`."""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from importlib import resources
from typing import Any

import yaml


@lru_cache(maxsize=None)
def load_rule(rule_id: str) -> dict[str, Any]:
    """Load e.g. 'eu/air_261_2004' from dibs/rules/data/eu/air_261_2004.yaml."""
    jurisdiction, name = rule_id.split("/", 1)
    path = resources.files("dibs.rules").joinpath("data", jurisdiction, f"{name}.yaml")
    rule = yaml.safe_load(path.read_text("utf-8"))
    if rule.get("id") != rule_id:
        raise ValueError(f"rule file {rule_id} declares id {rule.get('id')!r}")
    for key in ("source_urls", "last_verified"):
        if key not in rule:
            raise ValueError(f"rule {rule_id} is missing {key}")
    return rule


def all_rule_ids() -> list[str]:
    root = resources.files("dibs.rules").joinpath("data")
    ids = []
    for jur in root.iterdir():
        if jur.is_dir():
            ids += [f"{jur.name}/{f.name[:-5]}" for f in jur.iterdir() if f.name.endswith(".yaml")]
    return sorted(ids)


def stale_rules(today: date, max_age_days: int = 180) -> list[tuple[str, date]]:
    out = []
    for rid in all_rule_ids():
        verified = load_rule(rid)["last_verified"]
        if not isinstance(verified, date):
            verified = date.fromisoformat(str(verified))
        if (today - verified).days > max_age_days:
            out.append((rid, verified))
    return out
