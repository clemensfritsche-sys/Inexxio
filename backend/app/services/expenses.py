"""►►► **Geld geht hinaus – die Lieferantenrechnung** (Neubau E6-1; Bau-Soll ``docs/konzept/neubau/e5b-e6-ausland-
ausgaben.md`` §4, L1–L17; R58, R59). ◄◄◄

* ``voucher_out`` – **der Ausgabe-Beleg**: je Auftrag und Lieferant einer (der Auftrag ist der Kostenträger), an
  der Gesellschaft je Lieferant und Kostenart einer (``domain/cost_kinds``, R58). Er entsteht mit der ersten
  Lieferantenrechnung, nie vorher; seine Währung ist die der ersten.
* ``preview`` · ``book`` – **die Lieferantenrechnung buchen**: aus einem Dokument der Art «Lieferantenrechnung»
  (``document_problem`` ↔ ``assert_document``), von einem Lieferanten (``party_problem`` ↔ ``assert_party``), mit
  seiner Nummer (eindeutig je Gesellschaft und Lieferant, ``duplicate_problem`` ↔ ``assert_not_duplicate``), den
  Positionen (Ware · Kosten) und der Steuer je Satz **wie gedruckt** (``money.bill_rows``). Steuerpunkt =
  Belegdatum, Periode nach R66, Tor T13, Journalnummer, in Fremdwährung der Monatskurs des Rechnungsdatums. Das
  Dokument kommt ins Feld ``money.bill`` am Ort (Teil ``money:bill-<Journalnr>``) und ist ab da eingefroren.
* ``prepare_import`` · ``book_import`` – **die Einfuhr** (E6-2, L12): aus der Veranlagungsverfügung (Art
  «Veranlagungsverfügung Einfuhr», Feld ``money.import``), belastet vom Spediteur oder vom BAZG – EIN Geldereignis
  ``import`` mit einer Zeile ``import``, Netto 0, Steuer = Einfuhrsteuer, immer in Franken; am Beleg dessen, der sie
  belastet (``import_problem`` ↔ ``assert_import``).
* ``landed_of`` – **der Einstand je Ware** (E6-2, L14): Netto in Franken (Kurs ihrer Rechnung) + Anteil der
  Bezugskosten aller Ausgabe-Belege desselben Auftrags nach Wert (``money.landed``) – abgeleitet, nie gespeichert.
  Die Bezugsteuer einer Leistung aus dem Ausland ist abgeleitet (``money.acquisition_tax``), nie gespeichert.
* Bezahlt, ausgebucht (Skonto), gegengebucht wird über ``services/payments`` – dieselben Stellen wie beim Verkauf
  (``payments.out_payment_problem``).
* ``bill_by_reference`` – **die Lieferantenrechnung zu einer Zahlungsreferenz** (E6-3, L16): die Bankdatei ordnet
  eine Belastung nur über sie zu (``services/bank_file``); die Referenz liest die KI ab, der Code prüft sie
  (``domain/pay_reference``) und speichert sie kompakt am Geldereignis (``pay_reference``).
* ``place_view`` · ``company_view`` · ``payables`` – was die Oberfläche zeigt; die Aufgaben ``money-bill:<Dokument>``
  · ``money-import:<Dokument>`` (buchen) und ``money-pay:<Geldereignis>`` (bezahlen).

**Geldereignisse schreiben nur ``services/invoices``, ``services/payments`` und dieses Modul; Positionen nur
``services/money`` und dieses Modul** (R59).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Container, Optional

from sqlalchemy import and_, func, or_, text
from sqlalchemy.orm import Session

from ..core import clock, locks
from ..core import reading as reading_once
from ..domain import competences as comp
from ..domain import cost_kinds as ck
from ..domain import currency as cur
from ..domain import gates, money, number, pay_reference, policy, uid
from ..domain import vat_return as vr
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import Document, DocumentRef, MoneyEvent, MoneyLine, Order, UserProfile, Voucher, VoucherLine
from . import access, address, address_book, bill_supplier, documents, fx, journal, log, objects, payments, people, periods
from . import reading, record_labels, sites, tasks

#: Die Art des Dokuments, aus dem eine Lieferantenrechnung entsteht (§8: nur aus ihm).
ART = "Lieferantenrechnung"
#: Das Pflichtfeld am Ort (Auftrag bzw. Gesellschaft), in das das Dokument mit dem Buchen kommt.
FIELD = "money.bill"
#: E6-2: die Art des Dokuments der Einfuhr und ihr Feld am Ort.
IMPORT_ART = "Veranlagungsverfügung Einfuhr"
IMPORT_FIELD = "money.import"
#: Je Art des Papiers: das Feld am Ort und das Geldereignis, das daraus entsteht.
PAPERS: dict[str, tuple[str, str]] = {ART: (FIELD, money.SUPPLIER_INVOICE), IMPORT_ART: (IMPORT_FIELD, money.IMPORT)}
#: Die Stelle am Ort (``data-todo``) – der Teil «Ausgaben» im Abschnitt «Geld» (Auftrag bzw. Gesellschaft).
PART = "ausgaben"
#: Ab wann ein Dokument «Lieferantenrechnung» eine Aufgabe «buchen» wird (§8: ab 1.1.2027).
TASKS_FROM = date(2027, 1, 1)
#: «bezahlen» erscheint so viele Tage vor der Fälligkeit.
PAY_AHEAD = 5
#: Länge der Nummer des Lieferanten (``money_events.supplier_number``) und eines Positionstexts.
NUMBER_MAX, TEXT_MAX = 60, 500
#: Ein Beleg, der so viele Tage alt ist, ist ungewöhnlich – ein Hinweis, nie eine Sperre (oft ist es das Jahr).
OLD_DAYS = 183
#: Wie viele offene Lieferantenrechnungen eine Seite zeigt.
PAGE = payments.PAGE


# ---------------------------------------------------------------------------
# Der Ort und der Beleg
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Place:
    """Wo die Lieferantenrechnung steht: ein Auftrag (``order``) oder eine eigene Gesellschaft."""

    object_id: int
    company: int
    order: Optional[Order] = None


def place_of(db: Session, object_id: int, *, at_order: bool) -> Place:
    """Der Ort aus der Nummer der Route – ein Auftrag bzw. eine unserer Gesellschaften (sonst 404 bzw. 422)."""
    if at_order:
        order = db.query(Order).filter(Order.object_id == object_id).first()
        if order is None:
            raise NotFound(f"Einen Auftrag {objects.obj_nr(object_id)} gibt es nicht.")
        return Place(object_id, order.company_object_id, order)
    sites.require_own(db, object_id)
    return Place(object_id, object_id)


def voucher_out(db: Session, place: Place, party: int, cost_kind: Optional[str], *,
                currency: Optional[str] = None, actor: Optional[UserProfile] = None) -> Optional[Voucher]:
    """►►► **Der Ausgabe-Beleg** (L1) – je Auftrag und Lieferant bzw. je Gesellschaft, Lieferant und Kostenart einer
    (``uq_vouchers_order_party`` · ``uq_vouchers_company_party_kind``). Mit ``currency`` angelegt, wenn es ihn noch
    nicht gibt. ◄◄◄"""
    query = db.query(Voucher).filter(Voucher.direction == money.OUT, Voucher.party_object_id == party)
    if place.order is not None:
        query = query.filter(Voucher.order_id == place.order.id)
    else:
        query = query.filter(Voucher.order_id.is_(None), Voucher.company_object_id == place.company,
                             Voucher.cost_kind == cost_kind)
    row = query.first()
    if row is None and currency is not None:
        row = Voucher(order_id=place.order.id if place.order is not None else None, company_object_id=place.company,
                      cost_kind=None if place.order is not None else cost_kind, party_object_id=party,
                      direction=money.OUT, currency=currency, due_days=money.BILL_DUE_DAYS,
                      created_by=actor.id if actor is not None else None)
        db.add(row)
        db.flush()
    return row


def vouchers_at(db: Session, place: Place) -> list[Voucher]:
    """Die Ausgabe-Belege an einem Ort, älteste zuerst."""
    query = db.query(Voucher).filter(Voucher.direction == money.OUT)
    if place.order is not None:
        query = query.filter(Voucher.order_id == place.order.id)
    else:
        query = query.filter(Voucher.order_id.is_(None), Voucher.company_object_id == place.company)
    return query.order_by(Voucher.id).all()


def voucher_by_id(db: Session, voucher_id: int) -> Voucher:
    """Ein Ausgabe-Beleg – sonst 404."""
    row = db.get(Voucher, voucher_id)
    if row is None or row.direction != money.OUT:
        raise NotFound(f"Einen Ausgabe-Beleg {voucher_id} gibt es nicht.")
    return row


# ---------------------------------------------------------------------------
# Prüfen – je Regel zwei Formen
# ---------------------------------------------------------------------------

def party_problem(db: Session, party: Optional[int]) -> Optional[str]:
    """►► **Warum das kein Lieferant sein kann** – oder ``None`` (L3): eine fremde Firma oder eine Person; nie eine
    unserer Gesellschaften. ◄◄"""
    if party is None:
        return "Von wem ist die Rechnung? Den Lieferanten wählen – eine Firma oder eine Person."
    kind = objects.resolve_object_type(db, party)
    if kind == "organization":
        firm = sites.by_object_id(db, party)
        if firm is not None and firm.is_own:
            return f"{objects.obj_nr(party)} ist eine unserer Gesellschaften – kein Lieferant."
        return None
    if kind == "user":
        return None
    return f"{objects.obj_nr(party)} ist keine Firma und keine Person – ein Lieferant ist eines von beiden."


def assert_party(db: Session, party: Optional[int]) -> int:
    """Dieselbe Regel als Tor, am Feld ``party``."""
    why = party_problem(db, party)
    if why:
        raise Invalid(why, field="party")
    return int(party)                                  # type: ignore[arg-type]


def supplier_country(db: Session, party: int) -> Optional[str]:
    """►► **Wo der Lieferant sitzt** (ISO-2) – entscheidet, welche Sätze auf seinem Papier stehen können (L6):
    eine Firma nach ihrer MWST-Nummer (CHE → CH, sonst das Land vorne), ohne Nummer nach ihrem Land; eine Person
    nach ihrer Rechnungsanschrift (Geschäft vor Privat). Unbekannt: ``None`` – das gilt als Inland. ◄◄"""
    firm = sites.by_object_id(db, party)
    if firm is not None:
        key = uid.normalize(firm.uid_number)
        if key:
            return "CH" if key.startswith("CHE") else key[:2]
        return address.iso2(firm.country) if firm.country else None
    person = people.by_object_id(db, party)
    if person is None:
        return None
    for account in ("business", "private"):
        found = address_book.default(db, person.id, "billing", account)
        if found is not None and found.country:
            return address.iso2(found.country)
    return None


def country_hint(db: Session, party: int) -> Optional[str]:
    """►► **Sitz unbekannt** – dann rechnet das ERP wie im Inland (``supplier_country``); das steht als Hinweis am
    Lieferanten, mit dem, was ihn behebt: an einer Firma die MWST-Nummer (eine fremde Firma trägt keine Anschrift),
    an einer Person die Rechnungsanschrift. Keine Sperre. ◄◄"""
    if supplier_country(db, party) is not None:
        return None
    what = "die MWST-Nummer" if sites.by_object_id(db, party) is not None else "die Rechnungsanschrift"
    return (f"Sitz unbekannt: {what} dieses Lieferanten fehlt – gerechnet wird wie im Inland. Sitzt er im Ausland, "
            f"zuerst {what} am Lieferanten eintragen, sonst fehlt die Bezugsteuer.")


def document_of(db: Session, nr: Optional[int]) -> Optional[Document]:
    return db.query(Document).filter(Document.object_id == nr).first() if nr is not None else None


def booked_event(db: Session, doc: Document) -> Optional[MoneyEvent]:
    """Das Geldereignis, zu dem ein Dokument gehört – oder ``None``; ein gegengebuchtes zählt nicht (sein
    Papier ist wieder frei)."""
    return db.query(MoneyEvent).filter(MoneyEvent.document_id == doc.id, MoneyEvent.id.notin_(_reversed(db))).first()


def _reversed(db: Session) -> Any:
    """Die gegengebuchten Geldereignisse (Unterabfrage)."""
    return db.query(MoneyEvent.reverses_id).filter(MoneyEvent.reverses_id.isnot(None))


def _booking_no(db: Session, company: int, party: int, nr: str, doc: Document) -> int:
    """►► **Die wievielte Buchung** dieses Papiers bzw. dieser Nummer das ist – 1, nach einer Gegenbuchung 2 … ◄◄ Damit
    halten die eindeutigen Indizes (Dokument · Nummer je Lieferant) weiter jede Doppelbuchung ab."""
    last = db.query(func.max(MoneyEvent.booking_no)).filter(or_(
        MoneyEvent.document_id == doc.id,
        and_(MoneyEvent.company_object_id == company, MoneyEvent.party_object_id == party,
             MoneyEvent.supplier_number == nr, MoneyEvent.kind.in_([money.SUPPLIER_INVOICE, money.IMPORT])))).scalar()
    return (last or 0) + 1


def document_problem(db: Session, nr: Optional[int], art: str = ART) -> Optional[str]:
    """►► **Warum aus diesem Dokument keine Lieferantenrechnung (bzw. Einfuhr) wird** – oder ``None`` (L4, L12): es
    gibt es, nicht gelöscht, Art «Lieferantenrechnung» (bzw. «Veranlagungsverfügung Einfuhr»), in keinem
    Geldereignis. ◄◄"""
    doc = document_of(db, nr)
    if doc is None:
        return (f"Aus welchem Dokument? Gebucht wird nur aus dem abgelegten Papier «{art}»."
                if nr is None else f"Ein Dokument {objects.obj_nr(nr)} gibt es nicht.")
    if doc.deleted_at is not None:
        return f"Das Dokument {objects.obj_nr(doc.object_id)} ist gelöscht."
    if doc.art != art:
        return (f"Das Dokument {objects.obj_nr(doc.object_id)} ist eine «{doc.art}» – gebucht wird hier nur ein "
                f"Dokument der Art «{art}».")
    known = booked_event(db, doc)
    if known is not None:
        return f"Das Dokument {objects.obj_nr(doc.object_id)} ist schon gebucht (Journal {known.journal_no})."
    return None


def assert_document(db: Session, nr: Optional[int], viewer: UserProfile, art: str = ART) -> Document:
    """Dieselbe Regel als Tor, am Feld ``document`` – und nur ein Dokument, das ``viewer`` sehen darf."""
    doc = document_of(db, nr)
    if doc is not None and not access.visible(db.query(Document).filter(Document.id == doc.id), viewer).first():
        raise Invalid(f"Das Dokument {objects.obj_nr(doc.object_id)} ist vertraulich.", field="document")
    why = document_problem(db, nr, art)
    if why:
        raise Invalid(why, field="document")
    assert doc is not None
    return doc


def duplicate_problem(db: Session, company: int, party: int, nr: str) -> Optional[str]:
    """►► **Ist diese Nummer des Lieferanten schon gebucht?** (L5) – der Satz nennt Nummer, Lieferant und Journal;
    sonst ``None``; eine gegengebuchte Buchung gibt ihre Nummer wieder frei. Dieselbe Regel hält der eindeutige Index
    ``uq_money_events_supplier_number``. ◄◄"""
    known = (db.query(MoneyEvent).filter(MoneyEvent.company_object_id == company,
                                         MoneyEvent.party_object_id == party, MoneyEvent.supplier_number == nr,
                                         MoneyEvent.kind.in_([money.SUPPLIER_INVOICE, money.IMPORT]),
                                         MoneyEvent.id.notin_(_reversed(db))).first())
    if known is None:
        return None
    named = record_labels.labels(db, [party]).get(party)
    word = "Lieferantenrechnung" if known.kind == money.SUPPLIER_INVOICE else "Veranlagungsverfügung"
    return (f"{word} {nr} von {named.name if named else objects.obj_nr(party)} ist schon gebucht "
            f"(Journal {known.journal_no}).")


def assert_not_duplicate(db: Session, company: int, party: int, nr: str) -> None:
    """Dieselbe Regel als Tor – 409 ``duplicate`` am Feld ``number``."""
    why = duplicate_problem(db, company, party, nr)
    if why:
        raise Conflict(why, code="duplicate", field="number")


# ---------------------------------------------------------------------------
# Die Eingabe lesen
# ---------------------------------------------------------------------------

@dataclass
class Bill:
    """Eine geprüfte Lieferantenrechnung, bereit zum Buchen (nichts gespeichert)."""

    place: Place
    party: int
    doc: Document
    number: str
    day: date
    due_on: date
    currency: str
    cost_kind: Optional[str]
    lines: list[dict[str, Any]]
    rows: list[dict[str, str]]
    hints: list[str]
    reason: Optional[str]
    rate: Optional[fx.Fx]
    pay_reference: Optional[str] = None

    @property
    def gross(self) -> Decimal:
        return sum((Decimal(r["gross"]) for r in self.rows), Decimal(0))


def _decimal(value: Any, field: str, places: int) -> Decimal:
    try:
        found = number.decimal(value)
    except ValueError as exc:
        raise Invalid(str(exc), field=field) from None
    if found is None:
        raise Invalid("Hier fehlt eine Zahl.", field=field)
    if found != found.quantize(Decimal(1).scaleb(-places)):
        raise Invalid(f"«{value}» hat mehr als {places} Nachkommastellen.", field=field)
    if abs(found) > payments.MAX_AMOUNT:
        raise Invalid(f"«{value}» ist zu gross (höchstens {payments.MAX_AMOUNT}).", field=field)
    return found


def line_order_problem(db: Session, place: Place, nr: int) -> Optional[str]:
    """►► **Warum eine Position nicht zu diesem Auftrag gehören kann** – oder ``None``: nur an einer Rechnung am Auftrag, und nur
    zu einem Auftrag derselben Gesellschaft. ◄◄"""
    if place.order is None:
        return "Hier stehen Kosten ohne Auftrag – was zu einem Auftrag gehört, dort buchen."
    order = db.query(Order).filter(Order.object_id == nr).first()
    if order is None:
        return f"Einen Auftrag {objects.obj_nr(nr)} gibt es nicht."
    if order.company_object_id != place.company:
        return f"Der Auftrag {objects.obj_nr(nr)} gehört zu einer anderen Gesellschaft."
    return None


def assert_line_order(db: Session, place: Place, nr: Optional[int], field: str) -> Optional[int]:
    """Dieselbe Regel als Tor – der Auftrag (``orders.id``), leer bleibt leer."""
    if nr is None:
        return None
    why = line_order_problem(db, place, nr)
    if why:
        raise Invalid(why, field=field)
    return db.query(Order.id).filter(Order.object_id == nr).scalar()


def _lines(db: Session, place: Place, data: Any, *, country: Optional[str], currency: str) -> list[dict[str, Any]]:
    if not data.lines:
        raise Invalid("Eine Lieferantenrechnung hat mindestens eine Position.", field="lines")
    out = []
    for i, ln in enumerate(data.lines):
        row = {"kind": ln.kind, "text": (ln.text or "").strip(), "unit": (ln.unit or money.DEFAULT_UNIT).strip(),
               "quantity": _decimal(ln.quantity, f"lines.{i}.quantity", 3),
               "price": _decimal(ln.price, f"lines.{i}.price", cur.minor_units(currency)), "tax_code": ln.tax_code}
        if len(row["text"]) > TEXT_MAX:
            raise Invalid(f"Der Text ist zu lang ({len(row['text'])} Zeichen, höchstens {TEXT_MAX}).",
                          field=f"lines.{i}.text")
        money.assert_bill_line(row, at_order=place.order is not None, supplier_country=country, at=f"lines.{i}.")
        row["order_id"] = assert_line_order(db, place, ln.order, f"lines.{i}.order")
        out.append(row)
    return out


def _head(db: Session, data: Any, place: Place, paper: str = "Rechnung") -> tuple[str, date, date, str]:
    """Nummer, Datum, Fälligkeit, Währung – je am eigenen Feld abgewiesen (``paper``: Rechnung bzw. Verfügung)."""
    nr = (data.number or "").strip()
    if not nr:
        raise Invalid(f"Die Nummer der {paper}, wie sie auf dem Papier steht, fehlt.", field="number")
    if len(nr) > NUMBER_MAX:
        raise Invalid(f"Die Nummer ist zu lang ({len(nr)} Zeichen, höchstens {NUMBER_MAX}).", field="number")
    day = data.day
    if day is None:
        raise Invalid(f"Das Datum der {paper} fehlt.", field="day")
    if day > clock.today():
        raise Invalid(f"Der {clock.day(day)} liegt in der Zukunft – das Datum steht auf der {paper}.", field="day")
    due = data.due_on or day + timedelta(days=money.BILL_DUE_DAYS)
    if due < day:
        raise Invalid(f"Fällig am {clock.day(due)} – vor dem Datum der {paper} ({clock.day(day)}).", field="due_on")
    try:
        code = cur.assert_code(getattr(data, "currency", None) or money.HOME_CURRENCY)
    except ValueError as exc:
        raise Invalid(str(exc), field="currency") from None
    return nr, day, due, code


def _assert_liable(day: date, way: str, field: str) -> None:
    """Keine Steuer auf einem Beleg von vor der MWST-Pflicht (``vat_return.early_problem``)."""
    why = vr.early_problem(day, way)
    if why:
        raise Invalid(why, field=field)


def _old_hint(day: date) -> Optional[str]:
    """Ein ungewöhnlich altes Datum – meist ein Tippfehler im Jahr."""
    if (clock.today() - day).days <= OLD_DAYS:
        return None
    return f"Das Datum {clock.day(day)} liegt mehr als sechs Monate zurück. Stimmt das Jahr?"


def _alike(nr: str) -> str:
    """Eine Nummer ohne Leerzeichen, Striche und Gross/klein («2027-0815» = «2027 0815»)."""
    return "".join(c for c in nr.casefold() if c.isalnum())


def _alike_hint(db: Session, company: int, party: int, nr: str) -> Optional[str]:
    """►► **Dieselbe Nummer, anders geschrieben** – ein Hinweis, keine Sperre: vielleicht ist die Rechnung schon gebucht. ◄◄"""
    rows = db.query(MoneyEvent).filter(
        MoneyEvent.company_object_id == company, MoneyEvent.party_object_id == party, MoneyEvent.supplier_number.isnot(None),
        MoneyEvent.kind == money.SUPPLIER_INVOICE, MoneyEvent.id.notin_(_reversed(db))).order_by(MoneyEvent.id)
    known = next((e for e in rows if e.supplier_number != nr and _alike(nr) and _alike(e.supplier_number) == _alike(nr)), None)
    if known is None:
        return None
    return (f"Von diesem Lieferanten ist schon die Rechnung {known.supplier_number} vom {clock.day(known.doc_date)} gebucht "
            f"(Journal {known.journal_no}). Ist es dieselbe?")


def _stands(db: Session, voucher: Voucher) -> bool:
    """Steht an diesem Beleg noch etwas, das gilt? Ist alles gegengebucht (die falsche Währung), folgt er der neuen Rechnung."""
    events = payments.events_of(db, voucher)
    gone = payments.undone_ids(events)
    return any(e.reverses_id is None and e.id not in gone for e in events)


def prepare(db: Session, actor: UserProfile, object_id: int, data: Any, *, at_order: bool) -> Bill:
    """►►► **Eine Lieferantenrechnung prüfen** – alles, was ``book`` schreibt, ohne zu schreiben. Jede Abweisung
    nennt ihr Feld; fehlt der Kurs, 409 ``rate``. ◄◄◄"""
    policy.require(actor, "money.payment")
    place = place_of(db, object_id, at_order=at_order)
    party = assert_party(db, data.party)
    kind = None if at_order else ck.assert_cost_kind(getattr(data, "cost_kind", None))
    doc = assert_document(db, data.document, actor)
    nr, day, due, code = _head(db, data, place)
    lines = _lines(db, place, data, country=supplier_country(db, party), currency=code)
    for i, ln in enumerate(lines):
        if ln["tax_code"] != money.NONE:
            ck.assert_vat(kind, f"lines.{i}.tax_code")
            _assert_liable(day, "Mit «Ohne MWST» und dem ganzen Betrag samt Steuer buchen.", f"lines.{i}.tax_code")
    rows, hints = money.bill_rows(lines, [{"code": t.code, "tax": _decimal(t.tax, f"taxes.{i}.tax", 2)}
                                          for i, t in enumerate(data.taxes or [])], code, day)
    if not rows:
        raise Invalid("Alle Positionen ergeben 0 – eine Lieferantenrechnung über nichts gibt es nicht.",
                      field="lines")
    gross = sum((Decimal(r["gross"]) for r in rows), Decimal(0))
    reason = money.assert_reason(money.SUPPLIER_INVOICE, data.reason, minus=gross < 0) or None
    known = voucher_out(db, place, party, kind)
    if known is not None and known.currency != code and _stands(db, known):
        raise Invalid(f"Die Rechnungen dieses Lieferanten stehen hier in {known.currency} – eine in {code} gehört "
                      f"an einen eigenen Ort (anderer Auftrag, andere Kostenart).", field="currency")
    assert_not_duplicate(db, place.company, party, nr)
    hints += [h for h in (_old_hint(day), _alike_hint(db, place.company, party, nr)) if h]
    ref = pay_reference.of(getattr(data, "pay_reference", None))
    if ref is not None and bills_by_reference(db, place.company, ref):
        hints.append(f"Die Referenz {pay_reference.grouped(ref)} trägt schon eine andere Lieferantenrechnung – die "
                     f"Bankdatei ordnet eine Belastung mit ihr keiner von beiden zu (bezahlt wird dann von Hand).")
    rate = fx.freeze(db, code, day)
    return Bill(place=place, party=party, doc=doc, number=nr, day=day, due_on=due, currency=code, cost_kind=kind,
                lines=lines, rows=rows, hints=hints, reason=reason, rate=rate, pay_reference=ref)


# ---------------------------------------------------------------------------
# Vorschau und Buchen
# ---------------------------------------------------------------------------

def preview(db: Session, actor: UserProfile, object_id: int, data: Any, *, at_order: bool) -> dict[str, Any]:
    """►► **Vorschau** – geprüft wie das Buchen, nichts gespeichert: die Zeilen je Satz, die Summen, die Hinweise
    zur gedruckten Steuer, der Kurs und die Franken, der Vergleich mit dem gelesenen Gesamtbetrag. ◄◄"""
    bill = prepare(db, actor, object_id, data, at_order=at_order)
    return _bill_out(db, bill)


def _bill_out(db: Session, bill: Bill) -> dict[str, Any]:
    code = bill.currency
    chf = fx.chf_lines(bill.rate, bill.rows)
    total = sum((n + t for n, t in chf), Decimal(0))
    read = reading.bill_read(bill.doc.facts or {})
    hints = list(bill.hints)
    if read.get("amount") and abs(Decimal(read["amount"]) - bill.gross) > money.TOLERANCE:
        hints.append(f"Gelesen ist ein Gesamtbetrag von {cur.shown(Decimal(read['amount']), code)} – das Total hier "
                     f"ist {cur.shown(bill.gross, code)}.")
    totals = money.totals(bill.rows, code)
    taken = [(r, n) for r, (n, _) in zip(bill.rows, chf) if r["code"] == money.ACQUISITION]
    acquisition = money.acquisition_words(taken[0][1], Decimal(taken[0][0]["rate"])) if taken else None
    return {"rows": bill.rows, **totals, "currency": code, "hints": hints, "due_on": bill.due_on,
            "party_hint": country_hint(db, bill.party),
            "account_note": bill_supplier.account_note(db, bill.party, read.get("iban")),
            "acquisition": acquisition,
            "rate_line": money.rate_line(code, bill.rate.rate, bill.rate.source, bill.rate.day) if bill.rate else None,
            "chf": cur.money(total, money.HOME_CURRENCY) if bill.rate else None}


def book(db: Session, actor: UserProfile, object_id: int, data: Any, *, at_order: bool) -> MoneyEvent:
    """►►► **Die Lieferantenrechnung buchen** (L1–L13) – unter der Sperre des Journals der Gesellschaft geprüft
    (``prepare``: so findet die zweite gleiche Nummer die erste), dann der Beleg (``voucher_out``), seine Positionen,
    das Geldereignis ``supplier_invoice`` mit Journalnummer, Periode (R66), Tor T13, Kurs und Franken je Zeile; das
    Dokument ins Feld ``money.bill`` am Ort und an den Lieferanten. ◄◄◄"""
    place = place_of(db, object_id, at_order=at_order)
    locks.xact(db, locks.JOURNAL, place.company)
    bill = prepare(db, actor, object_id, data, at_order=at_order)
    voucher = voucher_out(db, place, bill.party, bill.cost_kind, currency=bill.currency, actor=actor)
    assert voucher is not None
    if voucher.currency != bill.currency:                   # noch nichts Gültiges gebucht: die Währung folgt
        voucher.currency = bill.currency
    event, jno = _event(db, actor, place, voucher, money.SUPPLIER_INVOICE, doc=bill.doc, party=bill.party,
                        number=bill.number, day=bill.day, due_on=bill.due_on, reason=bill.reason, rate=bill.rate,
                        pay_reference=bill.pay_reference)
    _money_lines(db, event, bill.rows, bill.rate)
    pos = max((ln.pos for ln in db.query(VoucherLine).filter(VoucherLine.voucher_id == voucher.id)), default=0)
    for i, ln in enumerate(bill.lines, 1):
        db.add(VoucherLine(voucher_id=voucher.id, pos=pos + i, kind=ln["kind"], text=ln["text"],
                           quantity=ln["quantity"], unit=ln["unit"], price=ln["price"], tax_code=ln["tax_code"],
                           money_event_id=event.id, order_id=ln["order_id"]))
        if ln["order_id"]:
            db.flush()
            _say_moved(db, voucher, db.query(VoucherLine).filter(VoucherLine.money_event_id == event.id).order_by(
                VoucherLine.pos.desc()).first(), {ln["order_id"]})
    db.flush()
    _take_over(db, event)
    _file(db, bill.doc, bill.place, bill.party, f"money:bill-{jno}", FIELD)
    log.event(db, f"money.{money.SUPPLIER_INVOICE}", place.object_id,
              {"journal_no": jno, "period": event.period.isoformat(), "document": bill.doc.object_id,
               "number": bill.number, "party": bill.party})
    db.flush()
    return event


def _take_over(db: Session, event: MoneyEvent) -> None:
    """►► **Neu gebucht nach einer Gegenbuchung: die Stücke folgen** ◄◄ – was mit einer Ware-Zeile der gegengebuchten Rechnung desselben
    Papiers (oder derselben Nummer) einging, hängt an der neuen und hat ihren Einstand (``pieces.follow_lines``)."""
    from . import pieces
    if event.booking_no == 1:
        return
    old = db.query(VoucherLine).join(MoneyEvent, MoneyEvent.id == VoucherLine.money_event_id).filter(
        or_(MoneyEvent.document_id == event.document_id, and_(MoneyEvent.party_object_id == event.party_object_id,
                                                              MoneyEvent.supplier_number == event.supplier_number)),
        MoneyEvent.kind == money.SUPPLIER_INVOICE, MoneyEvent.id != event.id, MoneyEvent.id.in_(_reversed(db)),
        MoneyEvent.company_object_id == event.company_object_id, VoucherLine.kind == money.GOODS).order_by(VoucherLine.id).all()
    new = db.query(VoucherLine).filter(VoucherLine.money_event_id == event.id, VoucherLine.kind == money.GOODS).all()
    pieces.follow_lines(db, old, new)


def _money_lines(db: Session, event: MoneyEvent, rows: list[dict[str, str]], rate: Optional[fx.Fx]) -> None:
    """Die Zeilen je Code mit ihren Franken (W5)."""
    for row, (net_chf, tax_chf) in zip(rows, fx.chf_lines(rate, rows)):
        db.add(MoneyLine(money_event_id=event.id, tax_code=row["code"], rate=Decimal(row["rate"]),
                         net=Decimal(row["net"]), tax=Decimal(row["tax"]), net_chf=net_chf, tax_chf=tax_chf))


def _file(db: Session, doc: Document, place: Place, party: int, part: str, field: str) -> None:
    """Das Dokument ins Feld am Ort (``money.bill`` Teil ``money:bill-<Journalnr>`` bzw. ``money.import`` Teil
    ``money:import-<Journalnr>``); eine blosse Referenz am selben Ort geht dafür weg (es steht dort genau einmal),
    dazu eine an den Lieferanten."""
    documents.set_field(db, document_object_id=doc.object_id, object_id=place.object_id, part=part, field=field)
    for ref in db.query(DocumentRef).filter(DocumentRef.document_id == doc.id,
                                            DocumentRef.object_id == place.object_id,
                                            DocumentRef.field.is_(None), DocumentRef.is_active.is_(True)):
        ref.is_active = False
    documents.add_refs(db, doc, [documents.RefIn(object_id=party)])


def _event(db: Session, actor: UserProfile, place: Place, voucher: Voucher, kind: str, *, doc: Document,
           party: int, number: str, day: date, due_on: date, reason: Optional[str],
           rate: Optional[fx.Fx], pay_reference: Optional[str] = None) -> tuple[MoneyEvent, int]:
    """Das Geldereignis einer Lieferantenrechnung bzw. Einfuhr – Journalnummer, Periode (R66), Tor T13, Kurs."""
    jno = journal.next_number(db, place.company)
    period = periods.booking_period(db, place.company, day)
    gates.require("T13", periods.closed_until(db, place.company), period)
    event = MoneyEvent(journal_no=jno, company_object_id=place.company, kind=kind, party_object_id=party,
                       voucher_id=voucher.id, document_id=doc.id, doc_date=day, tax_point=day, period=period,
                       currency=voucher.currency, rate=rate.rate if rate else None,
                       rate_source=rate.source if rate else None, rate_date=rate.day if rate else None,
                       supplier_number=number, due_on=due_on, reason=reason, pay_reference=pay_reference,
                       booking_no=_booking_no(db, place.company, party, number, doc),
                       created_by=actor.id)
    db.add(event)
    db.flush()
    return event, jno


# ---------------------------------------------------------------------------
# Die Einfuhr (E6-2, L12)
# ---------------------------------------------------------------------------

@dataclass
class Import:
    """Eine geprüfte Einfuhr, bereit zum Buchen (nichts gespeichert)."""

    place: Place
    party: int
    doc: Document
    number: str
    day: date
    due_on: date
    cost_kind: Optional[str]
    rows: list[dict[str, str]]


def import_problem(db: Session, place: Place, party: int, cost_kind: Optional[str]) -> Optional[str]:
    """►► **Warum die Einfuhr nicht an diesen Lieferanten geht** – oder ``None`` (L12): sie ist immer in Franken; stehen
    seine Rechnungen hier schon in einer anderen Währung, gehört die Einfuhr an einen eigenen Ort. ◄◄"""
    known = voucher_out(db, place, party, cost_kind)
    if known is None or known.currency == money.HOME_CURRENCY or not _stands(db, known):
        return None
    return (f"Die Rechnungen dieses Lieferanten stehen hier in {known.currency} – die Einfuhrsteuer ist immer in "
            f"{money.HOME_CURRENCY}. Buchen Sie sie auf den, der sie belastet (Spediteur oder BAZG).")


def assert_import(db: Session, place: Place, party: int, cost_kind: Optional[str]) -> None:
    """Dieselbe Regel als Tor, am Feld ``party``."""
    why = import_problem(db, place, party, cost_kind)
    if why:
        raise Invalid(why, field="party")


def prepare_import(db: Session, actor: UserProfile, object_id: int, data: Any, *, at_order: bool) -> Import:
    """►►► **Eine Einfuhr prüfen** (L12) – das Dokument «Veranlagungsverfügung Einfuhr», wer sie belastet (Spediteur
    oder BAZG), Nummer und Datum der Verfügung, Fälligkeit, Einfuhrsteuer in Franken über 0; an der Gesellschaft mit
    Kostenart. Jede Abweisung nennt ihr Feld. ◄◄◄"""
    policy.require(actor, "money.payment")
    place = place_of(db, object_id, at_order=at_order)
    kind = None if at_order else ck.assert_cost_kind(getattr(data, "cost_kind", None))
    ck.assert_vat(kind)
    party = assert_party(db, data.party)
    doc = assert_document(db, data.document, actor, IMPORT_ART)
    nr, day, due, _ = _head(db, data, place, "Verfügung")
    _assert_liable(day, "Die Rechnung des Spediteurs samt Einfuhrsteuer mit «Ohne MWST» buchen, die Verfügung nur ablegen.", "day")
    tax = None if data.tax in (None, "") else _decimal(data.tax, "tax", 2)
    rows = money.import_rows(tax, day)
    assert_import(db, place, party, kind)
    assert_not_duplicate(db, place.company, party, nr)
    return Import(place=place, party=party, doc=doc, number=nr, day=day, due_on=due, cost_kind=kind, rows=rows)


def book_import(db: Session, actor: UserProfile, object_id: int, data: Any, *, at_order: bool) -> MoneyEvent:
    """►►► **Die Einfuhr buchen** (L12) – unter der Sperre des Journals: der Beleg dessen, der sie belastet, das
    Geldereignis ``import`` mit einer Zeile ``import`` (Netto 0, Steuer = Einfuhrsteuer, in Franken), Journalnummer,
    Periode, T13; das Dokument ins Feld ``money.import`` am Ort (eingefroren) und an den Lieferanten. ◄◄◄"""
    place = place_of(db, object_id, at_order=at_order)
    locks.xact(db, locks.JOURNAL, place.company)
    imp = prepare_import(db, actor, object_id, data, at_order=at_order)
    voucher = voucher_out(db, place, imp.party, imp.cost_kind, currency=money.HOME_CURRENCY, actor=actor)
    assert voucher is not None
    if voucher.currency != money.HOME_CURRENCY:             # noch nichts Gültiges gebucht: die Währung folgt
        voucher.currency = money.HOME_CURRENCY
    event, jno = _event(db, actor, place, voucher, money.IMPORT, doc=imp.doc, party=imp.party, number=imp.number,
                        day=imp.day, due_on=imp.due_on, reason=None, rate=None)
    _money_lines(db, event, imp.rows, None)
    _file(db, imp.doc, place, imp.party, f"money:import-{jno}", IMPORT_FIELD)
    log.event(db, f"money.{money.IMPORT}", place.object_id,
              {"journal_no": jno, "period": event.period.isoformat(), "document": imp.doc.object_id,
               "number": imp.number, "party": imp.party})
    db.flush()
    return event


def booked_words(db: Session, doc: Document) -> Optional[str]:
    """►► **Das Etikett auf der Dokumentseite** (§4.7): «gebucht | Journal 17» bzw. «noch nicht gebucht – am
    Auftrag 100 000 123» – nur an einem Dokument «Lieferantenrechnung» bzw. «Veranlagungsverfügung Einfuhr»; keine
    Handlung. ◄◄"""
    if doc.art not in PAPERS or doc.deleted_at is not None:
        return None
    known = booked_event(db, doc)
    if known is not None:
        return f"gebucht{money.SEP}Journal {known.journal_no}"
    at = documents.hanging_at(db, [doc.id])[doc.id]
    if at is not None:                                       # abgelöst: gebucht wird das Dokument, an dem es hängt
        return f"nicht zu buchen – hängt an {objects.obj_nr(at)}"
    where = _home(db, doc.id, doc.art)
    if where is None:
        return "noch nicht gebucht – zuerst an einen Auftrag oder eine Gesellschaft hängen"
    kind = objects.resolve_object_type(db, where)
    return f"noch nicht gebucht – {'am Auftrag' if kind == 'order' else 'an der Gesellschaft'} {objects.obj_nr(where)}"


documents.STAMPS.append(booked_words)


# ---------------------------------------------------------------------------
# Was noch zu buchen ist – EINE Abfrage für Aufgabe und Ansicht
# ---------------------------------------------------------------------------

#: ►►► **Die Dokumente «Lieferantenrechnung» (bzw. «Veranlagungsverfügung Einfuhr»), die in keinem Geldereignis stehen** – je mit ihrem Ort (``home``: die
#: erste Referenz auf einen Auftrag oder eine unserer Gesellschaften) und ob sie überhaupt irgendwo hängen. Ein
#: Papier, das an einem anderen Dokument hängt (abgelöst durch einen Scan, ``documents.replace``), wartet nicht –
#: gebucht wird das neue. Ein gegengebuchtes wartet wieder – dort, wo es neu hängt, sonst am alten Ort
#: (das Pflichtfeld der ersten Buchung bleibt stehen, R60). ◄◄◄
_UNBOOKED_SQL = """
SELECT d.id, d.object_id AS doc, d.name, d.created_at, d.facts, d.viewers,
       (SELECT r.object_id FROM document_refs r
          LEFT JOIN orders o ON o.object_id = r.object_id
          LEFT JOIN company_settings c ON c.object_id = r.object_id AND c.is_own
         WHERE r.document_id = d.id AND r.is_active AND (o.id IS NOT NULL OR c.id IS NOT NULL)
         ORDER BY (r.field IS NOT NULL), r.id LIMIT 1) AS home,
       EXISTS (SELECT 1 FROM document_refs r WHERE r.document_id = d.id AND r.is_active) AS hangs
  FROM documents d
 WHERE d.art = :art AND d.deleted_at IS NULL
   AND d.created_at >= CAST(:since AS timestamptz)
   AND NOT EXISTS (SELECT 1 FROM money_events e WHERE e.document_id = d.id
                      AND NOT EXISTS (SELECT 1 FROM money_events o WHERE o.reverses_id = e.id))
   AND NOT EXISTS (SELECT 1 FROM document_refs r JOIN documents n ON n.object_id = r.object_id
                    WHERE r.document_id = d.id AND r.is_active AND n.deleted_at IS NULL)
 ORDER BY d.created_at, d.id
"""


def unbooked(db: Session, since: Optional[date] = None, art: str = ART) -> list[dict[str, Any]]:
    """Die offenen Dokumente mit ihrem Ort: ``home`` – sonst der Betreiber, wenn sie nur an etwas anderem hängen
    (einer Person, einer fremden Firma); ohne jede Referenz keiner (dann greift «ohne Referenz»)."""
    start = tasks.start_of(since) if since else tasks.start_of(date(1970, 1, 1))
    rows = [dict(r) for r in db.execute(text(_UNBOOKED_SQL), {"art": art, "since": start}).mappings()]
    if any(r["home"] is None and r["hangs"] for r in rows):
        operator = sites.find_operator(db)
        for r in rows:
            if r["home"] is None and r["hangs"] and operator is not None:
                r["home"] = operator.object_id
    return [r for r in rows if r["home"] is not None]


def _home(db: Session, doc_id: int, art: str = ART) -> Optional[int]:
    """Der Ort eines offenen Dokuments (``unbooked``)."""
    return next((r["home"] for r in unbooked(db, art=art) if r["id"] == doc_id), None)


def documents_at(db: Session, place: int, viewer: Optional[UserProfile], art: str = ART) -> list[dict[str, Any]]:
    """►► **Die Lieferantenrechnungen (bzw. Veranlagungsverfügungen), die an diesem Ort auf das Buchen warten** – mit
    dem Gelesenen (Nummer, Datum, Betrag, MWST je Satz … – ``reading.bill_read`` bzw. ``reading.import_read``, die
    Vorbelegung des Dialogs) und, an einer Lieferantenrechnung, dem Vorschlag dazu (``_proposed``); nur, was
    ``viewer`` sieht. ◄◄"""
    rows = [r for r in unbooked(db, art=art) if r["home"] == place]
    if not rows:
        return []
    seen = {d.id for d in access.visible(db.query(Document).filter(Document.id.in_([r["id"] for r in rows])),
                                         viewer)}
    return [{"object_id": r["doc"], "name": r["name"], "created_at": r["created_at"],
             **(_proposed(db, place, r["facts"] or {}, viewer) if art == ART
                else {"read": reading.import_read(r["facts"] or {})})}
            for r in rows if r["id"] in seen]


def _proposed(db: Session, place: int, facts: dict[str, Any], viewer: Optional[UserProfile]) -> dict[str, Any]:
    """►► **Die Vorbelegung der Maske** – das nachgerechnete Gelesene, je Feld der Satz, was zu prüfen ist, der
    vorgeschlagene Lieferant mit seiner Herkunft, ob sein Konto neu ist, und an der Gesellschaft die Kostenart wie beim letzten Mal. Gebucht
    wird nie von selbst. ◄◄"""
    read = reading.bill_checked(facts)
    party = bill_supplier.suggest(db, read.values, viewer)
    kind = bill_supplier.cost_kind_before(db, place, party["object_id"]) if party else None
    note = bill_supplier.account_note(db, party["object_id"], read.values.get("iban")) if party else None
    return {"read": read.values, "doubts": read.doubts, "supplier": party, "cost_kind": kind, "account_note": note}


def _bill_tasks(db: Session) -> list[tasks.Task]:
    """Aufgabe «buchen» (``money-bill:<Dokument>`` · ``money-import:<Dokument>``): ein Dokument «Lieferantenrechnung»
    bzw. «Veranlagungsverfügung Einfuhr» ab 1.1.2027, in keinem Geldereignis – am Ort (Auftrag bzw. Gesellschaft),
    «Büro», Datum = Anlage; ohne Altersfilter. Eine vergessene Verfügung ist verlorene Vorsteuer."""
    return [tasks.Task(key=f"{key}:{r['doc']}", object_id=r["home"], part=PART, competence=comp.BUERO,
                       since=r["created_at"], viewers=r["viewers"])
            for key, art in (("money-bill", ART), ("money-import", IMPORT_ART)) for r in unbooked(db, TASKS_FROM, art)
            if not (art == IMPORT_ART and _import_too_early(r["facts"] or {}))]


def _import_too_early(facts: dict[str, Any]) -> bool:
    """Eine Verfügung von vor der MWST-Pflicht wird nie gebucht (``prepare_import``) – sie ist auch keine Aufgabe."""
    read = reading.import_read(facts).get("date")
    return bool(read) and datetime.strptime(read, "%d.%m.%Y").date() < vr.LIABLE_FROM


# ---------------------------------------------------------------------------
# Was ein Ausgabe-Beleg weiss – abgeleitet
# ---------------------------------------------------------------------------

def bills_of(db: Session, voucher: Voucher, today: Optional[date] = None) -> list[dict[str, Any]]:
    """►►► **Die Lieferantenrechnungen und Einfuhren eines Belegs mit ihrem offenen Rest** – eine Zahlung an eine
    bestimmte Rechnung (``pays_id``, die Belastung der Bankdatei, E6-3) zuerst dieser, alles andere der Reihe nach,
    die älteste zuerst (``money.open_per_invoice``, wie beim Verkauf); je Rechnung der Stand (``money.EXPENSE_STATES``),
    die Art (``kind`` · ``word``) und bei einer Leistung aus dem Ausland die abgeleitete Bezugsteuer
    (``acquisition``, nie gespeichert – L13). Eine gegengebuchte steht nur noch in der Zeitlinie. ◄◄◄"""
    today = today or clock.today()
    events = payments.events_of(db, voucher)
    lines = payments.lines_by_event(db, events)
    undone = payments.undone_ids(events)
    bills = [e for e in events if e.kind in (money.SUPPLIER_INVOICE, money.IMPORT) and e.id not in undone]
    grosses = [payments.gross_of(lines[e.id]) for e in bills]
    # Eine Gutschrift des Lieferanten (Summe unter 0) ist keine Forderung: sie mindert, wie eine Zahlung, was
    # der Reihe nach angerechnet ist – offen hat sie nie etwas (sonst summierten die Rechnungen über den Saldo).
    # E6-3: eine Zahlung, die eine bestimmte Rechnung bezahlt (``pays_id`` – die Belastung mit ihrer Referenz), geht
    # zuerst an diese; nur was sie übersteigt, kommt mit dem Rest der Reihe nach an die älteste.
    aimed = _aimed(events, lines)
    whole = [max(g, Decimal(0)) for g in grosses]
    firsts = [min(aimed.get(e.id, Decimal(0)), c) for e, c in zip(bills, whole)]
    claims = money.open_per_invoice([c - f for c, f in zip(whole, firsts)], payments.balance_of(db, voucher).open)
    opens = [o if g > 0 else Decimal(0) for g, o in zip(grosses, claims)]
    papers = payments.papers_of(db, bills)
    code = voucher.currency
    return [{"id": e.id, "kind": e.kind, "word": money.EVENT_WORDS[e.kind], "acquisition": _acquisition(lines[e.id]),
             "number": e.supplier_number, "journal_no": e.journal_no,
             "pay_reference": pay_reference.grouped(e.pay_reference) if e.pay_reference else None,
             "doc_date": e.doc_date, "due_on": e.due_on, "gross": cur.money(g, code), "open": cur.money(max(o, Decimal(0)), code),
             "state": money.expense_state(gross=g, open_=o, due_on=e.due_on, today=today),
             "document_object_id": papers.get(e.document_id), "reason": e.reason,
             "rate_line": money.rate_line(code, e.rate, e.rate_source, e.rate_date) if e.rate else None}
            for e, g, o in zip(bills, grosses, opens)]


def only_open(db: Session, voucher: Voucher) -> Optional[MoneyEvent]:
    """Ist genau eine Rechnung offen, bezahlt eine Zahlung ohne Angabe diese – so findet ihre Gegenbuchung später genau ihre
    Zahlung; sonst ``None`` (der Reihe nach)."""
    left = [b for b in bills_of(db, voucher) if Decimal(b["open"]) > money.TOLERANCE]
    return db.get(MoneyEvent, left[0]["id"]) if len(left) == 1 else None


def open_bill(db: Session, voucher: Voucher, event_id: Optional[int]) -> Optional[MoneyEvent]:
    """Die Lieferantenrechnung oder Einfuhr, die eine Zahlung bezahlt (``pays``) – eine dieses Belegs, noch offen; sonst
    am Feld ``pays`` abgewiesen. Leer = der Reihe nach (``only_open``)."""
    if event_id is None:
        return None
    bill = next((b for b in bills_of(db, voucher) if b["id"] == event_id), None)
    if bill is None:
        raise Invalid("Diese Lieferantenrechnung gehört nicht zu diesem Lieferanten an diesem Ort.", field="pays")
    if Decimal(bill["open"]) <= money.TOLERANCE:
        raise Invalid(f"Lieferantenrechnung {bill['number']} ist schon bezahlt.", field="pays")
    return db.get(MoneyEvent, event_id)


def _aimed(events: list[MoneyEvent], lines: dict[int, list[MoneyLine]]) -> dict[int, Decimal]:
    """Je Lieferantenrechnung, was Zahlungen **an sie** (``pays_id``, E6-3) brutto zahlten – ohne gegengebuchte."""
    undone = payments.undone_ids(events)
    out: dict[int, Decimal] = {}
    for e in events:
        if e.kind == money.PAYMENT and e.pays_id is not None and e.id not in undone:
            out[e.pays_id] = out.get(e.pays_id, Decimal(0)) + payments.gross_of(lines[e.id])
    return out


def _acquisition(lines: list[MoneyLine]) -> Optional[str]:
    """Die Bezugsteuer einer Lieferantenrechnung als Satz (L13) – aus ihren Zeilen ``acquisition``; sonst ``None``."""
    found = [ln for ln in lines if ln.tax_code == money.ACQUISITION]
    if not found:
        return None
    net = sum((ln.net_chf if ln.net_chf is not None else ln.net for ln in found), Decimal(0))
    return money.acquisition_words(net, found[0].rate)


def voucher_view(db: Session, voucher: Voucher, viewer: Optional[UserProfile]) -> dict[str, Any]:
    """►► **Ein Lieferant am Ort** – Name, offen, Stand (offen · fällig · bezahlt), seine Rechnungen, die Zeitlinie
    und was ``viewer`` tun darf (bezahlen, ausbuchen, behalten). ◄◄"""
    today = clock.today()
    b = payments.balance_of(db, voucher)
    bills = bills_of(db, voucher, today)
    allowed = viewer is not None and policy.may(viewer, "money.payment")
    named = record_labels.known(db, [voucher.party_object_id]).get(voucher.party_object_id)
    open_due = [x["due_on"] for x in bills if Decimal(x["open"]) > money.TOLERANCE]
    state = "overpaid" if b.overpaid else "paid" if not b.owed else (
        "due" if any(x["state"] == "due" for x in bills) else "open")
    code = voucher.currency
    return {"voucher": voucher.id, "party": {"object_id": voucher.party_object_id,
                                             "name": named.name if named else None},
            "cost_kind": voucher.cost_kind, "cost_word": ck.word_of(voucher.cost_kind), "currency": code,
            "open": cur.money(b.open, code), "paid": cur.money(b.paid, code), "state": state,
            "state_word": money.EXPENSE_STATES[state], "due_on": min(open_due) if open_due else None,
            "bills": _with_lines(db, voucher, bills) if voucher.order_id else bills,
            "may_move": allowed and voucher.order_id is not None, "events": payments.events_out(db, voucher, viewer),
            "may_pay": allowed and b.owed, "pay_amount": cur.money(b.open, code) if b.owed else None,
            "may_write_off": allowed and money.settle_kind(b) == money.WRITEOFF,
            "may_keep": allowed and money.settle_kind(b) == money.OVERPAYMENT}


def _with_lines(db: Session, voucher: Voucher, bills: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Je Rechnung ihre Positionen und der Auftrag, zu dem eine gehört (leer: der des Belegs)."""
    rows = db.query(VoucherLine, Order).outerjoin(Order, Order.id == VoucherLine.order_id).filter(
        VoucherLine.voucher_id == voucher.id).order_by(VoucherLine.pos).all()
    names = record_labels.labels(db, {o.object_id for _, o in rows if o is not None})
    of: dict[Optional[int], list[dict[str, Any]]] = {}
    for ln, order in rows:
        net = money.line_net(ln.quantity, ln.price, voucher.currency)
        of.setdefault(ln.money_event_id, []).append({
            "line": ln.id, "kind": ln.kind, "word": money.BILL_KINDS[ln.kind], "text": ln.text, "net": cur.money(net, voucher.currency),
            "order": {"object_id": order.object_id, "name": names[order.object_id].name if order.object_id in names else None}
            if order is not None else None})
    return [b | {"lines": of.get(b["id"], [])} for b in bills]


def move_line(db: Session, actor: UserProfile, voucher: Voucher, line_id: int, order: Optional[int]) -> None:
    """►►► **Eine gebuchte Position gehört zu einem anderen Auftrag** – leer: wieder zu dem ihres Belegs. ◄◄◄ Nur die Kosten
    wandern; Rechnung, Zahlung und Journal bleiben, wo sie sind. Wer und wann steht im Log."""
    policy.require(actor, "money.payment")
    locks.xact(db, locks.JOURNAL, voucher.company_object_id)
    line = db.query(VoucherLine).filter(VoucherLine.id == line_id, VoucherLine.voucher_id == voucher.id).with_for_update().first()
    if line is None:
        raise NotFound(f"Diese Position ({line_id}) steht nicht auf einer Rechnung dieses Lieferanten hier.")
    if db.query(MoneyEvent.id).filter(MoneyEvent.reverses_id == line.money_event_id).first() is not None:
        raise Conflict("Diese Rechnung ist gegengebucht – ihre Positionen zählen nicht mehr.", field="order")
    home = db.get(Order, voucher.order_id) if voucher.order_id else None
    place = Place(home.object_id if home else voucher.company_object_id, voucher.company_object_id, home)
    if home is None:
        raise Invalid("Eine Position an der Gesellschaft gehört zu keinem Auftrag.", field="order")
    before, line.order_id = line.order_id, assert_line_order(db, place, order, "order")
    db.flush()
    _say_moved(db, voucher, line, {before, line.order_id})


def _say_moved(db: Session, voucher: Voucher, line: VoucherLine, ids: set[Optional[int]]) -> None:
    """Im Verlauf jedes anderen Auftrags, dessen Kosten sich damit ändern – am Auftrag der Rechnung steht die Zeile selbst."""
    nr = dict(db.query(Order.id, Order.object_id).filter(Order.id.in_({i for i in (*ids, voucher.order_id) if i})).all())
    for i in ids - {None, voucher.order_id}:
        log.event(db, "money.line_moved", nr[i], {"text": line.text, "bill_at": nr[voucher.order_id],
                                                  "order": nr[line.order_id or voucher.order_id]})


# ---------------------------------------------------------------------------
# Der Einstand je Ware (E6-2, L14) – abgeleitet, nie gespeichert
# ---------------------------------------------------------------------------

def priced_lines(db: Session, vouchers: list[Voucher],
                 kinds: tuple[str, ...] = (money.GOODS, money.LANDED), *,
                 gone: Optional[frozenset[int]] = None) -> list[tuple[Voucher, VoucherLine, Decimal]]:
    """Die Positionen (ohne Angabe Ware und Bezugskosten) der Lieferantenrechnungen dieser Belege – je mit ihrem Netto in Franken
    (Netto in der Währung des Belegs × Kurs ihrer Rechnung, ``money.to_chf``). Die Positionen einer
    gegengebuchten Rechnung zählen nirgends: nicht im Einstand, nicht in den Kosten, nicht im Inventar.
    ``gone`` = welche stattdessen nicht zählen (der Stichtag, ``services/inventory``)."""
    ids = [v.id for v in vouchers]
    if not ids:
        return []
    rows = (db.query(VoucherLine, MoneyEvent).join(MoneyEvent, MoneyEvent.id == VoucherLine.money_event_id)
            .filter(VoucherLine.voucher_id.in_(ids), VoucherLine.kind.in_(kinds), MoneyEvent.id.notin_(_reversed(db) if gone is None else gone))
            .order_by(MoneyEvent.id, VoucherLine.pos).all())
    by_id = {v.id: v for v in vouchers}
    out = []
    for ln, event in rows:
        voucher = by_id[ln.voucher_id]
        net = money.line_net(ln.quantity, ln.price, voucher.currency)
        out.append((voucher, ln, money.to_chf(net, event.rate)))
    return out


def order_lines(db: Session, order: Order, kinds: tuple[str, ...] = (money.GOODS, money.LANDED), *,
                known: Optional[Container[int]] = None, gone: Optional[frozenset[int]] = None) -> list[tuple[Voucher, VoucherLine, Decimal]]:
    """►►► **Was ein Auftrag von Lieferanten trägt** – die EINE Lesart für Einstand und Kosten: jede Position seiner Rechnungen, die
    nicht einem anderen Auftrag gehört, und jede Position fremder Rechnungen, die ihm gehört; je mit ihrem Betrag in Franken.
    ◄◄◄ Bezugskosten ohne eigenen Auftrag folgen der Ware ihrer Rechnung: geht diese auf mehrere Aufträge, verteilen sie sich
    darauf nach Wert (``money.spread``, kein Rappen verloren). ``known`` = die Aufträge, die es an einem Stichtag schon gab: was zu
    einem späteren gehört, zählt dann noch beim Auftrag seiner Rechnung (Jahresende)."""
    events = [i for (i,) in db.query(VoucherLine.money_event_id).join(Voucher, Voucher.id == VoucherLine.voucher_id).filter(
        Voucher.direction == money.OUT, VoucherLine.money_event_id.isnot(None),
        or_(Voucher.order_id == order.id, VoucherLine.order_id == order.id)).distinct()]
    if not events:
        return []
    vouchers = db.query(Voucher).join(MoneyEvent, MoneyEvent.voucher_id == Voucher.id).filter(MoneyEvent.id.in_(events)).all()
    of: dict[Optional[int], list[tuple[Voucher, VoucherLine, Decimal]]] = {}
    for row in priced_lines(db, vouchers, tuple(money.BILL_KINDS), gone=gone):
        if row[1].money_event_id in events:
            of.setdefault(row[1].money_event_id, []).append(row)
    return [(v, ln, part) for rows in of.values() for v, ln, chf in rows if ln.kind in kinds
            for part in [_part_of(order.id, v, ln, chf, rows, known)] if part is not None]


def _part_of(order: int, voucher: Voucher, line: VoucherLine, chf: Decimal,
             bill: list[tuple[Voucher, VoucherLine, Decimal]], known: Optional[Container[int]]) -> Optional[Decimal]:
    """Was von einer Position dieser Rechnung zu ``order`` gehört – ``None``: nichts."""
    def own(ln: VoucherLine) -> Optional[int]:
        return ln.order_id if known is None or ln.order_id in known else None

    if line.kind != money.LANDED or own(line) is not None:
        return chf if (own(line) or voucher.order_id) == order else None
    goods: dict[int, Decimal] = {}
    for v, ln, value in bill:
        if ln.kind == money.GOODS:
            to = own(ln) or v.order_id
            goods[to] = goods.get(to, Decimal(0)) + value
    if not goods:
        return chf if voucher.order_id == order else None
    # Eine Gutschrift trägt nur Minus: verteilt wird nach dem Betrag, sonst höbe sie ihre Rechnung je Auftrag nicht auf.
    sign = -1 if sum(goods.values(), Decimal(0)) < 0 else 1
    parts = dict(zip(goods, money.spread(chf, [sign * w for w in goods.values()])))
    return parts.get(order) or None


def _from_elsewhere(db: Session, order: Order) -> list[dict[str, Any]]:
    """Die Positionen aus Rechnungen, die an einem anderen Auftrag gebucht sind."""
    rows = [(v, ln, chf) for v, ln, chf in order_lines(db, order, tuple(money.BILL_KINDS)) if v.order_id != order.id]
    if not rows:
        return []
    events = {e.id: e for e in db.query(MoneyEvent).filter(MoneyEvent.id.in_({ln.money_event_id for _, ln, _ in rows}))}
    papers = dict(db.query(Document.id, Document.object_id).filter(Document.id.in_({e.document_id for e in events.values()})).all())
    homes = dict(db.query(Order.id, Order.object_id).filter(Order.id.in_({v.order_id for v, _, _ in rows})).all())
    names = record_labels.labels(db, {v.party_object_id for v, _, _ in rows})
    return [{"line": ln.id, "text": ln.text, "chf": cur.money(chf, money.HOME_CURRENCY), "order": homes[v.order_id],
             "number": events[ln.money_event_id].supplier_number, "document_object_id": papers.get(events[ln.money_event_id].document_id),
             "party": {"object_id": v.party_object_id, "name": names[v.party_object_id].name if v.party_object_id in names else None}}
            for v, ln, chf in rows]


def landed_of(db: Session, order_object_id: int, *, gone: Optional[frozenset[int]] = None) -> dict[str, Any]:
    """►►► **Der Einstand je Ware eines Auftrags** (L14, D14) – je Position Ware aller Ausgabe-Belege des Auftrags ihr
    Netto in Franken plus ihr Anteil an den Bezugskosten (alle Lieferanten des Auftrags, ``order_lines``), nach Wert verteilt
    (``money.landed``). Die Einfuhrsteuer geht nie hinein (sie ist Vorsteuer). Bezugskosten ohne Ware: der Satz
    ``money.LANDED_WITHOUT_GOODS``. ◄◄◄"""
    priced = order_lines(db, place_of(db, order_object_id, at_order=True).order, gone=gone)
    goods = [(v, ln, chf) for v, ln, chf in priced if ln.kind == money.GOODS]
    costs = sum((chf for _, ln, chf in priced if ln.kind == money.LANDED), Decimal(0))
    values = money.landed([chf for _, _, chf in goods], costs)
    names = record_labels.labels(db, {v.party_object_id for v, _, _ in goods})
    home = money.HOME_CURRENCY
    rows = [{"line": ln.id, "text": ln.text, "quantity": money.qty_text(ln.quantity), "unit": ln.unit,
             "party": {"object_id": v.party_object_id,
                       "name": names[v.party_object_id].name if v.party_object_id in names else None},
             "net_chf": cur.money(chf, home), "share": cur.money(value - chf, home), "landed": cur.money(value, home)}
            for (v, ln, chf), value in zip(goods, values)]
    return {"rows": rows, "costs": cur.money(costs, home),
            "total": cur.money(sum(values, Decimal(0)), home),
            "note": money.LANDED_WITHOUT_GOODS if costs and not goods else None}


def place_view(db: Session, place: int, viewer: Optional[UserProfile], *, at_order: bool) -> dict[str, Any]:
    """►► **Der Teil «Ausgaben» an einem Auftrag** – je Lieferant eine Zeile, die Dokumente, die auf das Buchen
    warten, und ob «Lieferantenrechnung buchen» geht (Recht «Büro» oder Admin). ◄◄"""
    where = place_of(db, place, at_order=at_order)
    # Ein Lesedurchgang: Buchungen, Zeilen, Papiere und Erklärungen aller Belege je in einer Abfrage.
    with reading_once.once():
        rows = vouchers_at(db, where)
        reading_once.expect("voucher", (v.id for v in rows))
        reading_once.expect("record", (v.party_object_id for v in rows))
        vouchers = [voucher_view(db, v, viewer) for v in rows]
    return {"vouchers": vouchers,
            "documents": documents_at(db, place, viewer),
            "imports": documents_at(db, place, viewer, IMPORT_ART),
            "landed": landed_of(db, place) if at_order else None,
            "elsewhere": _from_elsewhere(db, where.order) if where.order is not None else [],
            "may_book": viewer is not None and policy.may(viewer, "money.payment")}


def company_view(db: Session, company: int, viewer: Optional[UserProfile]) -> dict[str, Any]:
    """►► **Der Teil «Ausgaben» an der Gesellschaft** – je Kostenart (in der Reihenfolge der Liste) ihre Lieferanten
    mit Saldo; dazu die Dokumente, die hier auf das Buchen warten, und die wählbaren Kostenarten. ◄◄"""
    base = place_view(db, company, viewer, at_order=False)
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in base["vouchers"]:
        groups.setdefault(row["cost_kind"], []).append(row)
    order = list(ck.KINDS)
    kinds = [{"kind": k, "word": ck.word_of(k), "hint": ck.KINDS[k].hint if k in ck.KINDS else None,
              "vouchers": rows} for k, rows in sorted(groups.items(),
                                                       key=lambda x: order.index(x[0]) if x[0] in order else 99)]
    return {"company": company, "kinds": kinds, "documents": base["documents"], "imports": base["imports"],
            "may_book": base["may_book"]}


# ---------------------------------------------------------------------------
# Offene Lieferantenrechnungen und die Aufgabe «bezahlen»
# ---------------------------------------------------------------------------

#: Die Ausgabe-Belege mit offenem Saldo (wir schulden mehr als die Toleranz) – der Saldo in SQL wie beim Verkauf.
_OPEN_SUM = f"sum(({payments.SIGN_SQL}) * coalesce(l.net + l.tax, 0))"
_OWED_SQL = f"""
SELECT v.id FROM vouchers v
  JOIN money_events e ON e.voucher_id = v.id
  LEFT JOIN money_events o ON o.id = e.reverses_id
  LEFT JOIN money_lines l ON l.money_event_id = e.id
 WHERE v.direction = '{money.OUT}' AND (CAST(:company AS bigint) IS NULL OR v.company_object_id = :company)
 GROUP BY v.id
HAVING CASE WHEN :back THEN -{_OPEN_SUM} ELSE {_OPEN_SUM} END > :tolerance
 ORDER BY v.id
"""


def _unsettled(db: Session, company: Optional[int], *, back: bool) -> list[Voucher]:
    """Die Ausgabe-Belege, an denen wir noch schulden – mit ``back`` die, an denen der Lieferant uns schuldet."""
    ids = [r[0] for r in db.execute(text(_OWED_SQL), {"company": company, "tolerance": money.TOLERANCE, "back": back})]
    return db.query(Voucher).filter(Voucher.id.in_(ids)).order_by(Voucher.id).all() if ids else []


def open_bills(db: Session, company: Optional[int] = None) -> list[tuple[Voucher, dict[str, Any]]]:
    """Jede Lieferantenrechnung mit offenem Rest – je mit ihrem Beleg."""
    out = []
    today = clock.today()
    for v in _unsettled(db, company, back=False):
        out += [(v, b) for b in bills_of(db, v, today) if Decimal(b["open"]) > money.TOLERANCE]
    return out


def credits_left(db: Session, company: int) -> list[tuple[Voucher, Decimal]]:
    """Was uns Lieferanten zurückzahlen: zu viel bezahlt, meist nach ihrer Gutschrift – je Beleg der Betrag."""
    found = [(v, money.refundable(payments.balance_of(db, v))) for v in _unsettled(db, company, back=True)]
    return [(v, left) for v, left in found if left > money.TOLERANCE]


def _pay_tasks(db: Session) -> list[tasks.Task]:
    """Aufgabe «bezahlen» (``money-pay:<Geldereignis>``): offener Rest, ab fünf Tagen vor der Fälligkeit – am Ort
    des Belegs, «Büro», Datum = Fälligkeit − 5 Tage; ohne Altersfilter."""
    today = clock.today()
    out = []
    for v, b in open_bills(db):
        start = b["due_on"] - timedelta(days=PAY_AHEAD)
        if today >= start:
            out.append(tasks.Task(key=f"money-pay:{b['id']}", object_id=payments.place_of(db, v), part=PART,
                                  competence=comp.BUERO, since=tasks.start_of(start)))
    return out


def _cursor(value: Optional[str]) -> Optional[tuple[date, int]]:
    if not value:
        return None
    try:
        day, eid = value.split("_", 1)
        return date.fromisoformat(day), int(eid)
    except ValueError:
        raise Invalid(f"«{value}» ist keine Stelle in der Liste (Form «JJJJ-MM-TT_Nummer», aus `next`).",
                      field="after") from None


def payables(db: Session, company: int, *, after: Optional[str] = None) -> dict[str, Any]:
    """►► **Offene Lieferantenrechnungen einer Gesellschaft** – die fälligen zuerst (nach Fälligkeit), 30 je Seite
    (``next``), je Rechnung Lieferant, Ort, offen in ihrer Währung; die Summen je Währung über alle. ◄◄"""
    sites.require_own(db, company)
    rows = sorted(open_bills(db, company), key=lambda x: (x[1]["due_on"], x[1]["id"]))
    start = _cursor(after)
    page = [x for x in rows if start is None or (x[1]["due_on"], x[1]["id"]) > start]
    more = len(page) > PAGE
    page = page[:PAGE]
    names = record_labels.labels(db, {v.party_object_id for v, _ in page})
    today = clock.today()
    items = [{"voucher": v.id, "bill": b["id"], "number": b["number"], "place": payments.place_of(db, v),
              "party": {"object_id": v.party_object_id,
                        "name": names[v.party_object_id].name if v.party_object_id in names else None},
              "doc_date": b["doc_date"], "due_on": b["due_on"], "overdue": b["due_on"] < today,
              "open": b["open"], "currency": v.currency, "document_object_id": b["document_object_id"]}
             for v, b in page]
    sums: dict[str, list[Decimal]] = {}
    for v, b in rows:
        found = sums.setdefault(v.currency, [Decimal(0), Decimal(0)])
        found[0] += Decimal(b["open"])
        found[1] += 1
    last = page[-1][1] if more else None
    return {"company": company, "items": items,
            "sums": [{"currency": c, "open": cur.money(x[0], c), "count": int(x[1])}
                     for c, x in sorted(sums.items(), key=lambda y: (y[0] != money.HOME_CURRENCY, y[0]))],
            "next": f"{last['due_on'].isoformat()}_{last['id']}" if last else None}


tasks.source(lambda db, staff, now: _bill_tasks(db) + _pay_tasks(db))


def bills_by_reference(db: Session, company: int, reference: Optional[str]) -> list[MoneyEvent]:
    """►►► **Die Lieferantenrechnungen einer Gesellschaft mit dieser Zahlungsreferenz** (E6-3, L16) – verglichen
    kompakt (``pay_reference.compact``: Leerzeichen und Gross/klein gleich), ohne gegengebuchte. Die Bankdatei bucht
    eine Belastung nur, wenn es **genau eine** gibt; die Referenz ist das Einzige, worüber sie zuordnet (nie der
    Betrag, nie der Name). ◄◄◄"""
    ref = pay_reference.compact(reference)
    if not ref:
        return []
    return (db.query(MoneyEvent).filter(MoneyEvent.company_object_id == company,
                                        MoneyEvent.kind == money.SUPPLIER_INVOICE,
                                        MoneyEvent.pay_reference == ref, MoneyEvent.id.notin_(_reversed(db)))
            .order_by(MoneyEvent.id).all())


def event_of(db: Session, voucher: Voucher, event_id: int) -> MoneyEvent:
    """Ein Geldereignis dieses Ausgabe-Belegs – sonst am Feld ``event`` abgewiesen."""
    event = db.get(MoneyEvent, event_id)
    if event is None or event.voucher_id != voucher.id:
        raise Invalid(f"Das Geldereignis {event_id} gehört nicht zu diesem Lieferanten.", field="event")
    return event


def sale_problem(voucher: Voucher) -> Optional[str]:
    """►► **Gehört das zu unserem Verkauf?** – an einem Ausgabe-Beleg der Satz, wo es hingehört (Zahlung,
    Gegenbuchung und Bestätigung am Auftrag sind für das Geld, das hereinkommt). ↔ ``assert_sale``. ◄◄"""
    if voucher.direction != money.OUT:
        return None
    return ("Das ist Geld an einen Lieferanten – bezahlt, ausgebucht und gegengebucht wird es im Teil «Ausgaben» "
            "bei diesem Lieferanten.")


def assert_sale(voucher: Voucher) -> None:
    """Dieselbe Regel als Tor – 409 ``expense``."""
    why = sale_problem(voucher)
    if why:
        raise Conflict(why, code="expense")
