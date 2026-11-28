"""Money handling: Decimal amounts with an ISO 4217 currency. Never floats."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

_SYMBOLS = {"€": "EUR", "£": "GBP", "$": "USD"}


@dataclass(frozen=True, order=True)
class Money:
    amount: Decimal
    currency: str

    def __post_init__(self) -> None:
        if not isinstance(self.amount, Decimal):
            raise TypeError("Money.amount must be a Decimal")
        if len(self.currency) != 3 or not self.currency.isupper():
            raise ValueError(f"invalid ISO 4217 currency: {self.currency!r}")

    def __add__(self, other: Money) -> Money:
        if other.currency != self.currency:
            raise ValueError("cannot add amounts in different currencies")
        return Money(self.amount + other.amount, self.currency)

    def __mul__(self, factor: int) -> Money:
        return Money(self.amount * factor, self.currency)

    def close_to(self, other: Money, tolerance: Decimal = Decimal("0.01")) -> bool:
        return self.currency == other.currency and abs(self.amount - other.amount) <= tolerance

    def format(self) -> str:
        q = self.amount.quantize(Decimal("0.01"))
        whole, _, cents = f"{q:f}".partition(".")
        sign = "-" if whole.startswith("-") else ""
        whole = whole.lstrip("-")
        grouped = f"{int(whole):,}".replace(",", " ")
        symbol = {"EUR": "€", "GBP": "£", "USD": "$"}.get(self.currency, self.currency)
        return f"{sign}{grouped},{cents} {symbol}"


def parse_decimal(text: str | None) -> Decimal | None:
    """Parse amounts written the French or English way: '62,40', '1 234,56', '1,234.56', '84.60'."""
    if text is None:
        return None
    s = re.sub(r"[^\d,.\-]", "", str(text).replace(" ", "").replace("\xa0", "").replace(" ", ""))
    if not s or s in {"-", ".", ","}:
        return None
    if "," in s and "." in s:
        # The last separator is the decimal one.
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        head, _, tail = s.rpartition(",")
        s = f"{head.replace(',', '')}.{tail}" if len(tail) != 3 else s.replace(",", "")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def parse_money(amount: str | None, currency: str | None) -> Money | None:
    value = parse_decimal(amount)
    if value is None:
        return None
    cur = (currency or "").strip().upper()
    cur = _SYMBOLS.get(cur, cur)
    if len(cur) != 3:
        return None
    return Money(value, cur)
