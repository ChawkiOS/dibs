"""Airports, airlines and great-circle distances."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources

import yaml

# EC 261 territorial scope: the 27 EU member states (including outermost regions, which
# OurAirports lists under their own ISO codes) + Iceland, Norway, Switzerland.
EU_MEMBER_STATES = {
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU", "IE", "IT",
    "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE",
}
EU_OUTERMOST = {"GP", "MQ", "GF", "RE", "YT", "MF"}  # Guadeloupe, Martinique, Guyane, Réunion, Mayotte, St-Martin
EU_261_AREA = EU_MEMBER_STATES | EU_OUTERMOST | {"IS", "NO", "CH"}


@dataclass(frozen=True)
class Airport:
    iata: str
    name: str
    country: str
    lat: float
    lon: float


@lru_cache(maxsize=1)
def airports() -> dict[str, Airport]:
    text = resources.files("dibs.data").joinpath("airports.csv").read_text("utf-8")
    out = {}
    for row in csv.DictReader(text.splitlines()):
        out[row["iata"]] = Airport(row["iata"], row["name"], row["iso_country"],
                                   float(row["lat"]), float(row["lon"]))
    return out


def airport(iata: str | None) -> Airport | None:
    return airports().get((iata or "").upper())


@lru_cache(maxsize=1)
def _airlines() -> tuple[dict[str, str], dict[str, list[str]]]:
    raw = yaml.safe_load(resources.files("dibs.data").joinpath("airlines.yaml").read_text("utf-8"))
    return raw["carriers"], raw.get("ambiguous", {})


def carrier_countries(iata: str | None) -> list[str]:
    """Possible licence countries for an airline code ([] if unknown)."""
    carriers, ambiguous = _airlines()
    code = (iata or "").upper()
    if code in carriers:
        return [carriers[code]]
    return list(ambiguous.get(code, []))


def great_circle_km(a: Airport, b: Airport) -> float:
    r = 6371.0088
    p1, p2 = math.radians(a.lat), math.radians(b.lat)
    dp, dl = p2 - p1, math.radians(b.lon - a.lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))
