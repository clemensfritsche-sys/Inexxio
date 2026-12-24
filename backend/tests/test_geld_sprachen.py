"""►►► **Geldpapiere in der Sprache der Partei** (Inhaber 24.12.2026). ◄◄◄ Jede Art einmal in jeder Sprache gestellt
(``papers_every_kind``): kein deutscher Satz bleibt übrig, die Beträge sind dieselben, der Datensatz bleibt deutsch;
dazu der Wechsel der Sprache nach Offerte, Zusage und Rechnung, die Vorbelegung, die Texte der Mail."""

from __future__ import annotations

import html
import re
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core import clock, report
from app.domain import papers, tongue
from app.domain.errors import Invalid
from app.schemas.money import CreditIn, ServiceIn
from app.services import a4, credits, documents, invoices, mail_link, offers, payments, sending
from app.services import money as beleg
from tests.factories import party
from tests.papers_every_kind import every_paper
from tests.test_geld import line, make_order
from tests.test_geld_herein import _nr, db, staff  # noqa: F401
from tests.test_offerte_schluss import _accept, content

FOREIGN = tuple(x for x in tongue.LANGUAGES if x != tongue.SOURCE)
#: Wörter, die nur deutsch sind – auf keinem fremden Papier (Namen und Positionen der Bühne tragen keines davon).
GERMAN = re.compile(r"\b(Rechnung\w*|\w*rechnung|Offerte|Gutschrift|Quittung|Mahnung|Zahlung\w*|Zahlbar|Auftrag|Menge|Preis|Betrag|"
                    r"Bezeichnung|Netto(?=\W+(?:Normalsatz|zum))|Steuer\w*|MWST|Normalsatz|Ausfuhr|Miete|Muster|vom|bis|und|der|die|"
                    r"das|wir|Sie|Ihre\w*|nicht|Tage|Seite|Stk|Leistung\w*|Zolltarif|Ursprung|Abzug|abzüglich|Deutschland|Kopie)\b")


def _text(db, doc) -> str:  # noqa: F811
    raw = documents.raw_of(db, doc).decode()
    raw = re.sub(r"<(style|svg).*?</\1>", " ", raw[raw.index("<body"):], flags=re.S)
    # Die UID trägt englisch keinen eigenen Zusatz (UIDV: MWST, TVA oder IVA) – sie ist kein deutscher Satz.
    raw = re.sub(r"(CHE-[\d.]+) MWST", r"\1", raw)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "\n", raw)))


def _loud(monkeypatch):
    """Was sonst nur gemeldet wird («nicht übersetzt»), ist hier ein Fehler."""
    def warn(message, **kw):
        assert "nicht übersetzt" not in message, kw
    monkeypatch.setattr(report, "warn", warn)


def _amounts(words: str) -> list[str]:
    return sorted(re.findall(r"−?\d[\d' ]*\.\d\d\b(?!\.)", words))


@pytest.mark.parametrize("lang", FOREIGN)
def test_every_paper_speaks_the_language_of_its_voucher(db, staff, monkeypatch, lang):  # noqa: F811
    """►► Jede Art: Sprache am Blatt, kein deutsches Wort, dieselben Beträge wie deutsch; Art und Name im ERP deutsch. ◄◄"""
    _loud(monkeypatch)
    german = every_paper(db, staff, monkeypatch, "de")
    found = every_paper(db, staff, monkeypatch, lang)
    assert list(found) == list(german) and len(found) >= 21
    for name, doc in found.items():
        words, own = _text(db, doc), _text(db, german[name])
        assert beleg.language_of(db, doc) == lang and beleg.language_of(db, german[name]) == "de"
        assert not GERMAN.search(words), (name, GERMAN.findall(words))
        assert GERMAN.search(own), name                                   # die Suche fände Deutsch
        assert _amounts(words) == _amounts(own), name
        assert doc.art == german[name].art and doc.name.split()[0] == german[name].name.split()[0]


def test_the_german_search_and_the_loud_warning_bite(db, staff, monkeypatch):  # noqa: F811
    """Gegenprobe (Bug-Form): ein Satz ohne Übersetzung wird rot – über die Meldung und über die Wörter."""
    _loud(monkeypatch)
    real = tongue.book
    monkeypatch.setattr(tongue, "book", lambda lang: {k: v for k, v in real(lang).items() if k != "Zahlbar bis"})
    order = _order(db, staff, "fr")
    with pytest.raises(AssertionError):
        invoices.release(db, staff, order.object_id, ServiceIn())
    assert GERMAN.search("N° 1 Zahlbar bis 01.01.2027")


def _order(db, staff, language="de", **kw):  # noqa: F811
    who = party(db, "Kunde")
    who.language = language
    db.flush()
    order = make_order(db, staff, content=content(**kw), customer=who)
    beleg.add_line(db, order.object_id, line(text="Xaa", quantity="1", price="1000"))
    return order


def test_the_voucher_begins_with_the_language_of_the_person(db, staff):  # noqa: F811
    for lang in tongue.LANGUAGES:
        order = _order(db, staff, lang)
        assert beleg.voucher_of(db, order).language == lang
        view = beleg.view(db, order.object_id, staff)
        assert (view["language"], bool(view["language_hint"])) == (lang, lang != "de")
    order = _order(db, staff)
    # Danach gilt der Beleg: ändert die Person ihre Sprache, bleibt er.
    from app.services import people
    people.by_object_id(db, order.party_object_id).language = "it"
    db.flush()
    assert beleg.view(db, order.object_id, staff)["language"] == "de"


def test_an_unknown_language_is_refused_at_its_field(db, staff):  # noqa: F811
    order = _order(db, staff)
    with pytest.raises(Invalid) as e:
        beleg.set_language(db, order.object_id, "es")
    assert e.value.field == "language" and beleg.voucher_of(db, order).language == "de"
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.execute(text("UPDATE vouchers SET language = 'es' WHERE order_id = :o"), {"o": order.id})


def test_the_language_changes_any_time_and_touches_nothing_issued(db, staff):  # noqa: F811
    """►► Offerte deutsch gestellt, Sprache gewechselt: sie bleibt offen und unverändert, die Zusage gilt; nach der Zusage und
    nach der Rechnung geht der Wechsel weiter, das nächste Papier folgt. ◄◄"""
    order = _order(db, staff)
    offer, paper = offers.release(db, staff, order.object_id, None)
    raw, print_ = documents.raw_of(db, paper), offers.fingerprint_of(db, beleg.voucher_of(db, order))
    beleg.set_language(db, order.object_id, "fr")
    v = beleg.voucher_of(db, order)
    assert offers.fingerprint_of(db, v) == print_ and offers.offer_valid(db, v)
    assert offers.current(db, v).id == offer.id
    _accept(db, staff, order)
    assert beleg.edit_problem(db, order, v)                               # die Positionen sind jetzt fest …
    beleg.set_language(db, order.object_id, "it")                          # … die Sprache nicht
    _, bill = invoices.release(db, staff, order.object_id, ServiceIn())
    assert "Fattura" in _text(db, bill) and bill.art == "Rechnung"
    beleg.set_language(db, order.object_id, "en")
    _, note = credits.release(db, staff, order.object_id, CreditIn(invoice=_nr(bill), reason="falscher Betrag", mode="whole", rates=[]))
    assert beleg.language_of(db, note) == "en" and beleg.language_of(db, bill) == "it"
    assert documents.raw_of(db, paper) == raw


def test_the_mail_begins_in_the_language_of_the_voucher(db, staff):  # noqa: F811
    order = _order(db, staff, "fr")
    mail = beleg.view(db, order.object_id, staff)["mail"]
    assert mail["hello"].startswith("Bonjour") and mail["receipt"] == "Quittance"
    assert set(mail["leads"]) == set(papers.MAIL_LEADS)
    assert not [x for x in mail["leads"].values() if GERMAN.search(x)]
    _, bill = invoices.release(db, staff, order.object_id, ServiceIn())
    assert sending.paper_subject(bill, "fr") == f"Facture {_nr(bill)}"
    assert sending.paper_subject(bill) == f"Rechnung {_nr(bill)}"
    beleg.set_language(db, order.object_id, "de")
    mail = beleg.view(db, order.object_id, staff)["mail"]
    assert mail["leads"] == papers.MAIL_LEADS and mail["hello"].startswith("Guten Tag")


def test_the_preview_is_the_paper(db, staff):  # noqa: F811
    """Vorschau und Freigabe gehen durch dieselbe Sprache."""
    order = _order(db, staff, "it")
    shown = invoices.preview(db, order.object_id, ServiceIn())["html"]
    assert a4.language_of(shown) == "it" and "Pagabile entro" in shown


def test_the_next_of_a_repeat_keeps_the_language():
    """Eine Wiederholung erbt sie mit den übrigen Bedingungen (``money.TERMS``)."""
    assert "language" in beleg.TERMS


def test_the_whole_mail_speaks_the_language_of_its_paper(db, staff):  # noqa: F811
    """Bug-Form: Betreff und Satz französisch wie der Beleg, Kopf, Knopf und Gruss deutsch wie die Person – beim Stellen, beim
    späteren Senden und im Entwurf (``GET /messages/letter``) dieselbe Antwort."""
    order = _order(db, staff, "fr")
    person = [order.party_object_id]
    assert mail_link.language_of(db, person) != "it"
    beleg.set_language(db, order.object_id, "it")
    stated = SimpleNamespace(order=order.object_id)
    assert sending.mail_language(db, person, [], stated) == "it"
    _, bill = invoices.release(db, staff, order.object_id, ServiceIn())
    beleg.set_language(db, order.object_id, "de")
    assert sending.mail_language(db, person, [bill]) == "it", "eine frühere Rechnung behält ihre Sprache"
    scan = SimpleNamespace(language=None, mime="application/pdf")
    assert sending.mail_language(db, person, [scan]) == mail_link.language_of(db, person)
    assert sending.mail_language(db, person, [bill, SimpleNamespace(language=None, mime="text/html")]) \
        == mail_link.language_of(db, person), "zwei Sprachen: die der Person"


def test_the_mail_of_a_receipt_speaks_like_the_receipt(db, staff):  # noqa: F811
    """Bug-Form: die Quittung ist deutsch, der Beleg wechselt auf Französisch – ihre Mail begann «Bonjour» unter deutschem Kopf."""
    order = _order(db, staff, "de")
    beleg.voucher_of(db, order)
    payments.record(db, staff, beleg.voucher_of(db, order), day=clock.today(), amount=Decimal("100.00"), method="bank")
    beleg.set_language(db, order.object_id, "fr")
    view = beleg.view(db, order.object_id, staff)
    assert view["mail"]["receipt"] == "Quittance" and view["receipt_mail"]["receipt"] == "Quittung"
    assert view["receipt_mail"]["hello"].startswith("Guten Tag")
