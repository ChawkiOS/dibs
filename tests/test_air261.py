from decimal import Decimal

import pytest

from dibs.money import Money
from dibs.rules import air261
from dibs.rules.air261 import Verdict, classify_delay, evaluate, in_scope
from dibs.rules.geo import airport, carrier_countries, great_circle_km
from dibs.verifiers.flight_status import FlightStatus


def status(scheduled, actual, kind="in_block", st="Arrived", provider="test"):
    return FlightStatus(provider, st, None, None, scheduled, actual, kind, st in {"Arrived", "Canceled"})


def flight(**kw):
    base = dict(flight_number="TO1234", airline_iata="TO", origin_iata="ORY", destination_iata="TUN",
                passengers=2, cancelled=False, delay_announced=True, cancellation_notice_days=None,
                reason_given=None)
    base.update(kw)
    return base


def test_distance_and_data():
    d = great_circle_km(airport("ORY"), airport("TUN"))
    assert 1450 < d < 1500
    assert airport("PTP").country == "GP"           # outermost region keeps its own code
    assert carrier_countries("DY") == ["NO"]          # YAML 'NO' must not become False
    assert carrier_countries("U2") == ["GB", "AT", "CH"]


@pytest.mark.parametrize("origin,dest,carrier,expected", [
    ("ORY", "TUN", "TO", True),    # departure from the EU
    ("TUN", "ORY", "TO", True),    # arrival in the EU on a Community carrier
    ("TUN", "ORY", "TU", False),   # arrival in the EU on a non-EU carrier
    ("TUN", "ORY", "U2", None),    # ambiguous code
    ("TUN", "IST", "TK", False),   # outside the area
    ("LHR", "CDG", "BA", False),   # UK departure, non-EU carrier: UK261, not EC 261
    ("CDG", "PTP", "AF", True),
])
def test_scope(origin, dest, carrier, expected):
    assert in_scope(origin, dest, carrier)[0] is expected


def test_amount_bands():
    assert air261.amount_for(1499, intra_eu=False) == Money(Decimal("250"), "EUR")
    assert air261.amount_for(1501, intra_eu=False) == Money(Decimal("400"), "EUR")
    assert air261.amount_for(3501, intra_eu=False) == Money(Decimal("600"), "EUR")
    assert air261.amount_for(6700, intra_eu=True) == Money(Decimal("400"), "EUR")


@pytest.mark.parametrize("minutes,kind,n_sources,expected", [
    (164, "in_block", 1, Verdict.NOT_ELIGIBLE),
    (165, "in_block", 1, Verdict.NEEDS_CONFIRMATION),
    (179, "in_block", 2, Verdict.ELIGIBLE),
    (194, "in_block", 1, Verdict.NEEDS_CONFIRMATION),
    (195, "in_block", 1, Verdict.ELIGIBLE),
    (190, "runway", 1, Verdict.ELIGIBLE),            # +5 min runway margin
    (159, "runway", 1, Verdict.NOT_ELIGIBLE),
])
def test_delay_thresholds(minutes, kind, n_sources, expected):
    s = status("2026-03-10T10:00:00Z", "2026-03-10T13:00:00Z", kind)
    assert classify_delay(minutes, [s] * n_sources) is expected


def test_eligible_flight_is_per_passenger():
    ev = evaluate(flight(), [status("2026-03-10T11:40Z", "2026-03-10T15:02Z")])
    assert ev.verdict is Verdict.ELIGIBLE
    assert ev.delay_min == 202
    assert ev.total == Money(Decimal("500"), "EUR")   # 250 € (<1500 km) × 2 passengers


def test_short_delay_not_eligible_and_unknown_without_status():
    ev = evaluate(flight(), [status("2026-03-10T11:40Z", "2026-03-10T12:15Z")])
    assert ev.verdict is Verdict.NOT_ELIGIBLE and ev.total is None
    assert evaluate(flight(), []).verdict is Verdict.UNKNOWN


def test_cancellation_notice():
    assert evaluate(flight(cancelled=True, cancellation_notice_days=20), []).verdict is Verdict.NOT_ELIGIBLE
    assert evaluate(flight(cancelled=True, cancellation_notice_days=3), []).verdict is Verdict.ELIGIBLE
    assert evaluate(flight(cancelled=True), []).verdict is Verdict.NEEDS_CONFIRMATION


def test_out_of_scope_and_extraordinary_note():
    assert evaluate(flight(origin_iata="TUN", destination_iata="ORY", airline_iata="TU"), []).verdict \
        is Verdict.OUT_OF_SCOPE
    ev = evaluate(flight(reason_given="strike of air traffic control"),
                  [status("2026-03-10T11:40Z", "2026-03-10T15:30Z")])
    assert ev.verdict is Verdict.ELIGIBLE and any("extraordinary" in n for n in ev.notes)
