"""►►► **Was ein Modul an Dokumenten erwartet – abgeleitet, nie gespeichert.** ◄◄◄

Eine **Anforderung** ist ein Satz mit Lücken plus die Felder, die gebraucht werden – je
Modultyp einmal (``SENTENCES``). Die Lücken füllt das Modul aus seinen eigenen Angaben
(Partei, Bestellung, Betrag). Offen ist eine Anforderung, solange ihr Pflichtfeld leer ist;
eine Tabelle «offene Anforderungen» gibt es nicht.

Heute fordert die Zeiterfassung an (Nachweis einer Absenz); der Neubau meldet seine Quellen
in ``SOURCES`` an (Bauplan E2: Lieferantenrechnung, Ausfuhrnachweis). Eine offene Anforderung zählt ins «zu tun» des Datensatzes, an dem sie steht.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from typing import Callable, Optional

from sqlalchemy.orm import Session

from ..models import UserProfile
from . import time_book
from ..core import clock
from ..domain import policy


@dataclass(frozen=True)
class Requirement:
    """Ein Dokument, auf das ein Modul wartet."""

    key: str                      # «time.proof:<Eintrag>» – stabil, für die Zuordnung
    label: str                    # «Lieferantenrechnung fehlt»
    sentence: str                 # der Satz der Anforderung, Lücken gefüllt
    fields: tuple[str, ...]       # was die KI ablesen soll
    object_id: int                # wo es erscheint (Auftrag, Person)
    part: Optional[str]           # welcher Teil (``step:<id>``, ``time:<id>``)
    field: str                    # welches Pflichtfeld es füllt
    party_object_id: Optional[int] = None
    expected: dict = field(default_factory=dict)   # was der Code vergleicht (Betrag …)


#: ►►► **Die Sätze – je Art einmal.** ◄◄◄ ``{…}`` sind die Lücken. Eine angemeldete Quelle
#: bringt ihre eigenen mit.
SENTENCES = {
    "time.proof": (
        "Nachweis",
        "{proof} von {party} für die Absenz «{art}» ab {day}.",
        ("Datum", "Gültig von", "Gültig bis")),
    "pay.expense": (
        "Spesenquittung",
        "Eine Quittung für Auslagen von {party} (Bahn, Hotel, Essen, Material) – mit dem "
        "Gesamtbetrag, der MWST in Franken (alle Sätze zusammen; steht keine darauf, leer) und dem Datum der Quittung.",
        ("Gesamtbetrag", "MWST-Betrag", "Datum")),
}


#: ►►► **Unter welchem Namen ein abgelesener Wert ins Modul geht** – die Felder der Maske
#: (``bill``: ``reference`` · ``billed_on`` · ``party_uid`` · ``amount``; ``export``:
#: ``reference``). Abgelesen wird nach der Beschriftung, vorbelegt nach dem Schlüssel.
FIELD_KEYS = {
    "Rechnungsnummer": "reference", "Rechnungsdatum": "billed_on", "MWST-Nummer": "party_uid",
    "Gesamtbetrag": "amount", "MWST-Betrag": "vat", "Fälligkeit": "due_on",
    "Nummer der Veranlagungsverfügung": "reference", "Datum": "date",
    "Gültig von": "from", "Gültig bis": "to",
}


#: So lange nach der Absenz wird ein freiwilliger Nachweis (Arztzeugnis) ihr noch zugeordnet.
OPTIONAL_DAYS = 90


def _proofs(db: Session, viewer: UserProfile) -> list[Requirement]:
    from ..domain import timekeeping as tk
    out: list[Requirement] = []
    persons = db.query(UserProfile).filter(UserProfile.role.in_(policy.STAFF_ROLES)).all()
    today = clock.today()
    for person in persons:
        if not time_book.may_see(viewer, person):
            continue
        book = time_book.load(db, person)
        for a in time_book.absences(book):
            due = time_book.proof_due(book, a)
            kind = tk.ART_BY_KEY.get(a.art or "")
            # Ein Arztzeugnis ist nur auf Verlangen nötig – kommt es trotzdem, findet es seine Absenz.
            asked = kind is not None and kind.proof is not None and tk.proof_from(kind) is None \
                and a.day <= today <= (a.until or a.day) + timedelta(days=OPTIONAL_DAYS)
            if time_book.has_proof(book, a) or not (asked or (due is not None and due <= today)):
                continue
            art, text, fields = SENTENCES["time.proof"]
            out.append(Requirement(
                key=f"time.proof:{a.id}", label=kind.proof if asked else f"{kind.proof} fehlt",
                sentence=text.format(proof=kind.proof, party=person.display_name or "",
                                     art=kind.label, day=clock.day(a.day)),
                fields=fields, object_id=person.object_id, part=f"time:{a.id}",
                field="time.proof", party_object_id=person.object_id))
    return out


EXPENSE_HINT = "pay.expense:"


def expense(db: Session, viewer: UserProfile, hint: Optional[str]) -> Optional[Requirement]:
    """►► **Die Quittung, die jemand eben für eine Person ablegt** (``pay.expense:<Nummer>``) –
    keine offene Anforderung (eine Quittung wartet nie), aber mit derselben Form gelesen: Betrag
    und Datum, damit «Bestätigen» vorbelegt ist. Nur, wer die Zeit der Person sieht (sie selbst,
    der Admin). ◄◄"""
    rest = (hint or "").removeprefix(EXPENSE_HINT)
    if not (hint or "").startswith(EXPENSE_HINT) or not rest.isdigit():
        return None
    person = db.query(UserProfile).filter(UserProfile.object_id == int(rest)).first()
    if person is None or not time_book.may_see(viewer, person):
        return None
    art, text, fields = SENTENCES["pay.expense"]
    return Requirement(key=hint or "", label=art, sentence=text.format(party=person.display_name or ""),
                       fields=fields, object_id=person.object_id, part=None, field="pay.expense",
                       party_object_id=person.object_id)


#: Eine Quelle offener Anforderungen: ``(db, viewer)`` → was ``viewer`` sehen darf.
Source = Callable[[Session, UserProfile], list[Requirement]]

#: ►►► **Jede Quelle meldet sich an** (``source``). ◄◄◄ Hier die Zeiterfassung (Nachweis einer
#: Absenz); eine neue Quelle meldet sich ebenso an.
SOURCES: list[Source] = []


def source(fn: Source) -> Source:
    """Eine Quelle offener Anforderungen anmelden."""
    SOURCES.append(fn)
    return fn


source(_proofs)


def open_for(db: Session, viewer: UserProfile) -> list[Requirement]:
    """►►► **Alle offenen Anforderungen, die ``viewer`` sehen darf.** ◄◄◄ Die Zeiterfassung
    nur der Person selbst und dem Admin – dieselbe Regel wie überall (``access``)."""
    if not policy.is_staff(viewer):
        return []
    return [r for fn in SOURCES for r in fn(db, viewer)]
