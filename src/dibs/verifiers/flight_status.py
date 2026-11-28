"""Actual flight status from an external provider.

An airline email only gives an *estimated* new departure. EC 261 depends on the actual
arrival time (when a door opens, CJEU C-452/13), whose closest proxy is the gate
(in-block) arrival. Only (flight number, date) is ever sent to the provider.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal, Protocol

import httpx

ArrivalKind = Literal["in_block", "runway", "unknown"]


@dataclass(frozen=True)
class FlightStatus:
    provider: str
    status: str                       # Arrived | Canceled | Diverted | Unknown | …
    origin_iata: str | None
    destination_iata: str | None
    scheduled_arrival_utc: str | None
    actual_arrival_utc: str | None
    arrival_kind: ArrivalKind
    final: bool                       # data is consolidated (flight completed or cancelled)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> FlightStatus:
        return cls(**d)


class FlightStatusProvider(Protocol):
    name: str

    def fetch(self, flight_number: str, departure_date: str,
              origin_iata: str | None = None) -> FlightStatus | None: ...


def _utc(movement: dict[str, Any], key: str) -> str | None:
    value = (movement.get(key) or {}).get("utc")
    return value or None


def parse_aerodatabox(payload: list[dict[str, Any]], origin_iata: str | None) -> FlightStatus | None:
    """Pick the matching leg in an AeroDataBox /flights/Number response."""
    legs = payload or []
    if origin_iata:
        matching = [f for f in legs
                    if ((f.get("departure") or {}).get("airport") or {}).get("iata") == origin_iata]
        legs = matching or legs
    if not legs:
        return None
    f = legs[0]
    dep, arr = f.get("departure") or {}, f.get("arrival") or {}
    revised, runway = _utc(arr, "revisedTime"), _utc(arr, "runwayTime")
    # AeroDataBox: if runwayTime is set and differs from revisedTime, revisedTime is the gate time.
    if revised and runway and revised != runway:
        actual, kind = revised, "in_block"
    elif runway:
        actual, kind = runway, "runway"
    elif revised:
        actual, kind = revised, "unknown"
    else:
        actual, kind = None, "unknown"
    status = f.get("status") or "Unknown"
    return FlightStatus(
        provider="aerodatabox",
        status=status,
        origin_iata=(dep.get("airport") or {}).get("iata"),
        destination_iata=(arr.get("airport") or {}).get("iata"),
        scheduled_arrival_utc=_utc(arr, "scheduledTime"),
        actual_arrival_utc=actual,
        arrival_kind=kind,  # type: ignore[arg-type]
        final=status in {"Arrived", "Canceled", "Diverted"},
    )


class AeroDataBox:
    """https://doc.aerodatabox.com — direct gateway, X-Api-Key auth."""

    name = "aerodatabox"
    base_url = "https://api.aerodatabox.com"

    def __init__(self, api_key: str, client: httpx.Client | None = None):
        self.client = client or httpx.Client(base_url=self.base_url, timeout=20.0,
                                             headers={"X-Api-Key": api_key})

    def fetch(self, flight_number: str, departure_date: str,
              origin_iata: str | None = None) -> FlightStatus | None:
        resp = self.client.get(
            f"/flights/Number/{flight_number}/{departure_date}",
            params={"dateLocalRole": "Departure", "withAircraftImage": "false",
                    "withLocation": "false"},
        )
        if resp.status_code == 204 or resp.status_code == 404:
            return None
        resp.raise_for_status()
        return parse_aerodatabox(resp.json(), origin_iata)
