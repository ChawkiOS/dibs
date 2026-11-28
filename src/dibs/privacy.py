"""Mask sensitive identifiers before any text is sent to an external API."""

from __future__ import annotations

import re

MASK = "[MASKED]"

_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){2,7}(?:[ ]?[A-Z0-9]{1,4})?\b")
_CARD_CANDIDATE = re.compile(r"\b(?:\d[ -]?){12,18}\d\b")
_PHONE = re.compile(r"(?<!\w)(?:\+\d{1,3}[ .-]?)?(?:\(0\)[ .-]?)?\d(?:[ .-]?\d{2}){4}(?!\w)")


def _luhn_ok(digits: str) -> bool:
    total, parity = 0, len(digits) % 2
    for i, ch in enumerate(digits):
        d = int(ch)
        if i % 2 == parity:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def _mask_card(m: re.Match[str]) -> str:
    digits = re.sub(r"\D", "", m.group(0))
    return MASK if 13 <= len(digits) <= 19 and _luhn_ok(digits) else m.group(0)


def mask(text: str) -> str:
    text = _IBAN.sub(MASK, text)
    text = _CARD_CANDIDATE.sub(_mask_card, text)
    text = _PHONE.sub(MASK, text)
    return text
