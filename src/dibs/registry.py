"""The register of money that should come back to the user.

Every claim, whatever its family, becomes an `Item` with an explicit state. The register is
recomputed from stored facts on every run (deterministic, no hidden state), and user
confirmations ("I received it") override what the emails can show.

Families: A ignored rights · B promises not kept · C ended contracts still billed ·
D time-limited options · E dormant balances · F overpayments.
"""

from __future__ import annotations

import calendar
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Literal

from dibs.money import Money, parse_money
from dibs.rules import air261, load_rule
from dibs.verifiers.flight_status import FlightStatus

Section = Literal["overdue", "to_claim", "needs_confirmation", "window", "watch", "expected",
                  "received", "not_eligible"]

_STOPWORDS = {"france", "sas", "sa", "sarl", "the", "and", "les", "des", "service", "client",
              "clients", "group", "groupe", "international", "europe", "assurance", "assurances"}


@dataclass
class Item:
    key: str
    family: str
    section: Section
    title: str
    amount: Money | None
    reason: str
    action: str
    debtor: str | None = None
    due_date: date | None = None
    deadline_operator: date | None = None
    deadline_legal: date | None = None
    confidence: str = "medium"
    threads: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Payment:
    idx: int
    payer: str
    money: Money
    on: date
    channel: str
    reference: str | None
    thread_id: str
    is_refund: bool


# --- helpers ---------------------------------------------------------------

def _d(value: Any) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def add_months(d: date, months: int) -> date:
    m = d.month - 1 + months
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def name_tokens(name: str | None) -> set[str]:
    folded = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    return {t for t in re.split(r"[^a-z0-9]+", folded) if len(t) >= 3 and t not in _STOPWORDS}


def same_party(a: str | None, b: str | None) -> bool:
    return bool(name_tokens(a) & name_tokens(b))


def _norm_ref(ref: str | None) -> str:
    return re.sub(r"[^A-Z0-9]", "", (ref or "").upper())


def _key(*parts: Any) -> str:
    raw = ":".join(str(p) for p in parts)
    return re.sub(r"[^a-z0-9:.\-]", "", unicodedata.normalize("NFKD", raw).encode("ascii", "ignore")
                  .decode().lower())


def _payments(facts: Iterable[dict]) -> list[Payment]:
    out, seen = [], set()
    for f in facts:
        if f["kind"] != "payment_received":
            continue
        money, on = parse_money(f.get("amount"), f.get("currency")), _d(f.get("date"))
        if not money or not on:
            continue
        dedupe = (_key(f.get("payer")), money, on)
        if dedupe in seen:
            continue
        seen.add(dedupe)
        out.append(Payment(len(out), f.get("payer") or "", money, on, f.get("channel") or "other",
                           f.get("reference"), f["thread_id"], bool(f.get("is_refund", True))))
    return out


def match_payment(debtor: str | None, amount: Money | None, since: date, reference: str | None,
                  payments: list[Payment], used: set[int]) -> Payment | None:
    """Find evidence that a promised amount was paid. Exact amount when known."""
    ref = _norm_ref(reference)
    best = None
    for p in payments:
        if p.idx in used or p.on < since:
            continue
        ref_ok = bool(ref) and _norm_ref(p.reference) == ref
        party_ok = same_party(p.payer, debtor)
        if amount is not None and not p.money.close_to(amount):
            continue
        if not (ref_ok or party_ok):
            continue
        if best is None or ref_ok:
            best = p
            if ref_ok:
                break
    return best


# --- builders --------------------------------------------------------------

def _promises(facts: list[dict], payments: list[Payment], used: set[int],
              confirmations: dict[str, str], today: date) -> list[Item]:
    rules = load_rule("fr/promised_payment_defaults")
    items, seen = [], set()
    for f in facts:
        if f["kind"] != "promised_payment":
            continue
        promised_on = _d(f.get("promised_on"))
        if not promised_on:
            continue
        amount = parse_money(f.get("amount"), f.get("currency"))
        key = _key("B", f.get("debtor"), amount.amount if amount else "?", promised_on)
        if key in seen:
            continue
        seen.add(key)
        days = f.get("promised_within_days") or rules["default_days"].get(f.get("debtor_kind"), 30)
        due = promised_on + timedelta(days=days)
        title = f"{f.get('debtor')} — {f.get('reason')}"
        common = dict(key=key, family="B", title=title, amount=amount, debtor=f.get("debtor"),
                      due_date=due, threads=[f["thread_id"]])

        confirmed = confirmations.get(key)
        match = match_payment(f.get("debtor"), amount, promised_on, f.get("reference"), payments, used)
        if confirmed == "received" or match:
            if match:
                used.add(match.idx)
            how = "confirmed by you" if not match else f"{match.money.format()} on {match.on:%d/%m/%Y} ({match.channel})"
            items.append(Item(section="received", reason=f"payment found: {how}", action="—",
                              confidence="high", **common))
        elif today > due + timedelta(days=rules["grace_days"]):
            sure = confirmed == "not_received"
            items.append(Item(
                section="overdue",
                reason=(f"promised on {promised_on:%d/%m/%Y}, due {due:%d/%m/%Y}; "
                        + ("you confirmed nothing arrived" if sure else "no proof of payment found in your emails")),
                action=("send the reminder (dibs draft)" if sure else
                        f"check your bank statement, then: dibs confirm {key} received  (or not_received)"),
                confidence="high" if sure else "medium", **common))
        else:
            items.append(Item(section="expected", reason=f"due {due:%d/%m/%Y}",
                              action="nothing to do yet", **common))
    return items


def merge_flights(facts: list[dict]) -> list[dict]:
    merged: dict[tuple[str, str], dict] = {}
    for f in facts:
        if f["kind"] != "flight" or not f.get("flight_number"):
            continue
        day = (f.get("scheduled_departure_local") or "")[:10]
        if not day:
            continue
        k = (f["flight_number"].replace(" ", "").upper(), day)
        cur = merged.setdefault(k, {"threads": []})
        cur["threads"].append(f["thread_id"])
        for field_name, value in f.items():
            if field_name in {"thread_id", "kind"} or value in (None, "", "unknown"):
                continue
            if field_name in {"delay_announced", "cancelled"}:
                cur[field_name] = cur.get(field_name) or value
            elif field_name == "travelled":
                cur[field_name] = "no" if "no" in (value, cur.get(field_name)) else value
            else:
                cur[field_name] = value  # later emails (changes) win
        cur["flight_number"], cur["_date"] = k
    return list(merged.values())


def _flights(facts: list[dict], payments: list[Payment], used: set[int],
             statuses: dict[tuple[str, str], list[FlightStatus]],
             confirmations: dict[str, str], today: date) -> list[Item]:
    items = []
    for fl in merge_flights(facts):
        day = _d(fl["_date"])
        if not day or day >= today:
            continue
        number, pax = fl["flight_number"], fl.get("passengers") or 1
        route = f"{fl.get('origin_iata') or '?'} → {fl.get('destination_iata') or '?'}"
        title = f"Vol {number} {route}, {day:%d/%m/%Y}"
        threads = fl["threads"]

        if fl.get("travelled") == "no":
            per_pax = parse_money(fl.get("taxes_per_passenger"), fl.get("currency"))
            amount = per_pax * pax if per_pax else None
            key = _key("A-taxes", number, day)
            match = match_payment(None, amount, day - timedelta(days=60), fl.get("booking_reference"),
                                  payments, used)
            if match or confirmations.get(key) == "received":
                if match:
                    used.add(match.idx)
                items.append(Item(key, "A", "received", f"Taxes billet non utilisé — {title}",
                                  match.money if match else amount, "refund found", "—",
                                  confidence="high", threads=threads))
            else:
                items.append(Item(key, "A", "to_claim", f"Taxes billet non utilisé — {title}", amount,
                                  "ticket not used; airport taxes are refundable"
                                  + ("" if amount else " (amount on your invoice)"),
                                  "request the tax refund from the airline (dibs draft)",
                                  deadline_legal=air261.prescription_deadline(day), threads=threads))
            continue

        flight_statuses = statuses.get((number, fl["_date"]), [])
        ev = air261.evaluate(fl, flight_statuses)
        key = _key("A-261", number, day)
        base = dict(key=key, family="A", title=title, threads=threads,
                    deadline_legal=air261.prescription_deadline(day))
        if confirmations.get(key) == "received":
            items.append(Item(section="received", amount=ev.total, reason="confirmed by you",
                              action="—", **base))
        elif ev.verdict == air261.Verdict.ELIGIBLE:
            items.append(Item(section="to_claim", amount=ev.total, confidence=ev.confidence,
                              reason=f"EC 261: {ev.reason}; {pax} passenger(s)"
                              + (f"; {'; '.join(ev.notes)}" if ev.notes else ""),
                              action="send the claim to the airline (dibs draft)", **base))
        elif ev.verdict == air261.Verdict.NEEDS_CONFIRMATION or (
            ev.verdict == air261.Verdict.UNKNOWN and (fl.get("delay_announced") or fl.get("cancelled"))
        ):
            action = ("run: dibs verify-flights" if not flight_statuses
                      else "add a second source or proof of arrival time")
            items.append(Item(section="needs_confirmation", amount=ev.total, reason=ev.reason,
                              action=action, **base))
        elif ev.verdict in (air261.Verdict.NOT_ELIGIBLE, air261.Verdict.OUT_OF_SCOPE):
            items.append(Item(section="not_eligible", amount=None, reason=ev.reason, action="—",
                              confidence="high", **base))
    return items


def _contracts(facts: list[dict], today: date) -> list[Item]:
    items, seen = [], set()
    for f in facts:
        if f["kind"] != "contract_end":
            continue
        end = _d(f.get("end_date"))
        key = _key("C", f.get("provider"), end)
        if not end or key in seen or today > end + timedelta(days=90):
            continue
        seen.add(key)
        label = f" ({f['contract_label']})" if f.get("contract_label") else ""
        items.append(Item(key, "C", "watch", f"{f.get('provider')}{label} — résilié", None,
                          f"effective end {end:%d/%m/%Y}",
                          f"any charge after {end:%d/%m/%Y} is not owed: check your statements",
                          debtor=f.get("provider"), threads=[f["thread_id"]]))
    return items


def _windows(facts: list[dict], today: date) -> list[Item]:
    telecom = load_rule("fr/telecom_price_change")
    items, seen = [], set()
    for f in facts:
        if f["kind"] != "option_window":
            continue
        notified = _d(f.get("notified_on"))
        months = f.get("window_months")
        if months is None and "224-33" in (f.get("legal_basis") or ""):
            months = telecom["window_months"]
        if not notified or not months:
            continue
        end = add_months(notified, months)
        key = _key("D", f.get("provider"), notified)
        if key in seen or today > end:
            continue
        seen.add(key)
        delta = parse_money(f.get("monthly_delta"), f.get("currency"))
        items.append(Item(key, "D", "window", f"{f.get('provider')} — hausse de tarif",
                          delta * 12 if delta else None,
                          f"free termination until {end:%d/%m/%Y}"
                          + (f" ({f['legal_basis']})" if f.get("legal_basis") else "")
                          + (f"; +{delta.format()}/month" if delta else ""),
                          "decide: stay, negotiate, or terminate for free",
                          debtor=f.get("provider"), deadline_operator=end, threads=[f["thread_id"]]))
    return items


def build(facts: list[dict], statuses: dict[tuple[str, str], list[FlightStatus]],
          confirmations: dict[str, str], today: date | None = None) -> list[Item]:
    today = today or datetime.now().date()
    payments = _payments(facts)
    used: set[int] = set()
    items = []
    items += _promises(facts, payments, used, confirmations, today)
    items += _flights(facts, payments, used, statuses, confirmations, today)
    items += _contracts(facts, today)
    items += _windows(facts, today)
    # Remaining refunds the user received without a recorded promise (last 12 months).
    for p in payments:
        if (p.idx not in used and p.is_refund and p.channel != "debtor_notice"
                and (today - p.on).days <= 365):
            items.append(Item(_key("R", p.payer, p.money.amount, p.on), "B", "received",
                              f"{p.payer}", p.money, f"received on {p.on:%d/%m/%Y} ({p.channel})",
                              "—", confidence="high", threads=[p.thread_id]))
    return items


def total(items: Iterable[Item], sections: set[str]) -> dict[str, Decimal]:
    out: dict[str, Decimal] = {}
    for it in items:
        if it.section in sections and it.amount:
            out[it.amount.currency] = out.get(it.amount.currency, Decimal(0)) + it.amount.amount
    return out
