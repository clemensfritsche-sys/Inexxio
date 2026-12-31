"""►►► **Der Beleg am Auftrag – der Abschnitt «Geld»** (R58, R59, R63, R68; Bauplan E2). ◄◄◄

* ``voucher_of`` – der Beleg eines Auftrags: eine Partei (die Person des Auftrags), eine Richtung
  (Einnahme), ein Ort (der Auftrag, R58). Er entsteht mit der ersten Position, nie vorher; ein
  Beleg je Auftrag und Partei (``uq_vouchers_order_party``).
* ``add_line`` · ``change_line`` · ``drop_line`` – die Positionen (Soft-Delete), **solange es keine
  Zusage und keine Rechnung gibt** (``edit_problem``, E4): eine gestellte Rechnung ändert sich nie (R60) – ihre Zahlen stehen eingefroren
  im Geldereignis und im Papier.
* ``billing`` – an wen die Rechnung geht: die Person, mit Firma «z. H.»; die Anschrift aus dem
  Adressbuch (Geschäftskonto, wenn sie einer Firma zugeordnet ist). Daraus folgen die wählbaren
  Steuercodes (``money.choices``) – eingefroren erst im Papier.
* ``set_ownership`` – die Eigentumswahl (R15, E4), bis zur Zusage.
* ``lock`` – die Sperre des Belegs (= Journal der Gesellschaft): Positionen, Eigentum, Frist, Offerte, Zusage
  und jede Rechnung prüfen erst unter ihr (E4).
* ``addressee`` – die Anschrift der Partei, wie sie auf dem Papier steht (EINE Stelle).
* ``view`` – was der Abschnitt zeigt: Positionen, Summen je Satz, gestellte Rechnungen, und ob
  «Rechnung stellen» geht – sonst der Satz, warum (R84).

**Geld ändert nur der Beleg** (R59): Positionen schreibt nur dieses Modul, Geldereignisse nur
``services/invoices`` (Rechnung) und ``services/payments`` (Zahlung, Ausgleich, Gegenbuchung, E3).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from functools import wraps
from typing import Any, Callable, Iterable, Optional, TypeVar

from sqlalchemy.orm import Session

from ..core import clock, locks, reading
from ..domain import countries, hs, incoterms, money, number, papers, policy, tongue, vat_place, warranty, words
from ..domain import communication as dc
from ..domain import finish as dfin
from ..domain.errors import Conflict, Invalid, NotFound
from ..domain.tongue import say
from ..models import Cancellation, Document, MoneyEvent, MoneyLine, Order, Version, Voucher, VoucherLine
from ..schemas.money import LineIn, LinePatch
from . import address, address_book, objects, people, sites

#: Die Zahlungsfrist eines neuen Belegs.
DUE_DAYS = 30
#: Höchstbetrag eines Preises – gegen Tippfehler.
MAX_PRICE = Decimal("99999999.99")
#: Höchstbetrag einer Position (Menge × Preis) – mehr trägt kein Einzahlungsschein.
MAX_NET = Decimal("999999999.99")


def order_of(db: Session, object_id: int) -> Order:
    """Der Auftrag zu einer Objektnummer – sonst 404 mit der Nummer."""
    order = db.query(Order).filter(Order.object_id == object_id).first()
    if order is None:
        raise NotFound(f"Einen Auftrag {objects.obj_nr(object_id)} gibt es nicht.")
    return order


def expect(orders: Iterable[Order]) -> None:
    """Nach diesen Aufträgen wird gleich gefragt (``core/reading.expect``) – sie selbst, ihre Fassung, ihre Partei."""
    rows = list(orders)
    reading.expect("order", (o.id for o in rows))
    reading.expect("version", (o.version_id for o in rows))
    reading.expect("person", (o.party_object_id for o in rows))


def version_of(db: Session, version_id: int) -> Optional[Version]:
    """Eine Fassung nach ``versions.id`` (im Lesedurchgang alle erwarteten zusammen)."""
    if not reading.active():
        return db.get(Version, version_id)
    return reading.one("version", "row", version_id, lambda ids: {
        v.id: v for v in db.query(Version).filter(Version.id.in_(ids))})


def content_of(db: Session, order: Order) -> dict[str, Any]:
    """Der Inhalt der Fassung, nach der der Auftrag läuft (R24)."""
    version = version_of(db, order.version_id)
    return dict(version.content or {}) if version is not None else {}


def voucher_of(db: Session, order: Order, *, create: bool = False) -> Optional[Voucher]:
    """Der Beleg des Auftrags (Einnahme, an seine Partei) – mit ``create`` angelegt, in der Währung aus dem
    Land der Rechnungsanschrift (E5b-1, W1: ``money.sale_currency`` – die Währung der Gesellschaft entscheidet
    nicht mehr; geändert wird bis zum ersten Papier mit ``set_currency``)."""
    def many(ids: list[int]) -> dict[Any, Voucher]:
        rows = {v.order_id: v for v in db.query(Voucher).join(Order, Order.id == Voucher.order_id).filter(
            Voucher.order_id.in_(ids), Voucher.party_object_id == Order.party_object_id, Voucher.direction == money.IN)}
        reading.expect("voucher", (v.id for v in rows.values()))
        return rows

    row = reading.one("order", "voucher", order.id, many)
    if row is None and create:
        sites.require_own(db, order.company_object_id)
        country = billing(db, order).get("country")
        currency = money.sale_currency(address.iso2(country) if country else None)
        row = Voucher(order_id=order.id, company_object_id=order.company_object_id,
                      party_object_id=order.party_object_id, direction=money.IN,
                      currency=currency, due_days=DUE_DAYS, language=party_language(db, order))
        db.add(row)
        db.flush()
    return row


def lines_of(db: Session, voucher: Optional[Voucher]) -> list[VoucherLine]:
    """Die gültigen Positionen eines Belegs, in ihrer Reihenfolge."""
    if voucher is None:
        return []
    return list(reading.one("voucher", "lines", voucher.id, lambda ids: reading.grouped(
        db.query(VoucherLine).filter(VoucherLine.voucher_id.in_(ids), VoucherLine.is_active.is_(True))
        .order_by(VoucherLine.pos, VoucherLine.id), "voucher_id")) or [])


def free(db: Session, voucher: Optional[Voucher]) -> bool:
    """►► **Alles gratis** – es gibt Positionen, und ihr Total ist 0 (Garantie, Kulanz): dann ist nichts anzuzahlen
    und nichts zu bezahlen. Ohne eine Position ist noch nichts erfasst – ``False``. ◄◄"""
    from . import payments
    if voucher is None or not lines_of(db, voucher):
        return False
    split = payments.positions(db, voucher, clock.today())
    return Decimal(money.totals(split, voucher.currency)["gross"]) == 0


def gratis(db: Session, voucher: Optional[Voucher]) -> bool:
    """►► **Es gibt nichts zu verrechnen** – alles gratis (``free``) und nichts davon wird ausgeführt (die Proforma für
    den Zoll bleibt nötig). EINE Lesart für den Zustand des Auftrags, «Als Nächstes» und die Aufgabe. ◄◄"""
    return free(db, voucher) and not any(r.tax_code == money.EXPORT for r in lines_of(db, voucher))


def issued(db: Session, voucher: Optional[Voucher]) -> list[MoneyEvent]:
    """Die Rechnung am Schluss eines Belegs (Rechnung bzw. Schlussrechnung) – es gilt höchstens eine: jede weitere ersetzt
    die davor (``replaced``)."""
    return [e for e in billed(db, voucher) if e.kind == money.INVOICE]


def replaced(db: Session, voucher: Optional[Voucher]) -> dict[int, MoneyEvent]:
    """►► **Welche Rechnung welche ersetzt** – Ereignis der alten → die neue. Abgeleitet: eine zweite Rechnung am Schluss gibt es
    nur über «Rechnung ersetzen» (``services/replacing``; ``invoices.issue_problem`` hält jede andere). ◄◄"""
    finals = issued(db, voucher)
    return {old.id: new for old, new in zip(finals, finals[1:])}


def void(db: Session, voucher: Optional[Voucher]) -> set[int]:
    """►►► **Was im Saldo nicht mehr zählt** – Rechnungen samt ihren Gutschriften, als wären sie nie gestellt (zusammen immer 0). ◄◄◄
    Eine **ersetzte** Rechnung: sonst gälte dieselbe Leistung als zweimal gestellt, und zu viel Bezahltes liesse sich nicht
    behalten. Und eine Anzahlungs- oder Teilrechnung, die **ganz gutgeschrieben** ist, bevor Geld dafür kam: was danach
    eingeht, ist wieder eine Vorauszahlung mit Quittung. War sie bezahlt oder ist der Auftrag storniert, zählt sie weiter –
    das Geld gehört dann der Partei."""
    if voucher is None or voucher.direction != money.IN:
        return set()
    events = events_of(db, voucher)
    credits = [e for e in events if e.kind == money.CREDIT]
    if not credits:
        return set()
    gone = set(replaced(db, voucher))
    early = [e for e in events if e.kind in money.EARLIER_KINDS and any(c.credits_id == e.id for c in credits)]
    if early and cancellation_of(db, voucher) is None:
        lines = event_lines(db, [e.id for e in (*early, *credits)])
        gross = {i: sum((ln.net + ln.tax for ln in rows), Decimal(0)) for i, rows in lines.items()}
        paid = min((e.id for e in events if e.kind == money.PAYMENT and e.document_id is None), default=None)
        for e in early:
            mine = [c.id for c in credits if c.credits_id == e.id]
            if sum((gross[i] for i in mine), Decimal(0)) == gross[e.id] and (paid is None or paid > max(mine)):
                gone.add(e.id)
    return gone | {c.id for c in credits if c.credits_id in gone}


def billed(db: Session, voucher: Optional[Voucher]) -> list[MoneyEvent]:
    """►► **Jede gestellte Rechnung eines Belegs** – Anzahlungs-, Teil- und Schlussrechnung
    (``money.INVOICE_KINDS``), älteste zuerst. ◄◄"""
    if voucher is None:
        return []
    return [e for e in events_of(db, voucher) if e.kind in money.INVOICE_KINDS]


def counted(db: Session, voucher: Optional[Voucher]) -> list[MoneyEvent]:
    """►►► **Die Rechnungen, die noch zählen** (R61) – ``billed`` ohne die, die **ganz** gutgeschrieben sind. ◄◄◄
    Eine ganz gutgeschriebene Anzahlungs- oder Teilrechnung ist, als wäre sie nie gestellt: die Schlussrechnung zieht
    sie nicht ab, sie macht Platz für eine neue, und eine Anzahlung ist wieder zu stellen. Eine Teilgutschrift ist
    ein Nachlass – die Rechnung zählt weiter ganz. Was die Schlussrechnung schon abgezogen hat, zählt weiter: wird es
    danach gutgeschrieben, mindert das nur noch das Geld. Gelesen aus den Gutschriften, nie aus dem Rest: eine
    Ausbuchung nimmt eine Rechnung nicht zurück."""
    found = billed(db, voucher)
    credits = [e for e in events_of(db, voucher) if e.kind == money.CREDIT] if found else []
    if not credits:
        return found
    lines = event_lines(db, [e.id for e in (*found, *credits)])
    gross = {i: sum((ln.net + ln.tax for ln in rows), Decimal(0)) for i, rows in lines.items()}

    def stands(e: MoneyEvent, until: Optional[int] = None) -> bool:
        mine = [gross[c.id] for c in credits if c.credits_id == e.id and (until is None or c.id < until)]
        return not mine or sum(mine) != gross[e.id]

    final = next((e.id for e in reversed(found) if e.kind == money.INVOICE and stands(e)), None)
    return [e for e in found if stands(e, None if e.kind == money.INVOICE else final)]


def events_of(db: Session, voucher: Optional[Voucher]) -> list[MoneyEvent]:
    """Die Geldereignisse eines Belegs, in ihrer Reihenfolge."""
    if voucher is None:
        return []

    def many(ids: list[int]) -> dict[int, list[MoneyEvent]]:
        rows = db.query(MoneyEvent).filter(MoneyEvent.voucher_id.in_(ids)).order_by(MoneyEvent.id).all()
        reading.expect("event", (e.id for e in rows))
        reading.expect("document", (e.document_id for e in rows if e.document_id))
        reading.expect("record", (e.payer_object_id for e in rows if e.payer_object_id))
        return reading.grouped(rows, "voucher_id")

    return list(reading.one("voucher", "events", voucher.id, many) or [])


# ---------------------------------------------------------------------------
# An wen die Rechnung geht
# ---------------------------------------------------------------------------

def firm_of(db: Session, order: Order) -> Optional[Any]:
    """Die Firma, der die Person des Auftrags zugeordnet ist – ``None``, wenn sie keine hat."""
    u = people.by_object_id(db, order.party_object_id)
    return people.buying_firm(u)


def billing(db: Session, order: Order, business: Optional[bool] = None) -> dict[str, Any]:
    """►► **Der Leistungsempfänger, wie er auf der Rechnung steht** – Zeilen (Firma zuerst, die
    Person «z. H.»), Anschrift aus dem Adressbuch, Land von Sitz und Lieferung, ob eine Firma,
    die UID. **Ob für die Firma oder privat bestellt wird, sagt der Auftrag** (``orders.business``,
    nur mit Firma wirksam): Geschäftskonto bzw. privates Konto des Adressbuchs. Abgeleitet bis zur
    Freigabe; eingefroren im Papier. ``business`` fragt «wie wäre es, wenn …» (``buyer_problem``). ◄◄"""
    party = order.party_object_id
    u = people.by_object_id(db, party)
    if u is None:
        raise NotFound(f"Eine Person {objects.obj_nr(party)} gibt es nicht.")
    wants = order.business if business is None else business
    firm = people.buying_firm(u) if wants else None
    account = address_book.BUSINESS if firm is not None else address_book.PRIVATE
    billed = address_book.pick(db, u.id, None, "billing", account)
    shipped = address_book.pick(db, u.id, None, "delivery", account) or billed
    from . import web_orders
    return web_orders.typed(db, order) or {
        "lines": people.billing_name(u, firm=firm is not None),
        "name": sites.legal_name(firm) if firm is not None else people.name(u),
        "address": address_book.lines(billed),
        "street": billed.street1 if billed is not None else None,
        "zip": billed.zip if billed is not None else None,
        "city": billed.city if billed is not None else None,
        "country": billed.country if billed is not None else None,
        "delivery_country": shipped.country if shipped is not None else None,
        "delivery_zip": shipped.zip if shipped is not None else None,
        "delivery_address": address_book.lines(shipped),
        "business": firm is not None,
        "uid": sites.uid_of(firm),
    }


def billing_of(db: Session, voucher: Voucher) -> dict[str, Any]:
    """``billing`` zum Auftrag eines Belegs."""
    return billing(db, db.get(Order, voucher.order_id))


#: Die zwei Arten zu bestellen – das Wort im Satz.
BUYER_WORDS: dict[bool, str] = {True: "für die Firma", False: "privat"}


def buyer_problem(db: Session, order: Order, business: Optional[bool] = None) -> Optional[str]:
    """►►► **Warum sich «für die Firma · privat» nicht ändern lässt** – oder ``None``. ◄◄◄

    Fest, sobald ein Papier daraus freigegeben ist (Offerte, Rechnung jeder Art, Quittung – jedes
    Geldereignis am Beleg); ohne Firma gibt es nur privat. Mit ``business`` (der gewünschte Wert)
    dazu: jede Position, deren Steuercode danach nicht mehr wählbar wäre – nie still umgestellt."""
    from . import offers
    nr = objects.obj_nr(order.object_id)
    voucher = voucher_of(db, order)
    if voucher is not None and (offers.offers_of(db, voucher) or db.query(MoneyEvent.id).filter(
            MoneyEvent.voucher_id == voucher.id).first() is not None):
        return (f"Für den Auftrag {nr} ist schon ein Papier freigegeben – ob für die Firma oder "
                "privat bestellt wird, steht darauf fest.")
    firm = firm_of(db, order)
    if firm is None:
        return f"Die Person des Auftrags {nr} bestellt privat – sie ist keiner fremden Firma zugeordnet."
    if business is None or business == order.business:
        return None
    bill = billing(db, order, business)
    rows = lines_of(db, voucher)
    for ln in rows:
        choices = allowed(bill, ln.kind, ln.work_place, voucher=voucher, rows=rows)
        if ln.tax_code not in choices:
            word = money.CODES[ln.tax_code].word if ln.tax_code in money.CODES else ln.tax_code
            return (f"Position {ln.pos} «{ln.text}» hat «{word}» – {BUYER_WORDS[business]} bestellt "
                    "geht das nicht (möglich: " + ", ".join(money.CODES[c].word for c in choices)
                    + "). Zuerst die Position ändern oder entfernen.")
    return None


def assert_buyer(db: Session, order: Order, business: bool) -> None:
    """``buyer_problem`` als Tor: ein Papier → 409 ``issued``, sonst abgewiesen am Feld ``business``."""
    why = buyer_problem(db, order, business)
    if why is None:
        return
    if buyer_problem(db, order) is not None and firm_of(db, order) is not None:
        raise Conflict(why, code="issued")
    raise Invalid(why, field="business")


def set_buyer(db: Session, order: Order, business: bool) -> Order:
    """►► **Für die Firma oder privat bestellt** – unter der Sperre des Belegs, geprüft von
    ``assert_buyer``. ◄◄"""
    lock(db, order)
    if business != order.business:
        assert_buyer(db, order, business)
        order.business = business
        db.flush()
    return order


#: Die Zeilen einer Anschrift, die im Inland nicht auf das Papier gehören.
HOME_LINES = ("CH", "Schweiz")


def addressee(bill: dict[str, Any]) -> list[str]:
    """►► **Die Anschrift der Partei, wie sie auf dem Papier steht** – EINE Stelle für Offerte,
    Rechnungen und Quittung (und den Fingerabdruck der Offerte): die Namen, dann jede Zeile der Anschrift –
    Strasse, PLZ und Ort (``address.lines`` nennt keinen Namen). ◄◄"""
    return [_attention(x) for x in bill.get("lines", []) if x and x not in HOME_LINES] + address_lines(bill)


def address_lines(bill: dict[str, Any]) -> list[str]:
    """Strasse, PLZ und Ort, Land (nur im Ausland, in der Sprache des Papiers)."""
    return [told(x, countries.NAMES.values()) for x in (bill.get("address") or []) if x and x not in HOME_LINES]


def _attention(line: str) -> str:
    """«z. H. Muster» in der Sprache des Papiers (``people.billing_name``)."""
    mark = people.ATTENTION
    return say("z. H. {person}", person=line[len(mark):]) if line.startswith(mark) else line


# ---------------------------------------------------------------------------
# Die Sprache des Belegs
# ---------------------------------------------------------------------------

Built = TypeVar("Built")


def spoken(build: Callable[..., Built]) -> Callable[..., Built]:
    """►►► **Ein Papier in der Sprache seines Belegs** ◄◄◄ – ``build(db, entwurf, …)``; Vorschau und Freigabe gehen durch
    dieselbe Funktion, also durch dieselbe Sprache (``vouchers.language``)."""
    @wraps(build)
    def run(db: Session, d: Any, *args: Any, **kw: Any) -> Built:
        with tongue.speaking(d.voucher.language):
            return build(db, d, *args, **kw)
    return run


def told(text: str, known: Iterable[str]) -> str:
    """Ein Wort aus unserer Liste in der Sprache des Papiers – frei Geschriebenes bleibt, wie es ist."""
    return say(text) if text in known else text


def uid(value: Optional[str]) -> str:
    """Die UID mit dem Zusatz in der Sprache des Papiers («CHE-… MWST», «… TVA», «… IVA» – UIDV; englisch gibt es keinen eigenen)."""
    text = value or ""
    return text[:-len("MWST")] + say("MWST") if text.endswith(" MWST") else text


def unit(sign: Optional[str]) -> str:
    return told(sign or "", money.UNITS)


def qty(ln: Any) -> str:
    """Die Menge einer Position mit ihrer Einheit («2 Stk»)."""
    return " ".join(x for x in (money.qty_text(ln.quantity), unit(ln.unit)) if x)


def written(day: Optional[date]) -> str:
    """Ein Tag im Satz: deutsch «9. Januar 2027», sonst «09.01.2027»."""
    return clock.written(day) if tongue.current() == tongue.SOURCE else clock.day(day)


def party_language(db: Session, order: Order) -> str:
    """Womit der Beleg beginnt: die Sprache der Person, für die der Auftrag ist (bei einer Firma ihre Kontaktperson)."""
    u = people.by_object_id(db, order.party_object_id)
    return tongue.of(u.language if u is not None else None)


def language_of(db: Session, doc: Any) -> str:
    """Die Sprache, in der ein ausgestelltes Papier geschrieben ist – aus ihm selbst, nicht aus dem Beleg."""
    from . import a4, documents
    raw = documents.raw_of(db, doc)
    return a4.language_of(raw.decode("utf-8", "replace")) if raw else tongue.SOURCE


def set_language(db: Session, order_nr: int, language: str) -> Voucher:
    """►► **Die Sprache der Papiere dieses Auftrags** – immer änderbar, auch nach Offerte, Zusage und Rechnung: ausgestellte
    Papiere bleiben, wie sie sind, das nächste folgt. Sie gehört nicht zum Vereinbarten (``offers.fingerprint_of``). ◄◄"""
    order = order_of(db, order_nr)
    lock(db, order)
    voucher = voucher_of(db, order, create=True)
    assert voucher is not None
    if language not in tongue.LANGUAGES:
        raise Invalid(f"«{language}» ist keine Sprache unserer Papiere – {words.either(tongue.LANGUAGES)}.", field="language")
    voucher.language = language
    db.flush()
    return voucher


def receipt_language(db: Session, voucher: Optional[Voucher]) -> Optional[str]:
    """Die Sprache der jüngsten Quittung – sie steht schon, ihre Mail spricht wie sie, auch wenn der Beleg seither wechselte."""
    from . import payments
    found = payments.receipts(db, voucher) if voucher is not None else []
    if not found:
        return None
    doc = db.query(Document).filter(Document.object_id == int(found[-1]["number"])).first()
    return tongue.of(doc.language) if doc is not None else None


def language_view(db: Session, order: Order, voucher: Optional[Voucher]) -> dict[str, Any]:
    """Die Sprache, der Hinweis für die Positionen (nur, wenn nicht Deutsch) und die Texte der Mails dazu."""
    lang = voucher.language if voucher is not None else party_language(db, order)
    foreign = lang != tongue.SOURCE
    u = people.by_object_id(db, order.party_object_id)

    def words_in(spoken: str) -> dict[str, Any]:
        with tongue.speaking(spoken):
            return {"hello": say(dc.greeting("{name}"), name=people.name(u) if u is not None else ""),
                    "receipt": say("Quittung"), "leads": {k: say(x) for k, x in papers.MAIL_LEADS.items()}}

    # Ohne E-Mail keine Mail: beides ``None`` – die Oberfläche stellt das Papier dann ohne Mail.
    reach = u is not None and bool(u.email)
    return {"language": lang, "mail": words_in(lang) if reach else None,
            "receipt_mail": words_in(receipt_language(db, voucher) or lang) if reach else None,
            "language_hint": f"Positionen bitte auf {tongue.NAMES[lang]} schreiben." if foreign else None}


def place_of(bill: dict[str, Any], voucher: Optional[Voucher]) -> vat_place.Place:
    """►► **Die Angaben, aus denen der Ort der Leistung folgt** – Anschrift (``billing``), Lieferbedingung
    und Wahl der Montage (der Beleg). ◄◄"""
    return vat_place.Place(
        delivery_country=bill.get("delivery_country"), delivery_zip=bill.get("delivery_zip"),
        seat_country=bill.get("country"), seat_zip=bill.get("zip"), business=bool(bill.get("business")),
        uid=bill.get("uid"), incoterm=voucher.incoterm if voucher is not None else None,
        assembly=voucher.assembly if voucher is not None else None,
        incoterm_place=voucher.incoterm_place if voucher is not None else None)


def kinds_of(rows: list[VoucherLine]) -> list[tuple[str, Optional[str]]]:
    """(Art, Ort der Arbeit) je Position – was ``vat_place`` von den Positionen liest."""
    return [(ln.kind, ln.work_place) for ln in rows]


def allowed(bill: dict[str, Any], kind: str, work_place: Optional[str] = None, *,
            voucher: Optional[Voucher] = None, rows: Optional[list[VoucherLine]] = None) -> tuple[str, ...]:
    """Die Steuercodes, die an einer Position dieser Art wählbar sind (erster = Vorschlag) – mit den übrigen
    Positionen ``rows`` und dem Beleg (Lieferbedingung, Montage)."""
    lines = kinds_of(rows or [])
    if (kind, work_place) not in lines:
        lines.append((kind, work_place))
    return money.choices(kind, work_place, place_of(bill, voucher), lines)


def place_problem(db: Session, order: Order, voucher: Optional[Voucher],
                  bill: Optional[dict[str, Any]] = None) -> Optional[vat_place.Decision]:
    """►► **Der Halt des Orts der Leistung** (G) – die erste Position, für die kein Papier gehen darf
    (Montage nicht gewählt, Registrierung DE/AT nötig, UID in AT), oder ``None``. ◄◄"""
    rows = lines_of(db, voucher)
    if not rows:
        return None
    return vat_place.order_halt(place_of(bill or billing(db, order), voucher), kinds_of(rows))


def assert_place(db: Session, order: Order, voucher: Optional[Voucher], *, field: Optional[str] = None,
                 bill: Optional[dict[str, Any]] = None) -> None:
    """``place_problem`` als Tor – für **jeden** Weg zu einem Papier, das nicht über ``invoices._common_problem``
    geht (Quittung einer Vorauszahlung, Rechnung «Stornogebühr»): abgewiesen mit dem Satz des Halts, am Feld
    ``field`` der Eingabe (ohne: das Feld des Halts am Auftrag). Hält eine Position («Wo und woran?»), steht die
    Abweisung an ihrem Feld ``lines.{i}.work_place`` (``halt_field``) – dort wird geantwortet."""
    halt = place_problem(db, order, voucher, bill)
    if halt is not None:
        raise Invalid(halt.halt or "", field=halt_field(halt, field))


def halt_field(halt: vat_place.Decision, field: Optional[str] = None) -> Optional[str]:
    """►► **Das Feld eines Halts** – EINE Regel für jedes Papier: hält eine Position, ihr Feld
    (``lines.{i}.work_place``); sonst das Feld der Eingabe ``field``, ohne es das des Halts am Auftrag. ◄◄"""
    if halt.field and halt.field.startswith("lines."):
        return halt.field
    return field or halt.field


def _recode(db: Session, order: Order, voucher: Voucher) -> None:
    """Nach jeder Änderung am Ort der Leistung: jede Position, deren Code nicht mehr wählbar ist, bekommt den
    Vorschlag (im Ausland steht der Code fest – der Mensch wählt die Angaben, nicht den Code)."""
    bill, rows = billing(db, order), lines_of(db, voucher)
    for ln in rows:
        choices = allowed(bill, ln.kind, ln.work_place, voucher=voucher, rows=rows)
        if ln.tax_code not in choices:
            ln.tax_code = choices[0]


# ---------------------------------------------------------------------------
# Positionen
# ---------------------------------------------------------------------------

def _amount(value: Any, field: str, *, places: int) -> Decimal:
    try:
        found = number.decimal(value)
    except ValueError as exc:
        raise Invalid(str(exc), field=field) from None
    if found is None:
        raise Invalid("Hier fehlt eine Zahl.", field=field)
    if found != found.quantize(Decimal(1).scaleb(-places)):
        raise Invalid(f"«{value}» hat mehr als {places} Nachkommastellen.", field=field)
    if abs(found) > MAX_PRICE:
        raise Invalid(f"«{value}» ist zu gross (höchstens {MAX_PRICE}).", field=field)
    return found


def lock(db: Session, order: Order) -> None:
    """►►► **Die Sperre des Belegs – dieselbe wie das Journal der Gesellschaft** (``locks.JOURNAL``).
    Wer Positionen, Eigentum oder Frist ändert, eine Offerte stellt, eine Zusage erfasst oder eine
    Rechnung jeder Art stellt, nimmt sie **vor** dem Prüfen: so prüft jeder, was der andere eben
    gespeichert hat (Anzahlung + Teil ≤ Total, nichts ändert sich neben einer Zusage). ◄◄◄"""
    locks.xact(db, locks.JOURNAL, order.company_object_id)


def event_lines(db: Session, ids: list[int]) -> dict[int, list[MoneyLine]]:
    """Die Geldzeilen je Geldereignis (``money_events.id``) – EINE Abfrage."""
    reading.expect("event", ids)

    def many(wanted: list[int]) -> dict[int, list[MoneyLine]]:
        return reading.grouped(db.query(MoneyLine).filter(MoneyLine.money_event_id.in_(wanted)).order_by(MoneyLine.id),
                               "money_event_id")

    if len(ids) > 1 and not reading.active():
        found = many(ids)
        return {i: found.get(i, []) for i in ids}
    return {i: list(reading.one("event", "lines", i, many) or []) for i in ids}


def cancellation_of(db: Session, voucher: Optional[Voucher]) -> Optional[Cancellation]:
    """Der Storno eines Belegs (E5a) – höchstens einer; ``None``: nicht storniert."""
    if voucher is None or voucher.id is None:
        return None
    return reading.one("voucher", "cancelled", voucher.id, lambda ids: {
        c.voucher_id: c for c in db.query(Cancellation).filter(Cancellation.voucher_id.in_(ids))})


def cancelled_words(row: Cancellation) -> str:
    """Der Satz oben am Auftrag (S3) – «Storniert am 3. März 2027»."""
    return f"Storniert am {clock.written(row.created_at)}"


def cancelled_problem(db: Session, order: Optional[Order], voucher: Optional[Voucher]) -> Optional[str]:
    """►► **Der Auftrag ist storniert** (E5a, S3) – der Satz, der jede Offerte, Zusage, Rechnung und
    Position abweist; ``None``: nicht storniert. ◄◄"""
    row = cancellation_of(db, voucher)
    if row is None:
        return None
    nr = objects.obj_nr(order.object_id if order is not None else _place(db, voucher))
    return (f"Der Auftrag {nr} ist storniert ({cancelled_words(row)}) – es gibt keine Offerte, keine "
            f"Rechnung und keine Position mehr; ein neuer Auftrag ist der Weg.")


def assert_not_cancelled(db: Session, order: Optional[Order], voucher: Optional[Voucher]) -> None:
    """Dieselbe Regel als Tor – 409 ``cancelled``."""
    why = cancelled_problem(db, order, voucher)
    if why:
        raise Conflict(why, code="cancelled")


def _place(db: Session, voucher: Voucher) -> int:
    order = db.get(Order, voucher.order_id) if voucher.order_id else None
    return order.object_id if order is not None else voucher.company_object_id


def edit_problem(db: Session, order: Order, voucher: Optional[Voucher]) -> Optional[str]:
    """►► **Warum sich Positionen und Eigentumswahl nicht mehr ändern** – oder ``None``: es gibt eine
    Zusage oder eine Rechnung (auch eine Anzahlung, E4), oder der Auftrag ist storniert (E5a);
    ein Nachtrag ist ein neuer Auftrag. ◄◄"""
    from . import offers
    nr = objects.obj_nr(order.object_id)
    gone = cancelled_problem(db, order, voucher)
    if gone:
        return gone
    done = billed(db, voucher)
    if done:
        first = next(e for e in done if e.id not in replaced(db, voucher))
        word = money.EVENT_WORDS.get(first.kind, "Rechnung")
        return (f"Der Auftrag {nr} ist verrechnet ({word} {objects.obj_nr(_paper_nr(db, first))}) – "
                f"Positionen ändern sich nicht mehr; korrigiert wird mit einer Gutschrift.")
    yes = offers.acceptance_of(db, voucher)
    if yes is not None:
        return (f"Der Auftrag {nr} ist zugesagt (von {yes.name} am {clock.day(yes.at)}) – Positionen "
                f"und Eigentum ändern sich nicht mehr; ein Nachtrag ist ein neuer Auftrag.")
    return None


def _editable(db: Session, order: Order, voucher: Optional[Voucher]) -> None:
    assert_not_cancelled(db, order, voucher)
    why = edit_problem(db, order, voucher)
    if why:
        raise Conflict(why, code="issued")


def _paper_nr(db: Session, event: MoneyEvent) -> Optional[int]:
    from ..models import Document
    doc = db.get(Document, event.document_id) if event.document_id else None
    return doc.object_id if doc is not None else None


def _apply(db: Session, order: Order, voucher: Voucher, line: VoucherLine, fields: dict[str, Any]) -> None:
    """Die Werte an die Position – geprüft wie die Regel sie sagt (``money.line_problem``)."""
    if "kind" in fields:
        line.kind = fields["kind"]
        if line.kind != vat_place.WORK and "work_place" not in fields:
            line.work_place = None
    if "work_place" in fields:
        line.work_place = fields["work_place"]
    if "text" in fields:
        text = (fields["text"] or "").strip()
        if not text:
            raise Invalid("Eine Position braucht eine Bezeichnung.", field="text")
        line.text = text
    if "quantity" in fields:
        line.quantity = _amount(fields["quantity"], "quantity", places=3)
        if line.quantity <= 0:
            raise Invalid("Die Menge ist grösser als 0.", field="quantity")
    if "unit" in fields:
        line.unit = money.assert_unit(fields["unit"])
    if "price" in fields:
        line.price = _amount(fields["price"], "price", places=2)
    if abs(line.quantity * line.price) > MAX_NET:
        raise Invalid(f"Menge × Preis ergibt mehr als {number.grouped(MAX_NET)} – prüfe beide Zahlen.",
                      field="quantity" if "quantity" in fields and "price" not in fields else "price")
    if "zero_reason" in fields:
        line.zero_reason = fields["zero_reason"]
    _customs(line, fields)
    _warranty(line, fields)
    others = [ln for ln in lines_of(db, voucher) if ln.id != line.id]
    choices = allowed(billing(db, order), line.kind, line.work_place, voucher=voucher, rows=[*others, line])
    if fields.get("tax_code") is not None:
        line.tax_code = fields["tax_code"]
    elif line.warranty_months is not None and warranty.EXTENSION_CODE in choices:
        line.tax_code = warranty.EXTENSION_CODE
    elif not line.tax_code or line.tax_code not in choices:
        line.tax_code = choices[0]
    problem = money.line_problem(kind=line.kind, code=line.tax_code, price=line.price,
                                 zero_reason=line.zero_reason, allowed=choices,
                                 work_place=line.work_place) or extension_problem(db, order, voucher, line)
    _article(db, line, fields)
    if problem is None:
        from . import finish
        if "claim_piece" in fields:
            line.claim_piece_object_id = fields["claim_piece"]
        problem = finish.claim_problem(db, line, clock.local_day(line.created_at) if line.created_at
                                       else clock.today())
    if problem:
        raise Invalid(problem[1], field=problem[0])


def _article(db: Session, line: VoucherLine, fields: dict[str, Any]) -> None:
    """Der Artikel einer Ware – es gibt ihn; wird die Ware zur Arbeit, fällt er weg."""
    from . import articles
    if fields.get("article") is not None:
        if line.kind != vat_place.GOODS:
            raise Invalid("Einen Artikel trägt nur eine Ware.", field="article")
        if articles.by_object_id(db, fields["article"]) is None:
            raise Invalid(f"Einen Artikel {objects.obj_nr(fields['article'])} gibt es nicht.", field="article")
    if "article" in fields:
        line.article_object_id = fields["article"]
    if line.kind != vat_place.GOODS:
        line.article_object_id = None


def _warranty(line: VoucherLine, fields: dict[str, Any]) -> None:
    """Stück und Monate einer Garantieverlängerung (E10b) – beide oder keins; leer (``null``) nimmt sie weg."""
    if "warranty_piece" in fields:
        line.warranty_piece_object_id = fields["warranty_piece"]
    if "warranty_months" in fields:
        line.warranty_months = fields["warranty_months"]
    if (line.warranty_piece_object_id is None) != (line.warranty_months is None):
        field = "warranty_months" if line.warranty_months is None else "warranty_piece"
        raise Invalid("Eine Garantieverlängerung braucht das Stück und die Monate – beides oder keins.", field=field)


def extension_problem(db: Session, order: Order, voucher: Optional[Voucher],
                      line: VoucherLine) -> Optional[tuple[str, str]]:
    """►► **Darf diese Position die Garantie verlängern?** (E10b) – die Regel ``domain/warranty.extension_problem``
    mit dem Stück (in diesem Auftrag, uns gehörend – oder, E13, geliefert und noch gedeckt) und dem Ort (Sitz und Lieferadresse); (Feld, Satz) oder
    ``None``. Geprüft beim Speichern der Position und vor jedem Papier. ◄◄"""
    if line.warranty_piece_object_id is None:
        return None
    from ..models import Piece
    from . import pieces
    nr = objects.obj_nr(line.warranty_piece_object_id)
    found = db.query(Piece).filter(Piece.object_id == line.warranty_piece_object_id).one_or_none()
    if found is None:
        return "warranty_piece", f"Ein Stück {nr} gibt es nicht."
    bill = billing(db, order)
    from . import finish
    here = pieces.running_order(db, found.object_id) == order.object_id or found.id in finish.live_of(db, order)
    if not here:
        until = finish.cover(db, found).device_until
        here = until is not None and until >= clock.today()
    return warranty.extension_problem(
        months=line.warranty_months, code=line.tax_code,
        piece_here=here,
        piece_ours=pieces.ours(db, [found])[found.id],
        countries=(address.iso2(bill["country"]) if bill.get("country") else None,
                   address.iso2(bill["delivery_country"]) if bill.get("delivery_country") else None))


#: Die Zollangaben einer Ware (E5b-2) – die Felder der Position.
CUSTOMS_FIELDS = ("hs_code", "origin", "customs_value")


def _customs(line: VoucherLine, fields: dict[str, Any]) -> None:
    """►► **Die Zollangaben einer Ware** (E5b-2, A2) – Zolltarifnummer in der einen Form (``domain/hs``), Ursprung
    als ISO-2, Zollwert je Einheit ≥ 0; leer ist erlaubt (Pflicht erst beim Papier, ``money.customs_problem``).
    Nur an einer Ware: an einer Arbeit abgewiesen, und wird eine Ware zur Arbeit, fallen sie weg. ◄◄"""
    given = {k: fields[k] for k in CUSTOMS_FIELDS if k in fields}
    if line.kind != vat_place.GOODS:
        bad = next((k for k, v in given.items() if v not in (None, "")), None)
        if bad:
            raise Invalid("Zollangaben gibt es nur an einer Ware.", field=bad)
        line.hs_code = line.origin = line.customs_value = None
        return
    if "hs_code" in given:
        problem = hs.problem(given["hs_code"])
        if problem:
            raise Invalid(problem, field="hs_code")
        line.hs_code = hs.tidy(given["hs_code"])
    if "origin" in given:
        origin = (given["origin"] or "").strip().upper() or None
        problem = money.origin_problem(origin)
        if problem:
            raise Invalid(problem, field="origin")
        line.origin = origin
    if "customs_value" in given:
        raw = given["customs_value"]
        value = None if raw is None or str(raw).strip() == "" else _amount(raw, "customs_value", places=2)
        if value is not None and value < 0:
            raise Invalid("Der Zollwert ist nicht negativ.", field="customs_value")
        line.customs_value = value


def add_line(db: Session, order_nr: int, data: LineIn) -> VoucherLine:
    """►► **Eine Position anlegen** – der Beleg entsteht mit der ersten. ◄◄"""
    order = order_of(db, order_nr)
    lock(db, order)
    voucher = voucher_of(db, order, create=True)
    assert voucher is not None
    _editable(db, order, voucher)
    top = max((ln.pos for ln in lines_of(db, voucher)), default=0)
    line = VoucherLine(voucher_id=voucher.id, pos=top + 1, kind=data.kind, text="",
                       quantity=Decimal(1), unit=money.DEFAULT_UNIT, price=Decimal(0), tax_code="")
    _apply(db, order, voucher, line, data.model_dump())
    db.add(line)
    db.flush()
    _recode(db, order, voucher)
    db.flush()
    return line


def _line(db: Session, order: Order, line_id: int) -> tuple[Voucher, VoucherLine]:
    voucher = voucher_of(db, order)
    line = db.get(VoucherLine, line_id)
    if voucher is None or line is None or line.voucher_id != voucher.id or not line.is_active:
        raise NotFound(f"Die Position {line_id} gibt es am Auftrag "
                       f"{objects.obj_nr(order.object_id)} nicht.")
    return voucher, line


def change_line(db: Session, order_nr: int, line_id: int, data: LinePatch) -> VoucherLine:
    """Eine Position ändern – nur, was mitkam."""
    order = order_of(db, order_nr)
    lock(db, order)
    voucher, line = _line(db, order, line_id)
    _editable(db, order, voucher)
    _apply(db, order, voucher, line, {k: getattr(data, k) for k in data.model_fields_set})
    db.flush()
    _recode(db, order, voucher)
    db.flush()
    return line


def drop_line(db: Session, order_nr: int, line_id: int) -> None:
    """Eine Position entfernen (Soft-Delete) – solange nichts gestellt ist."""
    order = order_of(db, order_nr)
    lock(db, order)
    voucher, line = _line(db, order, line_id)
    _editable(db, order, voucher)
    line.is_active = False
    db.flush()
    _recode(db, order, voucher)
    db.flush()


def set_terms(db: Session, order_nr: int, due_days: int) -> Voucher:
    """Die Zahlungsfrist des Belegs – solange nichts gestellt ist."""
    order = order_of(db, order_nr)
    lock(db, order)
    voucher = voucher_of(db, order, create=True)
    assert voucher is not None
    _editable(db, order, voucher)
    voucher.due_days = due_days
    db.flush()
    return voucher


def currency_change_problem(db: Session, voucher: Optional[Voucher]) -> Optional[str]:
    """►► **Warum sich die Währung nicht mehr ändern lässt** (E5b-1, W2) – oder ``None``: fest, sobald ein Papier
    freigegeben ist (Offerte, Rechnung jeder Art, Quittung – jedes Geldereignis am Beleg), und an einem stornierten
    Auftrag. ◄◄"""
    from . import offers
    if voucher is None:
        return None
    if cancellation_of(db, voucher) is not None:
        return "Der Auftrag ist storniert – seine Währung bleibt."
    if offers.offers_of(db, voucher) or db.query(MoneyEvent.id).filter(
            MoneyEvent.voucher_id == voucher.id).first() is not None:
        return (f"Für diesen Auftrag ist schon ein Papier in {voucher.currency} freigegeben – die Währung steht "
                "darauf fest.")
    return None


def assert_currency_change(db: Session, voucher: Optional[Voucher]) -> None:
    """``currency_change_problem`` als Tor – 409 ``issued``."""
    why = currency_change_problem(db, voucher)
    if why:
        raise Conflict(why, code="issued", field="currency")


#: Der Satz zum Wechsel der Währung (W2) – die Preise werden nicht umgerechnet.
CURRENCY_NOTE = "Die Preise bleiben Zahlen – sie werden nicht umgerechnet."


def set_currency(db: Session, order_nr: int, currency: str) -> Voucher:
    """►► **Die Währung des Belegs** (E5b-1, W2) – CHF oder EUR, bis zum ersten Papier; die Preise bleiben
    Zahlen (``CURRENCY_NOTE``). ◄◄"""
    order = order_of(db, order_nr)
    lock(db, order)
    voucher = voucher_of(db, order, create=True)
    assert voucher is not None
    code = (currency or "").strip().upper()
    money.assert_currency(code)
    if code != voucher.currency:
        assert_currency_change(db, voucher)
        voucher.currency = code
        db.flush()
    return voucher


def set_ownership(db: Session, order_nr: int, ownership: str) -> Voucher:
    """►► **Die Eigentumswahl** (R15) – ``party`` · ``us``; änderbar bis zur Zusage bzw. Rechnung. ◄◄"""
    order = order_of(db, order_nr)
    lock(db, order)
    voucher = voucher_of(db, order, create=True)
    assert voucher is not None
    _editable(db, order, voucher)
    problem = money.ownership_problem([], ownership)
    if problem:
        raise Invalid(problem, field="ownership")
    voucher.ownership = ownership
    db.flush()
    return voucher


def set_abroad(db: Session, order_nr: int, *, incoterm: Optional[str], incoterm_place: Optional[str],
               assembly: Optional[str]) -> Voucher:
    """►► **Lieferbedingung und Montage im Ausland** (G) – bis zur Zusage bzw. Rechnung; danach folgt jeder
    Code dem Ort der Leistung (``_recode``). ◄◄"""
    order = order_of(db, order_nr)
    lock(db, order)
    voucher = voucher_of(db, order, create=True)
    assert voucher is not None
    _editable(db, order, voucher)
    try:
        term = incoterms.assert_incoterm(incoterm)
    except ValueError as exc:
        raise Invalid(str(exc), field="incoterm") from None
    problem = vat_place.assembly_problem(assembly)
    if problem:
        raise Invalid(problem, field="assembly")
    voucher.incoterm, voucher.assembly = term, assembly
    voucher.incoterm_place = (incoterm_place or "").strip() or None if term else None
    db.flush()
    _recode(db, order, voucher)
    db.flush()
    return voucher


def abroad_view(db: Session, order: Order, voucher: Optional[Voucher], bill: dict[str, Any]) -> dict[str, Any]:
    """►► **Was der Abschnitt zum Ort der Leistung zeigt** – Lieferbedingung, Montage (die Wahl nur, wenn
    sie gilt), die Hinweise und der Halt mit Satz. ◄◄"""
    from . import place as place_service
    rows = lines_of(db, voucher)
    place, kinds = place_of(bill, voucher), kinds_of(rows)
    codes = {ln.tax_code for ln in rows}
    halt = vat_place.order_halt(place, kinds) if rows else None
    return {"incoterm": voucher.incoterm if voucher is not None else None,
            "incoterm_place": voucher.incoterm_place if voucher is not None else None,
            "assembly": voucher.assembly if voucher is not None else None,
            "assembly_choices": list(vat_place.assembly_choices(place, kinds)),
            "needs_assembly": vat_place.needs_assembly(place, kinds),
            "abroad": vat_place.foreign(place),
            "place_hints": vat_place.hints(codes, place, kinds),
            "export_proof_open": place_service.proof_open(db, order),
            "place_halt": halt.halt if halt is not None else None,
            **_incoterm_view(place, codes)}


def _incoterm_view(place: vat_place.Place, codes: set[str]) -> dict[str, Any]:
    """Was der Lieferbedingung fehlt, solange der Auftrag Ausfuhr hat (E5b-2, A3) – Feld und Satz."""
    need = vat_place.incoterm_problem(place, codes)
    return {"incoterm_need": need[1] if need else None, "incoterm_field": need[0] if need else None}


# ---------------------------------------------------------------------------
# Was der Abschnitt zeigt
# ---------------------------------------------------------------------------

def line_dict(line: VoucherLine) -> dict[str, Any]:
    """Was T7 von einer Position liest."""
    return {"pos": line.pos, "text": line.text, "price": line.price,
            "zero_reason": line.zero_reason}


def currency_view(db: Session, voucher: Optional[Voucher], currency: str, today: Any) -> dict[str, Any]:
    """►► **Währung und Kurs im Abschnitt «Geld»** (E5b-1, §2.5): die Wahl CHF · EUR, solange sie geht (sonst der
    Satz), in Fremdwährung die leise Zeile «Kurs 0.94000 CHF/EUR | März 2027» mit ihrer Quelle. ◄◄"""
    from . import fx
    out: dict[str, Any] = {"currencies": list(money.SALE_CURRENCIES),
                           "currency_why": currency_change_problem(db, voucher),
                           "currency_note": CURRENCY_NOTE, "rate_line": None, "rate_hint": None}
    if currency != money.HOME_CURRENCY:
        row = fx.rate_of(db, currency, today)
        if row is None:
            out["rate_line"] = fx.missing_words(currency, today)
        else:
            out["rate_line"] = (f"Kurs {money.rate_shown(row.rate)} {money.HOME_CURRENCY}/{currency}{money.SEP}"
                                f"{fx.month_words(row.month)}")
            out["rate_hint"] = money.RATE_SOURCES[row.source] if row.source in money.RATE_SOURCES else row.source
    return out


def view(db: Session, order_nr: int, viewer: Optional[Any] = None) -> dict[str, Any]:
    """►► **Der Abschnitt «Geld»** – Positionen, Summen je Satz, gestellte Rechnungen,
    ``may_issue`` mit Satz; dazu Saldo, Zustand, fällig, die Geldereignisse und was ``viewer`` mit
    dem Geld tun darf (``payments.view``, E3). ◄◄"""
    from . import invoices, payments
    order = order_of(db, order_nr)
    voucher = voucher_of(db, order)
    bill = billing(db, order)
    currency = voucher.currency if voucher is not None else money.sale_currency(
        address.iso2(bill["country"]) if bill.get("country") else None)
    today = clock.today()
    rows = lines_of(db, voucher)
    lines = []
    for ln in rows:
        found = money.line_problem(kind=ln.kind, code=ln.tax_code, price=ln.price, zero_reason=ln.zero_reason,
                                   allowed=allowed(bill, ln.kind, ln.work_place, voucher=voucher, rows=rows),
                                   work_place=ln.work_place)
        customs = money.customs_problem(ln)
        ext = extension_problem(db, order, voucher, ln)
        problem = (found[1] if found else vat_place.where_problem(ln.kind, ln.work_place, place_of(bill, voucher))
                   or money.zero_problem(line_dict(ln)) or (customs[1] if customs else None)
                   or (ext[1] if ext else None))
        lines.append({"id": ln.id, "pos": ln.pos, "kind": ln.kind, "work_place": ln.work_place,
                      "text": ln.text, "quantity": money.qty_text(ln.quantity), "unit": ln.unit,
                      "price": f"{ln.price:.2f}", "tax_code": ln.tax_code,
                      "tax_word": money.CODES[ln.tax_code].word if ln.tax_code in money.CODES
                      else ln.tax_code, "zero_reason": ln.zero_reason,
                      "net": f"{money.line_net(ln.quantity, ln.price, currency):f}",
                      "customs": money.needs_customs(ln.kind, ln.tax_code), "hs_code": ln.hs_code,
                      "origin": ln.origin,
                      "customs_value": f"{ln.customs_value:.2f}" if ln.customs_value is not None else None,
                      "warranty_piece": ln.warranty_piece_object_id, "warranty_months": ln.warranty_months,
                      "claim_piece": ln.claim_piece_object_id, "problem": problem,
                      "problem_field": (customs[0] if customs and problem == customs[1]
                                        else ext[0] if ext and problem == ext[1] else None)})
    from . import finish, record_labels
    held = finish.line_pieces(db, [ln.id for ln in rows])
    short = {} if issued(db, voucher) or policy.problem(viewer, "money.issue") else finish.short_of(db, order, voucher)
    names = record_labels.labels(db, {ln.article_object_id for ln in rows if ln.article_object_id})
    for out, ln in zip(lines, rows):
        out["short"] = dfin.counted(short[ln.id], ln.unit) if ln.id in short else None
        out["pieces"] = [p.object_id for p in held.get(ln.id, [])]
        found = names.get(ln.article_object_id) if ln.article_object_id else None
        out["article"] = {"object_id": ln.article_object_id, "name": found.name if found else ""} if ln.article_object_id else None
    split = money.split([(ln.tax_code, money.line_net(ln.quantity, ln.price, currency))
                         for ln in rows if ln.tax_code in money.CODES], currency, today)
    kinds = [(k, None) for k in money.LINE_KINDS] + [(vat_place.WORK, w) for w in vat_place.WORK_PLACES]
    codes = {f"{k}:{w}" if w else k: [{"code": c, "word": money.CODES[c].word,
                                        "rate": f"{money.rate_of(c, today):.2f}", "note": money.CODES[c].note}
                                       for c in allowed(bill, k, w, voucher=voucher, rows=rows)]
             for k, w in kinds}
    who = policy.problem(viewer, "money.issue")      # wer es tut – erst, wenn sonst nichts fehlt
    why = invoices.issue_problem(db, order, voucher, today) or who
    from . import credits, expenses, offers, order_next
    out = {"order": order.object_id, "company": order.company_object_id,
            "party": order.party_object_id, "currency": currency, **currency_view(db, voucher, currency, today),
            "due_days": voucher.due_days if voucher is not None else DUE_DAYS, **language_view(db, order, voucher),
            "lines": lines, "codes": codes, "split": split, **money.totals(split, currency),
            **abroad_view(db, order, voucher, bill),
            "invoices": [invoices.issued_out(db, e) for e in billed(db, voucher)],
            **invoices.issue_words(money.totals(split, currency)["gross"], [ln.tax_code for ln in rows],
                                   voucher.language if voucher is not None else None),
            "pay_word": money.pay_word(bool(billed(db, voucher))),
            "may_edit": edit_problem(db, order, voucher) is None, "may_issue": why is None,
            "why": why, "reference": invoices.last_reference(db, order, voucher),
            "iban_why": _iban_why(db, order, voucher, Decimal(money.totals(split, currency)["gross"])),
            **payments.view(db, voucher, viewer),
            **offers.view(db, order, voucher, viewer),
            **credits.view(db, order, voucher, viewer),
            "sample_hint": finish.sample_hint(db, order, voucher, rows),
            "expenses": expenses.place_view(db, order.object_id, viewer, at_order=True)}
    out["turn"] = order_next.turn(db, order, out)
    return out


def _iban_why(db: Session, order: Order, voucher: Optional[Voucher], gross: Decimal) -> Optional[str]:
    """Warum die Rechnung noch nicht hinausgeht, weil unsere IBAN fehlt – ``None``, wenn schon alles bezahlt ist (dann fordert
    sie nichts)."""
    from . import payments, seller
    if voucher is not None and payments.balance_of(db, voucher).paid >= gross:
        return None
    return seller.payable_problem(sites.require_own(db, order.company_object_id))


#: Was ein Beleg aus einer Wiederholung (E15) von der Wurzel übernimmt – am Beleg und je Position.
TERMS = ("currency", "language", "due_days", "ownership", "incoterm", "incoterm_place", "assembly")
COPIED = ("kind", "text", "quantity", "unit", "price", "tax_code", "zero_reason", "work_place", "hs_code", "origin",
          "customs_value", "article_object_id")


def repeat(db: Session, old: Voucher, new: Voucher, rows: list[VoucherLine]) -> None:
    """►► **Derselbe Beleg für den nächsten Termin** (R74) – Bedingungen und diese Positionen, unverändert. ◄◄"""
    for name in TERMS:
        setattr(new, name, getattr(old, name))
    for pos, ln in enumerate(rows, start=1):
        db.add(VoucherLine(voucher_id=new.id, pos=pos, **{k: getattr(ln, k) for k in COPIED}))
    db.flush()
