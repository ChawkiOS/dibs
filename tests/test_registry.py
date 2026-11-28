from datetime import date
from decimal import Decimal

from dibs import registry
from dibs.money import Money
from dibs.verifiers.flight_status import FlightStatus

TODAY = date(2026, 11, 28)


def promise(**kw):
    base = dict(kind="promised_payment", thread_id="t1", debtor="Assureur Exemple",
                debtor_kind="insurer", amount="62.40", currency="EUR",
                reason="pro-rata refund", reference=None, promised_on="2026-10-02",
                promised_within_days=15)
    base.update(kw)
    return base


def paid(**kw):
    base = dict(kind="payment_received", thread_id="t2", payer="ASSUREUR EXEMPLE SA", amount="62,40",
                currency="EUR", date="2026-10-20", channel="bank_email", reference=None, is_refund=True)
    base.update(kw)
    return base


def section(items, key_prefix):
    return [i for i in items if i.key.startswith(key_prefix)]


def test_promise_without_proof_becomes_overdue_after_grace():
    items = registry.build([promise()], {}, {}, TODAY)
    (it,) = section(items, "b:")
    assert it.section == "overdue" and it.due_date == date(2026, 10, 17)
    assert "confirm" in it.action
    # Not overdue yet within the grace period
    assert section(registry.build([promise()], {}, {}, date(2026, 10, 20)), "b:")[0].section == "expected"


def test_promise_matched_by_exact_amount_and_payer():
    items = registry.build([promise(), paid()], {}, {}, TODAY)
    (it,) = section(items, "b:")
    assert it.section == "received"
    assert not section(items, "r:")  # the payment is not listed twice


def test_amount_mismatch_or_payment_before_promise_does_not_match():
    assert section(registry.build([promise(), paid(amount="61.00")], {}, {}, TODAY), "b:")[0].section == "overdue"
    assert section(registry.build([promise(), paid(date="2026-09-25")], {}, {}, TODAY), "b:")[0].section == "overdue"


def test_unknown_amount_escrow_uses_default_delay_and_user_confirmation():
    p = promise(debtor="Office notarial", debtor_kind="notary_escrow", amount=None, currency=None,
                promised_on="2025-03-03", promised_within_days=None, reason="séquestre")
    (it,) = section(registry.build([p], {}, {}, TODAY), "b:")
    assert it.section == "overdue" and it.amount is None and it.due_date == date(2025, 3, 18)
    confirmed = registry.build([p], {}, {it.key: "received"}, TODAY)
    assert section(confirmed, "b:")[0].section == "received"
    not_received = registry.build([p], {}, {it.key: "not_received"}, TODAY)
    assert section(not_received, "b:")[0].confidence == "high"


def test_duplicate_promises_across_threads_are_merged():
    items = registry.build([promise(), promise(thread_id="t9")], {}, {}, TODAY)
    assert len(section(items, "b:")) == 1


def flight_fact(**kw):
    base = dict(kind="flight", thread_id="f1", flight_number="TO1234", airline_iata="TO",
                booking_reference="ABC123", origin_iata="ORY", destination_iata="TUN",
                scheduled_departure_local="2026-03-10T10:25", scheduled_arrival_local="2026-03-10T12:40",
                passengers=2, taxes_per_passenger="42.30", total_paid=None, currency="EUR",
                delay_announced=False, announced_new_departure_local=None, cancelled=False,
                cancellation_notice_days=None, travelled="unknown", reason_given=None)
    base.update(kw)
    return base


def test_unused_ticket_taxes_matched_by_booking_reference():
    facts = [flight_fact(travelled="no"),
             paid(payer="AIRLINE EXAMPLE", amount="84.60", date="2026-03-14", reference="ABC123")]
    (it,) = section(registry.build(facts, {}, {}, TODAY), "a-taxes")
    assert it.section == "received" and it.amount == Money(Decimal("84.60"), "EUR")
    (claim,) = section(registry.build([flight_fact(travelled="no")], {}, {}, TODAY), "a-taxes")
    assert claim.section == "to_claim" and claim.amount == Money(Decimal("84.60"), "EUR")


def test_flight_emails_are_merged_and_verified():
    facts = [flight_fact(), flight_fact(thread_id="f2", delay_announced=True,
                                        announced_new_departure_local="2026-03-10T13:00")]
    # No status yet: an announced delay asks for verification
    (it,) = section(registry.build(facts, {}, {}, TODAY), "a-261")
    assert it.section == "needs_confirmation" and "verify-flights" in it.action
    s = FlightStatus("aerodatabox", "Arrived", "ORY", "TUN", "2026-03-10T11:40Z", "2026-03-10T15:02Z",
                     "in_block", True)
    (it,) = section(registry.build(facts, {("TO1234", "2026-03-10"): [s]}, {}, TODAY), "a-261")
    assert it.section == "to_claim" and it.amount == Money(Decimal("500"), "EUR")
    assert it.deadline_legal == date(2031, 3, 10)


def test_flight_without_signal_and_without_status_is_silent():
    assert not section(registry.build([flight_fact()], {}, {}, TODAY), "a-261")


def test_future_flights_are_ignored():
    assert not registry.build([flight_fact(scheduled_departure_local="2026-12-24T08:00",
                                           delay_announced=True)], {}, {}, TODAY)


def test_option_window_from_legal_basis():
    f = dict(kind="option_window", thread_id="w", provider="Opérateur Box", trigger="price_increase",
             monthly_delta="3,00", currency="EUR", notified_on="2026-10-05", window_months=None,
             legal_basis="L.224-33")
    (it,) = registry.build([f], {}, {}, TODAY)
    assert it.section == "window" and it.deadline_operator == date(2027, 2, 5)
    assert it.amount == Money(Decimal("36.00"), "EUR")
    assert registry.build([f], {}, {}, date(2027, 2, 6)) == []


def test_contract_end_is_watched_then_dropped():
    f = dict(kind="contract_end", thread_id="c", provider="Salle de sport", contract_label=None,
             end_date="2026-11-05", requested_on="2026-10-08")
    (it,) = registry.build([f], {}, {}, TODAY)
    assert it.section == "watch" and "05/11/2026" in it.action
    assert registry.build([f], {}, {}, date(2027, 3, 1)) == []


def test_ordinary_transfers_are_not_listed_as_recovered():
    items = registry.build([paid(payer="Un ami", is_refund=False)], {}, {}, TODAY)
    assert items == []


def test_report_renders():
    from dibs.report import render
    text = render(registry.build([promise(), flight_fact(travelled="no")], {}, {}, TODAY), TODAY)
    assert "Promises not kept" in text and "62,40 €" in text and "not legal advice" in text


def test_drafts_exist_for_every_actionable_family():
    from dibs.drafts import draft
    facts = [promise(), flight_fact(travelled="no"),
             dict(kind="option_window", thread_id="w", provider="Box", trigger="price_increase",
                  monthly_delta="3", currency="EUR", notified_on="2026-10-05", window_months=4,
                  legal_basis=None),
             dict(kind="contract_end", thread_id="c", provider="Gym", contract_label=None,
                  end_date="2026-11-05", requested_on=None)]
    for it in registry.build(facts, {}, {}, TODAY):
        letter = draft(it)
        assert letter.startswith("Objet") and "[Prénom Nom]" in letter
