"""Structured facts that Claude extracts from an email thread.

The LLM only *extracts* these facts. Every decision (eligibility, amounts, deadlines)
is computed later by deterministic code in `dibs.rules` and `dibs.registry`.

Amounts are strings (parsed to Decimal by `dibs.money`), dates are ISO strings,
and anything not stated in the emails must be null.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class FlightFact(BaseModel):
    """One flight segment found in the thread (booking, change, delay or cancellation notice)."""

    flight_number: str = Field(description="IATA flight number, e.g. 'AF1234', no spaces")
    airline_iata: str | None = Field(description="2-character IATA airline code, e.g. 'TO'")
    booking_reference: str | None
    origin_iata: str | None = Field(description="3-letter IATA code of the departure airport")
    destination_iata: str | None = Field(description="3-letter IATA code of the arrival airport")
    scheduled_departure_local: str | None = Field(description="YYYY-MM-DDTHH:MM, airport local time")
    scheduled_arrival_local: str | None = Field(description="YYYY-MM-DDTHH:MM, airport local time")
    passengers: int | None = Field(description="Number of passengers on the booking")
    taxes_per_passenger: str | None = Field(description="Airport taxes/fees per passenger, if stated")
    total_paid: str | None
    currency: str | None = Field(description="ISO 4217 code, e.g. EUR")
    delay_announced: bool = Field(description="True if the airline announced a delay")
    announced_new_departure_local: str | None = Field(
        description="New *estimated* departure time announced by the airline (YYYY-MM-DDTHH:MM)"
    )
    cancelled: bool = Field(description="True if the airline cancelled the flight")
    cancellation_notice_days: int | None = Field(
        description="Days between the cancellation notice and the scheduled departure"
    )
    travelled: Literal["yes", "no", "unknown"] = Field(
        description="'no' only if the emails show the passenger did not fly (resale failed, "
        "unused ticket, taxes refund requested, no-show); otherwise 'unknown' unless clearly flown"
    )
    reason_given: str | None = Field(description="Reason given by the airline for a disruption")


class PromisedPayment(BaseModel):
    """Someone wrote that they will pay / refund / return money to the user."""

    debtor: str = Field(description="Who owes the money (company, notary, agency, landlord…)")
    debtor_kind: Literal[
        "merchant", "airline", "rail", "insurer", "telecom", "energy", "platform",
        "notary_escrow", "landlord_deposit", "bank", "public_body", "other"
    ]
    amount: str | None = Field(description="Promised amount if stated, else null")
    currency: str | None
    reason: str = Field(description="Short reason, e.g. 'pro-rata refund after cancelling car insurance'")
    reference: str | None = Field(description="Order, contract or case reference if stated")
    promised_on: str = Field(description="YYYY-MM-DD date of the email containing the promise")
    promised_within_days: int | None = Field(
        description="Delay stated in the email, in days ('sous 15 jours' -> 15; '2 semaines' -> 14)"
    )


class PaymentReceived(BaseModel):
    """Evidence that money actually reached the user (or was issued to them)."""

    payer: str = Field(description="Who paid, as named in the email (e.g. 'TRANSAVIA FRANCE')")
    amount: str
    currency: str
    date: str = Field(description="YYYY-MM-DD")
    channel: Literal["bank_statement", "bank_email", "paypal", "klarna", "card_refund",
                     "debtor_notice", "other"] = Field(
        description="'debtor_notice' when only the payer says it has sent the money"
    )
    reference: str | None
    is_refund: bool = Field(
        description="True for a refund, compensation, deposit return or sale payout owed to the "
        "user; false for ordinary transfers (friends, salary, own accounts)"
    )


class ContractEnd(BaseModel):
    """A contract or subscription was terminated."""

    provider: str
    contract_label: str | None
    end_date: str = Field(description="Effective end date YYYY-MM-DD (notice period included)")
    requested_on: str | None = Field(description="YYYY-MM-DD when termination was requested/confirmed")


class OptionWindow(BaseModel):
    """A time-limited right the user can exercise, e.g. free termination after a price increase."""

    provider: str
    trigger: Literal["price_increase", "contract_change", "other"]
    monthly_delta: str | None = Field(description="Monthly price change if stated")
    currency: str | None
    notified_on: str = Field(description="YYYY-MM-DD date of the notification email")
    window_months: int | None = Field(description="Length of the window if stated, in months")
    legal_basis: str | None = Field(description="Legal article cited in the email, e.g. 'L.224-33'")


class ThreadFacts(BaseModel):
    flights: list[FlightFact]
    promised_payments: list[PromisedPayment]
    payments_received: list[PaymentReceived]
    contract_ends: list[ContractEnd]
    option_windows: list[OptionWindow]

    def as_rows(self) -> list[tuple[str, dict]]:
        rows: list[tuple[str, dict]] = []
        for kind, items in (
            ("flight", self.flights),
            ("promised_payment", self.promised_payments),
            ("payment_received", self.payments_received),
            ("contract_end", self.contract_ends),
            ("option_window", self.option_windows),
        ):
            rows.extend((kind, item.model_dump()) for item in items)
        return rows
