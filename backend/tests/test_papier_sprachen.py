"""►►► **Jeder Satz auf einem Papier steht in jeder Sprache** (``domain/tongue``). ◄◄◄

Der deutsche Text ist der Schlüssel. Geprüft wird: jeder feste Text in ``say`` hat in jeder Sprache eine Übersetzung mit denselben
Werten, kein Eintrag ist verwaist, keiner steht zweimal, und jeder Aufruf nennt einen festen Text oder eine angemeldete Liste (``TABLES``).
"""

import ast
import json
import re
from pathlib import Path

import pytest

from app.domain import communication, countries, incoterms, loop, money, papers, tongue, vat_place
from app.domain import conformity as dk
from app.domain import steps as ds
from app.services import a4, credits, invoices, legal, mail_link, offers, payments, replacing

APP = Path(__file__).resolve().parent.parent / "app"
OTHERS = [x for x in tongue.LANGUAGES if x != tongue.SOURCE]


def _tables() -> set[str]:
    """Was über eine Variable gesagt wird (``say(word)``): die Listen der Fachschicht, aus denen das Wort kommt."""
    out: set[str] = set(mail_link.BUTTONS)                                       # der Knopf der Mail
    out |= {x for pair in legal.KINDS.values() for x in pair}                     # das Wort und der Titel eines Rechtstexts
    out |= set(ds.DEVIATIONS.values())                                           # Abweichungen im Prüfprotokoll
    out |= {*dk.MACHINES, *(x for act in dk.ACTS.values() for x in act[1:])}      # Vorschriften auf der Konformitätserklärung
    return out | _money_tables()


def _money_tables() -> set[str]:
    """Die Geldpapiere und ihre Mails: Arten, Steuercodes mit Pflichtsatz, Einheiten, Wege, Gründe, Länder, Sätze."""
    codes = money.CODES.values()
    return {
        invoices.NO_NUMBER, invoices.ART, invoices.REFERENCE, offers.ART, credits.ART, credits.NEW_OPEN, credits.FEE_BACK,
        payments.RECEIPT_ART, payments.RECEIPT_CREDIT_ART,
        money.EVENT_WORDS[money.DEPOSIT], money.EVENT_WORDS[money.PARTIAL], *(c.word for c in codes),
        *(c.note for c in codes if c.note), vat_place.NOTE_SHIFT, *money.RATE_SOURCES, *money.ZERO_REASONS.values(),
        *money.UNITS, *money.METHODS.values(), *money.CREDIT_REASONS, money.STORNO_REASON, replacing.REASON, money.FEE_TEXT,
        money.FEE_KINDS[money.FEE_DAMAGES], money.PROFORMA_NOTE, incoterms.LABEL, *loop.EVERY_WORDS.values(),
        *(x for iso, x in countries.NAMES.items() if iso != "CH"), communication.greeting("{name}"),
        papers.INVOICE_NOUN, papers.PROFORMA_WORD, papers.PROFORMA_LEAD, papers.PROFORMA_TOTAL, papers.CREDIT_LEAD,
        papers.STORNO_LEAD, *papers.STORNO_PAPERS.values(), papers.REPLACE_LEAD, *papers.REMIND_LEVELS, *papers.REMINDER_LEADS,
        *papers.MAIL_LEADS.values()}


def _said() -> set[str]:
    out = _tables()
    for file in APP.rglob("*.py"):
        text = file.read_text(encoding="utf-8")
        if "say(" not in text or file.name == "tongue.py":
            continue
        for node in ast.walk(ast.parse(text)):
            name = getattr(getattr(node, "func", None), "id", None) or getattr(getattr(node, "func", None), "attr", None)
            if isinstance(node, ast.Call) and name == "say" and node.args and isinstance(node.args[0], ast.Constant):
                out.add(node.args[0].value)
    return out


def _slots(text: str) -> set[str]:
    return set(re.findall(r"\{(\w+)[^}]*\}", text))


@pytest.mark.parametrize("lang", OTHERS)
def test_every_sentence_is_translated(lang):
    book, said = tongue.book(lang), _said()
    assert said - set(book) == set(), "nicht übersetzt"
    assert set(book) - said == set(), "verwaist"
    assert [k for k, v in book.items() if _slots(k) != _slots(v) or not v.strip() or "ß" in v or "·" in v] == []


@pytest.mark.parametrize("lang", OTHERS)
def test_no_sentence_stands_twice(lang):
    keys = [k for f in (APP / "assets" / "papiere" / lang).glob("*.json") for k in json.loads(f.read_text(encoding="utf-8"))]
    assert len(keys) == len(set(keys))


def _doc() -> a4.Doc:
    return a4.Doc(word="X", number="100000001", to=["A"], facts=[], day="01.01.2027", lines=[a4.Line("1", "Y", price="1", amount="1")],
                  total="1.00", rest="1.00", agb=a4.Agb(day="01.01.2027", url="https://x"),
                  payslip=a4.Payslip("CH", ["A"], [], "R", "CHF", "1.00", "I", "<svg/>"))


@pytest.mark.parametrize("lang", tongue.LANGUAGES)
def test_the_paper_speaks_one_language(lang):
    with tongue.speaking(lang):
        html = a4.render(_doc())
    assert a4.language_of(html) == lang
    assert tongue.current() == tongue.SOURCE
    german = [k for k in ("Seite 1", "Empfangsschein", "Noch zu bezahlen", "Bezeichnung") if k in html]
    assert bool(german) == (lang == "de")
