from datetime import date
from decimal import Decimal

import pytest

from dibs.money import Money, parse_decimal, parse_money
from dibs.prefilter import classify
from dibs.privacy import MASK, mask


@pytest.mark.parametrize("text,expected", [
    ("62,40", "62.40"), ("84.60", "84.60"), ("1 234,56", "1234.56"), ("1,234.56", "1234.56"),
    ("€84.60", "84.60"), ("331,00 €", "331.00"), ("1.234,56", "1234.56"), ("12,000", "12000"),
])
def test_parse_decimal(text, expected):
    assert parse_decimal(text) == Decimal(expected)


def test_parse_money_rejects_bad_currency_and_floats():
    assert parse_money("10", "€") == Money(Decimal("10"), "EUR")
    assert parse_money("10", "euros") is None
    with pytest.raises(TypeError):
        Money(10.0, "EUR")  # type: ignore[arg-type]


def test_money_never_mixes_currencies():
    with pytest.raises(ValueError):
        Money(Decimal(1), "EUR") + Money(Decimal(1), "GBP")
    assert Money(Decimal("400"), "EUR").format() == "400,00 €"
    assert Money(Decimal("1234.5"), "EUR").format() == "1 234,50 €"


@pytest.mark.parametrize("sender,subject,expected", [
    ("Transavia <TIP@transavia.com>", "Votre vol est retardé", "airline"),
    ("noreply@e.transavia.com", "-20% sur tous les vols", None),          # marketing
    ("Office notarial <x@paris.notaires.fr>", "Rendez-vous", "real_estate"),
    ("agent@agence-immo.fr", "RE: Restitution de l'apport", "signal"),     # unknown sender, strong subject
    ("ami@gmail.com", "On se voit samedi ?", None),
    ("service@paypal.fr", "Vous avez reçu un remboursement", "payment"),
])
def test_prefilter(sender, subject, expected):
    assert classify(sender, subject) == expected


def test_mask_iban_card_phone_but_not_amounts_or_dates():
    text = ("IBAN FR76 3000 6000 0112 3456 7890 189, carte 4111 1111 1111 1111, "
            "tel +33 7 12 34 56 78. Montant 62,40 € le 02/10/2026, vol XY1234.")
    out = mask(text)
    assert "FR76" not in out and "4111 1111" not in out and "12 34 56 78" not in out
    assert out.count(MASK) == 3
    assert "62,40 €" in out and "02/10/2026" in out and "XY1234" in out


def test_rules_files_are_complete():
    from dibs.rules import all_rule_ids, load_rule, stale_rules
    ids = all_rule_ids()
    assert "eu/air_261_2004" in ids
    for rid in ids:
        assert load_rule(rid)["source_urls"]
    assert stale_rules(date(2026, 12, 1)) == []
