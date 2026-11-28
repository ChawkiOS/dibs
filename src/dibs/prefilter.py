"""Decide, without any LLM, whether an email is worth reading.

Only matching emails are stored and possibly sent to Claude: this is the main
data-minimisation step.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from email.utils import parseaddr
from functools import lru_cache
from importlib import resources

import yaml

# Marketing noise that matches subject signals but never carries a claim.
_NOISE = re.compile(r"\b(?:newsletter|promo|offre|soldes|black friday|webinar)\b|-\s?\d+\s?%", re.I)


def _fold(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().casefold()


@dataclass(frozen=True)
class SenderRules:
    domains: dict[str, str]
    signals: tuple[str, ...]


@lru_cache(maxsize=1)
def load_rules() -> SenderRules:
    raw = yaml.safe_load(resources.files("dibs.data").joinpath("senders.yaml").read_text("utf-8"))
    domains = {d.lower(): cat for cat, ds in raw["categories"].items() for d in ds}
    signals = tuple(_fold(s) for s in raw["subject_signals"])
    return SenderRules(domains, signals)


def sender_domain(sender: str) -> str:
    addr = parseaddr(sender)[1].lower()
    return addr.rpartition("@")[2]


def classify(sender: str, subject: str, rules: SenderRules | None = None) -> str | None:
    """Return a category name, or None if the email should be ignored."""
    rules = rules or load_rules()
    if _NOISE.search(subject):
        return None
    domain = sender_domain(sender)
    parts = domain.split(".")
    for i in range(len(parts) - 1):
        cat = rules.domains.get(".".join(parts[i:]))
        if cat:
            return cat
    folded = _fold(subject)
    if any(sig in folded for sig in rules.signals):
        return "signal"
    return None
