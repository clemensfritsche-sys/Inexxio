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
* ``refund`` – die Rückzahlung (E5a, Z1–Z3): Geld geht an die Partei zurück, nur bei «überzahlt»,
  verteilt je Satz wie die Überzahlung; von Hand nie ``online`` – eine Kartenzahlung erstattet der
  Zahlungsdienst, gebucht wird sie über seinen Webhook (``stripe_pay``). Behalten lässt sich nur, was
  zu viel bezahlt ist (``money.keepable``).
* ``balance_of`` · ``due_of`` · ``events_out`` · ``open_items`` – was der Beleg weiss (abgeleitet, nie
  gespeichert; der Saldo rechnet ``domain/money.balance``).
* ``voucher_by_invoice_number`` – der Beleg zu einer Rechnungsnummer, auch aus der Referenz ``RF…``
  oder einer QR-Referenz (für die Bankdatei).
* Die Aufgabe «mahnen» (``money-due:<Beleg>``) steht in ``services/reminders``; hier
  ``money-refund:<Beleg>`` – überzahlt, und nichts davon lässt sich behalten (Z3).

**Geldereignisse schreiben nur ``services/invoices``, ``services/expenses`` (die Lieferantenrechnung, E6-1) und
dieses Modul** (R59). Zahlung, Ausbuchung, Überzahlung und Gegenbuchung gehen an einem Ausgabe-Beleg (``out``)
genauso – nur nie online, nie vor der Lieferantenrechnung (``out_payment_problem``), ohne Quittung, ohne Bestätigung.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Callable, Iterable, Optional

from sqlalchemy import or_, text
from sqlalchemy.orm import Session

from ..core import clock, locks, reading, report
from ..core.config import payment_service_ready
from ..domain import communication as dc
from ..domain import competences as comp
from ..domain import currency as cur
from ..domain import camt, gates, money, number, pay_reference, policy, tongue, vat_return
from ..domain.errors import Conflict, Forbidden, Invalid, NotFound
from ..domain.tongue import say
from ..models import Document, MoneyEvent, MoneyLine, Offer, Order, UserProfile, Voucher
from . import a4, documents, fx, journal, log, objects, periods, qrbill, record_labels, sites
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
#: So viele Tage neben der Valuta ist derselbe Betrag am selben Beleg vielleicht dieselbe Zahlung (von Hand und in der Bankdatei).
NEAR_DAYS = 7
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
    """Die Geldereignisse eines Belegs, in ihrer Reihenfolge (``money.events_of``)."""
    return beleg.events_of(db, voucher)


def _lines_by_event(db: Session, events: list[MoneyEvent]) -> dict[int, list[MoneyLine]]:
    """Die Zeilen je Ereignis – EINE Abfrage."""
    return beleg.event_lines(db, [e.id for e in events])


def _gross(lines: list[MoneyLine]) -> Decimal:
    return sum((ln.net + ln.tax for ln in lines), Decimal(0))


#: Öffentlich für die Ausgaben (``services/expenses``): die Zeilen je Ereignis und ihr Brutto.
lines_by_event = _lines_by_event
gross_of = _gross


def _entries(db: Session, voucher: Optional[Voucher]) -> list[money.Entry]:
    """Die Ereignisse für den Saldo – ohne, was nicht mehr zählt (``money.void``)."""
    gone = beleg.void(db, voucher)
    events = [e for e in events_of(db, voucher) if e.id not in gone]
    lines = _lines_by_event(db, events)
    kinds = {e.id: e.kind for e in events}
    return [money.Entry(e.kind, _gross(lines[e.id]),
                        reverses=kinds.get(e.reverses_id) if e.reverses_id else None)
            for e in events]


def positions(db: Session, voucher: Voucher, day: date) -> list[dict[str, str]]:
    """Die Aufteilung der Positionen je Steuercode am Tag ``day`` (vor jeder Rechnung)."""
    return money.split([(ln.tax_code, money.line_net(ln.quantity, ln.price, voucher.currency))
                        for ln in beleg.lines_of(db, voucher) if ln.tax_code in money.CODES],
                       voucher.currency, day)


def balance_of(db: Session, voucher: Optional[Voucher], extra: Iterable[money.Entry] = ()) -> money.Balance:
    """►►► **Der Saldo eines Belegs** – aus seinen Geldereignissen (``money.balance``). Vor jeder
    Rechnung ist die Forderung das Total der Positionen (so heisst eine volle Vorauszahlung
    «beglichen»), ausser der Auftrag ist storniert (E5a, S4: dann ist nichts gefordert). Einem Lieferanten ist ohne gültige
    Rechnung nichts geschuldet (gegengebucht: seine Positionen stehen noch da); danach zählen nur
    die gestellten Rechnungen und ihre Gutschriften. ``extra`` = Ereignisse, die erst entstünden (der Satz
    der Mail einer Gutschrift: wie steht der Saldo danach?). ◄◄◄"""
    entries = _entries(db, voucher) + list(extra)
    if (voucher is not None and voucher.direction == money.IN and not _invoiced(db, voucher)
            and beleg.cancellation_of(db, voucher) is None):
        gross = Decimal(money.totals(positions(db, voucher, clock.today()), voucher.currency)["gross"])
        entries.insert(0, money.Entry(money.INVOICE, gross))
    return money.balance(entries)


def balance_after_cancel(db: Session, voucher: Voucher, extra: Iterable[money.Entry]) -> money.Balance:
    """Der Saldo, wie er nach dem Storno mit seinen Gutschriften und der Gebühr (``extra``) stünde – gefordert ist dann nur
    noch, was gestellt ist, nie die Positionen (S4)."""
    return money.balance(_entries(db, voucher) + list(extra))


def due_of(db: Session, voucher: Optional[Voucher]) -> Optional[date]:
    """«Zahlbar bis» – der Tag der **ältesten nicht gedeckten Rechnung** plus die Frist des Belegs
    (``_OPEN_SQL``, dieselbe Abfrage wie offene Posten und die Aufgabe «fällig»); nichts offen oder
    ohne Rechnung: keins."""
    if voucher is None:
        return None
    rows = _open_rows(db, voucher=voucher.id, limit=1)
    return rows[0]["due"] if rows else None


def _invoiced(db: Session, voucher: Optional[Voucher]) -> bool:
    """Ist schon eine Rechnung gestellt – irgendeine Art (E4: auch Anzahlung und Teil; E6-1: die
    Lieferantenrechnung, ``money.CLAIM_KINDS``)? Eine gegengebuchte zählt nicht, auch keine Anzahlung, die
    unbezahlt ganz gutgeschrieben ist (``money.void``)."""
    events = events_of(db, voucher)
    undone = undone_ids(events) | beleg.void(db, voucher)
    return any(e.kind in money.CLAIM_KINDS and e.id not in undone for e in events)


def undone_ids(events: Iterable[MoneyEvent]) -> set[int]:
    """Die Ereignisse eines Belegs, die eine Gegenbuchung aufhebt."""
    return {e.reverses_id for e in events if e.reverses_id is not None}


# ---------------------------------------------------------------------------
# Prüfen
# ---------------------------------------------------------------------------

def _may(actor: Optional[UserProfile], source: str) -> None:
    """Wer bucht: eine Person mit «Büro» oder der Admin (``money.payment``); ohne Person nur der
    Zahlungsdienst (``stripe_pay``)."""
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


def chf_of(value: Optional[str]) -> Optional[Decimal]:
    """Der Betrag in CHF einer Zahlung in Fremdwährung aus einer Eingabe – leer: keiner (E5b-1, Feld ``chf``)."""
    if value is None or not str(value).strip():
        return None
    try:
        return number.decimal(value)
    except ValueError as exc:
        raise Invalid(str(exc), field="chf") from None


#: Der Satz zu einem Betrag ≤ 0 an einer Zahlung.
PAY_POSITIVE = "Eine Zahlung ist grösser als 0 – was zurückgeht, ist eine Gegenbuchung."


def _amount(value: Any, currency: str, *, zero: str = PAY_POSITIVE) -> Decimal:
    try:
        amount = Decimal(str(value))
    except Exception:                                   # noqa: BLE001 – jede Form ist ein Satz
        raise Invalid(f"«{value}» ist kein Betrag.", field="amount") from None
    if amount != cur.round_to(amount, currency):
        raise Invalid(f"«{value}» hat mehr Nachkommastellen, als {currency} kennt.", field="amount")
    if amount <= 0:
        raise Invalid(zero, field="amount")
    if amount > MAX_AMOUNT:
        raise Invalid(f"«{value}» ist zu gross (höchstens {MAX_AMOUNT}).", field="amount")
    return amount


#: So weit zurück lässt sich Geld höchstens erfassen – davor ist es ein Tippfehler im Jahr.
BACK_YEARS = 2


def _day(day: date) -> date:
    if day.year < clock.today().year - BACK_YEARS:
        raise Invalid(f"Der {day:%d.%m.%Y} liegt mehr als {BACK_YEARS} Jahre zurück – stimmt das Jahr?", field="day")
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


def same_reference(column: Any, reference: str) -> Any:
    """Diese Referenz der Bank – wie sie dasteht oder mit der Prüfsumme der Bankdatei (``camt.numbered``)."""
    return or_(column == reference, column.startswith(f"{reference}{camt.MARK}", autoescape=True))


def reference_problem(db: Session, company: int, reference: Optional[str]) -> Optional[str]:
    """Warum die Referenz nicht geht – oder ``None``: sie gehört schon einer Zahlung dieser
    Gesellschaft (dieselbe Gutschrift zweimal eingelesen bucht nichts doppelt)."""
    if reference is None:
        return None
    known = (db.query(MoneyEvent).filter(MoneyEvent.company_object_id == company,
                                         same_reference(MoneyEvent.reference, reference)).first())
    if known is None:
        return None
    return (f"Die Referenz «{camt.shown_key(reference) or 'der Bank'}» ist schon gebucht – Zahlung vom {clock.day(known.doc_date)}, "
            f"Journal Nr. {known.journal_no}. Ist es eine zweite Zahlung, die Referenz leer lassen.")


def assert_reference(db: Session, company: int, reference: Optional[str]) -> None:
    why = reference_problem(db, company, reference)
    if why:
        raise Conflict(why, code="reference", field="reference")


def _payer(db: Session, voucher: Voucher, payer: Optional[int], field: str = "payer") -> int:
    """Der Zahler – vorbelegt die Partei; sonst eine Person oder eine Firma (R67)."""
    if payer is None:
        return voucher.party_object_id
    if objects.resolve_object_type(db, payer) not in ("user", "organization"):
        raise Invalid(f"{objects.obj_nr(payer)} ist keine Person und keine Firma – Geld geht nur an bzw. "
                      f"kommt nur von einer von beiden.", field=field)
    return payer


def _voucher_ok(voucher: Voucher) -> None:
    """Ein Beleg, an dem Geld fliesst: unser Verkauf in CHF oder EUR – oder (E6-1) ein Ausgabe-Beleg in der Währung
    seiner Lieferantenrechnungen (``out_payment_problem`` prüft, was dort dazukommt)."""
    if voucher.direction == money.OUT:
        return
    problem = money.currency_problem(voucher.currency)
    if problem:
        raise Invalid(problem)


#: «Privat bezahlt» heisst: jemand hat eine Rechnung **an uns** aus der eigenen Tasche bezahlt.
PRIVATE_ONLY_OUT = "«Privat bezahlt» gibt es nur bei der Rechnung eines Lieferanten."


def out_payment_problem(db: Session, voucher: Voucher, method: str) -> Optional[str]:
    """►► **Warum eine Zahlung an den Lieferanten nicht geht** – oder ``None`` (E6-1, L15): nie ``online`` (wir zahlen
    nicht über den Zahlungsdienst), und nie vor einer Lieferantenrechnung – eine Quittung gibt es nur, wo wir
    verkaufen. An einem Beleg ``in`` nie ein Satz. ◄◄"""
    if voucher.direction != money.OUT:
        return PRIVATE_ONLY_OUT if method == money.PRIVATE else None
    if method == money.ONLINE:
        return "Einen Lieferanten bezahlen wir nie online – Überweisung, bar oder Karte am Terminal."
    if not _invoiced(db, voucher):
        return "Zuerst die Lieferantenrechnung buchen – bezahlt wird, was gebucht ist."
    return None


def assert_out_payment(db: Session, voucher: Voucher, method: str) -> None:
    """Dieselbe Regel als Tor – am Feld ``method`` (online) bzw. ``amount``."""
    why = out_payment_problem(db, voucher, method)
    if why:
        raise Invalid(why, field="method" if method == money.ONLINE or voucher.direction != money.OUT else "amount")


# ---------------------------------------------------------------------------
# E5b-1: die Franken einer Zahlung in Fremdwährung (W6, D4)
# ---------------------------------------------------------------------------

#: Woher ein Franken-Betrag kommt, je Weg (``money.RATE_SOURCES``): die Überweisung von der Bank, bar von der
#: Kasse, am Terminal von der Karte.
CHF_SOURCE = {"bank": money.BANK, "cash": money.CASH_RATE, "card": money.CARD_RATE, money.PRIVATE: money.CARD_RATE}


def chf_problem(db: Session, voucher: Voucher, method: str, source: str, chf: Optional[Decimal], *,
                amount: Decimal, day: date) -> Optional[str]:
    """►► **Was am Franken-Betrag einer Zahlung in Fremdwährung nicht passt** (W6) – oder ``None``: in CHF gibt
    es ihn nicht; eine Überweisung in Fremdwährung braucht ihn (die Bank nennt ihn immer – er ist die Tatsache);
    bar und Karte am Terminal, wenn bekannt (sonst gilt der Monatskurs); online nie (der Monatskurs der Valuta).
    Der Kurs aus ``chf`` ÷ ``amount`` höchstens 10 % neben dem Monatskurs des Tages ``day`` (``money.bank_rate_problem``
    – ein Tippfehler × 10 wird sonst ein Kurs; fehlt der Monatskurs, keine Prüfung). Gelesen von der Bankdatei
    (eine Zeile, die nicht passt, steht «ohne Zuordnung» mit diesem Satz) und als Tor ``assert_chf``. ◄◄"""
    code = voucher.currency
    if code == money.HOME_CURRENCY:
        return None if chf is None else (f"Der Auftrag rechnet in {code} – einen Betrag «in CHF» gibt es nur bei "
                                         f"einer Fremdwährung.")
    if method == money.ONLINE:
        return None if chf is None else ("Online gilt der Monatskurs der Valuta – einen Betrag in CHF nennt der "
                                         "Zahlungsdienst nicht.")
    if chf is None:
        if method == "bank":
            return (f"Eine Überweisung in {code} braucht den Betrag, den die Bank in CHF gutschrieb oder "
                    f"belastete – er steht auf dem Auszug.")
        return None
    if chf <= 0 or chf != cur.round_to(chf, money.HOME_CURRENCY) or chf > MAX_AMOUNT:
        return "Der Betrag in CHF ist grösser als 0, auf den Rappen («838.12»)."
    month = fx.rate_of(db, code, day)
    return money.bank_rate_problem(amount, chf, Decimal(month.rate) if month is not None else None, code)


def assert_chf(db: Session, voucher: Voucher, method: str, source: str, chf: Optional[Decimal], *,
               amount: Decimal, day: date) -> None:
    """Dieselbe Regel als Tor, am Feld ``chf``."""
    problem = chf_problem(db, voucher, method, source, chf, amount=amount, day=day)
    if problem:
        raise Invalid(problem, field="chf")


def pay_rate(db: Session, voucher: Voucher, *, method: str, day: date, amount: Decimal,
             chf: Optional[Decimal], official: bool = False) -> Optional[fx.Fx]:
    """►► **Der Kurs einer Zahlung** (W6, D4) – in CHF keiner; mit Franken-Betrag CHF ÷ Betrag (Quelle «Bank» bzw.
    «Karte»), die Zeilen summieren genau auf ihn; online der Monatskurs der Valuta – fehlt er (Monatswechsel), der
    jüngste frühere mit Meldung, nie verloren; sonst der Monatskurs (fehlt er: der Halt). Mit ``official``
    (``money.official_rate``: eine Vorauszahlung mit Steuer) zählt der Franken-Betrag nicht als Kurs. ◄◄"""
    if voucher.currency == money.HOME_CURRENCY:
        return None
    if chf is not None and not official:
        return fx.given(amount, chf, CHF_SOURCE.get(method, money.BANK), day)
    if method == money.ONLINE and fx.rate_problem(db, voucher.currency, day):
        before = fx.latest_before(db, voucher.currency, day)
        if before is not None:
            report.warn("Kurs fehlt – Kartenzahlung mit dem jüngsten früheren Monatskurs gebucht",
                        currency=voucher.currency, day=day.isoformat(), month=before.month.isoformat())
            return fx.Fx(Decimal(before.rate), money.ESTV, before.month)
    return fx.freeze(db, voucher.currency, day)


# ---------------------------------------------------------------------------
# Verteilen: nach welchen Beträgen je Steuercode
# ---------------------------------------------------------------------------

def _invoice_weights(events: list[MoneyEvent], lines: dict[int, list[MoneyLine]]
                     ) -> tuple[dict[str, Decimal], dict[str, Decimal]]:
    """Brutto je Code aus den gestellten Rechnungen (jede Art) abzüglich ihrer Gutschriften (E5a) – mit
    ihrem eingefrorenen Satz. Ist alles gutgeschrieben, die Rechnungen selbst (eine Zahlung, die danach
    noch kommt, verteilt sich wie sie; sie wird zurückbezahlt)."""
    weights: dict[str, Decimal] = {}
    gross: dict[str, Decimal] = {}
    rates: dict[str, Decimal] = {}
    undone = undone_ids(events)
    for e in events:
        if (e.kind not in money.CLAIM_KINDS and e.kind != money.CREDIT) or e.id in undone:
            continue
        sign = -1 if e.kind == money.CREDIT else 1
        for ln in lines[e.id]:
            weights[ln.tax_code] = weights.get(ln.tax_code, Decimal(0)) + sign * (ln.net + ln.tax)
            if sign > 0:
                gross[ln.tax_code] = gross.get(ln.tax_code, Decimal(0)) + ln.net + ln.tax
            rates[ln.tax_code] = ln.rate
    if not any(w > 0 for w in weights.values()):
        weights = gross
    return {c: w for c, w in weights.items() if w > 0}, rates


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
          reverses_id: Optional[int] = None, credits_id: Optional[int] = None,
          paper: Optional[Callable[[], Document]] = None, card: Optional[int] = None,
          rate: Optional[fx.Fx] = None, chf: Optional[list[tuple[Decimal, Decimal]]] = None,
          pays_id: Optional[int] = None, bank_chf: Optional[Decimal] = None) -> MoneyEvent:
    """►►► **Ein Geldereignis buchen** – wie ``invoices.release``: Journalnummer unter der Sperre der
    Gesellschaft, die Referenz eindeutig (unter derselben Sperre geprüft), die Periode nach dem
    Datum (geschlossen → die nächste offene, R66), Tor T13; dann das Papier (Quittung), das
    Ereignis und je Steuercode eine Zeile mit ihren Franken. In Fremdwährung der Kurs ``rate`` (E5b-1, W4) –
    ohne ihn der Monatskurs des Tages (``fx.freeze``: Ausbuchung, Überzahlung, Rückzahlung ohne Betrag in CHF);
    ``chf`` = die Franken je Zeile, wo sie feststehen (die Gegenbuchung: die des Originals, umgekehrt).
    ``bank_chf`` = der Franken-Betrag der Bank, wo er nicht der Kurs ist (Vorauszahlung mit Steuer): er steht im
    Ereignis im Log (``chf``) – die Differenz ist eine Kursdifferenz. ◄◄◄"""
    if rate is None and voucher.currency != money.HOME_CURRENCY:
        rate = fx.freeze(db, voucher.currency, day)
    company = voucher.company_object_id
    jno = journal.next_number(db, company)            # sperrt das Journal der Gesellschaft
    assert_reference(db, company, reference)
    period = periods.booking_period(db, company, day, taxed=voucher.direction == money.IN
                                    and any(Decimal(r["tax"]) != 0 for r in rows))
    gates.require("T13", periods.closed_until(db, company), period)
    doc = paper() if paper is not None else None
    event = MoneyEvent(journal_no=jno, company_object_id=company, kind=kind,
                       party_object_id=voucher.party_object_id, payer_object_id=payer,
                       voucher_id=voucher.id, document_id=doc.id if doc is not None else None,
                       doc_date=day, tax_point=day, period=period, currency=voucher.currency,
                       method=method, reference=reference, reason=reason, reverses_id=reverses_id,
                       credits_id=credits_id, pays_id=pays_id, created_by=actor.id if actor is not None else None,
                       rate=rate.rate if rate else None, rate_source=rate.source if rate else None,
                       rate_date=rate.day if rate else None)
    db.add(event)
    db.flush()
    for row, (net_chf, tax_chf) in zip(rows, chf if chf is not None else fx.chf_lines(rate, rows)):
        db.add(MoneyLine(money_event_id=event.id, tax_code=row["code"], rate=Decimal(row["rate"]),
                         net=Decimal(row["net"]), tax=Decimal(row["tax"]), net_chf=net_chf, tax_chf=tax_chf))
    db.flush()
    payload: dict[str, Any] = {"journal_no": jno, "period": period.isoformat()}
    if doc is not None:
        payload["document"] = doc.object_id
    if reverses_id is not None:
        payload["reverses"] = reverses_id
    if credits_id is not None:
        payload["credits"] = credits_id
    if pays_id is not None:
        payload["pays"] = pays_id                     # die Lieferantenrechnung, die sie bezahlt (E6-3)
    if bank_chf is not None:
        payload["chf"] = f"{bank_chf:.2f}"            # was die Bank gutschrieb bzw. belastete
    if card is not None:
        payload["payment"] = card                     # die Kartenzahlung, die erstattet ist (``card_refunded``)
    log.event(db, f"money.{kind}", place_of(db, voucher), payload)
    return event


#: Der Satz zu einer Kartenzahlung (Z2) – erstattet wird im Zahlungsdienst, gebucht über den Webhook.
ONLINE_REFUND = money.ONLINE_REFUND

#: Der Satz, wenn vor der Rechnung nichts da ist, nach dem sich die Steuer richten könnte (R65).
NO_LINES = "Zuerst Positionen erfassen – die Steuer richtet sich nach ihnen."


def twin_question(db: Session, events: list[MoneyEvent], *, day: date, amount: Decimal,
                  pays: Optional[MoneyEvent]) -> Optional[str]:
    """►► **Ist das dieselbe Zahlung noch einmal?** ◄◄ – derselbe Betrag am selben Beleg, höchstens ``NEAR_DAYS`` daneben: die
    Rückfrage, sonst ``None``. Bezahlen sie zwei verschiedene Lieferantenrechnungen, sind es zwei."""
    gone, lines = undone_ids(events), _lines_by_event(db, events)
    for e in reversed(events):
        if (e.kind != money.PAYMENT or e.id in gone or abs((e.doc_date - day).days) > NEAR_DAYS
                or gross_of(lines[e.id]) != amount
                or (pays is not None and e.pays_id is not None and e.pays_id != pays.id)):
            continue
        return (f"Vielleicht schon erfasst: am {clock.day(e.doc_date)} ist derselbe Betrag gebucht (Journal {e.journal_no}). Ist es "
                f"eine zweite Zahlung?")
    return None


def record(db: Session, actor: Optional[UserProfile], voucher: Voucher, *, day: date,
           amount: Decimal, method: str, payer: Optional[int] = None,
           reference: Optional[str] = None, source: str = HAND, chf: Optional[Decimal] = None,
           pays: Optional[MoneyEvent] = None, sure: bool = False) -> MoneyEvent:
    """►►► **Eine Zahlung erfassen – die EINE Stelle** (von Hand, Bankdatei, Zahlungsdienst). ◄◄◄

    ``day`` = Valuta (nicht in der Zukunft), ``amount`` brutto > 0, ``method`` aus ``money.METHODS``
    (``online`` nur mit ``source="stripe"``), ``payer`` vorbelegt die Partei (R67), ``reference``
    eindeutig je Gesellschaft (sonst 409 ``reference``). Nach der Rechnung verteilt nach ihren
    Beträgen je Satz; **vor jeder Rechnung eine Vorauszahlung** – verteilt nach den Positionen
    (ohne Positionen abgewiesen), Steuerpunkt = ``day``, Papier «Quittung» (R65). In Fremdwährung ``chf`` = der
    Betrag in Franken (``chf_problem``, E5b-1 W6) – daraus der Kurs der Zahlung (``pay_rate``), ausser sie ist eine
    Vorauszahlung mit Steuer: dort der Kurs der ESTV (``money.official_rate``). ``pays`` = die
    Lieferantenrechnung desselben Belegs, die sie bezahlt (E6-3: die Belastung mit ihrer Referenz) – ihr zuerst
    angerechnet (``expenses.bills_of``), sonst der einzigen offenen, sonst der Reihe nach. **Von Hand fragt sie nach**, wenn sie schon erfasst sein
    könnte (``twin_question``, 409 ``ask``) – ausser mit ``sure``; die Bankdatei fragt selbst (``bank_file``)."""
    _may(actor, source)
    _voucher_ok(voucher)
    if pays is not None and (pays.voucher_id != voucher.id or pays.kind not in (money.SUPPLIER_INVOICE, money.IMPORT)):
        raise Invalid("Eine Zahlung bezahlt nur eine Lieferantenrechnung oder Einfuhr ihres eigenen Belegs.", field="pays")
    assert_method(method, source)
    assert_out_payment(db, voucher, method)
    amount = _amount(amount, voucher.currency)
    day = _day(day)
    assert_chf(db, voucher, method, source, chf, amount=amount, day=day)
    reference = _reference(reference)
    if method == money.PRIVATE and payer in (None, voucher.party_object_id):
        raise Invalid("Wer hat privat bezahlt? Die Firma schuldet es dieser Person.", field="payer")
    who = _payer(db, voucher, payer)
    # Dieselbe Sperre wie Storno und Rechnung: «storniert?» und die Buchung in einem Zug (S3).
    locks.xact(db, locks.JOURNAL, voucher.company_object_id)
    events = events_of(db, voucher)
    ask = (twin_question(db, events, day=day, amount=amount, pays=pays)
           if source == HAND and not sure else None)
    if ask:
        assert_reference(db, voucher.company_object_id, reference)      # dieselbe Referenz: abgewiesen, keine Frage
        raise Conflict(ask, code="ask", field="sure")
    if pays is None and voucher.direction == money.OUT:
        from . import expenses
        pays = expenses.only_open(db, voucher)
    paper: Optional[Callable[[], Document]] = None
    if not _invoiced(db, voucher):
        beleg.assert_not_cancelled(db, None, voucher)
        _assert_receipt_place(db, voucher)
    if _invoiced(db, voucher):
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
    official = money.official_rate(rows, prepaid=not _invoiced(db, voucher))
    rate = pay_rate(db, voucher, method=method, day=day, amount=amount, chf=chf, official=official)
    if not _invoiced(db, voucher):
        paper = lambda: _receipt(db, actor, voucher, day=day, method=method, payer=who,  # noqa: E731
                                 rows=rows, rate=rate)
    return _book(db, actor, voucher, kind=money.PAYMENT, day=day, rows=rows, method=method,
                 payer=who, reference=reference, paper=paper, rate=rate,
                 pays_id=pays.id if pays is not None else None, bank_chf=chf if official else None)


def _receipt_halt(db: Session, voucher: Voucher) -> Optional[str]:
    """Der Halt des Orts der Leistung (``money.place_problem``) für die Quittung einer Vorauszahlung – oder
    ``None``. Ohne Auftrag (Kostenart) gibt es keinen."""
    order = db.get(Order, voucher.order_id) if voucher.order_id is not None else None
    halt = beleg.place_problem(db, order, voucher) if order is not None else None
    return halt.halt if halt is not None else None


def _assert_receipt_place(db: Session, voucher: Voucher) -> None:
    """Vor jeder Rechnung entsteht mit der Zahlung ein Papier (Quittung) – es hält wie jedes am Ort der
    Leistung (G): abgewiesen am Feld ``amount``, bevor etwas gebucht ist (EINE Regel, ``money.assert_place``)."""
    if voucher.order_id is not None:
        beleg.assert_place(db, db.get(Order, voucher.order_id), voucher, field="amount")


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
    if not _invoiced(db, voucher):
        raise Conflict(f"Am Auftrag {nr} ist noch keine Rechnung gestellt – ausgeglichen wird erst "
                       f"danach.", code="not_invoiced")
    b = balance_of(db, voucher)
    if money.settle_kind(b) != kind:
        words = {money.WRITEOFF: "zu wenig bezahlt", money.OVERPAYMENT: "zu viel bezahlt"}
        raise Conflict(f"Am Auftrag {nr} ist nicht {words[kind]} – offen {cur.money(b.open, voucher.currency)} "
                       f"({money.STATES[b.state]}).", code="state")
    sign = 1 if kind == money.WRITEOFF else -1
    amount = sign * b.open
    if kind == money.OVERPAYMENT:                 # Z3: nur, was zu viel bezahlt ist – nie eine Gutschrift
        cancelled = beleg.cancellation_of(db, voucher) is not None
        why = money.keep_problem(b, cancelled=cancelled, currency=voucher.currency)
        if why:
            raise Conflict(why, code="keep")
        amount = money.keepable(b, cancelled=cancelled)
    rows = _settle_rows(db, voucher, events, amount, sign, day)
    return _book(db, actor, voucher, kind=kind, day=day, rows=rows,
                 reason=(reason or "").strip() or None)


def write_off(db: Session, actor: Optional[UserProfile], voucher: Voucher, *, day: date,
              reason: str) -> MoneyEvent:
    """►► **«Rest ausbuchen»** – der offene Rest je Satz (Entgeltsminderung, MWSTG 41), Grund
    Pflicht; nur nach der Rechnung und wenn mehr als die Toleranz offen ist. ◄◄"""
    return _settle(db, actor, voucher, kind=money.WRITEOFF, day=day, reason=reason)


def keep_overpayment(db: Session, actor: Optional[UserProfile], voucher: Voucher, *,
                     day: date) -> MoneyEvent:
    """►► **«Überzahlung behalten»** – das Zuviel je Satz (Entgelt, MWSTG 24); nur wenn überzahlt, und nur
    was über alles Gestellte hinaus bezahlt ist (E5a, Z3: ``money.keepable``). ◄◄"""
    return _settle(db, actor, voucher, kind=money.OVERPAYMENT, day=day, reason=None)


def _cancelled(db: Session, event: MoneyEvent) -> bool:
    voucher = db.get(Voucher, event.voucher_id) if event.voucher_id else None
    return beleg.cancellation_of(db, voucher) is not None


def _receipt_credited(db: Session, event: MoneyEvent) -> Optional[str]:
    """Die Nummer der ersten «Gutschrift zur Quittung», die auf diese Zahlung zeigt (``credits_id``) – oder
    ``None``."""
    if event.kind != money.PAYMENT:
        return None
    back = reading.one("event", "credited", event.id, lambda ids: {e.credits_id: e for e in db.query(MoneyEvent).filter(
        MoneyEvent.credits_id.in_(ids), MoneyEvent.kind == money.REFUND).order_by(MoneyEvent.id.desc())})
    if back is None:
        return None
    paper = db.get(Document, back.document_id) if back.document_id else None
    return objects.obj_nr(paper.object_id) if paper is not None else f"(Journal Nr. {back.journal_no})"


#: ►► **Zahlungen, die ein anderer Bereich festhält** – je eine Satz-Funktion (die Bank: eine Kartenauszahlung zählt sie mit). ◄◄
HELD: list[Callable[[Session, MoneyEvent], Optional[str]]] = []


def reverse_problem(db: Session, event: MoneyEvent) -> Optional[str]:
    """Warum sich dieses Ereignis nicht gegenbuchen lässt – oder ``None``: nur Zahlung, Ausbuchung,
    Überzahlung, Rückzahlung, die Einfuhr und die Lieferantenrechnung (bezahlt erst nach ihrer Zahlung, ``_import_paid`` ·
    ``_bill_paid``, ``_kept``); eine Online-Zahlung nie von Hand; je Original genau einmal; eine Ausbuchung an einem
    stornierten Auftrag nie (sie steht dort für die Gutschrift, die der Storno nicht mehr stellte); eine
    Vorauszahlung nie, sobald eine «Gutschrift zur Quittung» auf sie zeigt (A2 – die Steuer der Quittung ist
    dann schon korrigiert; eine Gegenbuchung zöge sie ein zweites Mal ab)."""
    word = money.EVENT_WORDS.get(event.kind, event.kind)
    if event.kind not in money.REVERSIBLE:
        return f"Eine {word} (Journal Nr. {event.journal_no}) wird nicht gegengebucht."
    if event.kind == money.REFUND and event.credits_id is not None:
        return (f"Die {word} (Journal Nr. {event.journal_no}) hat ihr Papier «Gutschrift zur Quittung» – sie "
                f"bleibt; was falsch ist, korrigiert eine neue Zahlung.")
    if event.kind == money.WRITEOFF and _cancelled(db, event):
        return (f"Die {word} (Journal Nr. {event.journal_no}) bleibt – der Auftrag ist storniert, sie steht "
                f"für das, was der Storno nicht mehr gutschrieb.")
    if event.method == money.ONLINE:
        return (f"Die {word} online (Journal Nr. {event.journal_no}) wird nicht von Hand gegengebucht – "
                f"{ONLINE_REFUND}")
    credited = _receipt_credited(db, event)
    if credited is not None:
        return (f"Die {word} (Journal Nr. {event.journal_no}) hat schon ihre Gutschrift zur Quittung "
                f"{credited} – sie bleibt; was falsch ist, korrigiert eine neue Zahlung.")
    done = reading.one("event", "offset", event.id, lambda ids: {
        e.reverses_id: e for e in db.query(MoneyEvent).filter(MoneyEvent.reverses_id.in_(ids))})
    if done is not None:
        return (f"Die {word} (Journal Nr. {event.journal_no}) ist schon gegengebucht "
                f"(Journal Nr. {done.journal_no}).")
    if event.kind == money.IMPORT:
        return _import_paid(db, event) or _kept(db, event)
    if event.kind == money.SUPPLIER_INVOICE:
        return _bill_paid(db, event) or _kept(db, event)
    return next((why for held in HELD if (why := held(db, event))), None)


def _import_paid(db: Session, event: MoneyEvent) -> Optional[str]:
    """►► **Ist diese Einfuhr schon bezahlt oder ausgebucht?** – der Satz, was zuerst zu tun ist, sonst ``None``. ◄◄ Am
    Beleg darf nach der Gegenbuchung nicht mehr Einfuhrsteuer beglichen sein, als noch gebucht ist – sonst bliebe eine
    Zahlung (und ein Teil Vorsteuer) ohne ihre Einfuhr stehen."""
    events = events_of(db, db.get(Voucher, event.voucher_id))
    lines = _lines_by_event(db, events)
    left = _rest(events, lines).get(money.IMPORT, Decimal(0)) - _gross(lines[event.id])
    if left >= -money.TOLERANCE:
        return None
    undone = undone_ids(events)
    last = max((e for e in events if e.kind in (money.PAYMENT, money.WRITEOFF) and e.id not in undone
                and any(ln.tax_code == money.IMPORT for ln in lines[e.id])), key=lambda e: e.id, default=None)
    if last is None:
        return None
    word = money.EVENT_WORDS[last.kind]
    return (f"Die Einfuhr (Journal Nr. {event.journal_no}) ist schon beglichen – zuerst die {word} vom "
            f"{last.doc_date:%d.%m.%Y} (Journal Nr. {last.journal_no}) gegenbuchen, dann die Einfuhr; danach beides "
            f"neu erfassen.")


def _kept(db: Session, event: MoneyEvent) -> Optional[str]:
    """►► **Wurde nach dieser Buchung eine Überzahlung behalten?** – der Satz, was zuerst zu tun ist, sonst ``None``. ◄◄ Das Zuviel
    war an ihr gemessen; ohne sie bliebe es als Schuld stehen, die niemand hat."""
    events = events_of(db, db.get(Voucher, event.voucher_id))
    undone = undone_ids(events)
    last = next((e for e in reversed(events) if e.kind == money.OVERPAYMENT and e.id > event.id and e.id not in undone), None)
    if last is None:
        return None
    word = money.EVENT_WORDS[event.kind]
    return (f"Nach der {word} (Journal Nr. {event.journal_no}) ist eine Überzahlung behalten – zuerst die Überzahlung vom "
            f"{last.doc_date:%d.%m.%Y} (Journal Nr. {last.journal_no}) gegenbuchen, dann die {word}.")


def _bill_paid(db: Session, event: MoneyEvent) -> Optional[str]:
    """►► **Ist diese Lieferantenrechnung schon beglichen?** – der Satz, was zuerst zu tun ist, sonst ``None``. ◄◄ Beglichen ist
    sie, wenn eine Zahlung auf sie zeigt oder ihr der Reihe nach etwas angerechnet ist (``expenses.bills_of``, wie die Seite es
    zeigt); eine Gutschrift des Lieferanten, wenn er sie auszahlte. Sonst stünde die Zahlung danach bei einer anderen Rechnung."""
    from . import expenses
    voucher = db.get(Voucher, event.voucher_id)
    events = events_of(db, voucher)
    lines, undone = _lines_by_event(db, events), undone_ids(events)
    gross = _gross(lines[event.id])
    kinds = (money.PAYMENT, money.WRITEOFF) if gross > 0 else (money.REFUND,)
    # Was an eine andere Rechnung ging, hält diese nicht fest.
    found = [e for e in events if e.kind in kinds and e.id not in undone and e.pays_id in (None, event.id)]
    if not found:
        return None
    aimed = [e for e in found if e.pays_id == event.id]
    if gross > 0 and not aimed:
        bills = reading.cached(("bills", voucher.id), lambda: expenses.bills_of(db, voucher))
        bill = next(b for b in bills if b["id"] == event.id)
        if gross - Decimal(bill["open"]) <= money.TOLERANCE:
            return None
    # Mehrere ohne Ziel: zuerst die über genau diesen Betrag.
    last = max(aimed or found, key=lambda e: (_gross(lines[e.id]) == abs(gross), e.id))
    word = money.EVENT_WORDS[last.kind]
    return (f"Die Lieferantenrechnung (Journal Nr. {event.journal_no}) ist schon beglichen – zuerst die {word} vom "
            f"{last.doc_date:%d.%m.%Y} (Journal Nr. {last.journal_no}) gegenbuchen, dann die Rechnung; danach beides "
            f"neu erfassen.")


def reverse(db: Session, actor: Optional[UserProfile], event_id: int, *, reason: str) -> MoneyEvent:
    """►►► **«Gegenbuchen»** – eine falsch erfasste Zahlung, Ausbuchung, Überzahlung, Einfuhr oder Lieferantenrechnung aufheben:
    ihre Zeilen mit umgekehrtem Vorzeichen, Grund Pflicht, je Original genau einmal (eindeutiger
    Index ``reverses_id``), heute gebucht – eine Lieferantenrechnung oder Einfuhr am Tag ihres Belegs (Periode wie jede
    Buchung). ◄◄◄"""
    _may(actor, HAND)
    event = event_by_id(db, event_id)
    why = money.reason_problem(money.OFFSET, reason)
    if why:
        raise Invalid(why, field="reason")
    locks.xact(db, locks.JOURNAL, event.company_object_id)
    why = reverse_problem(db, event)
    if why:
        raise Conflict(why, code="reversed" if event.kind in money.REVERSIBLE
                       and event.method != money.ONLINE else "not_reversible")
    return _offset(db, actor, event, reason.strip())


def refund_came_back(db: Session, event: MoneyEvent, reason: str) -> bool:
    """►► **Eine gebuchte Erstattung ist beim Zahlungsdienst gescheitert** – das Geld ist nicht draussen, also hebt eine
    Gegenbuchung sie auf, genau einmal (``False``: schon geschehen). ◄◄ Nur der Zahlungsdienst ruft das. Danach steht am
    Auftrag wieder «Zu viel bezahlt klären» (``_refund_tasks``), und die Karte lässt sich noch einmal erstatten."""
    locks.xact(db, locks.JOURNAL, event.company_object_id)
    if db.query(MoneyEvent.id).filter(MoneyEvent.reverses_id == event.id).first() is not None:
        return False
    _offset(db, None, event, reason)
    return True


def _offset(db: Session, actor: Optional[UserProfile], event: MoneyEvent, reason: str) -> MoneyEvent:
    voucher = db.get(Voucher, event.voucher_id)
    original = db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id).order_by(MoneyLine.id).all()
    rows = [{"code": ln.tax_code, "rate": f"{ln.rate:.2f}", "net": f"{-ln.net:.2f}",
             "tax": f"{-ln.tax:.2f}"} for ln in original]
    # E5b-1: die Gegenbuchung hebt genau auf – derselbe Kurs, dieselben Franken mit umgekehrtem Vorzeichen.
    # Eine Lieferantenrechnung oder Einfuhr geht am Tag ihres Belegs zurück: so steht die Gegenbuchung in derselben Periode, in die das
    # neue Buchen fällt (die des Belegs, ist sie zu, die nächste offene), und Vorsteuer und Kosten zählen in keiner zweimal.
    day = event.doc_date if event.kind in (money.SUPPLIER_INVOICE, money.IMPORT) else clock.today()
    return _book(db, actor, voucher, kind=money.OFFSET, day=day, rows=rows,
                 method=event.method, payer=event.payer_object_id, reason=reason,
                 reverses_id=event.id, rate=fx.of_event(event),
                 chf=[(-ln.net_chf, -ln.tax_chf) for ln in original])


# ---------------------------------------------------------------------------
# Die Rückzahlung (E5a, Z1–Z3)
# ---------------------------------------------------------------------------

def online_left(db: Session, voucher: Optional[Voucher]) -> Decimal:
    """Was online mit Karte kam und noch nicht erstattet ist – Zahlungen ``online`` minus Rückzahlungen
    ``online`` (beides bucht nur der Zahlungsdienst). Den Teil erstattet der Dienst (Z2)."""
    every = events_of(db, voucher)
    undone = undone_ids(every)                        # eine gescheiterte Erstattung (``refund_came_back``)
    events = [e for e in every if e.method == money.ONLINE and e.kind in (money.PAYMENT, money.REFUND) and e.id not in undone]
    lines = _lines_by_event(db, events)
    return sum((_gross(lines[e.id]) * (1 if e.kind == money.PAYMENT else -1) for e in events), Decimal(0))


def refund_problem(db: Session, voucher: Voucher, amount: Decimal) -> Optional[str]:
    """►► **Warum diese Rückzahlung von Hand nicht geht** – oder ``None`` (Z1, Z2): grösser als 0, nur bei
    «überzahlt», höchstens was eingegangen ist, ohne den Teil, den der Zahlungsdienst erstattet
    (``money.refund_problem``). ◄◄"""
    return money.refund_problem(balance_of(db, voucher), amount, voucher.currency,
                                online=online_left(db, voucher))


def assert_refund(db: Session, voucher: Voucher, amount: Decimal) -> None:
    """Dieselbe Regel als Tor – 409 ``refund`` am Feld ``amount``."""
    why = refund_problem(db, voucher, amount)
    if why:
        raise Conflict(why, code="refund", field="amount")


# ---------------------------------------------------------------------------
# «Mit Karte erstatten» (E5 Runde 2, E2) – ausgelöst im ERP, gebucht nur durch den Webhook
# ---------------------------------------------------------------------------

#: ►► **Die Ereignisse einer im ERP ausgelösten Erstattung** (``stripe_pay.card_refund``) – alle drei in eigener,
#: sofort gespeicherter Sitzung (sie gelten, auch wenn die Anfrage danach zurückrollt): ``requested`` **vor** dem
#: Aufruf des Dienstes (Schlüssel, Zahlung, Betrag – ab da zählt der Betrag gegen die Obergrenze), ``sent`` mit
#: der Kennung der Erstattung ``re_…``, ``failed``, wenn der Dienst abweist oder sie später scheitert (dann
#: wartet sie nicht mehr). Gebucht wird sie erst, wenn der Dienst sie meldet (Referenz = ``re_…``). ◄◄
REFUND_REQUESTED = "money.refund_requested"
REFUND_SENT = "money.refund_sent"
REFUND_FAILED = "money.refund_failed"
#: Der Schlüssel eines Dialogs «Mit Karte erstatten» (vom Browser beim Öffnen gewählt).
KEY_PATTERN = r"^[A-Za-z0-9-]{8,64}$"

_REQUESTED_SQL = text(
    "SELECT payload FROM log WHERE event = :name AND object_id = :place ORDER BY id")


def _logged(db: Session, name: str, place: int, voucher: Voucher) -> list[dict[str, Any]]:
    return [r[0] for r in db.execute(_REQUESTED_SQL, {"name": name, "place": place})
            if r[0] and str(r[0].get("voucher")) == str(voucher.id)]


def requested_refunds(db: Session, voucher: Optional[Voucher], *, waiting: bool = True) -> list[dict[str, Any]]:
    """►► **Die ausgelösten Erstattungen eines Belegs** (``money.refund_requested``, je mit ``refund`` aus
    ``money.refund_sent``, sobald der Dienst sie angenommen hat) – mit ``waiting`` nur die, die noch **nicht
    gebucht** sind (keine Rückzahlung ``online`` mit ihrer Kennung) und nicht gescheitert (``money.refund_failed``
    zu ihrem Schlüssel bzw. ihrer Kennung). EINE Lesart für Obergrenze und Anzeige «ausgelöst, wird gebucht». ◄◄"""
    if voucher is None:
        return []
    place = place_of(db, voucher)
    asked = _logged(db, REFUND_REQUESTED, place, voucher)
    if not asked:
        return []
    sent = {str(r.get("key")): str(r.get("refund") or "") for r in _logged(db, REFUND_SENT, place, voucher)}
    rows = [{**r, "refund": r.get("refund") or sent.get(str(r.get("key"))) or None} for r in asked]
    if not waiting:
        return rows
    ids = [str(r["refund"]) for r in rows if r["refund"]]
    booked = {e.reference for e in db.query(MoneyEvent.reference).filter(
        MoneyEvent.company_object_id == voucher.company_object_id, MoneyEvent.kind == money.REFUND,
        MoneyEvent.method == money.ONLINE, MoneyEvent.reference.in_(ids))} if ids else set()
    failed = _logged(db, REFUND_FAILED, place, voucher)
    gone = {str(r.get("key")) for r in failed if r.get("key")} | {
        f"re:{r.get('refund')}" for r in failed if r.get("refund")}
    return [r for r in rows if r["refund"] not in booked and str(r.get("key")) not in gone
            and f"re:{r['refund']}" not in gone]


def _waiting_sum(rows: list[dict[str, Any]], payment: Optional[int] = None) -> Decimal:
    return sum((Decimal(str(r.get("amount") or 0)) for r in rows
                if payment is None or str(r.get("payment")) == str(payment)), Decimal(0))


def card_refunded(db: Session, voucher: Optional[Voucher]) -> dict[int, Decimal]:
    """►► **Was je Kartenzahlung schon erstattet und gebucht ist** – die Rückzahlungen ``online``, deren Buchung
    (Ereignis ``money.refund``) die Zahlung nennt (der Webhook kennt sie über die Kennung ``payment_intent``). ◄◄"""
    if voucher is None:
        return {}
    every = events_of(db, voucher)
    undone = undone_ids(every)
    events = [e for e in every if e.kind == money.REFUND and e.method == money.ONLINE and e.id not in undone]
    if not events:
        return {}
    of = {str(r.get("journal_no")): r.get("payment") for r in _logged_any(db, f"money.{money.REFUND}",
                                                                          place_of(db, voucher))}
    lines = _lines_by_event(db, events)
    out: dict[int, Decimal] = {}
    for e in events:
        payment = of.get(str(e.journal_no))
        if payment is not None:
            out[int(payment)] = out.get(int(payment), Decimal(0)) + _gross(lines[e.id])
    return out


def _logged_any(db: Session, name: str, place: int) -> list[dict[str, Any]]:
    return [r[0] for r in db.execute(_REQUESTED_SQL, {"name": name, "place": place}) if r[0]]


def card_refundable(db: Session, voucher: Optional[Voucher]) -> Decimal:
    """►►► **Was sich mit Karte erstatten lässt** (E2) – die Obergrenze wie bei jeder Rückzahlung: höchstens das
    Zurückzahlbare (``money.refundable``) und was online kam und nicht erstattet ist (``online_left``), **abzüglich
    der ausgelösten, noch nicht gebuchten Erstattungen** – ein zweiter Dialog erstattet nie dasselbe Geld. ◄◄◄"""
    if voucher is None:
        return Decimal(0)
    b = balance_of(db, voucher)
    whole = min(max(online_left(db, voucher), Decimal(0)), money.refundable(b))
    return max(Decimal(0), whole - _waiting_sum(requested_refunds(db, voucher)))


def card_left(db: Session, voucher: Voucher, payment: MoneyEvent) -> Decimal:
    """►►► **Was sich von DIESER Kartenzahlung noch erstatten lässt** – bezahlt minus ihre gebuchten
    Rückzahlungen online (``card_refunded``) minus ihre ausgelösten, wartenden, und nie mehr als der ganze Beleg
    (``card_refundable``). EINE Zahl für Obergrenze, Knopf und vorbelegten Betrag. ◄◄◄"""
    paid = _gross(_lines_by_event(db, [payment])[payment.id])
    own = (paid - card_refunded(db, voucher).get(payment.id, Decimal(0))
           - _waiting_sum(requested_refunds(db, voucher), payment.id))
    return max(Decimal(0), min(card_refundable(db, voucher), own))


def card_payment(db: Session, voucher: Voucher, payment: int) -> MoneyEvent:
    """Die Kartenzahlung, die erstattet wird – eine Zahlung ``online`` dieses Belegs, nicht gegengebucht."""
    event = db.get(MoneyEvent, payment)
    if (event is None or event.voucher_id != voucher.id or event.kind != money.PAYMENT
            or event.method != money.ONLINE or not event.reference):
        raise Invalid(f"Das Geldereignis {payment} ist keine Kartenzahlung dieses Auftrags.", field="payment")
    return event


def card_refund_problem(db: Session, voucher: Voucher, payment: MoneyEvent, amount: Decimal
                        ) -> Optional[str]:
    """►► **Warum diese Erstattung mit Karte nicht geht** – oder ``None``: grösser als 0, in der Genauigkeit der
    Währung, höchstens ``card_left`` dieser Zahlung (und damit ``card_refundable`` des Belegs). ◄◄"""
    code = voucher.currency
    if amount <= 0:
        return money.REFUND_POSITIVE
    if amount != cur.round_to(amount, code):
        return f"«{amount}» hat mehr Nachkommastellen, als {code} kennt."
    if card_refundable(db, voucher) <= money.TOLERANCE:
        if not balance_of(db, voucher).overpaid:
            return ("Erstattet wird nur, was zu viel bezahlt ist – zuerst eine Gutschrift bzw. den Storno "
                    "stellen.")
        return ("Mit Karte ist nichts mehr zu erstatten – ausgelöste Erstattungen werden gebucht, sobald der "
                "Zahlungsdienst sie meldet.")
    cap = card_left(db, voucher, payment)
    if amount > cap:
        return f"Mit Karte erstattet wird von dieser Zahlung höchstens {code} {cur.shown(cap, code)}."
    return None


def assert_card_refund(db: Session, voucher: Voucher, payment: MoneyEvent, amount: Decimal) -> None:
    """Dieselbe Regel als Tor – 409 ``refund`` am Feld ``amount``."""
    why = card_refund_problem(db, voucher, payment, amount)
    if why:
        raise Conflict(why, code="refund", field="amount")


def last_payer(db: Session, voucher: Optional[Voucher]) -> Optional[int]:
    """Wer zuletzt bezahlt hat (nicht gegengebucht) – der vorbelegte Empfänger einer Rückzahlung (R67)."""
    events = events_of(db, voucher)
    undone = {e.reverses_id for e in events if e.reverses_id}
    paid = [e for e in events if e.kind == money.PAYMENT and e.id not in undone]
    if not paid:
        return voucher.party_object_id if voucher is not None else None
    return paid[-1].payer_object_id or voucher.party_object_id


def _refund_rows(db: Session, voucher: Voucher, events: list[MoneyEvent], amount: Decimal,
                 day: date) -> list[dict[str, str]]:
    """Die Rückzahlung je Satz – verteilt wie die Überzahlung (der Rest je Code, ``_settle_rows``); ohne
    Rechnung (Storno nach einer Vorauszahlung) wie die Zahlungen."""
    lines = _lines_by_event(db, events)
    if _invoice_weights(events, lines)[0]:
        return _settle_rows(db, voucher, events, amount, -1, day)
    weights: dict[str, Decimal] = {}
    rates: dict[str, Decimal] = {}
    for e in events:
        if e.kind == money.PAYMENT:
            for ln in lines[e.id]:
                weights[ln.tax_code] = weights.get(ln.tax_code, Decimal(0)) + ln.net + ln.tax
                rates[ln.tax_code] = ln.rate
    return money.allocate(amount, {c: w for c, w in weights.items() if w > 0}, voucher.currency, day,
                          rates)


def refund(db: Session, actor: Optional[UserProfile], voucher: Voucher, *, day: date, amount: Decimal,
           method: str, payee: Optional[int] = None, reference: Optional[str] = None,
           source: str = HAND, card: Optional[int] = None, chf: Optional[Decimal] = None) -> MoneyEvent:
    """►►► **«Rückzahlung erfassen»** (Z1) – Geld geht an die Partei zurück: nur bei «überzahlt», Betrag
    höchstens die Überzahlung, Weg ohne ``online`` (eine Kartenzahlung erstattet der Zahlungsdienst; sein
    Webhook bucht sie mit ``source="stripe"`` – das Geld ist dann schon draussen, gebucht wird es immer),
    Empfänger vorbelegt der Zahler der letzten Zahlung (R67). Je Satz verteilt wie die Überzahlung;
    gegenbuchbar wie eine Zahlung. Geprüft unter der Sperre des Journals. ◄◄◄

    **Vor jeder Rechnung** (E5 Runde 2, A2) korrigiert sie eine Vorauszahlung mit Quittung: je Quittung
    (die jüngste zuerst, keine über ihren Rest) eine Rückzahlung mit ``credits_id`` = die Zahlung und dem
    Papier «Gutschrift zur Quittung <Nr> vom <Datum>» (Netto und Steuer je Satz wie die Quittung); diese
    wird nicht gegengebucht. Nach einer Gutschrift oder einer doppelten Zahlung bleibt sie ohne Papier.
    Zurück kommt die erste gebuchte Rückzahlung. ``card`` (nur vom Zahlungsdienst): die Kartenzahlung, die
    erstattet ist – sie steht im Ereignis (``card_refunded``). In Fremdwährung ``chf`` wie bei der Zahlung
    (``chf_problem``): mehrere Ereignisse teilen ihn nach ihren Beträgen, das letzte nimmt den Rest (``_chf_share``)."""
    _may(actor, source)
    _voucher_ok(voucher)
    if voucher.direction == money.OUT and source != BANK_FILE:
        raise Invalid("Was ein Lieferant zurückgibt, ist zuerst seine Gutschrift (eine Lieferantenrechnung mit Minus) – kommt das "
                      "Geld, erklärt man seine Bankzeile unter «Bank».", field="amount")
    assert_method(method, source)
    assert_out_payment(db, voucher, method)
    amount = _amount(amount, voucher.currency, zero=money.REFUND_POSITIVE)
    day = _day(day)
    assert_chf(db, voucher, method, source, chf, amount=amount, day=day)
    share = _chf_share(amount, chf)
    reference = _reference(reference)
    who = _payer(db, voucher, payee if payee is not None else last_payer(db, voucher), field="payee")
    locks.xact(db, locks.JOURNAL, voucher.company_object_id)      # Saldo und Buchung in einem Zug
    if source != STRIPE:
        assert_refund(db, voucher, amount)
    events = events_of(db, voucher)
    first: Optional[MoneyEvent] = None
    if not _invoiced(db, voucher):
        first, amount = _refund_receipts(db, actor, voucher, day=day, amount=amount, method=method, who=who,
                                         reference=reference, share=share)
        if amount <= 0 and first is not None:
            return first
        events = events_of(db, voucher)
    try:
        rows = _refund_rows(db, voucher, events, amount, day)
    except ValueError:
        if first is not None:
            return first
        raise Invalid(f"Am Auftrag {objects.obj_nr(place_of(db, voucher))} ist kein Geld eingegangen – "
                      f"zurückbezahlt wird nur, was da ist.", field="amount") from None
    event = _book(db, actor, voucher, kind=money.REFUND, day=day, rows=rows, method=method,
                  payer=who, reference=reference if first is None else None,
                  card=card if source == STRIPE else None,
                  rate=pay_rate(db, voucher, method=method, day=day, amount=amount,
                                chf=share(amount, last=True)))
    return first or event


def _refund_receipts(db: Session, actor: Optional[UserProfile], voucher: Voucher, *, day: date, amount: Decimal,
                     method: str, who: int, reference: Optional[str], share: Callable[..., Optional[Decimal]]
                     ) -> tuple[Optional[MoneyEvent], Decimal]:
    """►► A2: vor jeder Rechnung korrigiert die Rückzahlung eine Quittung – je Quittung ihr Papier; zurück kommen das
    erste Ereignis und was danach übrig ist. **Trug die Quittung Steuer, gilt ihr Kurs** (``money.official_rate``;
    MWST-Info 07 Ziff. 1.3.2.2), der Rest auch in Franken (``_receipt_francs``); was die Bank belastete, steht im
    Ereignis. Ohne Steuer der Kurs der Rückzahlung (``pay_rate``). ◄◄"""
    first: Optional[MoneyEvent] = None
    for receipt, rows in _receipt_portions(db, voucher, amount, day):
        portion = sum((Decimal(r["net"]) + Decimal(r["tax"]) for r in rows), Decimal(0))
        bank = share(portion, last=portion >= amount)
        official = receipt.rate is not None and money.official_rate(rows, prepaid=True)
        rate = (fx.of_event(receipt) if official
                else pay_rate(db, voucher, method=method, day=day, amount=portion, chf=bank))
        chf = _receipt_francs(db, receipt, rows, rate) if official else fx.chf_lines(rate, rows)
        event = _book(db, actor, voucher, kind=money.REFUND, day=day, rows=rows, method=method,
                      payer=who, reference=reference if first is None else None, credits_id=receipt.id,
                      paper=lambda r=receipt, rr=rows, f=rate, c=chf: _receipt_credit(
                          db, actor, voucher, r, day=day, method=method, rows=rr, rate=f, chf=c),
                      rate=rate, chf=chf, bank_chf=bank if official else None)
        first = first or event
        amount -= portion
    return first, amount


def _receipt_francs(db: Session, receipt: MoneyEvent, rows: list[dict[str, str]],
                    rate: Optional[fx.Fx]) -> list[tuple[Decimal, Decimal]]:
    """Die Franken je Zeile einer Rückzahlung zum Kurs ihrer Quittung; wer den Rest eines Codes nimmt, nimmt ihn auch
    in Franken (``money.rest_chf``) – ausser eine frühere Rückzahlung rechnete noch zu einem anderen Kurs."""
    base = fx.chf_lines(rate, rows)
    back = db.query(MoneyEvent).filter(MoneyEvent.credits_id == receipt.id, MoneyEvent.kind == money.REFUND).all()
    if any(b.rate != receipt.rate for b in back):
        return base
    left: dict[str, tuple[Decimal, ...]] = {}
    for event_id, lines in _lines_by_event(db, [receipt, *back]).items():
        sign = 1 if event_id == receipt.id else -1
        for ln in lines:
            left[ln.tax_code] = tuple(a + sign * b for a, b in zip(
                left.get(ln.tax_code, (Decimal(0),) * 4), (ln.net, ln.tax, ln.net_chf, ln.tax_chf)))
    return money.rest_chf(rows, base, left)


def _chf_share(total: Decimal, chf: Optional[Decimal]) -> Callable[..., Optional[Decimal]]:
    """Den Franken-Betrag einer Rückzahlung auf ihre Ereignisse teilen: je Teil nach dem Kurs des Ganzen
    (``money.to_chf``), das letzte bekommt, was übrig ist – Σ = ``chf`` genau. Ohne Betrag ``None``."""
    if chf is None:
        return lambda part, last=False: None
    rate = money.bank_rate(chf, total)
    used = [Decimal(0)]

    def share(part: Decimal, last: bool = False) -> Decimal:
        value = chf - used[0] if last else money.to_chf(part, rate)
        used[0] += value
        return value
    return share


def receipt_left(db: Session, voucher: Optional[Voucher]) -> list[tuple[MoneyEvent, dict[str, dict[str, Decimal]]]]:
    """►► **Was von jeder Quittung noch steht** (A2) – je Vorauszahlung mit Papier, nicht gegengebucht,
    älteste zuerst: je Steuercode ``{rate, net, tax}`` minus jede Rückzahlung, die auf sie zeigt
    (``credits_id``). Eine Quittung ohne Rest steht nicht da. EINE Lesart für Rückzahlung und
    Anrechnung (``receipts``). ◄◄"""
    events = events_of(db, voucher)
    undone = {e.reverses_id for e in events if e.reverses_id}
    paid = [e for e in events if e.kind == money.PAYMENT and e.document_id and e.id not in undone]
    back = [e for e in events if e.kind == money.REFUND and e.credits_id and e.id not in undone]
    lines = _lines_by_event(db, paid + back)
    out = []
    for e in paid:
        rows = {ln.tax_code: {"rate": ln.rate, "net": ln.net, "tax": ln.tax} for ln in lines[e.id]}
        for r in back:
            if r.credits_id != e.id:
                continue
            for ln in lines[r.id]:
                row = rows.setdefault(ln.tax_code, {"rate": ln.rate, "net": Decimal(0), "tax": Decimal(0)})
                row["net"] -= ln.net
                row["tax"] -= ln.tax
        rows = {c: r for c, r in rows.items() if r["net"] + r["tax"] > 0}
        if rows:
            out.append((e, rows))
    return out


def _receipt_portions(db: Session, voucher: Voucher, amount: Decimal, day: date
                      ) -> list[tuple[MoneyEvent, list[dict[str, str]]]]:
    """Die Rückzahlung auf die Quittungen verteilt – die jüngste zuerst, keine über ihren Rest; je
    Quittung die Zeilen je Satz (ihr ganzer Rest genau, ein Teil verteilt nach ihren Beträgen, ihr Satz)."""
    code = voucher.currency
    out = []
    for receipt, left in reversed(receipt_left(db, voucher)):
        if amount <= 0:
            break
        whole = sum((r["net"] + r["tax"] for r in left.values()), Decimal(0))
        if amount >= whole:
            rows = [{"code": c, "rate": f"{r['rate']:.2f}", "net": cur.money(r["net"], code),
                     "tax": cur.money(r["tax"], code), "gross": cur.money(r["net"] + r["tax"], code),
                     "word": money.CODES[c].word if c in money.CODES else c,
                     "note": money.CODES[c].note if c in money.CODES else None} for c, r in left.items()]
            portion = whole
        else:
            rows = money.allocate(amount, {c: r["net"] + r["tax"] for c, r in left.items()}, code, day,
                                  {c: r["rate"] for c, r in left.items()})
            portion = amount
        out.append((receipt, sorted(rows, key=lambda r: -Decimal(r["rate"]))))
        amount -= portion
    return out


def _refund_tasks(db: Session) -> list[tasks.Task]:
    """Aufgabe «Zu viel bezahlt klären» (``money-refund:<Beleg>``) – am Auftrag, «Büro», Datum = Tag der jüngsten
    Gutschrift (sonst des jüngsten Ereignisses): überzahlt, und das Geld ist noch da. Lässt sich alles behalten (Z3:
    doppelt bezahlt), erst nach der Schlussrechnung oder einer Ausbuchung – vorher ist das Zuviel eine Vorauszahlung
    an die nächste Rechnung. Sie endet mit der Rückzahlung oder mit «Überzahlung behalten». Eine Abfrage findet die
    wenigen überzahlten Belege, den Saldo sagt ``balance_of`` wie im Abschnitt."""
    out = []
    rows = db.execute(text(_REFUND_SQL), {"tolerance": money.TOLERANCE}).mappings().all()
    vouchers = {v.id: v for v in db.query(Voucher).filter(Voucher.id.in_([r["voucher"] for r in rows]))} if rows else {}
    reading.expect("voucher", vouchers)               # ihre Ereignisse und Zeilen liest der Durchgang zusammen
    for r in rows:
        voucher = vouchers[r["voucher"]]
        if not r["cancelled"] and not _invoiced(db, voucher):
            continue                                  # vor der Rechnung ist eine Vorauszahlung kein Zuviel
        b = balance_of(db, voucher)
        there = money.refundable(b)
        early = not r["final"] and b.written_off <= money.TOLERANCE
        if early:
            there -= money.keepable(b, cancelled=r["cancelled"])
        if there <= money.TOLERANCE:
            continue
        out.append(tasks.Task(key=f"money-refund:{r['voucher']}", object_id=r["order_nr"], part=PART,
                              competence=comp.BUERO, since=tasks.start_of(r["credited_on"] or r["last_day"])))
    return out


# ---------------------------------------------------------------------------
# Die Quittung (R65) – das Papier einer Vorauszahlung
# ---------------------------------------------------------------------------

def receipt_for(db: Session, voucher: Voucher) -> tuple[str, Optional[str]]:
    """►► **Die Pflichtzeile «Für» der Quittung** (G, ``mwst-ort-und-codes.md`` §4; MWSTG 26: die Leistung) –
    «<erste Position> und n weitere Positionen gemäss Offerte <Nr> vom <Datum>» und die Offertnummer
    (angenommen, sonst die jüngste; ohne Offerte keine). **Der Titel des Auftrags steht nie darauf** – er ist
    intern (Entscheid B3); beschrieben wird die Leistung mit den Positionen, die die Offerte trägt (nach der
    Zusage ändert sich keine). ◄◄"""
    from . import offers
    rows = beleg.lines_of(db, voucher)
    what = rows[0].text.strip() if rows else ""
    more = len(rows) - 1
    if more == 1:
        what = say("{what} und 1 weitere Position", what=what)
    elif more > 1:
        what = say("{what} und {more} weitere Positionen", what=what, more=more)
    if not what:
        what = say("Auftrag {number}", number=objects.obj_nr(place_of(db, voucher)))
    yes = offers.acceptance_of(db, voucher)
    offer = db.get(Offer, yes.offer_id) if yes is not None else offers.current(db, voucher)
    if offer is None:
        return what, None
    nr = offers.number_of(db, offer.id)
    return say("{what} gemäss Offerte {number} vom {day}", what=what, number=nr, day=clock.day(offer.created_at)), nr


def shows_tax(day: date) -> bool:
    """Weist eine Quittung vom ``day`` die MWST aus? Vor der Steuerpflicht nie (MWSTG 27) – gebucht ist sie dann in der ersten
    Periode mit Steuer (``periods.booking_period``), ausgewiesen auf der Rechnung."""
    return day >= vat_return.LIABLE_FROM


def _receipt(db: Session, actor: Optional[UserProfile], voucher: Voucher, *, day: date,
             method: str, payer: int, rows: list[dict[str, str]], rate: Optional[fx.Fx] = None) -> Document:
    """►► **Die Quittung** – Objektnummer ziehen, das A4-Papier aus derselben Vorlage (Beträge je Satz,
    die Steuer darin ausgewiesen, «Erhalten am»), als Dokument am Auftrag (Feld ``money.receipt``,
    je Quittung ein Teil ``money:receipt-<Nummer>`` – es kann mehrere geben)
    und an der Partei; eingefroren wie die Rechnung (``documents.FROZEN``). ◄◄"""
    order_nr = place_of(db, voucher)
    bill = beleg.billing_of(db, voucher)
    nr = objects.next_object_id(db, "document")
    number = objects.obj_nr(nr)
    code = voucher.currency
    gross = sum((Decimal(r["gross"]) for r in rows), Decimal(0))
    with tongue.speaking(voucher.language):
        html = _receipt_paper(db, voucher, number, bill, day=day, method=method, payer=payer, rows=rows, rate=rate)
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


def _receipt_paper(db: Session, voucher: Voucher, number: str, bill: dict[str, Any], *, day: date, method: str,
                   payer: int, rows: list[dict[str, str]], rate: Optional[fx.Fx]) -> str:
    """Das Papier der Quittung – in der Sprache des Belegs."""
    from . import invoices
    order_nr = place_of(db, voucher)
    company = sites.require_own(db, voucher.company_object_id)
    code = voucher.currency
    gross = sum((Decimal(r["gross"]) for r in rows), Decimal(0))
    for_line, offer = receipt_for(db, voucher)
    facts = [(say("Für"), for_line), (say("Erhalten am"), clock.day(day)), (say("Weg"), say(money.METHODS[method]))]
    # Der rote Faden: der Auftrag, die Offerte (angenommen, sonst die jüngste) und die jüngste Rechnung.
    refs = [(say("Auftrag"), objects.obj_nr(order_nr))]
    if offer is not None:
        refs.append((say("Offerte"), offer))
    billed = beleg.billed(db, voucher)
    if billed:
        last = invoices.issued_out(db, billed[-1])
        if last["number"]:
            refs.append((say(last["word"]), last["number"]))
    if payer != voucher.party_object_id:
        named = record_labels.labels(db, [payer]).get(payer)
        facts.append((say("Bezahlt von"), named.name if named else objects.obj_nr(payer)))
    # Ausfuhr, Lieferung im Ausland, Reverse Charge: keine Steuer – nur der Pflichtsatz (G).
    taxed = [r for r in rows if Decimal(r["rate"]) != 0]
    shows = shows_tax(day)
    sums = [(say("darin MWST {word} {rate} % auf {net}", word=say(r["word"]), rate=f"{Decimal(r['rate']):.1f}",
                 net=cur.shown(Decimal(r["net"]), code)), cur.shown(Decimal(r["tax"]), code)) for r in taxed if shows]
    notes = invoices.law_notes(rows)
    if taxed and not shows:
        notes.append(say("Diese Quittung weist keine MWST aus. Die MWST steht auf der Rechnung."))
    notes += invoices.place_notes(rows, bill, voucher) + invoices.rate_notes(voucher, rate, rows)
    return a4.render(a4.Doc(
        word=say(RECEIPT_ART), number=number, day=clock.day(day), refs=refs, facts=facts,
        to=beleg.addressee(bill),
        letter="<p>" + say("Wir bestätigen, am {day} {amount} als Vorauszahlung für den Auftrag {order} erhalten zu haben. "
                           "Herzlichen Dank.", day=beleg.written(day), amount=f"{code} {cur.shown(gross, code)}",
                           order=objects.obj_nr(order_nr)) + "</p>",
        currency=code, sums=sums, notes=notes, total=cur.shown(gross, code),
        total_label=say("Erhalten"), sender=invoices.sender_of(company)))


#: Das Papier einer Rückzahlung vor der Rechnung (A2) – die Gutschrift zur Quittung, im Feld der Gutschrift.
RECEIPT_CREDIT_ART = "Gutschrift"
RECEIPT_CREDIT_FIELD = "money.credit"


def _receipt_credit(db: Session, actor: Optional[UserProfile], voucher: Voucher, receipt: MoneyEvent, *,
                    day: date, method: str, rows: list[dict[str, str]], rate: Optional[fx.Fx] = None,
                    chf: Optional[list[tuple[Decimal, Decimal]]] = None) -> Document:
    """►► **«Gutschrift zur Quittung <Nr> vom <Datum>»** (A2) – das Papier einer Rückzahlung, die eine
    Vorauszahlung mit Quittung korrigiert: Netto und Steuer je Satz (anteilig wie die Quittung), Faden
    «Auftrag | Quittung», Dokument am Auftrag (Feld ``money.credit``, Teil ``money:credit-<Nr>``) und an
    der Partei; eingefroren wie jede Gutschrift. ◄◄"""
    order_nr = place_of(db, voucher)
    bill = beleg.billing_of(db, voucher)
    paper_of = db.get(Document, receipt.document_id)
    receipt_nr = objects.obj_nr(paper_of.object_id) if paper_of is not None else ""
    nr = objects.next_object_id(db, "document")
    number = objects.obj_nr(nr)
    code = voucher.currency
    gross = sum((Decimal(r["net"]) + Decimal(r["tax"]) for r in rows), Decimal(0))
    with tongue.speaking(voucher.language):
        html = _receipt_credit_paper(db, voucher, number, bill, receipt, receipt_nr, day=day, method=method, rows=rows,
                                     rate=rate, chf=chf)
    doc, _ = documents.file(
        db, raw=html.encode("utf-8"), filename=f"Gutschrift-{number}.html", mime="text/html",
        art=RECEIPT_CREDIT_ART,
        name=f"{RECEIPT_CREDIT_ART} {number} {bill.get('name') or objects.obj_nr(voucher.party_object_id)}",
        source="payment", actor=actor, object_id=nr,
        refs=[documents.RefIn(object_id=order_nr, field=RECEIPT_CREDIT_FIELD, part=f"money:credit-{number}"),
              documents.RefIn(object_id=voucher.party_object_id)],
        facts={"Gutschrift": number, "Quittung": receipt_nr, "Auftrag": objects.obj_nr(order_nr),
               "Zurückbezahlt am": clock.day(day), "Total": f"{code} {cur.shown(gross, code)}"})
    return doc


def _receipt_credit_paper(db: Session, voucher: Voucher, number: str, bill: dict[str, Any], receipt: MoneyEvent,
                          receipt_nr: str, *, day: date, method: str, rows: list[dict[str, str]],
                          rate: Optional[fx.Fx], chf: Optional[list[tuple[Decimal, Decimal]]]) -> str:
    """Das Papier der Gutschrift zur Quittung – in der Sprache des Belegs."""
    from . import invoices
    order_nr = place_of(db, voucher)
    company = sites.require_own(db, voucher.company_object_id)
    code = voucher.currency
    net = sum((Decimal(r["net"]) for r in rows), Decimal(0))
    gross = sum((Decimal(r["net"]) + Decimal(r["tax"]) for r in rows), Decimal(0))
    # Wie die Quittung (G): ein Code ohne Steuer (Ausfuhr, Lieferung im Ausland …) trägt nur seinen Pflichtsatz.
    taxed = [r for r in rows if Decimal(r["rate"]) != 0] if shows_tax(receipt.doc_date) else []
    sums = [(say("Netto"), cur.shown(net, code)), *(invoices.tax_line(r, code) for r in taxed)] if taxed else []
    notes = invoices.law_notes(rows)
    notes += invoices.rate_notes(voucher, rate, rows, chf)
    lines = [a4.Line(qty="", name=say("Rückzahlung zu Satz {word}", word=say(r["word"]))
                     + (f" {Decimal(r['rate']):.1f} %" if Decimal(r["rate"]) != 0 else ""), sub="",
                     price="", amount=cur.shown(Decimal(r["net"]), code)) for r in rows]
    facts = [(say("Quittung vom"), clock.day(receipt.doc_date)), (say("Zurückbezahlt am"), clock.day(day)),
             (say("Weg"), say(money.METHODS[method]))]
    return a4.render(a4.Doc(
        word=say(RECEIPT_CREDIT_ART), number=number, day=clock.day(day),
        refs=[(say("Auftrag"), objects.obj_nr(order_nr)), (say(RECEIPT_ART), receipt_nr)], facts=facts,
        to=beleg.addressee(bill), lead=receipt_credit_lead(receipt_nr, receipt.doc_date),
        lines=lines, currency=code, sums=sums, notes=notes, total=cur.shown(gross, code),
        total_label=say("Gutschrift total"), sender=invoices.sender_of(company)))


def receipt_credit_lead(receipt_nr: str, day: date) -> str:
    """Die erste Zeile des Papiers: «Gutschrift zur Quittung <Nr> vom <Datum>»."""
    return say("Gutschrift zur Quittung {number} vom {day}", number=receipt_nr, day=beleg.written(day))


def receipts(db: Session, voucher: Optional[Voucher]) -> list[dict[str, Any]]:
    """Die Vorauszahlungen eines Belegs mit Quittung, die nicht gegengebucht sind, älteste zuerst:
    Nummer, Tag, Brutto, Zeilen je Satz – **ohne was eine Gutschrift zur Quittung zurückgab**
    (``receipt_left``, A2). Welche Rechnung welche anrechnet, sagt ``invoices.credited`` (der Reihe
    nach, nie doppelt)."""
    found = receipt_left(db, voucher)
    if not found:
        return []
    papers = {d.id: d.object_id for d in db.query(Document).filter(
        Document.id.in_([e.document_id for e, _ in found]))}
    return [{"number": objects.obj_nr(papers[e.document_id]), "day": e.doc_date,
             "gross": sum((r["net"] + r["tax"] for r in rows.values()), Decimal(0)),
             "rows": [{"code": c, "rate": r["rate"], "word": money.CODES[c].word
                       if c in money.CODES else c, "tax": r["tax"], "gross": r["net"] + r["tax"]}
                      for c, r in sorted(rows.items(), key=lambda x: -x[1]["rate"])]}
            for e, rows in found]


# ---------------------------------------------------------------------------
# Der Beleg zu einer Rechnungsnummer (Bankdatei)
# ---------------------------------------------------------------------------

def invoice_number_of(value: str) -> Optional[int]:
    """Die Rechnungsnummer (Objektnummer des Papiers) aus dem, was die Bank zurückgibt: die Nummer
    selbst, die Creditor Reference ``RF…`` (geprüft) oder eine QR-Referenz (27 Ziffern, geprüft – die
    neun Stellen vor der Prüfziffer). Sonst ``None``."""
    raw = "".join(c for c in (value or "") if c.isalnum()).upper()
    if raw.startswith("RF"):
        body = raw[4:]
        if not body or qrbill.reference(body) != raw:
            return None
    elif pay_reference.is_qrr(raw):
        if not pay_reference.qrr_ok(raw):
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

#: Öffentlich für die Ausgaben (``services/expenses``) – derselbe Saldo in SQL.
SIGN_SQL = _SIGN_SQL

_KINDS_SQL = ", ".join(f"'{k}'" for k in money.INVOICE_KINDS)

#: ►►► **Offen und fällig je Beleg – die EINE Abfrage** (offene Posten, Aufgabe «fällig», «Zahlbar bis»
#: im Abschnitt). ◄◄◄ Der Saldo aus allen Ereignissen (``money.balance`` in SQL); bezahlt ist
#: ``gestellt − offen``, angerechnet **der Reihe nach, älteste Rechnung zuerst**: fällig ist die erste
#: Rechnung, deren Summe bis zu ihr mehr als das Bezahlte (+ Toleranz) ist – ihre Nummer, ihr Datum,
#: ihr «Zahlbar bis».
_OPEN_SQL = f"""
SELECT * FROM (
  SELECT b.voucher, b.company, b.party, b.order_nr, b.currency, d.object_id AS invoice, inv.doc_date,
         inv.doc_date + b.due_days AS due, b.open
    FROM (
      SELECT v.id AS voucher, v.company_object_id AS company, v.party_object_id AS party,
             v.due_days, v.currency, ord.object_id AS order_nr,
             sum(({_SIGN_SQL}) * coalesce(l.net + l.tax, 0)) AS open,
             sum(CASE WHEN e.kind IN ({_KINDS_SQL}) THEN coalesce(l.net + l.tax, 0)
                      WHEN e.kind = '{money.CREDIT}' THEN -coalesce(l.net + l.tax, 0) ELSE 0 END)
               AS claimed
        FROM vouchers v
        JOIN money_events e ON e.voucher_id = v.id
        LEFT JOIN money_events o ON o.id = e.reverses_id
        LEFT JOIN money_lines l ON l.money_event_id = e.id
        LEFT JOIN orders ord ON ord.id = v.order_id
       WHERE v.direction = '{money.IN}'
         AND (CAST(:company AS bigint) IS NULL OR v.company_object_id = :company)
         AND (CAST(:voucher AS bigint) IS NULL OR v.id = :voucher)
       GROUP BY v.id, ord.object_id
      HAVING sum(({_SIGN_SQL}) * coalesce(l.net + l.tax, 0)) > :tolerance
    ) b
    JOIN LATERAL (
      SELECT x.document_id, x.doc_date FROM (
        SELECT i.id, i.document_id, i.doc_date,
               sum(coalesce((SELECT sum(m.net + m.tax) FROM money_lines m WHERE m.money_event_id = i.id), 0)
                   - coalesce((SELECT sum(c.net + c.tax) FROM money_events g
                                 JOIN money_lines c ON c.money_event_id = g.id
                                WHERE g.credits_id = i.id AND g.kind = 'credit'), 0)) OVER (ORDER BY i.id) AS upto
          FROM money_events i
         WHERE i.voucher_id = b.voucher AND i.kind IN ({_KINDS_SQL})) x
       WHERE x.upto > b.claimed - b.open + :tolerance
       ORDER BY x.id LIMIT 1) inv ON true
    JOIN documents d ON d.id = inv.document_id
) t
WHERE (CAST(:due_before AS date) IS NULL OR t.due < :due_before)
  AND (CAST(:after_due AS date) IS NULL OR (t.due, t.voucher) > (:after_due, :after_id))
ORDER BY t.due, t.voucher
LIMIT :limit
"""

#: ►► **Welche Belege überzahlt sind** – für die Aufgabe «Zu viel bezahlt klären» (``_refund_tasks``), nur mit
#: Rechnung oder Storno (vorher ist eine Vorauszahlung kein Zuviel). ◄◄
_REFUND_SQL = f"""
SELECT v.id AS voucher, ord.object_id AS order_nr,
       EXISTS (SELECT 1 FROM cancellations c WHERE c.voucher_id = v.id) AS cancelled,
       bool_or(e.kind = '{money.INVOICE}') AS final,
       max(e.doc_date) FILTER (WHERE e.kind = '{money.CREDIT}') AS credited_on,
       max(e.doc_date) AS last_day
  FROM vouchers v
  JOIN money_events e ON e.voucher_id = v.id
  LEFT JOIN money_events o ON o.id = e.reverses_id
  LEFT JOIN money_lines l ON l.money_event_id = e.id
  JOIN orders ord ON ord.id = v.order_id
 WHERE v.direction = '{money.IN}'
 GROUP BY v.id, ord.object_id
HAVING sum(({_SIGN_SQL}) * coalesce(l.net + l.tax, 0)) < -:tolerance
   AND (bool_or(e.kind IN ({_KINDS_SQL}))
        OR EXISTS (SELECT 1 FROM cancellations c WHERE c.voucher_id = v.id))
"""


def _open_rows(db: Session, *, company: Optional[int] = None, voucher: Optional[int] = None,
               due_before: Optional[date] = None, after: Optional[tuple[date, int]] = None,
               limit: int = 100_000) -> list[Any]:
    return list(db.execute(text(_OPEN_SQL), {
        "company": company, "voucher": voucher, "tolerance": money.TOLERANCE, "due_before": due_before,
        "after_due": after[0] if after else None, "after_id": after[1] if after else 0,
        "limit": limit}).mappings())


def open_rows(db: Session, company: int) -> list[Any]:
    """Jeder offene Beleg des Verkaufs einer Gesellschaft (Buchhaltung 2b: welche Rechnung eine Bankzeile bezahlt)."""
    return _open_rows(db, company=company)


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
    offen: Rechnung Nr., Partei, Datum, fällig, offen in seiner Währung; die ältesten fälligen zuerst, in Seiten
    (``PAGE``; ``next`` ist die Stelle für die nächste Seite); die Summen je Währung über alle (E5b-1, W8 – nie
    gemischt). ◄◄"""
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
              "open": cur.money(r["open"], r["currency"]), "currency": r["currency"]} for r in page]
    last = page[-1] if len(rows) > PAGE else None
    sums: dict[str, list[Decimal]] = {}
    for r in _open_rows(db, company=company):
        found = sums.setdefault(r["currency"], [Decimal(0), Decimal(0)])
        found[0] += r["open"]
        found[1] += 1
    return {"company": company, "items": items,
            "sums": [{"currency": c, "open": cur.money(v[0], c), "count": int(v[1])}
                     for c, v in sorted(sums.items(), key=lambda x: (x[0] != money.HOME_CURRENCY, x[0]))],
            "next": f"{last['due'].isoformat()}_{last['voucher']}" if last else None}


tasks.source(lambda db, staff, now: _refund_tasks(db))


# ---------------------------------------------------------------------------
# Was der Abschnitt «Geld» zeigt
# ---------------------------------------------------------------------------

def papers_of(db: Session, events: list[MoneyEvent]) -> dict[int, int]:
    """Je Papier dieser Geldereignisse seine Nummer (``documents.id`` → Objektnummer)."""
    ids = {e.document_id for e in events if e.document_id}
    reading.expect("document", ids)
    found = {i: reading.one("document", "number", i, lambda wanted: dict(
        db.query(Document.id, Document.object_id).filter(Document.id.in_(wanted)).all())) for i in ids}
    return {i: nr for i, nr in found.items() if nr is not None}


def events_out(db: Session, voucher: Optional[Voucher], viewer: Optional[UserProfile] = None
               ) -> list[dict[str, Any]]:
    """Die Geldereignisse eines Belegs als Liste: Art, Datum, Brutto, Weg, Zahler, Referenz, Grund,
    Papier, gegengebucht durch, und ob «Gegenbuchen» geht (``can_reverse`` – Auskunft UND Tor); an einer Zahlung
    und Rückzahlung, ob «Bestätigung senden» geht (``can_confirm``, ``confirmed_at``)."""
    events = events_of(db, voucher)
    lines = _lines_by_event(db, events)
    by_id = {e.id: e for e in events}
    undone = {e.reverses_id: e.id for e in events if e.reverses_id}
    papers = papers_of(db, events)
    names = record_labels.known(db, {e.payer_object_id for e in events if e.payer_object_id})
    allowed = viewer is not None and policy.may(viewer, "money.payment")
    card = _card_rows(db, voucher, events, allowed)
    outgoing = voucher is not None and voucher.direction == money.OUT
    sent = {} if outgoing else confirmed(db, voucher)
    with reading.once():                              # «Gegenbuchen» fragt je Ereignis dasselbe
        may_undo = {e.id for e in events if allowed and e.kind in money.REVERSIBLE and reverse_problem(db, e) is None}
    out = []
    for e in events:
        payer = e.payer_object_id
        credits = by_id.get(e.credits_id) if e.credits_id else None
        out.append({"id": e.id, "kind": e.kind, "word": money.EVENT_WORDS.get(e.kind, e.kind),
                    "credits": objects.obj_nr(papers[credits.document_id])
                    if credits is not None and credits.document_id in papers else None,
                    "journal_no": e.journal_no, "doc_date": e.doc_date, "period": e.period,
                    "gross": cur.money(_gross(lines[e.id]), e.currency), "method": e.method,
                    "minus": e.kind in money.MINUS,
                    "payer": {"object_id": payer, "name": names[payer].name if payer in names else None}
                    if payer else None,
                    "reference": camt.shown_key(e.reference), "reason": e.reason,
                    "document_object_id": papers.get(e.document_id) if e.document_id else None,
                    "reverses": e.reverses_id if e.reverses_id in by_id else None,
                    "reversed_by": undone.get(e.id),
                    "can_reverse": e.id in may_undo,
                    **({} if outgoing else _confirm_row(db, e, sent, allowed)), **card.get(e.id, {})})
    return out


def _confirm_row(db: Session, e: MoneyEvent, sent: dict[int, Any], allowed: bool) -> dict[str, Any]:
    """«Bestätigung senden» an einer Zahlung oder Rückzahlung: wann zuletzt, ob es geht und warum nicht."""
    if not allowed or e.kind not in CONFIRMABLE or e.reverses_id is not None:
        return {}
    why = confirm_problem(db, e, again=e.id in sent)
    return {"confirmed_at": sent.get(e.id), "can_confirm": why is None, "confirm_why": why}


def _card_rows(db: Session, voucher: Optional[Voucher], events: list[MoneyEvent], allowed: bool
               ) -> dict[int, dict[str, Any]]:
    """Je Kartenzahlung, was «Mit Karte erstatten» braucht: ob es geht (``can_card_refund`` – Recht, Dienst
    eingerichtet, von DIESER Zahlung etwas zu erstatten), wie viel höchstens (``card_refund_left`` – ``card_left``,
    der vorbelegte Betrag) und was ausgelöst ist und noch auf die Buchung wartet (``card_pending``)."""
    cards = [e for e in events if e.kind == money.PAYMENT and e.method == money.ONLINE and e.reference]
    if voucher is None or not cards:
        return {}
    waiting = requested_refunds(db, voucher)
    ready = allowed and payment_service_ready()
    out = {}
    for e in cards:
        pending = _waiting_sum(waiting, e.id)
        left = card_left(db, voucher, e) if ready else Decimal(0)
        out[e.id] = {"can_card_refund": left > money.TOLERANCE,
                     "card_refund_left": cur.money(left, voucher.currency) if left > money.TOLERANCE else None,
                     "card_pending": cur.money(pending, voucher.currency) if pending > 0 else None}
    return out


def view(db: Session, voucher: Optional[Voucher], viewer: Optional[UserProfile] = None
         ) -> dict[str, Any]:
    """►► **Saldo, Zustand, fällig und die Ereignisse** – mit den Handlungen, die gehen (``may_*``,
    für ``viewer``; ohne ihn keine): Zahlung, Ausbuchung, behalten (nur was zu viel bezahlt ist, Z3) und
    die Rückzahlung (E5a, Z1) mit ihrem vorbelegten Empfänger; bei einer Kartenzahlung der Satz, dass
    der Zahlungsdienst erstattet (Z2). ◄◄"""
    events = events_of(db, voucher)
    allowed = viewer is not None and policy.may(viewer, "money.payment")
    gone = beleg.cancellation_of(db, voucher) is not None
    if voucher is None or beleg.void(db, voucher).issuperset(e.id for e in events):
        # Vor der ersten Rechnung bzw. Quittung ist nichts offen – auch nicht mit Positionen oder einer
        # Offerte; eine Vorauszahlung (Quittung) geht, sobald es Positionen gibt (nicht nach dem Storno).
        return {"open": "0.00", "state": None, "due": None, "overdue": False, "events": events_out(db, voucher, viewer),
                "may_pay": allowed and voucher is not None and not gone
                and bool(positions(db, voucher, clock.today())) and _receipt_halt(db, voucher) is None,
                "may_write_off": False, "may_keep": False, "may_refund": False}
    b = balance_of(db, voucher)
    due = due_of(db, voucher)
    invoiced = _invoiced(db, voucher)
    pay_ok = allowed and (invoiced or (not gone and bool(positions(db, voucher, clock.today()))
                                       and _receipt_halt(db, voucher) is None))
    keep = money.keepable(b, cancelled=gone)
    online = min(max(online_left(db, voucher), Decimal(0)), money.refundable(b))
    hand = money.refund_by_hand(b, online)
    payee = last_payer(db, voucher) if b.overpaid else None
    names = record_labels.labels(db, [payee]) if payee else {}
    return {"open": cur.money(b.open, voucher.currency), "state": b.state,
            "paid": cur.money(b.paid, voucher.currency), "due": due,
            "overdue": money.overdue(b, due, clock.today()),
            "events": events_out(db, voucher, viewer), "may_pay": pay_ok,
            "may_write_off": allowed and invoiced and money.settle_kind(b) == money.WRITEOFF,
            "may_keep": allowed and invoiced and money.keep_problem(b, cancelled=gone) is None,
            "keepable": cur.money(keep, voucher.currency),
            "keep_why": money.keep_problem(b, cancelled=gone, currency=voucher.currency)
            if b.overpaid else None,
            "credited": cur.money(b.credited, voucher.currency),
            "refunded": cur.money(b.refunded, voucher.currency),
            "may_refund": allowed and hand > money.TOLERANCE,
            "refund_amount": cur.money(hand, voucher.currency) if hand > money.TOLERANCE else None,
            "refund_payee": {"object_id": payee, "name": names[payee].name if payee in names else None}
            if payee else None,
            "refund_note": " ".join(x for x in (
                money.overpaid_note(b, cancelled=gone, currency=voucher.currency) if invoiced else None,
                f"{cur.money(online, voucher.currency)} kam online mit Karte – {ONLINE_REFUND}"
                if online > money.TOLERANCE else None) if x) or None,
            **_card_view(db, voucher, allowed)}


def _card_view(db: Session, voucher: Voucher, allowed: bool) -> dict[str, Any]:
    """«Mit Karte erstatten» am Abschnitt (E2): ob es geht und wie viel höchstens (vorbelegt)."""
    cap = card_refundable(db, voucher)
    may = allowed and payment_service_ready() and cap > money.TOLERANCE
    return {"may_card_refund": may, "card_refund_amount": cur.money(cap, voucher.currency) if may else None}


def voucher_for_order(db: Session, order_nr: int) -> Voucher:
    """Der Beleg eines Auftrags – ohne ihn (keine Position) gibt es nichts zu bezahlen."""
    order = beleg.order_of(db, order_nr)
    voucher = beleg.voucher_of(db, order)
    if voucher is None:
        raise Invalid(f"Der Auftrag {objects.obj_nr(order_nr)} hat noch keine Position. {NO_LINES}")
    return voucher


def event_by_id(db: Session, event_id: int) -> MoneyEvent:
    """Ein Geldereignis an einem Beleg – sonst ``NotFound``."""
    event = db.get(MoneyEvent, event_id)
    if event is None or event.voucher_id is None:
        raise NotFound(f"Ein Geldereignis {event_id} an einem Beleg gibt es nicht.")
    return event


def voucher_of_event(db: Session, event: MoneyEvent) -> Voucher:
    """Der Beleg eines Geldereignisses."""
    voucher = db.get(Voucher, event.voucher_id) if event.voucher_id else None
    if voucher is None:
        raise NotFound(f"Das Geldereignis {event.id} hängt an keinem Beleg.")
    return voucher


# ---------------------------------------------------------------------------
# «Bestätigung senden» – eine Mail ohne MWST (R1 Korrekturen, Punkt 8, Inhaber 20.12.2026)
# ---------------------------------------------------------------------------

#: Das Ereignis je gesendeter Bestätigung (``payload``: Beleg, Geldereignis, automatisch oder von Hand).
CONFIRMED = "money.confirmed"
#: Was bestätigt wird – eine Zahlung oder eine Rückzahlung.
CONFIRMABLE = (money.PAYMENT, money.REFUND)

_CONFIRMED_SQL = text("SELECT payload ->> 'event', max(at) FROM log WHERE event = :name AND object_id = :place "
                      "AND payload ->> 'voucher' = :voucher GROUP BY 1")


def confirm_subject(kind: str, *, order: str, invoice: Optional[str] = None) -> str:
    """Der Betreff der Bestätigung in der Sprache der Mail (``tongue``) – nie «Quittung», nie eine Steuer (eine Quittung mit
    MWST gibt es nur vor jeder Rechnung)."""
    if kind == money.REFUND:
        return say("Rückzahlung – Rechnung {nr}", nr=invoice) if invoice else say("Rückzahlung – Auftrag {nr}", nr=order)
    return say("Zahlung erhalten – Rechnung {nr}", nr=invoice) if invoice else say("Zahlung erhalten – Auftrag {nr}", nr=order)


def confirm_lead(kind: str, *, amount: str, order: str, day: str, invoice: Optional[str] = None, card: bool = False) -> str:
    """►► **Der Satz der Bestätigung** in der Sprache der Mail (``tongue``) – wie man schreibt: Betrag, Tag, Auftrag (und
    Rechnung). Ohne Steuer, ohne «Quittung» – die Rechnung ist der Beleg (MWSTG Art. 26; OR 88: auf Verlangen). ◄◄"""
    v = {"amount": amount, "order": order, "day": day}
    if kind == money.REFUND:
        return say("Gerne bestätigen wir: wir haben Ihnen am {day} {amount} zurückbezahlt (Auftrag {order}).", **v)
    if invoice and card:
        return say("Ihre Zahlung von {amount} für die Rechnung {invoice} (Auftrag {order}) ist am {day} mit Karte bei uns "
                   "eingegangen. Vielen Dank!", invoice=invoice, **v)
    if invoice:
        return say("Ihre Zahlung von {amount} für die Rechnung {invoice} (Auftrag {order}) ist am {day} bei uns eingegangen. "
                   "Vielen Dank!", invoice=invoice, **v)
    if card:
        return say("Ihre Zahlung von {amount} für den Auftrag {order} ist am {day} mit Karte bei uns eingegangen. Vielen Dank!", **v)
    return say("Ihre Zahlung von {amount} für den Auftrag {order} ist am {day} bei uns eingegangen. Vielen Dank!", **v)


def confirmed(db: Session, voucher: Optional[Voucher]) -> dict[int, Any]:
    """►► **Welche Zahlungen und Rückzahlungen bestätigt sind** – Geldereignis → wann zuletzt. ◄◄"""
    if voucher is None:
        return {}
    rows = db.execute(_CONFIRMED_SQL, {"name": CONFIRMED, "place": place_of(db, voucher),
                                       "voucher": str(voucher.id)}).all()
    return {int(e): at for e, at in rows if e and str(e).isdigit()}


def confirm_problem(db: Session, event: MoneyEvent, *, again: bool = False) -> Optional[str]:
    """►► **Warum es zu diesem Geldereignis keine Bestätigung gibt** – oder ``None``: eine Zahlung oder
    Rückzahlung, nicht gegengebucht, die Partei hat eine E-Mail, das Postfach der Gesellschaft kann senden; schon
    bestätigt nur mit «Neu senden» (``again``). ↔ ``assert_confirm``. ◄◄"""
    from . import mailbox, people
    if event.kind not in CONFIRMABLE or event.reverses_id is not None:
        return "Bestätigt wird eine Zahlung oder eine Rückzahlung."
    if voucher_of_event(db, event).direction == money.OUT:
        return "Eine Zahlung an einen Lieferanten bestätigt man nicht – die Bestätigung ist für unsere Kunden."
    if db.query(MoneyEvent.id).filter(MoneyEvent.reverses_id == event.id).first() is not None:
        return "Diese Buchung ist gegengebucht – es gibt nichts zu bestätigen."
    voucher = voucher_of_event(db, event)
    who = people.by_object_id(db, voucher.party_object_id)
    if who is None or not people.is_email((who.email or "").strip()):
        return "Die Partei des Auftrags hat keine E-Mail – die Bestätigung geht per Mail."
    if mailbox.usable(db, dc.company(voucher.company_object_id)) is None:
        return "Das Postfach der Gesellschaft ist nicht verbunden – ohne es geht keine Mail hinaus."
    if not again and event.id in confirmed(db, voucher):
        return "Schon bestätigt – ein zweites Mal mit «Neu senden»."
    return None


def assert_confirm(db: Session, event: MoneyEvent, *, again: bool = False) -> None:
    """``confirm_problem`` als Tor – schon bestätigt: 409 ``confirmed``, sonst 409 ``confirm``."""
    why = confirm_problem(db, event, again=again)
    if why:
        code = "confirmed" if not again and event.id in confirmed(db, voucher_of_event(db, event)) else "confirm"
        raise Conflict(why, code=code)


def _invoice_of_payment(db: Session, voucher: Voucher, event: MoneyEvent) -> Optional[Document]:
    """►► **Die Rechnung, die eine Zahlung betrifft** – so, wie das ERP sie zuordnet: nennt ihre Referenz eine
    Rechnung des Belegs (Nummer, QR- oder RF-Referenz, ``invoice_number_of``), diese; sonst die älteste, die
    unmittelbar vor der Zahlung noch offen war (``money.open_per_invoice`` über ``reminders.states`` bis vor
    sie – die Zahlung geht der Reihe nach an die älteste). Ist keine mehr offen (Überzahlung), die jüngste;
    gibt es noch keine (Vorauszahlung), ``None``. ◄◄"""
    from . import reminders
    bills = [e for e in beleg.billed(db, voucher) if e.id < event.id and e.document_id]
    if not bills:
        return None
    papers = {d.id: d for d in db.query(Document).filter(Document.id.in_([e.document_id for e in bills]))}
    named = invoice_number_of(event.reference) if event.reference else None
    finals = [e for e in bills if e.kind == money.INVOICE]
    for e in bills:
        if named is not None and papers[e.document_id].object_id == named:
            # Bezahlt mit der Referenz einer ersetzten Rechnung: es gilt die neue.
            return papers[(finals[-1] if e.kind == money.INVOICE else e).document_id]
    states = reminders.states(db, [voucher], until=event.id - 1).get(voucher.id, [])
    first = next((s for s in states if s.owed and s.event.document_id), None)
    return papers.get(first.event.document_id) if first is not None else papers[bills[-1].document_id]


def confirm(db: Session, actor: Optional[UserProfile], event: MoneyEvent, *, again: bool = False,
            invoice: Optional[Document] = None) -> None:
    """►►► **«Bestätigung senden»** – EINE Stelle für den Knopf an jeder Zahlung und Rückzahlung und für die
    automatische Zahlungsbestätigung nach einer Kartenzahlung (``stripe_pay._thank``): eine Mail des Hauses über
    ``outbox.deliver``, **ohne Papier und ohne MWST**; der Knopf führt zur Rechnung, wenn sie ohne Schloss ist.
    Genau einmal je Geldereignis (``money.confirmed``, unter der Sperre des Belegs), ein zweites Mal nur mit
    ``again``. ◄◄◄"""
    from . import inquiry, mail_link, outbox, people
    if actor is not None:
        policy.require(actor, "money.payment")
    voucher = voucher_of_event(db, event)
    order = place_of(db, voucher)
    if voucher.order_id is not None:
        beleg.lock(db, db.get(Order, voucher.order_id))
    assert_confirm(db, event, again=again)
    who = people.by_object_id(db, voucher.party_object_id)
    assert who is not None
    paper = invoice if invoice is not None else (
        _invoice_of_payment(db, voucher, event) if event.kind == money.PAYMENT else None)
    code = voucher.currency
    amount = f"{code} {cur.shown(_gross_of(db, event), code)}"
    docs = [paper] if paper is not None and paper.viewers is None else []
    lang = mail_link.language_of(db, [who.object_id])
    about = {"order": objects.obj_nr(order), "invoice": objects.obj_nr(paper.object_id) if paper is not None else None}
    with tongue.speaking(lang):
        subject = confirm_subject(event.kind, **about)
        lead = confirm_lead(event.kind, amount=amount, day=clock.written(event.doc_date, lang),
                            card=event.method == money.ONLINE, **about)
    outbox.deliver(db, channel=dc.company(voucher.company_object_id), to=[who.object_id], subject=subject,
                   lead=f"{inquiry.hello(who.display_name or '', lang)}\n\n{lead}", lang=lang,
                   author=actor, documents=docs, word="Rechnung", about=[order])
    log.event(db, CONFIRMED, order, {"voucher": voucher.id, "event": event.id, "again": again,
                                     "auto": actor is None})


def _gross_of(db: Session, event: MoneyEvent) -> Decimal:
    return sum((ln.net + ln.tax for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id)),
               Decimal(0))
