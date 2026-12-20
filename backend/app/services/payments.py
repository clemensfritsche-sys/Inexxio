"""►►► **Geld kommt herein** – Zahlung, Ausbuchung, Überzahlung, Gegenbuchung, Quittung (Neubau E3;
Soll ``docs/konzept/neubau/e3-geld-herein.md``; R59, R64–R67). ◄◄◄

* ``record`` – **die EINE Stelle, an der eine Zahlung entsteht** (von Hand, aus der Bankdatei, vom
  Zahlungsdienst): Betrag anteilig auf die Steuercodes verteilt (``money.allocate``), Journalnummer
  unter Sperre, Periode nach Datum (geschlossen → die nächste offene, R66), Tor T13 – wie die Rechnung
  (``invoices.release``). ``online`` nur vom Zahlungsdienst; die Referenz ist je Gesellschaft eindeutig;
  der Zahler darf eine andere Partei sein (R67). **Vor jeder Rechnung ist eine Zahlung eine
  Vorauszahlung**: Steuerpunkt = ihr Datum, Papier «Quittung» (R65).
* ``write_off`` · ``keep_overpayment`` – den Rest ausgleichen, je Satz (MWSTG 41 · 24).
* ``reverse`` – die Gegenbuchung: die Zeilen des Originals mit umgekehrtem Vorzeichen, je Original
  genau einmal; eine Online-Zahlung nie von Hand.
* ``balance_of`` · ``due_of`` · ``events_out`` · ``open_items`` – was der Beleg weiss (abgeleitet, nie
  gespeichert; der Saldo rechnet ``domain/money.balance``).
* ``voucher_by_invoice_number`` – der Beleg zu einer Rechnungsnummer, auch aus der Referenz ``RF…``
  oder einer QR-Referenz (für die Bankdatei).
* Aufgabe ``money-due:<Beleg>`` – eine Rechnung über «Zahlbar bis» und offen: am Auftrag, «Büro».

**Geldereignisse schreiben nur ``services/invoices`` und dieses Modul** (R59).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Callable, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import competences as comp
from ..domain import currency as cur
from ..domain import gates, money, number, policy
from ..domain import voucher as vo
from ..domain.errors import Conflict, Forbidden, Invalid, NotFound
from ..models import Document, MoneyEvent, MoneyLine, Order, UserProfile, Voucher
from . import a4, documents, journal, log, objects, periods, qrbill, record_labels, sites
from . import money as beleg
from . import tasks

#: Woher eine Zahlung kommt: von Hand (Route), aus der Bankdatei, vom Zahlungsdienst.
HAND, BANK_FILE, STRIPE = "hand", "camt", "stripe"
SOURCES: tuple[str, ...] = (HAND, BANK_FILE, STRIPE)
#: Die Art des Dokuments einer Vorauszahlung und ihr Pflichtfeld am Auftrag.
RECEIPT_ART = "Quittung"
RECEIPT_FIELD = "money.receipt"
#: Höchstbetrag einer Zahlung – gegen Tippfehler (wie ein Preis).
MAX_AMOUNT = beleg.MAX_PRICE
#: Länge der Referenz (``money_events.reference``).
REFERENCE_MAX = 80
#: Wie viele offene Posten eine Seite zeigt.
PAGE = 30
#: Die Stelle am Auftrag (``data-todo``) – der Abschnitt «Geld».
PART = "geld"


# ---------------------------------------------------------------------------
# Lesen: Ereignisse, Saldo, Fälligkeit
# ---------------------------------------------------------------------------

def events_of(db: Session, voucher: Optional[Voucher]) -> list[MoneyEvent]:
    """Die Geldereignisse eines Belegs, in ihrer Reihenfolge."""
    if voucher is None:
        return []
    return (db.query(MoneyEvent).filter(MoneyEvent.voucher_id == voucher.id)
            .order_by(MoneyEvent.id).all())


def _lines_by_event(db: Session, events: list[MoneyEvent]) -> dict[int, list[MoneyLine]]:
    """Die Zeilen je Ereignis – EINE Abfrage."""
    out: dict[int, list[MoneyLine]] = {e.id: [] for e in events}
    if events:
        for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id.in_(list(out))):
            out[ln.money_event_id].append(ln)
    return out


def _gross(lines: list[MoneyLine]) -> Decimal:
    return sum((ln.net + ln.tax for ln in lines), Decimal(0))


def _entries(events: list[MoneyEvent], lines: dict[int, list[MoneyLine]]) -> list[money.Entry]:
    kinds = {e.id: e.kind for e in events}
    return [money.Entry(e.kind, _gross(lines[e.id]),
                        reverses=kinds.get(e.reverses_id) if e.reverses_id else None)
            for e in events]


def positions(db: Session, voucher: Voucher, day: date) -> list[dict[str, str]]:
    """Die Aufteilung der Positionen je Steuercode am Tag ``day`` (vor jeder Rechnung)."""
    return money.split([(ln.tax_code, money.line_net(ln.quantity, ln.price, voucher.currency))
                        for ln in beleg.lines_of(db, voucher) if ln.tax_code in money.CODES],
                       voucher.currency, day)


def balance_of(db: Session, voucher: Optional[Voucher]) -> money.Balance:
    """►►► **Der Saldo eines Belegs** – aus seinen Geldereignissen (``money.balance``). Vor jeder
    Rechnung ist die Forderung das Total der Positionen (so heisst eine volle Vorauszahlung
    «beglichen»); danach zählen nur die gestellten Rechnungen. ◄◄◄"""
    events = events_of(db, voucher)
    entries = _entries(events, _lines_by_event(db, events))
    if voucher is not None and not _invoiced(events):
        gross = Decimal(money.totals(positions(db, voucher, clock.today()), voucher.currency)["gross"])
        entries.insert(0, money.Entry(money.INVOICE, gross))
    return money.balance(entries)


def due_of(db: Session, voucher: Optional[Voucher]) -> Optional[date]:
    """«Zahlbar bis» – der Tag der **ältesten nicht gedeckten Rechnung** plus die Frist des Belegs
    (``_OPEN_SQL``, dieselbe Abfrage wie offene Posten und die Aufgabe «fällig»); nichts offen oder
    ohne Rechnung: keins."""
    if voucher is None:
        return None
    rows = _open_rows(db, voucher=voucher.id, limit=1)
    return rows[0]["due"] if rows else None


def _invoiced(events: list[MoneyEvent]) -> bool:
    """Ist schon eine Rechnung gestellt – irgendeine Art (E4: auch Anzahlung und Teil)?"""
    return any(e.kind in money.INVOICE_KINDS for e in events)


# ---------------------------------------------------------------------------
# Prüfen
# ---------------------------------------------------------------------------

def _may(actor: Optional[UserProfile], source: str) -> None:
    """Wer bucht: eine Person mit «Büro» oder der Admin (``money.payment``); ohne Person nur der
    Zahlungsdienst (Webhook)."""
    if source not in SOURCES:
        raise Invalid(f"«{source}» ist keine Quelle einer Zahlung. Möglich: {', '.join(SOURCES)}.")
    if actor is None:
        if source != STRIPE:
            raise Forbidden("Geld bucht eine Person – ohne sie nur der Zahlungsdienst.")
        return
    policy.require(actor, "money.payment")


def amount_of(value: str) -> Decimal:
    """Ein Betrag aus einer Eingabe («1'037.76») – ``domain/number``, die eine Stelle für Zahlen."""
    try:
        found = number.decimal(value)
    except ValueError as exc:
        raise Invalid(str(exc), field="amount") from None
    if found is None:
        raise Invalid("Hier fehlt ein Betrag.", field="amount")
    return found


def _amount(value: Any, currency: str) -> Decimal:
    try:
        amount = Decimal(str(value))
    except Exception:                                   # noqa: BLE001 – jede Form ist ein Satz
        raise Invalid(f"«{value}» ist kein Betrag.", field="amount") from None
    if amount != cur.round_to(amount, currency):
        raise Invalid(f"«{value}» hat mehr Nachkommastellen, als {currency} kennt.", field="amount")
    if amount <= 0:
        raise Invalid("Eine Zahlung ist grösser als 0 – was zurückgeht, ist eine Gegenbuchung.",
                      field="amount")
    if amount > MAX_AMOUNT:
        raise Invalid(f"«{value}» ist zu gross (höchstens {MAX_AMOUNT}).", field="amount")
    return amount


def _day(day: date) -> date:
    if day > clock.today():
        raise Invalid(f"Am {clock.day(day)} ist noch nichts eingegangen – das Datum liegt in der "
                      f"Zukunft.", field="day")
    return day


def method_problem(method: str, source: str) -> Optional[str]:
    """Warum dieser Weg nicht geht – oder ``None``. ``online`` bucht nur der Zahlungsdienst: was
    niemand verifiziert, steht nicht als von Hand."""
    if method not in money.METHODS:
        return (f"«{method}» ist kein Weg einer Zahlung. Möglich: "
                + ", ".join(f"{k} ({w})" for k, w in money.METHODS.items()) + ".")
    if method == money.ONLINE and source != STRIPE:
        return ("Eine Online-Zahlung bucht nur der Zahlungsdienst – was niemand verifiziert, steht "
                "nicht als von Hand.")
    return None


def assert_method(method: str, source: str) -> None:
    why = method_problem(method, source)
    if why:
        raise Invalid(why, field="method")


def _reference(value: Optional[str]) -> Optional[str]:
    ref = (value or "").strip() or None
    if ref is not None and len(ref) > REFERENCE_MAX:
        raise Invalid(f"Die Referenz ist zu lang ({len(ref)} Zeichen, höchstens {REFERENCE_MAX}).",
                      field="reference")
    return ref


def reference_problem(db: Session, company: int, reference: Optional[str]) -> Optional[str]:
    """Warum die Referenz nicht geht – oder ``None``: sie gehört schon einer Zahlung dieser
    Gesellschaft (dieselbe Gutschrift zweimal eingelesen bucht nichts doppelt)."""
    if reference is None:
        return None
    known = (db.query(MoneyEvent).filter(MoneyEvent.company_object_id == company,
                                         MoneyEvent.reference == reference).first())
    if known is None:
        return None
    return (f"Die Referenz «{reference}» ist schon gebucht – Zahlung vom {clock.day(known.doc_date)}, "
            f"Journal Nr. {known.journal_no}.")


def assert_reference(db: Session, company: int, reference: Optional[str]) -> None:
    why = reference_problem(db, company, reference)
    if why:
        raise Conflict(why, code="reference", field="reference")


def _payer(db: Session, voucher: Voucher, payer: Optional[int]) -> int:
    """Der Zahler – vorbelegt die Partei; sonst eine Person oder eine Firma (R67)."""
    if payer is None:
        return voucher.party_object_id
    if objects.resolve_object_type(db, payer) not in ("user", "organization"):
        raise Invalid(f"{objects.obj_nr(payer)} ist keine Person und keine Firma – zahlen kann nur "
                      f"eine von beiden.", field="payer")
    return payer


def _voucher_ok(voucher: Voucher) -> None:
    if voucher.direction != vo.IN:
        raise Invalid("In E3 kommt Geld nur zu einem Beleg herein, den wir stellen.")
    problem = money.currency_problem(voucher.currency)
    if problem:
        raise Invalid(problem)


# ---------------------------------------------------------------------------
# Verteilen: nach welchen Beträgen je Steuercode
# ---------------------------------------------------------------------------

def _invoice_weights(events: list[MoneyEvent], lines: dict[int, list[MoneyLine]]
                     ) -> tuple[dict[str, Decimal], dict[str, Decimal]]:
    """Brutto je Code aus den gestellten Rechnungen (jede Art) – mit ihrem eingefrorenen Satz."""
    weights: dict[str, Decimal] = {}
    rates: dict[str, Decimal] = {}
    for e in events:
        if e.kind not in money.INVOICE_KINDS:
            continue
        for ln in lines[e.id]:
            weights[ln.tax_code] = weights.get(ln.tax_code, Decimal(0)) + ln.net + ln.tax
            rates[ln.tax_code] = ln.rate
    return weights, rates


def _rest(events: list[MoneyEvent], lines: dict[int, list[MoneyLine]]) -> dict[str, Decimal]:
    """Der Saldo je Code (+ = noch offen) – die Grundlage des Ausgleichs «je Satz»."""
    kinds = {e.id: e.kind for e in events}
    rest: dict[str, Decimal] = {}
    for e in events:
        entry_kind = kinds.get(e.reverses_id, e.kind) if e.kind == money.OFFSET else e.kind
        for ln in lines[e.id]:
            rest[ln.tax_code] = (rest.get(ln.tax_code, Decimal(0))
                                 + money.SIGN[entry_kind] * (ln.net + ln.tax))
    return rest


def _settle_rows(db: Session, voucher: Voucher, events: list[MoneyEvent], amount: Decimal,
                 sign: int, day: date) -> list[dict[str, str]]:
    """Den Ausgleich (Ausbuchung ``sign`` +1, Überzahlung −1) verteilen: nach dem Rest je Code, wo
    er dieselbe Richtung hat – so geht der Rest je Satz genau auf; sonst nach den Rechnungen."""
    lines = _lines_by_event(db, events)
    weights, rates = _invoice_weights(events, lines)
    rest = {c: sign * v for c, v in _rest(events, lines).items() if v != 0}
    if rest and all(v > 0 for v in rest.values()):
        weights = rest
    return money.allocate(amount, weights, voucher.currency, day, rates)


# ---------------------------------------------------------------------------
# Buchen – die eine Stelle für jedes Geldereignis von E3
# ---------------------------------------------------------------------------

def place_of(db: Session, voucher: Voucher) -> int:
    """Wo der Beleg steht: der Auftrag – sonst die Gesellschaft (Kostenart, ab E6)."""
    if voucher.order_id is not None:
        order = db.get(Order, voucher.order_id)
        if order is not None:
            return order.object_id
    return voucher.company_object_id


def _book(db: Session, actor: Optional[UserProfile], voucher: Voucher, *, kind: str, day: date,
          rows: list[dict[str, str]], method: Optional[str] = None, payer: Optional[int] = None,
          reference: Optional[str] = None, reason: Optional[str] = None,
          reverses_id: Optional[int] = None,
          paper: Optional[Callable[[], Document]] = None) -> MoneyEvent:
    """►►► **Ein Geldereignis buchen** – wie ``invoices.release``: Journalnummer unter der Sperre der
    Gesellschaft, die Referenz eindeutig (unter derselben Sperre geprüft), die Periode nach dem
    Datum (geschlossen → die nächste offene, R66), Tor T13; dann das Papier (Quittung), das
    Ereignis und je Steuercode eine Zeile. ◄◄◄"""
    company = voucher.company_object_id
    jno = journal.next_number(db, company)            # sperrt das Journal der Gesellschaft
    assert_reference(db, company, reference)
    period = periods.booking_period(db, company, day)
    gates.require("T13", periods.closed_until(db, company), period)
    doc = paper() if paper is not None else None
    event = MoneyEvent(journal_no=jno, company_object_id=company, kind=kind,
                       party_object_id=voucher.party_object_id, payer_object_id=payer,
                       voucher_id=voucher.id, document_id=doc.id if doc is not None else None,
                       doc_date=day, tax_point=day, period=period, currency=voucher.currency,
                       method=method, reference=reference, reason=reason, reverses_id=reverses_id,
                       created_by=actor.id if actor is not None else None)
    db.add(event)
    db.flush()
    for row in rows:
        db.add(MoneyLine(money_event_id=event.id, tax_code=row["code"], rate=Decimal(row["rate"]),
                         net=Decimal(row["net"]), tax=Decimal(row["tax"])))
    db.flush()
    payload: dict[str, Any] = {"journal_no": jno, "period": period.isoformat()}
    if doc is not None:
        payload["document"] = doc.object_id
    if reverses_id is not None:
        payload["reverses"] = reverses_id
    log.event(db, f"money.{kind}", place_of(db, voucher), payload)
    return event


#: Der Satz, wenn vor der Rechnung nichts da ist, nach dem sich die Steuer richten könnte (R65).
NO_LINES = "Zuerst Positionen erfassen – die Steuer richtet sich nach ihnen."


def record(db: Session, actor: Optional[UserProfile], voucher: Voucher, *, day: date,
           amount: Decimal, method: str, payer: Optional[int] = None,
           reference: Optional[str] = None, source: str = HAND) -> MoneyEvent:
    """►►► **Eine Zahlung erfassen – die EINE Stelle** (von Hand, Bankdatei, Zahlungsdienst). ◄◄◄

    ``day`` = Valuta (nicht in der Zukunft), ``amount`` brutto > 0, ``method`` aus ``money.METHODS``
    (``online`` nur mit ``source="stripe"``), ``payer`` vorbelegt die Partei (R67), ``reference``
    eindeutig je Gesellschaft (sonst 409 ``reference``). Nach der Rechnung verteilt nach ihren
    Beträgen je Satz; **vor jeder Rechnung eine Vorauszahlung** – verteilt nach den Positionen
    (ohne Positionen abgewiesen), Steuerpunkt = ``day``, Papier «Quittung» (R65)."""
    _may(actor, source)
    _voucher_ok(voucher)
    assert_method(method, source)
    amount = _amount(amount, voucher.currency)
    day = _day(day)
    reference = _reference(reference)
    who = _payer(db, voucher, payer)
    events = events_of(db, voucher)
    paper: Optional[Callable[[], Document]] = None
    if _invoiced(events):
        weights, rates = _invoice_weights(events, _lines_by_event(db, events))
    else:
        split = positions(db, voucher, day)
        if not split:
            raise Invalid(NO_LINES, field="amount")
        weights = {r["code"]: Decimal(r["net"]) + Decimal(r["tax"]) for r in split}
        rates = {r["code"]: Decimal(r["rate"]) for r in split}
    try:
        rows = money.allocate(amount, weights, voucher.currency, day, rates)
    except ValueError:
        raise Invalid(f"Am Auftrag {objects.obj_nr(place_of(db, voucher))} ist nichts zu bezahlen – "
                      f"die Rechnung ist über 0.", field="amount") from None
    if not _invoiced(events):
        paper = lambda: _receipt(db, actor, voucher, day=day, method=method, payer=who,  # noqa: E731
                                 rows=rows)
    return _book(db, actor, voucher, kind=money.PAYMENT, day=day, rows=rows, method=method,
                 payer=who, reference=reference, paper=paper)


def _settle(db: Session, actor: Optional[UserProfile], voucher: Voucher, *, kind: str,
            day: date, reason: Optional[str]) -> MoneyEvent:
    """Den Rest ausgleichen: Ausbuchung (zu wenig) bzw. Überzahlung behalten (zu viel), je Satz."""
    _may(actor, HAND)
    _voucher_ok(voucher)
    day = _day(day)
    why = money.reason_problem(kind, reason)
    if why:
        raise Invalid(why, field="reason")
    locks.xact(db, locks.JOURNAL, voucher.company_object_id)      # Saldo und Buchung in einem Zug
    events = events_of(db, voucher)
    nr = objects.obj_nr(place_of(db, voucher))
    if not _invoiced(events):
        raise Conflict(f"Am Auftrag {nr} ist noch keine Rechnung gestellt – ausgeglichen wird erst "
                       f"danach.", code="not_invoiced")
    b = balance_of(db, voucher)
    if money.settle_kind(b) != kind:
        words = {money.WRITEOFF: "zu wenig bezahlt", money.OVERPAYMENT: "zu viel bezahlt"}
        raise Conflict(f"Am Auftrag {nr} ist nicht {words[kind]} – offen {cur.money(b.open, voucher.currency)} "
                       f"({money.STATES[b.state]}).", code="state")
    sign = 1 if kind == money.WRITEOFF else -1
    rows = _settle_rows(db, voucher, events, sign * b.open, sign, day)
    return _book(db, actor, voucher, kind=kind, day=day, rows=rows,
                 reason=(reason or "").strip() or None)


def write_off(db: Session, actor: Optional[UserProfile], voucher: Voucher, *, day: date,
              reason: str) -> MoneyEvent:
    """►► **«Rest ausbuchen»** – der offene Rest je Satz (Entgeltsminderung, MWSTG 41), Grund
    Pflicht; nur nach der Rechnung und wenn mehr als die Toleranz offen ist. ◄◄"""
    return _settle(db, actor, voucher, kind=money.WRITEOFF, day=day, reason=reason)


def keep_overpayment(db: Session, actor: Optional[UserProfile], voucher: Voucher, *,
                     day: date) -> MoneyEvent:
    """►► **«Überzahlung behalten»** – das Zuviel je Satz (Entgelt, MWSTG 24); nur wenn überzahlt. ◄◄"""
    return _settle(db, actor, voucher, kind=money.OVERPAYMENT, day=day, reason=None)


def reverse_problem(db: Session, event: MoneyEvent) -> Optional[str]:
    """Warum sich dieses Ereignis nicht gegenbuchen lässt – oder ``None``: nur Zahlung, Ausbuchung,
    Überzahlung; eine Online-Zahlung nie von Hand; je Original genau einmal."""
    word = money.EVENT_WORDS.get(event.kind, event.kind)
    if event.kind not in money.REVERSIBLE:
        return f"Eine {word} (Journal Nr. {event.journal_no}) wird nicht gegengebucht."
    if event.method == money.ONLINE:
        return (f"Die Online-Zahlung (Journal Nr. {event.journal_no}) wird nicht von Hand gegengebucht – "
                f"erstattet wird über den Zahlungsdienst (E5).")
    done = db.query(MoneyEvent).filter(MoneyEvent.reverses_id == event.id).first()
    if done is not None:
        return (f"Die {word} (Journal Nr. {event.journal_no}) ist schon gegengebucht "
                f"(Journal Nr. {done.journal_no}).")
    return None


def reverse(db: Session, actor: Optional[UserProfile], event_id: int, *, reason: str) -> MoneyEvent:
    """►►► **«Gegenbuchen»** – eine falsch erfasste Zahlung, Ausbuchung oder Überzahlung aufheben:
    ihre Zeilen mit umgekehrtem Vorzeichen, Grund Pflicht, je Original genau einmal (eindeutiger
    Index ``reverses_id``), heute gebucht (Periode wie jede Buchung). ◄◄◄"""
    _may(actor, HAND)
    event = db.get(MoneyEvent, event_id)
    if event is None or event.voucher_id is None:
        raise NotFound(f"Ein Geldereignis {event_id} an einem Beleg gibt es nicht.")
    why = money.reason_problem(money.OFFSET, reason)
    if why:
        raise Invalid(why, field="reason")
    locks.xact(db, locks.JOURNAL, event.company_object_id)
    why = reverse_problem(db, event)
    if why:
        raise Conflict(why, code="reversed" if event.kind in money.REVERSIBLE
                       and event.method != money.ONLINE else "not_reversible")
    voucher = db.get(Voucher, event.voucher_id)
    rows = [{"code": ln.tax_code, "rate": f"{ln.rate:.2f}", "net": f"{-ln.net:.2f}",
             "tax": f"{-ln.tax:.2f}"}
            for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id)]
    return _book(db, actor, voucher, kind=money.OFFSET, day=clock.today(), rows=rows,
                 method=event.method, payer=event.payer_object_id, reason=reason.strip(),
                 reverses_id=event.id)


# ---------------------------------------------------------------------------
# Die Quittung (R65) – das Papier einer Vorauszahlung
# ---------------------------------------------------------------------------

def _receipt(db: Session, actor: Optional[UserProfile], voucher: Voucher, *, day: date,
             method: str, payer: int, rows: list[dict[str, str]]) -> Document:
    """►► **Die Quittung** – Objektnummer ziehen, das A4-Papier aus derselben Vorlage (Beträge je Satz,
    die Steuer darin ausgewiesen, «Erhalten am»), als Dokument am Auftrag (Feld ``money.receipt``,
    je Quittung ein Teil ``money:receipt-<Nummer>`` – es kann mehrere geben)
    und an der Partei; eingefroren wie die Rechnung (``documents.FROZEN``). ◄◄"""
    from . import invoices
    order_nr = place_of(db, voucher)
    bill = beleg.billing(db, voucher.party_object_id)
    company = sites.require_own(db, voucher.company_object_id)
    nr = objects.next_object_id(db, "document")
    number = objects.obj_nr(nr)
    code = voucher.currency
    gross = sum((Decimal(r["gross"]) for r in rows), Decimal(0))
    facts = [("Erhalten am", clock.day(day)), ("Weg", money.METHODS[method])]
    # Der rote Faden: der Auftrag und, wo es eine gibt, die jüngste gestellte Rechnung.
    refs = [("Auftrag", objects.obj_nr(order_nr))]
    billed = beleg.billed(db, voucher)
    if billed:
        last = invoices.issued_out(db, billed[-1])
        if last["number"]:
            refs.append((last["word"], last["number"]))
    if payer != voucher.party_object_id:
        named = record_labels.labels(db, [payer]).get(payer)
        facts.append(("Bezahlt von", named.name if named else objects.obj_nr(payer)))
    sums = [(f"darin MWST {r['word']} {Decimal(r['rate']):.1f} % auf {cur.shown(Decimal(r['net']), code)}",
             cur.shown(Decimal(r["tax"]), code)) for r in rows]
    notes = list(dict.fromkeys(r["note"] for r in rows if r.get("note")))
    html = a4.render(a4.Doc(
        word=RECEIPT_ART, number=number, day=clock.day(day), refs=refs, facts=facts,
        to=beleg.addressee(bill),
        letter=(f"<p>Wir bestätigen, am {clock.written(day)} {code} {cur.shown(gross, code)} als "
                f"Vorauszahlung für den Auftrag {objects.obj_nr(order_nr)} erhalten zu haben. "
                f"Herzlichen Dank.</p>"),
        currency=code, sums=sums, notes=notes, total=cur.shown(gross, code),
        total_label="Erhalten", sender=invoices.sender_of(company)))
    doc, _ = documents.file(
        db, raw=html.encode("utf-8"), filename=f"Quittung-{number}.html", mime="text/html",
        art=RECEIPT_ART,
        name=f"{RECEIPT_ART} {number} {bill.get('name') or objects.obj_nr(voucher.party_object_id)}",
        source="payment", actor=actor, object_id=nr,
        refs=[documents.RefIn(object_id=order_nr, field=RECEIPT_FIELD, part=f"money:receipt-{number}"),
              documents.RefIn(object_id=voucher.party_object_id)],
        facts={"Quittung": number, "Auftrag": objects.obj_nr(order_nr),
               "Erhalten am": clock.day(day), "Total": f"{code} {cur.shown(gross, code)}"})
    return doc


def receipts(db: Session, voucher: Optional[Voucher]) -> list[dict[str, Any]]:
    """Die Vorauszahlungen eines Belegs mit Quittung, die nicht gegengebucht sind, älteste zuerst:
    Nummer, Tag, Brutto, Zeilen je Satz. Welche Rechnung welche anrechnet, sagt
    ``invoices.credited`` (der Reihe nach, nie doppelt)."""
    events = [e for e in events_of(db, voucher) if e.kind == money.PAYMENT and e.document_id]
    if not events:
        return []
    undone = {r for (r,) in db.query(MoneyEvent.reverses_id).filter(
        MoneyEvent.reverses_id.in_([e.id for e in events]))}
    lines = _lines_by_event(db, events)
    papers = {d.id: d.object_id for d in db.query(Document).filter(
        Document.id.in_([e.document_id for e in events]))}
    return [{"number": objects.obj_nr(papers[e.document_id]), "day": e.doc_date,
             "gross": _gross(lines[e.id]),
             "rows": [{"code": ln.tax_code, "rate": ln.rate, "word": money.CODES[ln.tax_code].word
                       if ln.tax_code in money.CODES else ln.tax_code, "tax": ln.tax,
                       "gross": ln.net + ln.tax}
                      for ln in sorted(lines[e.id], key=lambda x: -x.rate)]}
            for e in events if e.id not in undone]


# ---------------------------------------------------------------------------
# Der Beleg zu einer Rechnungsnummer (Bankdatei)
# ---------------------------------------------------------------------------

_QRR_TABLE = (0, 9, 4, 6, 8, 2, 7, 1, 3, 5)


def _qrr_ok(digits: str) -> bool:
    """Die Prüfziffer einer QR-Referenz (Modulo 10 rekursiv)."""
    carry = 0
    for c in digits[:-1]:
        carry = _QRR_TABLE[(carry + int(c)) % 10]
    return (10 - carry) % 10 == int(digits[-1])


def invoice_number_of(value: str) -> Optional[int]:
    """Die Rechnungsnummer (Objektnummer des Papiers) aus dem, was die Bank zurückgibt: die Nummer
    selbst, die Creditor Reference ``RF…`` (geprüft) oder eine QR-Referenz (27 Ziffern, geprüft – die
    neun Stellen vor der Prüfziffer). Sonst ``None``."""
    raw = "".join(c for c in (value or "") if c.isalnum()).upper()
    if raw.startswith("RF"):
        body = raw[4:]
        if not body or qrbill.reference(body) != raw:
            return None
    elif raw.isdigit() and len(raw) == 27:
        if not _qrr_ok(raw):
            return None
        body = raw[-10:-1]
    else:
        body = raw
    if not (body.isdigit() and len(body) == 9):
        return None
    return int(body)


def voucher_by_invoice_number(db: Session, number: str) -> Optional[Voucher]:
    """►► **Der Beleg zu einer Rechnungsnummer** – «123456789», «RF…» oder eine QR-Referenz; ``None``,
    wenn es keine Rechnung mit dieser Nummer gibt (die Bankdatei sagt dann «ohne Zuordnung»). ◄◄"""
    nr = invoice_number_of(number)
    if nr is None:
        return None
    return (db.query(Voucher).join(MoneyEvent, MoneyEvent.voucher_id == Voucher.id)
            .join(Document, Document.id == MoneyEvent.document_id)
            .filter(Document.object_id == nr, MoneyEvent.kind.in_(list(money.INVOICE_KINDS))).first())


# ---------------------------------------------------------------------------
# Offene Posten und die Aufgabe «fällig» – EINE Abfrage über alle Belege
# ---------------------------------------------------------------------------

#: Das Vorzeichen je Art – aus ``money.SIGN`` erzeugt (eine Gegenbuchung zählt wie ihr Original).
_SIGN_SQL = "CASE coalesce(o.kind, e.kind) " + " ".join(
    f"WHEN '{k}' THEN {s}" for k, s in money.SIGN.items()) + " ELSE 0 END"

_KINDS_SQL = ", ".join(f"'{k}'" for k in money.INVOICE_KINDS)

#: ►►► **Offen und fällig je Beleg – die EINE Abfrage** (offene Posten, Aufgabe «fällig», «Zahlbar bis»
#: im Abschnitt). ◄◄◄ Der Saldo aus allen Ereignissen (``money.balance`` in SQL); bezahlt ist
#: ``gestellt − offen``, angerechnet **der Reihe nach, älteste Rechnung zuerst**: fällig ist die erste
#: Rechnung, deren Summe bis zu ihr mehr als das Bezahlte (+ Toleranz) ist – ihre Nummer, ihr Datum,
#: ihr «Zahlbar bis».
_OPEN_SQL = f"""
SELECT * FROM (
  SELECT b.voucher, b.company, b.party, b.order_nr, d.object_id AS invoice, inv.doc_date,
         inv.doc_date + b.due_days AS due, b.open
    FROM (
      SELECT v.id AS voucher, v.company_object_id AS company, v.party_object_id AS party,
             v.due_days, ord.object_id AS order_nr,
             sum(({_SIGN_SQL}) * coalesce(l.net + l.tax, 0)) AS open,
             sum(CASE WHEN e.kind IN ({_KINDS_SQL}) THEN coalesce(l.net + l.tax, 0) ELSE 0 END)
               AS claimed
        FROM vouchers v
        JOIN money_events e ON e.voucher_id = v.id
        LEFT JOIN money_events o ON o.id = e.reverses_id
        LEFT JOIN money_lines l ON l.money_event_id = e.id
        LEFT JOIN orders ord ON ord.id = v.order_id
       WHERE v.direction = '{vo.IN}'
         AND (CAST(:company AS bigint) IS NULL OR v.company_object_id = :company)
         AND (CAST(:voucher AS bigint) IS NULL OR v.id = :voucher)
       GROUP BY v.id, ord.object_id
      HAVING sum(({_SIGN_SQL}) * coalesce(l.net + l.tax, 0)) > :tolerance
    ) b
    JOIN LATERAL (
      SELECT x.document_id, x.doc_date FROM (
        SELECT i.id, i.document_id, i.doc_date,
               sum(sum(coalesce(m.net + m.tax, 0))) OVER (ORDER BY i.id) AS upto
          FROM money_events i LEFT JOIN money_lines m ON m.money_event_id = i.id
         WHERE i.voucher_id = b.voucher AND i.kind IN ({_KINDS_SQL})
         GROUP BY i.id) x
       WHERE x.upto > b.claimed - b.open + :tolerance
       ORDER BY x.id LIMIT 1) inv ON true
    JOIN documents d ON d.id = inv.document_id
) t
WHERE (CAST(:due_before AS date) IS NULL OR t.due < :due_before)
  AND (CAST(:after_due AS date) IS NULL OR (t.due, t.voucher) > (:after_due, :after_id))
ORDER BY t.due, t.voucher
LIMIT :limit
"""


def _open_rows(db: Session, *, company: Optional[int] = None, voucher: Optional[int] = None,
               due_before: Optional[date] = None, after: Optional[tuple[date, int]] = None,
               limit: int = 100_000) -> list[Any]:
    return list(db.execute(text(_OPEN_SQL), {
        "company": company, "voucher": voucher, "tolerance": money.TOLERANCE, "due_before": due_before,
        "after_due": after[0] if after else None, "after_id": after[1] if after else 0,
        "limit": limit}).mappings())


def _cursor(value: Optional[str]) -> Optional[tuple[date, int]]:
    if not value:
        return None
    try:
        day, vid = value.split("_", 1)
        return date.fromisoformat(day), int(vid)
    except ValueError:
        raise Invalid(f"«{value}» ist keine Stelle in der Liste (Form «JJJJ-MM-TT_Nummer», aus "
                      f"`next`).", field="after") from None


def open_items(db: Session, company: int, *, after: Optional[str] = None) -> dict[str, Any]:
    """►► **Offene Posten einer eigenen Gesellschaft** – je Beleg mit Rechnung, mehr als die Toleranz
    offen: Rechnung Nr., Partei, Datum, fällig, offen; die ältesten fälligen zuerst, in Seiten
    (``PAGE``; ``next`` ist die Stelle für die nächste Seite). ◄◄"""
    sites.require_own(db, company)
    rows = _open_rows(db, company=company, after=_cursor(after), limit=PAGE + 1)
    page = rows[:PAGE]
    names = record_labels.labels(db, {r["party"] for r in page})
    today = clock.today()
    items = [{"voucher": r["voucher"], "order": r["order_nr"], "invoice": objects.obj_nr(r["invoice"]),
              "invoice_object_id": r["invoice"],
              "party": {"object_id": r["party"],
                        "name": names[r["party"]].name if r["party"] in names else None},
              "doc_date": r["doc_date"], "due": r["due"], "overdue": r["due"] < today,
              "open": cur.money(r["open"], money.HOME_CURRENCY)} for r in page]
    last = page[-1] if len(rows) > PAGE else None
    return {"company": company, "items": items,
            "next": f"{last['due'].isoformat()}_{last['voucher']}" if last else None}


def _due_tasks(db: Session) -> list[tasks.Task]:
    """Aufgabe: eine Rechnung über «Zahlbar bis» und mehr als die Toleranz offen – am Auftrag,
    Abschnitt «Geld», «Büro», Datum = fällig. EINE Abfrage für alle Belege (Mahnen kommt mit E5)."""
    return [tasks.Task(key=f"money-due:{r['voucher']}", object_id=r["order_nr"], part=PART,
                       competence=comp.BUERO, since=tasks.start_of(r["due"]))
            for r in _open_rows(db, due_before=clock.today()) if r["order_nr"] is not None]


tasks.source(lambda db, staff, now: _due_tasks(db))


# ---------------------------------------------------------------------------
# Was der Abschnitt «Geld» zeigt
# ---------------------------------------------------------------------------

def events_out(db: Session, voucher: Optional[Voucher], viewer: Optional[UserProfile] = None
               ) -> list[dict[str, Any]]:
    """Die Geldereignisse eines Belegs als Liste: Art, Datum, Brutto, Weg, Zahler, Referenz, Grund,
    Papier, gegengebucht durch, und ob «Gegenbuchen» geht (``can_reverse`` – Auskunft UND Tor)."""
    events = events_of(db, voucher)
    lines = _lines_by_event(db, events)
    by_id = {e.id: e for e in events}
    undone = {e.reverses_id: e.id for e in events if e.reverses_id}
    papers = {d.id: d.object_id for d in db.query(Document).filter(
        Document.id.in_([e.document_id for e in events if e.document_id]))} if events else {}
    names = record_labels.labels(db, {e.payer_object_id for e in events if e.payer_object_id})
    allowed = viewer is not None and policy.may(viewer, "money.payment")
    out = []
    for e in events:
        payer = e.payer_object_id
        out.append({"id": e.id, "kind": e.kind, "word": money.EVENT_WORDS.get(e.kind, e.kind),
                    "journal_no": e.journal_no, "doc_date": e.doc_date, "period": e.period,
                    "gross": cur.money(_gross(lines[e.id]), e.currency), "method": e.method,
                    "payer": {"object_id": payer, "name": names[payer].name if payer in names else None}
                    if payer else None,
                    "reference": e.reference, "reason": e.reason,
                    "document_object_id": papers.get(e.document_id) if e.document_id else None,
                    "reverses": e.reverses_id if e.reverses_id in by_id else None,
                    "reversed_by": undone.get(e.id),
                    "can_reverse": allowed and e.kind in money.REVERSIBLE
                    and e.method != money.ONLINE and e.id not in undone})
    return out


def view(db: Session, voucher: Optional[Voucher], viewer: Optional[UserProfile] = None
         ) -> dict[str, Any]:
    """►► **Saldo, Zustand, fällig und die Ereignisse** – mit den Handlungen, die gehen (``may_*``,
    für ``viewer``; ohne ihn keine). ◄◄"""
    events = events_of(db, voucher)
    allowed = viewer is not None and policy.may(viewer, "money.payment")
    if voucher is None or not events:
        # Vor der ersten Rechnung bzw. Quittung ist nichts offen – auch nicht mit Positionen oder einer
        # Offerte; eine Vorauszahlung (Quittung) geht, sobald es Positionen gibt.
        return {"open": "0.00", "state": None, "due": None, "overdue": False, "events": [],
                "may_pay": allowed and voucher is not None
                and bool(positions(db, voucher, clock.today())),
                "may_write_off": False, "may_keep": False}
    b = balance_of(db, voucher)
    due = due_of(db, voucher)
    invoiced = _invoiced(events)
    pay_ok = allowed and (invoiced or bool(positions(db, voucher, clock.today())))
    return {"open": cur.money(b.open, voucher.currency), "state": b.state,
            "paid": cur.money(b.paid, voucher.currency), "due": due,
            "overdue": money.overdue(b, due, clock.today()),
            "events": events_out(db, voucher, viewer), "may_pay": pay_ok,
            "may_write_off": allowed and invoiced and money.settle_kind(b) == money.WRITEOFF,
            "may_keep": allowed and invoiced and money.settle_kind(b) == money.OVERPAYMENT}


def voucher_for_order(db: Session, order_nr: int) -> Voucher:
    """Der Beleg eines Auftrags – ohne ihn (keine Position) gibt es nichts zu bezahlen."""
    order = beleg.order_of(db, order_nr)
    voucher = beleg.voucher_of(db, order)
    if voucher is None:
        raise Invalid(f"Der Auftrag {objects.obj_nr(order_nr)} hat noch keine Position. {NO_LINES}")
    return voucher


def voucher_of_event(db: Session, event: MoneyEvent) -> Voucher:
    """Der Beleg eines Geldereignisses."""
    voucher = db.get(Voucher, event.voucher_id) if event.voucher_id else None
    if voucher is None:
        raise NotFound(f"Das Geldereignis {event.id} hängt an keinem Beleg.")
    return voucher
