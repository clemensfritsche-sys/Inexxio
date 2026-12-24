"""►►► **Welche Angaben eine Rechnung braucht** – von unserer Gesellschaft und vom Empfänger (MWSTG Art. 26, OR 958f). ◄◄◄

EINE Stelle für jede Rechnung (Schluss, Anzahlung, Teil, Stornogebühr): die Anschrift, mit Steuer die MWST-Nummer, solange
sie Geld fordert die IBAN (``assert_payable``), und dass
wir an dem Tag überhaupt steuerpflichtig sind (``vat_return.LIABLE_FROM``). **Nicht** für Offerte, Quittung, Gutschrift und eine
Kartenzahlung – die Offerte fordert nichts, und Geld, das da ist, wird nie abgewiesen (``periods.booking_period`` bucht es
in die erste Periode mit Steuer). Was hier fehlt, trägt man an der Gesellschaft ein; das Feld heisst ``company.<Feld>``."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Iterable, Optional

from ..core import clock
from ..domain import money, vat_return
from ..domain.errors import Invalid
from . import sites

#: Die Pflichtangaben der Anschrift: Feld → Wort.
ADDRESS: dict[str, str] = {"street": "Strasse", "zip_code": "PLZ", "city": "Ort"}

Problem = Optional[tuple[Optional[str], str]]


def _empty(company: Any, field: str) -> bool:
    return not str(getattr(company, field, None) or "").strip()


def _missing(company: Any, field: str, word: str) -> tuple[str, str]:
    name = sites.legal_name(company) or "der Gesellschaft"
    return (f"company.{field}", f"Auf der Rechnung fehlt unsere Angabe «{word}» – trage sie an der Gesellschaft «{name}» ein "
                                "(ERP, Gesellschaft), dann geht die Rechnung.")


def _taxed(codes: Iterable[str], day: date) -> bool:
    """Trägt einer der Codes an dem Tag Steuer? (Ausfuhr, Ausland, Schadenersatz nicht.)"""
    for code in codes:
        try:
            if money.rate_of(code, day) > 0:
                return True
        except ValueError:                    # kein Satz für den Tag – das sagt ``money.rate_problem``
            continue
    return False


def problem(company: Any, codes: Iterable[str], day: date, last: Optional[date] = None) -> Problem:
    """►► **Warum diese Gesellschaft (noch) keine Rechnung stellen kann** – (Feld, Satz) oder ``None``. ``day`` = das
    Datum der Rechnung, ``last`` = der letzte Tag der Leistung. ◄◄"""
    taxed, start = _taxed(codes, last or day), clock.day(vat_return.LIABLE_FROM)
    if taxed and day < vat_return.LIABLE_FROM:
        return None, (f"Steuerpflichtig sind wir erst ab dem {start} – vorher weist keine Rechnung MWST aus. Stelle sie ab "
                      f"dem {start}. Eine Zahlung lässt sich schon vorher erfassen.")
    if taxed and last is not None and last < vat_return.LIABLE_FROM:
        return "service_to", (f"Die Leistung liegt ganz vor dem {start}, da waren wir noch nicht steuerpflichtig – sie trägt "
                              "keine MWST. Prüfe den Leistungszeitraum; stimmt er, kläre die Rechnung mit dem Treuhänder.")
    for field, word in ADDRESS.items():
        if _empty(company, field):
            return _missing(company, field, word)
    if taxed and _empty(company, "vat_number"):
        return _missing(company, "vat_number", "MWST-Nummer")
    return None


def party_problem(bill: dict[str, Any]) -> Problem:
    """►► **Wem die Rechnung gilt, muss darauf stehen: Name und Ort** (MWSTG Art. 26 Abs. 2 Bst. b) – (Feld, Satz) oder ``None``. ◄◄
    Die Strasse verlangt das Gesetz nicht, sie hält nicht an. Eine Ausnahme für kleine Beträge gibt es nicht: die gilt nur für
    Kassenzettel bis CHF 400 (Abs. 3), und den schreibt das ERP nicht. ``bill`` = ``money.billing``."""
    if str(bill.get("city") or "").strip():
        return None
    where = "für die Firma" if bill.get("business") else "privat"
    return "party", (f"Auf der Rechnung fehlt der Ort von «{bill.get('name') or 'der Partei'}»: {where} ist keine Anschrift mit Ort "
                     "erfasst. Erfasse zuerst die Anschrift an der Person, dann geht die Rechnung.")


def payable_problem(company: Any) -> Optional[str]:
    """Der Satz, solange die IBAN der Gesellschaft fehlt – sonst ``None``. ↔ ``assert_payable``."""
    if not _empty(company, "iban"):
        return None
    name = sites.legal_name(company) or "der Gesellschaft"
    return (f"Es fehlt die IBAN der Firma «{name}», so kann der Kunde die Rechnung nicht bezahlen. Trage sie an der "
            "Gesellschaft ein (ERP, Gesellschaft), dann geht die Rechnung. Ist schon bar bezahlt: erfasse zuerst die Zahlung.")


def assert_payable(company: Any, rest: Decimal) -> None:
    """►► **Ohne IBAN geht keine Rechnung hinaus, die noch Geld fordert** (Inhaber 24.12.2026) – jede Art, auch die
    Stornogebühr, ohne Ausnahme für die Karte: ohne Zahlteil und Bankverbindung kann der Kunde nicht bezahlen. Frei ist, was
    nichts mehr fordert (``rest`` 0), dazu Offerte, Gutschrift und jede Vorschau. ◄◄"""
    why = payable_problem(company) if rest > 0 else None
    if why:
        raise Invalid(why, field="company.iban")


def assert_ready(company: Any, codes: Iterable[str], day: date, last: Optional[date] = None, *, bill: dict[str, Any]) -> None:
    """``problem`` und ``party_problem`` als Tor – abgewiesen am Feld."""
    found = problem(company, codes, day, last) or party_problem(bill)
    if found:
        raise Invalid(found[1], field=found[0])
