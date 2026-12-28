"""►►► **Lesen und zuordnen – der Vorschlag für einen Entwurf.** ◄◄◄

Ein Entwurf wird gelesen, **bevor** etwas gespeichert ist (Regel 2): die KI liest die Datei
und schlägt Art, Name und Referenz vor; der Mensch prüft und gibt frei. Ohne KI (kein
Schlüssel, Deckel, Fehler) bleiben Art und Name leer – die Zuordnung über den Absender geht
trotzdem.

**Regel 5 – die Zuordnung:** ein wartendes Modul geht vor, dann unsere Nummer auf dem Blatt,
dann der Absender, sonst bleibt die Referenz leer. Der erste Treffer gewinnt.

**Die KI liest ab, der Code entscheidet.** Wählt die KI eine Anforderung, vergleicht der
Code die abgelesenen Werte mit dem Modul (Betrag mit Toleranz) und sagt «passt» oder
«weicht ab». Die KI sagt nie selbst «passt».
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from datetime import date, datetime
from typing import Callable, Optional

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..models import Document, UserProfile
from ..core import clock
from ..domain import bill_reading, number, uid
from ..domain.words import joined
from . import ai, objects, record_labels
from .requirements import FIELD_KEYS, Requirement, expense, open_for


class Fact(BaseModel):
    label: str
    value: str


class Read(BaseModel):
    """Die feste Antwortform der Aufgabe «lesen»."""

    art: str = Field(description="Die Art, ein kurzes deutsches Wort, z. B. Lieferantenrechnung")
    name: str = Field(description="Was es von anderen derselben Art unterscheidet")
    text: str = Field(description="Der lesbare Text, wörtlich, höchstens 6000 Zeichen")
    keywords_de: list[str]
    keywords_en: list[str]
    numbers: list[str] = Field(description="Alle Nummern und Referenzen auf dem Blatt")
    facts: list[Fact] = Field(description="Alle Angaben: Bezeichnung und Wert")
    requirement: Optional[int] = Field(description="Nummer der passenden Anforderung, sonst null")
    values: list[Fact] = Field(description="Die Felder der gewählten Anforderung, wie gedruckt")
    valid_until: str = Field("", description="Bis wann das Papier gilt, wenn man es danach erneuern muss, sonst leer")


SYSTEM = (
    "Du liest Dokumente für das ERP eines Schweizer Maschinenbau-KMU: Rechnungen, Lieferscheine, "
    "Zeugnisse, Verträge, Fotos von Bauteilen, Tabellen, 3D-Modelle (Art «3D-Modell»). Von allem, was kein PDF und "
    "kein Bild ist, bekommst du nicht die Datei, sondern was das ERP aus ihr liest. Antworte ausschliesslich in der verlangten Form. "
    "Erfinde nichts: was nicht auf dem Dokument steht, lässt du leer."
)


@dataclass
class Ref:
    object_id: int
    label: str
    part: Optional[str] = None
    field: Optional[str] = None


@dataclass
class Proposal:
    art: str = ""
    name: str = ""
    text: str = ""
    keywords: str = ""
    facts: dict = field(default_factory=dict)
    refs: list[Ref] = field(default_factory=list)
    why: str = ""
    read: bool = False                 # hat die KI gelesen?
    values: dict = field(default_factory=dict)
    requirement: Optional[str] = None  # Schlüssel der gewählten Anforderung
    valid_until: Optional[date] = None  # «gültig bis», nur ein Tag, der noch kommt
    problem: str = ""                  # warum die KI diese Datei nicht lesen kann


def _prompt(reqs: list[Requirement], arts: list[str], hint: Optional[str] = None) -> str:
    lines = ["Lies dieses Dokument vollständig, auch Stempel, Handschrift und einen QR-Zahlteil.",
             "- art: ein kurzes deutsches Wort. Nimm eine dieser vorhandenen Arten, wenn sie passt: "
             + (", ".join(arts) if arts else "(noch keine)") + ".",
             "- name: Absender und die Nummer des Dokuments, z. B. «Hydro AG RE-26-4471». Bei einem "
             "Foto: was darauf zu sehen ist.",
             "- text: der lesbare Text, wörtlich, höchstens 6000 Zeichen (der Anfang, wenn es mehr ist).",
             "- keywords_de / keywords_en: je 5 bis 15 Stichworte für die Suche.",
             "- numbers: jede Nummer und Referenz (Bestellnummer, Rechnungsnummer, neunstellige "
             "Nummern, Lose).",
             "- facts: die wichtigsten Angaben (höchstens 40) als Bezeichnung und Wert. Ist es die Rechnung eines "
             "Lieferanten an uns (art «Lieferantenrechnung» – auch ein Kassenbon, eine Tankquittung oder jede andere Quittung über etwas, "
             "das wir gekauft und schon bezahlt haben, nie art «Quittung»; steht keine Rechnungsnummer darauf, nimm als «Rechnungsnummer» "
             "die Nummer des Bons), nimm dazu genau diese Bezeichnungen, soweit sie auf "
             "dem Blatt stehen – " + "; ".join(f"«{f}»: {_bill_help(f)}" for f in BILL_FIELDS) + ". Ist es eine "
             "Veranlagungsverfügung der Einfuhr an uns als Importeurin (art «Veranlagungsverfügung Einfuhr»), "
             "nimm diese Bezeichnungen – " + "; ".join(f"«{f}»: {_help(f)}" for f in IMPORT_FIELDS) + ".",
             "- valid_until: der letzte Tag, an dem das Papier gilt, als JJJJ-MM-TT – nur, wenn es ausdrücklich darauf steht und "
             "man das Papier danach erneuern muss (Ausweis, Bewilligung, Zeugnis, Versicherungsnachweis, Prüfung, Vignette). Nie die "
             "Gültigkeit einer Offerte oder eines Preises, nie eine Zahlungsfrist, nie eine Garantie. Sonst leer.",
             "- requirement und values: Passt das Dokument zu einer dieser offenen Anforderungen, "
             "gib ihre Nummer an und lies jedes ihrer Felder ab, wie es dort beschrieben ist (label "
             "= der Name des Feldes). Sonst null und leere values."]
    if hint:
        lines.append("  Der Mensch kam aus dem Modul der Anforderung 1 – das Dokument gehört zu ihr: "
                     "wähle sie und lies ihre Felder ab.")
    for i, r in enumerate(reqs, 1):
        fields = "; ".join(f"«{f}»: {_help(f)}" for f in r.fields)
        lines.append(f"  {i}. {r.sentence} Felder – {fields}.")
    return "\n".join(lines)


def _day(text: str) -> Optional[str]:
    """Ein Datum, wie es gedruckt ist → «03.12.2026», die Form, die das Feld der Maske nimmt."""
    got = _date(text)
    return clock.day(got) if got else None


def _until(text: str) -> Optional[date]:
    """«Gültig bis», wie gelesen – ein vergangener Tag ist kein Vorschlag (er wäre sofort eine Aufgabe)."""
    got = _date(text)
    return got if got and got >= clock.today() else None


def _date(text: str) -> Optional[date]:
    """Ein Datum, wie es gedruckt ist (2026-12-03 · 3.12.2026 · 03.12.26). Was keines ist, bleibt leer."""
    t = text.strip()
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", t)
    found = (m.group(1), m.group(2), m.group(3)) if m else None
    if found is None:
        m = re.search(r"(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{4}|\d{2})(?!\d)", t)
        if m:
            year = m.group(3) if len(m.group(3)) == 4 else f"20{m.group(3)}"
            found = (year, m.group(2), m.group(1))
    if found is None:
        return None
    try:
        return date(int(found[0]), int(found[1]), int(found[2]))
    except ValueError:
        return None


def _amount(text: str) -> Optional[str]:
    got = number.lenient(text)
    return None if got is None else f"{got:.2f}"


def _uid(text: str) -> Optional[str]:
    """Die MWST-Nummer ohne Zusatz und Satzzeichen-Wirrwarr – die Nummer, wie ein Beleg sie
    schreibt («CHE-123.456.789»); was keine UID ist, bleibt leer (`domain/uid`)."""
    return None if not text.strip() or uid.problem(text) else uid.display(text)


#: ►►► **Je Art eines Feldes EIN Leser und EIN Satz** (B39, B41) – der Satz sagt der KI, was sie
#: abliest, der Leser bringt es in die Form des Feldes der Maske. Ein Feld ohne Art ist Text,
#: wie gedruckt.
_KINDS: dict[str, tuple[str, Callable[[str], Optional[str]]]] = {
    "day": ("das Datum als JJJJ-MM-TT", _day),
    "amount": ("der Betrag als Zahl mit Punkt, ohne Währung und Tausender-Zeichen, z. B. 4812.60",
               _amount),
    "uid": ("die MWST-Nummer bzw. UID, z. B. CHE-123.456.789", _uid),
}
def _currency(text: str) -> Optional[str]:
    """Die Währung als ISO-Code («CHF», «EUR», auch «Fr.» und «€»); was keine bekannte ist, bleibt leer."""
    from ..domain import currency as cur
    t = text.strip().upper().replace(".", "")
    t = {"FR": "CHF", "SFR": "CHF", "€": "EUR", "$": "USD", "US$": "USD"}.get(t, t)
    return t if t in cur.CURRENCIES else None


def _iban(text: str) -> Optional[str]:
    """Die IBAN in Gruppen zu vier («CH93 0076 2011 6238 5295 7»), geprüft (``domain/iban``); sonst leer."""
    from ..domain import iban
    raw = "".join(text.split()).upper()
    return None if not raw or iban.problem(raw) else iban.grouped(raw)


def _pay_reference(text: str) -> Optional[str]:
    """Die Zahlungsreferenz in Gruppen (QRR «21 00000 00003 13947 14300 09017», RF in Vierergruppen) – nur mit
    stimmender Prüfziffer (``domain/pay_reference``); sonst leer. **Die KI liest ab, der Code prüft.**"""
    from ..domain import pay_reference
    return None if not text.strip() or pay_reference.problem(text) else pay_reference.grouped(text)


_KINDS["currency"] = ("die Währung als ISO-Code, z. B. CHF oder EUR", _currency)
_KINDS["pay_reference"] = ("die Referenz aus dem Zahlteil, genau wie gedruckt: eine QR-Referenz mit 27 Ziffern "
                           "(z. B. 21 00000 00003 13947 14300 09017) oder eine Referenz, die mit RF beginnt – "
                           "keine Mitteilung, keine Rechnungsnummer", _pay_reference)
_KINDS["iban"] = ("die IBAN aus dem Zahlteil, z. B. CH93 0076 2011 6238 5295 7", _iban)

#: ►► **Die Felder einer Lieferantenrechnung** (E6-1, §4.4) – die KI liest sie in ``facts`` ab, sobald das Blatt die
#: Rechnung eines Lieferanten an uns ist; die Leser bringen sie in die Form des Dialogs «Lieferantenrechnung buchen»
#: (``bill_read``). Netto und MWST je Satz heissen nach dem Satz von heute, gespeichert unter dem Code. ◄◄
#: **Das Nettototal hat ein eigenes Feld**: es stand sonst im steuerfreien Teil (Befund Dezember 2026, «Total exkl.
#: MWST» ↔ «ohne MWST»); nachgerechnet wird in ``domain/bill_reading``.
BILL_FIELDS: tuple[str, ...] = (
    "Name des Lieferanten", "Rechnungsnummer", "Rechnungsdatum", "Fälligkeit", "Gesamtbetrag", "Währung",
    "MWST-Nummer", "IBAN", "Zahlungsreferenz",
    "Netto 8.1 %", "MWST 8.1 %", "Netto 2.6 %", "MWST 2.6 %", "Netto 3.8 %", "MWST 3.8 %",
    "Total exkl. MWST", "Total MWST", "steuerfreier Betrag zu 0 %")
#: Wie ein Feld früher hiess – so steht es in den Angaben älterer Dokumente, gelesen wird es weiter.
OLD_BILL_FIELDS: tuple[str, ...] = ("ohne MWST",)
#: Was die KI zu einem Feld wissen muss, damit sie es nicht mit einem anderen verwechselt.
_BILL_HELP: dict[str, str] = {
    "Name des Lieferanten": "wer die Rechnung stellt, mit Rechtsform, wie gedruckt – nie der Empfänger",
    "Gesamtbetrag": "was zu bezahlen ist, inklusive MWST",
    "MWST-Nummer": "die des Lieferanten, nie die des Empfängers",
    "IBAN": "das Konto des Lieferanten",
    **{f"Netto {rate} %": f"nur der Betrag, auf dem {rate} % MWST liegen, ohne diese MWST"
       for rate in ("8.1", "2.6", "3.8")},
    "Total exkl. MWST": "die Summe aller Beträge vor der MWST (auch «Nettototal», «Zwischentotal», «ohne MWST»)",
    "Total MWST": "die Summe der MWST über alle Sätze",
    "steuerfreier Betrag zu 0 %": "nur der Teil, auf dem ausdrücklich keine MWST liegt (0 %, von der Steuer "
                                  "ausgenommen) – NIE das Total exkl. MWST; gibt es keinen, weglassen",
}
FIELD_KEYS.update({"Währung": "currency", "IBAN": "iban", "Zahlungsreferenz": "pay_reference",
                   "Netto 8.1 %": "net_normal", "MWST 8.1 %": "tax_normal",
                   "Netto 2.6 %": "net_reduced", "MWST 2.6 %": "tax_reduced", "Netto 3.8 %": "net_lodging",
                   "MWST 3.8 %": "tax_lodging", "steuerfreier Betrag zu 0 %": "net_none", "ohne MWST": "net_none",
                   "Total exkl. MWST": bill_reading.NET_TOTAL, "Total MWST": bill_reading.TAX_TOTAL,
                   "Name des Lieferanten": "party_name"})

#: ►► **Die Felder einer Veranlagungsverfügung Einfuhr** (E6-2, §4.7) – Nummer, Datum und die Einfuhrsteuer
#: (der Betrag «Mehrwertsteuer» der Verfügung); in der Form des Dialogs «Einfuhr buchen» (``import_read``). ◄◄
IMPORT_FIELDS: tuple[str, ...] = ("Nummer der Veranlagungsverfügung", "Datum der Veranlagungsverfügung",
                                  "Einfuhrsteuer")
FIELD_KEYS.update({"Datum der Veranlagungsverfügung": "date", "Einfuhrsteuer": "import_tax"})

_KIND_OF = {"billed_on": "day", "due_on": "day", "date": "day", "from": "day", "to": "day",
            "amount": "amount", "vat": "amount", "net": "amount", "import_tax": "amount", "party_uid": "uid", "currency": "currency", "iban": "iban",
            "pay_reference": "pay_reference",
            **{f"{side}_{code}": "amount" for side in ("net", "tax") for code in ("normal", "reduced", "lodging", "none")}}


def _bill_label(label: str) -> Optional[str]:
    """Der Name des Feldes zu einer Bezeichnung in den Angaben – «MWST 8.1%» ist «MWST 8.1 %»."""
    def plain(text: str) -> str:
        return "".join(text.split()).casefold()
    return next((f for f in OLD_BILL_FIELDS + BILL_FIELDS if plain(f) == plain(label)), None)


def bill_checked(facts: dict) -> bill_reading.Settled:
    """►►► **Was von einer Lieferantenrechnung gelesen ist, nachgerechnet** – aus den Angaben des Dokuments
    (``facts``) die Felder ``BILL_FIELDS`` (und ``OLD_BILL_FIELDS``), je durch ihren Leser (``clean``), die Beträge
    durch ``bill_reading.settle``: was nicht aufgeht, fehlt, mit dem Satz am Feld (``doubts``). ◄◄◄"""
    named = [(_bill_label(k), str(v)) for k, v in (facts or {}).items()]
    read: dict[str, str] = {}
    for old in (True, False):                                        # der neue Name gilt vor dem alten
        read.update(clean({k: v for k, v in named if k and (k in OLD_BILL_FIELDS) is old}))
    billed = read.get("billed_on")
    return bill_reading.settle(read, clock.today(), datetime.strptime(billed, "%d.%m.%Y").date() if billed else None)


def bill_read(facts: dict) -> dict[str, str]:
    """Nur die Werte von ``bill_checked``."""
    return bill_checked(facts).values


def import_read(facts: dict) -> dict[str, str]:
    """►► **Was von einer Veranlagungsverfügung Einfuhr gelesen ist** – ``IMPORT_FIELDS`` durch ihre Leser
    (``reference`` · ``date`` · ``import_tax``); was der Leser nicht versteht, fehlt. ◄◄"""
    return clean({k: str(v) for k, v in (facts or {}).items() if k in IMPORT_FIELDS})


def _bill_help(label: str) -> str:
    """Was die KI für ein Feld der Lieferantenrechnung abliest – die Form, und was es nicht ist."""
    said = [_BILL_HELP.get(label), _help(label)]
    return ", ".join(t for t in said if t and not (t == "wie gedruckt" and said[0]))


def _help(label: str) -> str:
    kind = _KIND_OF.get(FIELD_KEYS.get(label, ""))
    return _KINDS[kind][0] if kind else "wie gedruckt"


def clean(read: dict[str, str]) -> dict[str, str]:
    """►►► **Das Abgelesene in der Form der Maske** – Schlüssel des Feldes, Wert durch seinen
    Leser. Was der Leser nicht versteht, fehlt (nie still etwas anderes)."""
    out: dict[str, str] = {}
    for label, value in read.items():
        key = FIELD_KEYS.get(label, label)
        kind = _KIND_OF.get(key)
        got = _KINDS[kind][1](value) if kind else (value or "").strip() or None
        if got:
            out[key] = got
    return out


def check(req: Requirement, values: dict) -> tuple[bool, str]:
    """►►► **Der Code entscheidet, nicht die KI.** ◄◄◄ Passt das Gelesene (``clean``) zur
    Anforderung? Der Betrag darf um höchstens 5 % abweichen (Fracht, Rundung); eine
    Abweichung ist kein Fehler, sie wird beim Buchen mit Grund angenommen."""
    expected = req.expected.get("amount")
    if expected:
        got = Decimal(values["amount"]) if values.get("amount") else None
        want = Decimal(expected)
        if got is None:
            return False, "Den Gesamtbetrag finde ich auf dem Dokument nicht."
        if want and abs(got - want) > want * Decimal("0.05"):
            return False, f"Der Betrag weicht ab: vereinbart {want:.2f}, auf dem Dokument {got:.2f}."
    missing = [f for f in req.fields if not values.get(FIELD_KEYS.get(f, f))]
    if missing:
        return True, f"Passt; nicht gefunden: {', '.join(missing)}."
    return True, "Passt: alle Angaben gefunden."


def values_for(db: Session, doc: Document, *, field: str, part: Optional[str],
               actor: UserProfile) -> tuple[dict, str]:
    """►►► **Ein vorhandenes Dokument in ein Pflichtfeld – dieselben Werte wie ein neues.** ◄◄◄
    (B44) Wer eine schon freigegebene Rechnung wählt, bekommt Nummer, Datum, MWST-Nummer und
    Betrag genauso abgelesen wie im Entwurf – EIN Leser (``propose`` mit der Anforderung als
    Hinweis). Ist das Feld keine offene Anforderung (oder im Probelauf), wird nichts gelesen."""
    from ..core import outside
    from . import documents
    if not part or outside.probing():
        return {}, ""
    key = f"{field}:{part.split(':', 1)[-1]}"
    if not any(r.key == key for r in open_for(db, actor)):
        return {}, ""
    raw = documents.raw_of(db, doc)
    if raw is None:
        return {}, ""
    p = propose(db, raw=raw, mime=doc.mime, actor=actor, hint=key)
    return (p.values, p.why) if p.requirement == key and p.read else ({}, "")


def _by_number(db: Session, numbers: list[str]) -> Optional[tuple[int, str]]:
    """Stufe 2: eine unserer Objektnummern auf dem Blatt."""
    for n in numbers:
        digits = re.sub(r"\D", "", n)
        if len(digits) == 9 and objects.resolve_object_type(db, int(digits)):
            return int(digits), n
    return None


def _arts(db: Session) -> list[str]:
    """Die Arten, die es schon gibt – damit nicht «Rechnung Lieferant» neben
    «Lieferantenrechnung» steht. Abgeleitet, kein Katalog."""
    rows = (db.query(Document.art).filter(Document.deleted_at.is_(None))
            .group_by(Document.art).limit(80).all())
    return sorted(a for (a,) in rows)


#: Die Felder, deren Dokument behält, was gelesen ist (``facts`` unter den Namen der Anforderung): die Quittung
#: (``payroll_time.expense_read``) und der Ausfuhrnachweis (E5b-2, A5 – Nummer und Datum der Verfügung).
FACT_FIELDS = ("pay.expense", "money.export_proof")


def propose(db: Session, *, raw: bytes, mime: str, actor: UserProfile,
            sender_object_id: Optional[int] = None, hint: Optional[str] = None) -> Proposal:
    """►►► **Der Vorschlag für einen Entwurf** – Lesen (KI) und Zuordnen (Code). ◄◄◄
    ``hint`` ist die Anforderung, aus der der Mensch kam (er öffnete das Feld im Modul): sie
    geht dann vor, ohne dass die KI sie wählen muss."""
    reqs = open_for(db, actor)
    receipt = expense(db, actor, hint)
    if receipt is not None:
        reqs = [receipt] + reqs
    if hint:
        reqs = [r for r in reqs if r.key == hint] + [r for r in reqs if r.key != hint]
    hinted = hint if reqs and reqs[0].key == hint else None
    out = Proposal()
    # Was nicht PDF und nicht Bild ist, liest das ERP selbst – ganz und auch ohne KI (so findet es die Suche).
    content, out.problem = ai.readable(raw, mime)
    out.text = (content or {}).get("text", "")[:20000]
    found: Optional[Read] = None
    if content is not None:
        found = ai.ask(db, task="read", actor=actor, system=SYSTEM, schema=Read,
                       content=[content, {"type": "text", "text": _prompt(reqs, _arts(db), hinted)}])
    if found is not None:
        out.read = True
        out.art, out.name = found.art.strip()[:80], found.name.strip()[:200]
        out.text = out.text or found.text[:20000]
        out.keywords = " ".join(dict.fromkeys(found.keywords_de + found.keywords_en))[:4000]
        out.facts = {f.label[:80]: f.value[:300] for f in found.facts[:80]}
        out.valid_until = _until(found.valid_until)
    chosen = None
    if found is not None and found.requirement and 1 <= found.requirement <= len(reqs):
        chosen = reqs[found.requirement - 1]
    elif hinted:
        chosen = reqs[0]
    if chosen is not None:
        values = clean({v.label: v.value for v in (found.values if found else [])})
        ok, why = check(chosen, values) if found else (True, "Aus dem Modul geöffnet.")
        label = record_labels.labels(db, [chosen.object_id]).get(chosen.object_id)
        out.refs = [Ref(chosen.object_id, joined([f"{label.label if label else chosen.object_id}",
                                chosen.label.replace(' fehlt', '')]), chosen.part, chosen.field)]
        out.values = values
        out.requirement = chosen.key
        if chosen.field in FACT_FIELDS:
            # Die Quittung behält, was gelesen ist, unter den Namen ihrer Felder (``facts``) –
            # so belegt «Bestätigen» Betrag und Tag vor (``payroll_time.expense_read``).
            out.facts.update({f: values[FIELD_KEYS[f]] for f in chosen.fields
                              if values.get(FIELD_KEYS[f])})
        out.why = f"Das Modul wartet auf genau dieses Dokument. {why}"
        return out
    hit = _by_number(db, found.numbers) if found is not None else None
    if hit is not None:
        rec = record_labels.labels(db, [hit[0]]).get(hit[0])
        out.refs = [Ref(hit[0], rec.label if rec else str(hit[0]))]
        out.why = f"Die Nummer {hit[1]} steht auf dem Dokument."
        return out
    if sender_object_id:
        rec = record_labels.labels(db, [sender_object_id]).get(sender_object_id)
        if rec is not None:
            out.refs = [Ref(sender_object_id, rec.label)]
            out.why = "Der Absender ist bekannt."
    return out
