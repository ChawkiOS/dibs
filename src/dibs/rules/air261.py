"""EC 261/2004 evaluation for one flight. Pure functions: facts in, verdict out."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from dibs.money import Money
from dibs.rules import load_rule
from dibs.rules.geo import EU_261_AREA, airport, carrier_countries, great_circle_km
from dibs.verifiers.flight_status import FlightStatus

RULE_ID = "eu/air_261_2004"


class Verdict(str, Enum):
    ELIGIBLE = "eligible"
    NEEDS_CONFIRMATION = "needs_confirmation"
    NOT_ELIGIBLE = "not_eligible"
    OUT_OF_SCOPE = "out_of_scope"
    UNKNOWN = "unknown"


@dataclass
class Evaluation:
    verdict: Verdict
    reason: str
    amount_per_passenger: Money | None = None
    passengers: int = 1
    distance_km: float | None = None
    delay_min: int | None = None
    confidence: str = "medium"
    notes: list[str] = field(default_factory=list)

    @property
    def total(self) -> Money | None:
        return self.amount_per_passenger * self.passengers if self.amount_per_passenger else None


def in_scope(origin: str | None, destination: str | None, carrier: str | None) -> tuple[bool | None, str]:
    """Return (covered, explanation). None when it cannot be decided."""
    dep, arr = airport(origin), airport(destination)
    if not dep or not arr:
        return None, "unknown airport"
    if dep.country in EU_261_AREA:
        return True, f"departure from {dep.country}"
    if arr.country in EU_261_AREA:
        countries = carrier_countries(carrier)
        if not countries:
            return None, f"arrival in {arr.country}, carrier {carrier} not in airlines.yaml"
        covered = [c in EU_261_AREA for c in countries]
        if all(covered):
            return True, f"arrival in {arr.country} on a Community carrier"
        if not any(covered):
            return False, f"arrival in {arr.country} on a non-EU carrier"
        return None, f"carrier code {carrier} is shared by EU and non-EU licences"
    return False, "neither departure nor arrival in the EC 261 area"


def amount_for(distance_km: float, intra_eu: bool) -> Money:
    rule = load_rule(RULE_ID)
    if intra_eu and distance_km > 3500:
        return Money(Decimal(rule["intra_eu_over_3500_amount"]), rule["currency"])
    for band in rule["amounts"]:
        if band["max_km"] is None or distance_km <= band["max_km"]:
            return Money(Decimal(band["amount"]), rule["currency"])
    raise AssertionError("amount bands must end with max_km: null")


def classify_delay(delay_min: int, sources: list[FlightStatus]) -> Verdict:
    rule = load_rule(RULE_ID)["delay"]
    if not sources:
        return Verdict.UNKNOWN
    if sources[0].arrival_kind != "in_block":
        delay_min += rule["runway_margin_min"]
    if delay_min >= rule["borderline_high_min"]:
        return Verdict.ELIGIBLE
    if delay_min >= rule["borderline_low_min"]:
        agreeing = [s for s in sources if s.actual_arrival_utc]
        return Verdict.ELIGIBLE if len(agreeing) >= 2 else Verdict.NEEDS_CONFIRMATION
    return Verdict.NOT_ELIGIBLE


def _minutes_between(a_iso: str, b_iso: str) -> int:
    a = datetime.fromisoformat(a_iso.replace("Z", "+00:00"))
    b = datetime.fromisoformat(b_iso.replace("Z", "+00:00"))
    return round((b - a).total_seconds() / 60)


def evaluate(flight: dict, statuses: list[FlightStatus]) -> Evaluation:
    """Evaluate one extracted flight fact against verified statuses."""
    origin, dest = flight.get("origin_iata"), flight.get("destination_iata")
    carrier = flight.get("airline_iata") or (flight.get("flight_number") or "")[:2]
    passengers = flight.get("passengers") or 1

    covered, why = in_scope(origin, dest, carrier)
    if covered is False:
        return Evaluation(Verdict.OUT_OF_SCOPE, why, passengers=passengers)

    dep, arr = airport(origin), airport(dest)
    distance = great_circle_km(dep, arr) if dep and arr else None
    intra_eu = bool(dep and arr and dep.country in EU_261_AREA and arr.country in EU_261_AREA)
    amount = amount_for(distance, intra_eu) if distance is not None else None
    notes = [] if covered else [f"scope uncertain: {why}"]
    if flight.get("reason_given"):
        notes.append(f"airline reason: {flight['reason_given']} (may be invoked as extraordinary)")

    status = statuses[0] if statuses else None
    if (status and status.status == "Canceled") or flight.get("cancelled"):
        notice = flight.get("cancellation_notice_days")
        limit = load_rule(RULE_ID)["cancellation"]["notice_days_lt"]
        if notice is not None and notice >= limit:
            return Evaluation(Verdict.NOT_ELIGIBLE, f"cancelled with {notice} days notice",
                              passengers=passengers, distance_km=distance)
        verdict = Verdict.ELIGIBLE if notice is not None and covered else Verdict.NEEDS_CONFIRMATION
        notes.append("compensation may be reduced if a re-routing arrived close to schedule")
        return Evaluation(verdict, "cancelled" + ("" if notice is not None else ", notice unknown"),
                          amount, passengers, distance, confidence="medium", notes=notes)

    if not status or not status.final or not status.actual_arrival_utc or not status.scheduled_arrival_utc:
        return Evaluation(Verdict.UNKNOWN, "no verified arrival time yet", amount, passengers,
                          distance, notes=notes)

    delay = _minutes_between(status.scheduled_arrival_utc, status.actual_arrival_utc)
    verdict = classify_delay(delay, statuses)
    if verdict == Verdict.ELIGIBLE and not covered:
        verdict = Verdict.NEEDS_CONFIRMATION
    confidence = "high" if verdict == Verdict.ELIGIBLE and covered else "medium"
    reason = f"arrival delay {delay // 60}h{delay % 60:02d} ({status.provider}, {status.arrival_kind})"
    return Evaluation(verdict, reason, amount if verdict != Verdict.NOT_ELIGIBLE else None,
                      passengers, distance, delay, confidence, notes)


def prescription_deadline(flight_date: date) -> date:
    years = load_rule(load_rule(RULE_ID)["prescription_rule"])["years"]
    try:
        return flight_date.replace(year=flight_date.year + years)
    except ValueError:  # 29 February
        return flight_date.replace(year=flight_date.year + years, day=28)
