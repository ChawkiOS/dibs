import mailbox
from email.message import EmailMessage
from types import SimpleNamespace

from dibs.collectors import html_to_text
from dibs.collectors.mbox import read_mbox
from dibs.db import Store
from dibs.extract import Extractor, render_thread
from dibs.models import PromisedPayment, ThreadFacts
from dibs.verifiers.flight_status import parse_aerodatabox


def _msg(sender, subject, html=None, text=None, thrid="1700000000000000001"):
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = sender, "me@example.com", subject
    m["Date"] = "Wed, 02 Oct 2026 15:15:14 +0200"
    m["Message-ID"] = f"<{abs(hash(subject))}@example.com>"
    m["X-GM-THRID"] = thrid
    if text:
        m.set_content(text)
    if html:
        m.add_alternative(html, subtype="html") if text else m.set_content(html, subtype="html")
    return m


def test_mbox_import_filters_and_threads(tmp_path):
    path = tmp_path / "Takeout.mbox"
    box = mailbox.mbox(str(path))
    box.add(_msg("Assureur <relationclient@directassurance.fr>", "Re: résiliation contrat",
                 text="Vous serez remboursé de 62.40 euros sous 15 jours."))
    box.add(_msg("ami@gmail.com", "Dîner samedi", text="Salut !", thrid="2"))
    box.add(_msg("TIP@transavia.com", "Votre vol est retardé",
                 html="<html><style>p{}</style><p>Nouvelle heure&nbsp;: 18:30</p><a href='https://x.y/z'>ici</a></html>",
                 thrid="3"))
    box.flush()
    box.close()

    kept = [e for _, e in read_mbox(path) if e]
    assert [e["category"] for e in kept] == ["insurer", "airline"]
    assert kept[0]["thread_id"] == "gm:1700000000000000001"
    assert kept[0]["date_utc"] == "2026-10-02T13:15:14+00:00"
    assert "18:30" in kept[1]["body"] and "p{}" not in kept[1]["body"]

    store = Store(tmp_path / "db.sqlite3")
    assert all(store.upsert_email(e) for e in kept)
    assert not store.upsert_email(kept[0])  # idempotent
    assert len(store.threads()) == 2


def test_html_to_text_skips_styles():
    assert html_to_text("<head><title>x</title></head><style>a{}</style><p>Bonjour</p>").strip() == "Bonjour"


def test_render_thread_masks_identifiers():
    rows = [dict(message_id="m", thread_id="t", date_utc="2026-10-02", sender="a@b.fr", subject="IBAN",
                 body="Votre IBAN FR76 3000 6000 0112 3456 7890 189 sera crédité.")]
    assert "FR76" not in render_thread(rows)


def test_extractor_handles_parsed_output_and_refusal():
    facts = ThreadFacts(flights=[], payments_received=[], contract_ends=[], option_windows=[],
                        promised_payments=[PromisedPayment(
                            debtor="X", debtor_kind="insurer", amount="1", currency="EUR",
                            reason="r", reference=None, promised_on="2026-10-02",
                            promised_within_days=15)])
    calls = []

    class FakeMessages:
        def __init__(self, stop):
            self.stop = stop

        def parse(self, **kw):
            calls.append(kw)
            return SimpleNamespace(stop_reason=self.stop, parsed_output=facts)

    rows = [dict(message_id="m", thread_id="t", date_utc="d", sender="s", subject="x", body="b")]
    ok = Extractor("claude-opus-5-5", client=SimpleNamespace(beta=SimpleNamespace(messages=FakeMessages("end_turn"))))
    assert ok.extract(rows) is facts
    assert calls[0]["output_format"] is ThreadFacts and calls[0]["fallbacks"] == "default"
    refused = Extractor("claude-opus-5-5", client=SimpleNamespace(beta=SimpleNamespace(messages=FakeMessages("refusal"))))
    assert refused.extract(rows) is None


AERODATABOX = [{
    "number": "TO 1234", "status": "Arrived",
    "departure": {"airport": {"iata": "ORY"}, "scheduledTime": {"utc": "2026-03-10 08:25Z"}},
    "arrival": {"airport": {"iata": "TUN"},
                "scheduledTime": {"utc": "2026-03-10 11:40Z", "local": "2026-03-10 12:40+01:00"},
                "revisedTime": {"utc": "2026-03-10 15:02Z"},
                "runwayTime": {"utc": "2026-03-10 14:55Z"}},
}]


def test_parse_aerodatabox_prefers_gate_time():
    s = parse_aerodatabox(AERODATABOX, "ORY")
    assert s.actual_arrival_utc == "2026-03-10 15:02Z" and s.arrival_kind == "in_block" and s.final
    only_runway = [dict(AERODATABOX[0], arrival={**AERODATABOX[0]["arrival"], "revisedTime": None})]
    assert parse_aerodatabox(only_runway, None).arrival_kind == "runway"
    assert parse_aerodatabox([], "ORY") is None
