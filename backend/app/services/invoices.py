"""►►► **Rechnung stellen – Vorschau und Freigabe** (R1, R5, R59, R60, R63, R66, R68; Tore T7,
T13; Bauplan E2). ◄◄◄

* ``preview`` – das A4-Papier, wie es freigegeben würde, **ohne Nummer** («wird bei der Freigabe
  vergeben»), der Zahlteil ohne QR-Code (ein Code mit falscher Referenz liesse sich bezahlen).
  Gezogen wird nichts, gespeichert nichts.
* ``release`` – **in EINER Transaktion**: Objektnummer ziehen → das Papier mit genau dieser
  Nummer setzen → das Dokument «Rechnung» ablegen (``documents.file`` mit der gezogenen Nummer)
  → das Geldereignis (Journalnummer, Periode, Belegdatum, Dokument) und je Steuercode eine
  Geldzeile. Auch eine Rechnung über 0 bekommt Papier und Nummer.
* ``paper_for_mail`` – «Freigeben und senden»: die Mail (``communication.create``) gibt mit
  ``MessageIn.invoice`` frei und trägt das Papier; in ihrer Vorschau entsteht nur ein Papier ohne
  Nummer, nie ein Dokument (``sending.PREVIEW``).

**E4 «Anzahlung, Teil, Schluss»** (R61): ``part_preview`` · ``part_release`` – eine Anzahlungs- bzw.
Teilrechnung über einen Anteil des Totals (Prozent oder Betrag, brutto, ``money.part_amount``), verteilt
nach den Sätzen (``money.allocate``). Die Rechnung am Schluss zieht frühere je Satz ab
(``money.final_rows``) – auf dem Papier «Abzüglich», in den Geldzeilen netto und Steuer je für sich –
und heisst dann «Schlussrechnung»; ohne frühere bleibt sie die «Rechnung» aus E2. Sie hält Tor T2
(«Geld vorher») und die Eigentumswahl (R15).

**E5a**: ``_issue`` bucht auch die Gutschrift (``credit``, Feld ``money.credit``, mit ihrer Rechnung
``credits_id`` und dem Grund) und die Rechnung «Stornogebühr» (``fee``) – ``services/credits`` stellt
sie zusammen, gebucht wird hier.

**Geldereignisse schreibt nur dieses Modul** (R59, Wächter in ``tests/test_geld.py``). Das
Rechnungspapier meldet sich bei ``documents.FROZEN`` an: es wird nie abgelöst und nie gelöscht
(R60) – korrigiert wird mit einer Gutschrift.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Callable, Optional, Sequence

from sqlalchemy.orm import Session

from ..core import clock, reading
from ..domain import currency as cur
from ..domain import gates, incoterms, money, papers, policy, tongue, vat_place
from ..domain import template as tpl
from ..domain.errors import Conflict, Invalid
from ..domain.tongue import say
from ..models import Document, MoneyEvent, MoneyLine, Order, UserProfile, Voucher
from ..schemas.money import ServiceIn
from . import a4, address, documents, fx, journal, log, objects, periods, qrbill, sending, seller, sites
from . import money as beleg

#: Was auf dem Papier statt der Nummer steht, solange es eine Vorschau ist.
NO_NUMBER = "wird bei der Freigabe vergeben"
#: Die Art des Dokuments und das Pflichtfeld am Auftrag.
ART = "Rechnung"
FIELD = "money.invoice"
#: Das Pflichtfeld der Gutschrift (E5a, G7) – eingefroren wie die Rechnung.
CREDIT_FIELD = "money.credit"
#: Die Zeilen einer Anschrift, die im Inland nicht auf das Papier gehören (``money.addressee``).
HOME_LINES = beleg.HOME_LINES


@dataclass
class Draft:
    """Was eine Rechnung braucht – zusammengetragen, noch ohne Nummer."""

    order: Order
    voucher: Voucher
    bill: dict[str, Any]
    lines: list[Any]
    split: list[dict[str, str]]
    sums: dict[str, str]
    doc_date: date
    tax_day: date
    service_from: Optional[date]
    service_to: Optional[date]
    codes: list[str] = field(default_factory=list)
    #: Die Quittungen (R65), die diese Rechnung anrechnet – der Reihe nach, nie doppelt
    #: (``credited``) – «Bereits erhalten».
    received: list[dict[str, Any]] = field(default_factory=list)
    #: Frühere Anzahlungs- und Teilrechnungen (E4, ``earlier``) – «Abzüglich» je Satz.
    earlier: list[dict[str, Any]] = field(default_factory=list)
    #: Der Kurs (E5b-1, W4) – in CHF ``None``; derselbe für Papier und Geldzeilen.
    fx: Optional[fx.Fx] = None
    #: «Ihre Referenz» – die Bestellnummer der Partei, nur auf diesem Papier.
    reference: str = ""
    #: Ersetzt sie eine andere (``services/replacing``): der Satz des Papiers – und was sie noch fordert.
    replaces: Optional[tuple[str, date]] = None
    open: Optional[Decimal] = None

    @property
    def gross(self) -> Decimal:
        return Decimal(self.sums["gross"])

    @property
    def own(self) -> Decimal:
        """Der Betrag dieser Rechnung: die ganze Leistung minus die früheren Rechnungen."""
        return self.gross - sum((r["gross"] for r in self.earlier), Decimal(0))

    @property
    def rest(self) -> Decimal:
        """Der Zahlteil: der Betrag dieser Rechnung minus die hier angerechneten Quittungen; ersetzt sie eine andere,
        was danach noch offen ist (auch Zahlungen und Rückzahlungen nach der alten Rechnung)."""
        if self.open is not None:
            return self.open
        return self.own - sum((r["gross"] for r in self.received), Decimal(0))

    @property
    def rows(self) -> list[dict[str, str]]:
        """Die Geldzeilen: die ganze Leistung je Satz minus die früheren (R61, ``final_rows``)."""
        if not self.earlier:
            return money.proforma_rows(self.split, self.codes, self.voucher.currency)
        return money.final_rows(self.split, (e["rows"] for e in self.earlier), self.voucher.currency)

    @property
    def word(self) -> str:
        return "Schlussrechnung" if self.earlier else money.paper_word(self.gross, self.codes)

    @property
    def proforma(self) -> bool:
        """Die Rechnung über 0 mit Ausfuhr (A4) – ohne Zahlteil, mit «Wert für Zollzwecke»."""
        return self.word == papers.PROFORMA_WORD


def issue_words(gross: Any, codes: list[str], language: Optional[str] = None) -> dict[str, Any]:
    """►► **Wie der Knopf und die Mail der Rechnung heissen** (E5b-2, A4): über 0 mit Ausfuhr «Proforma-Rechnung»
    mit ihrem Satz für die Mail (``papers.PROFORMA_LEAD``), sonst «Rechnung» ohne eigenen Satz. ◄◄"""
    word = money.paper_word(Decimal(gross), codes)
    with tongue.speaking(language):
        return {"invoice_word": word,
                "invoice_lead": say(papers.PROFORMA_LEAD) if word == papers.PROFORMA_WORD else None}


# ---------------------------------------------------------------------------
# Darf gestellt werden?
# ---------------------------------------------------------------------------

def issue_problem(db: Session, order: Order, voucher: Optional[Voucher], day: date,
                  service: Optional[ServiceIn] = None) -> Optional[str]:
    """►► **Warum «Rechnung stellen» nicht geht** – oder ``None`` (R84: der Knopf sagt seinen
    Grund). Eine Rechnung am Schluss je Beleg, Positionen, Tor T7, Hauswährung, Eigentumswahl bei Ware
    (R15), Steuercodes nach Anschrift, Sätze über den Leistungszeitraum, kein Minus, Tor T2 (E4); an einem
    stornierten Auftrag nichts mehr (E5a, S3); unser Material beim Kunden entschieden (E12, R16); jedes Stück
    abgeschlossen und geliefert unser auf einer Position (E13, T7). ◄◄"""
    nr = objects.obj_nr(order.object_id)
    gone = beleg.cancelled_problem(db, order, voucher)
    if gone:
        return gone
    if beleg.issued(db, voucher):
        return f"Der Auftrag {nr} ist verrechnet – eine Einzelrechnung je Auftrag."
    rows = beleg.lines_of(db, voucher)
    if voucher is None or not rows:
        return f"Der Auftrag {nr} hat keine Position – eine Rechnung braucht mindestens eine."
    gate = gates.check("T7", beleg.content_of(db, order), [beleg.line_dict(ln) for ln in rows])
    if gate:
        return gate
    from . import uses
    material = uses.halt_problem(db, order)
    if material:
        return material
    from . import finish
    end = finish.halt_problem(db, order, voucher)
    if end:
        return end
    customs = money.customs_halt(rows)
    return _common_problem(db, order, voucher, rows, day, service) or (customs[1] if customs else None) or \
        seller_problem(db, voucher, rows, day, service)[1] or \
        switch_problem(db, voucher, rows, _span(service, day)[1], "Schlussrechnung") or \
        gates.check("T2", beleg.content_of(db, order), **work_state(db, voucher)) or \
        fx.rate_problem(db, voucher.currency, day)


def seller_problem(db: Session, voucher: Voucher, rows: list[Any], day: date,
                   service: Optional[ServiceIn]) -> tuple[Optional[str], Optional[str]]:
    """Was für diese Rechnung an Angaben fehlt: bei unserer Gesellschaft (``seller.problem``), sonst beim Empfänger
    (``seller.party_problem``) – (Feld, Satz) oder zweimal ``None``."""
    return seller.problem(sites.require_own(db, voucher.company_object_id), (ln.tax_code for ln in rows), day,
                          _span(service, day)[1]) or seller.party_problem(beleg.billing_of(db, voucher)) or (None, None)


def _assert_seller(db: Session, voucher: Voucher, day: date, service: ServiceIn, why: str) -> None:
    """``seller_problem`` als Tor – nur, wenn genau er das Papier hält (``why``)."""
    field, said = seller_problem(db, voucher, beleg.lines_of(db, voucher), day, service)
    if said == why:
        raise Invalid(why, field=field)


def switch_problem(db: Session, voucher: Voucher, rows: list[Any], tax_day: date,
                   what: str) -> Optional[str]:
    """Ein Satzwechsel zwischen dieser Rechnung (Satz am Steuertag ``tax_day``) und einer früheren –
    ``money.rate_change_problem``; ``None``, wenn alle Sätze gleich sind."""
    rates = {}
    for ln in rows:
        try:
            rates[ln.tax_code] = money.rate_of(ln.tax_code, tax_day)
        except ValueError:                    # kein Satz für den Tag – das sagt ``rate_problem``
            continue
    return money.rate_change_problem(rates, earlier(db, voucher), what)


def work_state(db: Session, voucher: Optional[Voucher]) -> dict[str, Any]:
    """Was Tor T2 liest (``money.work_problem``): gibt es die Zusage, die Anzahlung, ist sie bezahlt?
    Ist alles gratis (Positionen mit Total 0), gibt es nichts anzuzahlen – die Arbeit wartet nur auf die Zusage."""
    from . import offers, payments
    events = beleg.counted(db, voucher)
    deposits = [e for e in events if e.kind == money.DEPOSIT]
    accepted = offers.agreed(db, voucher)
    if not deposits or voucher is None:
        return {"accepted": accepted, "deposit": None,
                "deposited": voucher is not None and beleg.free(db, voucher)}
    b = payments.balance_of(db, voucher)
    total = sum((Decimal(issued_out(db, e)["gross"]) for e in deposits), Decimal(0))
    # Was ganz gutgeschrieben ist, hat nichts beglichen – es zählt auch nicht als gestellt.
    void = sum((Decimal(issued_out(db, e)["gross"]) for e in beleg.billed(db, voucher)
                if e not in events and e.id not in beleg.void(db, voucher)), Decimal(0))
    left = money.deposit_open(total, b.claimed - void, b.open)
    first = issued_out(db, deposits[0])
    return {"accepted": accepted, "deposited": left <= money.TOLERANCE,
            "deposit": money.Deposit(number=first["number"], open=left, currency=voucher.currency)}


def _common_problem(db: Session, order: Order, voucher: Voucher, rows: list[Any], day: date,
                    service: Optional[ServiceIn]) -> Optional[str]:
    """Was jede Rechnung braucht (Schluss, Anzahlung, Teil – und die Offerte ohne Leistungsdatum):
    eine Währung des Verkaufs (CHF · EUR), Eigentumswahl bei Ware (R15), Steuercodes nach dem Ort der Leistung und sein Halt (G:
    Montage wählen, Registrierung DE/AT, UID in AT), Sätze über den Leistungszeitraum, kein Minus."""
    problem = money.currency_problem(voucher.currency)
    if problem:
        return problem
    problem = money.ownership_problem(money.owned_kinds(rows), voucher.ownership)
    if problem:
        return problem
    problem = money.rent_problem((ln.tax_code for ln in rows), voucher.due_days)
    if problem:
        return problem
    bill = beleg.billing(db, order)
    for ln in rows:
        found = money.line_problem(kind=ln.kind, code=ln.tax_code, price=ln.price, zero_reason=ln.zero_reason,
                                   allowed=beleg.allowed(bill, ln.kind, ln.work_place, voucher=voucher, rows=rows),
                                   work_place=ln.work_place)
        found = found or beleg.extension_problem(db, order, voucher, ln)
        if found:
            return f"Position {ln.pos} «{ln.text}»: {found[1]}"
    halt = beleg.place_problem(db, order, voucher, bill)
    if halt is not None:
        return halt.halt
    term = vat_place.incoterm_problem(beleg.place_of(bill, voucher), (ln.tax_code for ln in rows))
    if term:
        return term[1]
    first, last = _span(service, day)
    for code in dict.fromkeys(ln.tax_code for ln in rows):
        problem = money.rate_problem(code, first, last)
        if problem:
            return problem
    if sum((money.line_net(ln.quantity, ln.price, voucher.currency) for ln in rows),
           Decimal(0)) < 0:
        return "Eine Rechnung geht nicht unter 0 – was zurückgeht, ist eine Gutschrift."
    return None


def common_field(db: Session, order: Order, voucher: Voucher, why: str) -> Optional[str]:
    """►► **Das Feld zum Satz von ``_common_problem``** – für jede Abweisung eines Papiers (Rechnung, Offerte,
    Anzahlung, Teil): die Eigentumswahl (``ownership``), der Halt des Orts der Leistung mit seinem Feld
    (``money.halt_field``: «Wo und woran?» an ``lines.{i}.work_place``), die Lieferbedingung bei Ausfuhr
    (``incoterm`` · ``incoterm_place``, E5b-2) oder die Zollangaben einer Position (``lines.{i}.hs_code`` …);
    sonst ``None``. ◄◄"""
    rows = beleg.lines_of(db, voucher)
    if money.ownership_problem(money.owned_kinds(rows), voucher.ownership) == why:
        return "ownership"
    halt = beleg.place_problem(db, order, voucher)
    if halt is not None and halt.halt == why:
        return beleg.halt_field(halt)
    term = vat_place.incoterm_problem(beleg.place_of(beleg.billing(db, order), voucher), (ln.tax_code for ln in rows))
    if term and term[1] == why:
        return term[0]
    customs = money.customs_halt(rows)
    if customs and customs[1] == why:
        return customs[0]
    return None


def earlier(db: Session, voucher: Optional[Voucher]) -> list[dict[str, Any]]:
    """►► **Die früheren Anzahlungs- und Teilrechnungen** eines Belegs, die noch zählen (``money.counted``) – Art, Nummer, Datum, Brutto und
    ihre Zeilen je Satz (``code, rate, word, net, tax``) – das «Abzüglich» der Schlussrechnung. ◄◄"""
    events = [e for e in beleg.counted(db, voucher) if e.kind in money.EARLIER_KINDS]
    if not events:
        return []
    lines: dict[int, list[MoneyLine]] = {e.id: [] for e in events}
    for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id.in_(list(lines))):
        lines[ln.money_event_id].append(ln)
    out = []
    for e in events:
        rows = [{"code": ln.tax_code, "rate": f"{ln.rate:.2f}", "net": f"{ln.net:.2f}",
                 "tax": f"{ln.tax:.2f}", "word": money.CODES[ln.tax_code].word
                 if ln.tax_code in money.CODES else ln.tax_code}
                for ln in sorted(lines[e.id], key=lambda x: -x.rate)]
        out.append({"kind": e.kind, "word": money.EVENT_WORDS[e.kind],
                    "number": issued_out(db, e)["number"], "day": e.doc_date, "rows": rows,
                    "gross": sum((ln.net + ln.tax for ln in lines[e.id]), Decimal(0))})
    return out


def _span(service: Optional[ServiceIn], day: date) -> tuple[date, date]:
    """Erster und letzter Tag der Leistung – ohne Angabe das Rechnungsdatum."""
    if service is None or service.service_from is None:
        if service is not None and service.service_to is not None:
            raise Invalid("Ein Leistungszeitraum braucht seinen Beginn.", field="service_from")
        return day, day
    last = service.service_to or service.service_from
    if last < service.service_from:
        raise Invalid(f"Der Leistungszeitraum endet ({last:%d.%m.%Y}) vor seinem Beginn "
                      f"({service.service_from:%d.%m.%Y}).", field="service_to")
    return service.service_from, last


def service_of(db: Session, order: Order, service: ServiceIn) -> ServiceIn:
    """►► **Der Leistungszeitraum** – wie angegeben; ohne Angabe bei einer Miete ihre Periode (E15, R73). ◄◄"""
    from . import loops
    if service.service_from is not None or service.service_to is not None:
        return service
    span = loops.rent_period(db, order)
    return service.model_copy(update={"service_from": span[0], "service_to": span[1]}) if span else service


#: Wie die Bestellnummer der Partei auf dem Papier und am Dokument heisst.
REFERENCE = "Ihre Referenz"


def reference_of(data: Any) -> str:
    """«Ihre Referenz» aus der Eingabe – eine Zeile, ohne Leerraum am Rand."""
    return " ".join(str(getattr(data, "reference", None) or "").split())


def last_reference(db: Session, order: Order, voucher: Optional[Voucher]) -> Optional[str]:
    """►► **Der Vorschlag für «Ihre Referenz»** – wie auf der letzten Rechnung dieses Auftrags; an einer Wiederholung ohne
    eigene Rechnung die der Periode davor. Gespeichert ist sie nur am Papier. ◄◄"""
    from . import loops
    found = beleg.billed(db, voucher)
    if not found and order.loop_order_id is not None:
        root = loops.root_of(db, order)
        before = [o for o in (root, *loops.successors(db, root)) if o.id != order.id]
        found = sorted((e for o in before for e in beleg.billed(db, beleg.voucher_of(db, o))), key=lambda e: e.id)
    if not found or found[-1].document_id is None:
        return None
    doc = db.get(Document, found[-1].document_id)
    return (doc.facts or {}).get(REFERENCE) if doc is not None else None


def reference_facts(value: str) -> list[tuple[str, str]]:
    return [(REFERENCE, value)] if value else []


def reference_line(value: str) -> list[tuple[str, str]]:
    """Dieselbe Angabe auf dem Papier – in seiner Sprache (am Dokument steht das deutsche Feld)."""
    return [(say(k), v) for k, v in reference_facts(value)]


def _draft(db: Session, order_nr: int, service: ServiceIn) -> Draft:
    """Alles, was die Rechnung braucht – oder die Abweisung mit dem Satz von ``issue_problem``."""
    order = beleg.order_of(db, order_nr)
    voucher = beleg.voucher_of(db, order)
    day = clock.today()
    service = service_of(db, order, service)
    why = issue_problem(db, order, voucher, day, service)
    if why:
        beleg.assert_not_cancelled(db, order, voucher)
        if beleg.issued(db, voucher):
            raise Conflict(why, code="issued")
        if voucher is not None:                       # das Tor mit seiner Art und seinem Code
            gates.require("T7", beleg.content_of(db, order),
                          [beleg.line_dict(ln) for ln in beleg.lines_of(db, voucher)])
            field = common_field(db, order, voucher, why)
            if field:
                raise Invalid(why, field=field)
            _assert_seller(db, voucher, day, service, why)
            if why == switch_problem(db, voucher, beleg.lines_of(db, voucher),
                                     _span(service, day)[1], "Schlussrechnung"):
                raise Invalid(why, field="service_to")
            gates.require("T2", beleg.content_of(db, order), **work_state(db, voucher))
            fx.assert_rate(db, voucher.currency, day)
        raise Invalid(why)
    assert voucher is not None
    first, last = _span(service, day)
    rows = beleg.lines_of(db, voucher)
    split = money.split([(ln.tax_code, money.line_net(ln.quantity, ln.price, voucher.currency))
                         for ln in rows], voucher.currency, last)
    d = Draft(order=order, voucher=voucher, bill=beleg.billing(db, order),
              lines=rows, split=split, sums=money.totals(split, voucher.currency),
              doc_date=day, tax_day=last,
              service_from=service.service_from, service_to=service.service_to,
              codes=list(dict.fromkeys(ln.tax_code for ln in rows)), earlier=earlier(db, voucher),
              fx=fx.freeze(db, voucher.currency, day), reference=reference_of(service))
    d.received = credited(db, voucher, d.own)
    return d


def credited(db: Session, voucher: Voucher, own: Decimal, without: Optional[int] = None) -> list[dict[str, Any]]:
    """►► **Die Quittungen, die eine neue Rechnung über ``own`` anrechnet** (R65, E4) – der Reihe nach
    auf die gestellten Rechnungen verteilt (``money.credit_receipts``): was eine frühere schon
    angerechnet hat, steht hier nicht noch einmal, und keine nimmt mehr als ihren eigenen Betrag. ``without`` = die Rechnung,
    die diese ersetzt – was sie angerechnet hat, rechnet jetzt die neue an. ◄◄"""
    from . import payments
    found = payments.receipts(db, voucher)
    if not found:
        return []
    amounts = [Decimal(issued_out(db, e)["gross"]) for e in beleg.counted(db, voucher) if e.id != without]
    return money.credit_receipts(found, [*amounts, own], voucher.currency)[-1]


# ---------------------------------------------------------------------------
# Das Papier
# ---------------------------------------------------------------------------

def _shown(value: Any, code: str) -> str:
    return cur.shown(Decimal(value), code)


def _facts(d: Draft) -> list[tuple[str, str]]:
    facts: list[tuple[str, str]] = []
    if d.service_from is not None and d.service_to not in (None, d.service_from):
        facts.append((say("Leistungszeitraum"), f"{clock.day(d.service_from)} – {clock.day(d.service_to)}"))
    else:
        facts.append((say("Leistungsdatum"), clock.day(d.service_from or d.doc_date)))
    # Die Frist steht nur hier, als Tag – keine zweite Zeile «Zahlungsfrist» darunter (Inhaber 19.12.2026);
    # die Proforma-Rechnung hat nichts zu zahlen (A4).
    if not d.proforma and not (d.replaces and d.rest <= 0):
        facts.append((say("Zahlbar bis"), clock.day(d.doc_date + timedelta(days=d.voucher.due_days))))
    if d.bill.get("uid"):
        facts.append((say("Ihre UID"), beleg.uid(d.bill["uid"])))
    facts += reference_line(d.reference)
    term = incoterms.sentence(d.voucher.incoterm, d.voucher.incoterm_place)
    if term:
        facts.append((say(incoterms.LABEL), term))
    return facts


def extension_parts(ln: Any) -> list[str]:
    """Eine Garantieverlängerung (E10b) nennt auf dem Papier Stück und Monate: «Garantie + 24 Monate | Stück 1…»
    (Teile für ``a4.joined``)."""
    months = getattr(ln, "warranty_months", None)
    if not months:
        return []
    return [say("Garantie + {months} Monate", months=months),
            say("Stück {pieces}", pieces=objects.obj_nr(ln.warranty_piece_object_id))]


#: So viele Stücke nennt eine Position auf der Rechnung; der Rest steht auf dem Lieferschein.
PIECES_SHOWN = 5


def pieces_part(held: Sequence[Any]) -> str:
    """Welche Stücke eine Position verrechnet (R62): «Stück 1…, 1…» – ab dem sechsten «und n weitere (Lieferschein)»."""
    if not held:
        return ""
    more = len(held) - PIECES_SHOWN
    shown = ", ".join(objects.obj_nr(p.object_id) for p in held[:PIECES_SHOWN])
    if more > 0:
        return say("Stück {pieces} und {more} weitere (Lieferschein)", pieces=shown, more=more)
    return say("Stück {pieces}", pieces=shown)


def zero_part(ln: Any) -> str:
    """Der Grund bei Preis 0 (``money.ZERO_REASONS``) – sonst leer."""
    return say(money.ZERO_REASONS.get(ln.zero_reason or "", ""))


def customs_sub(ln: Any, held: Sequence[Any] = ()) -> str:
    """►► **Die leise zweite Zeile einer Position** (E5b-2, §3.3): der Grund bei Preis 0, die Stücke (``held``) und –
    an einer Ware mit Ausfuhr – «Zolltarif 8426.19 | Ursprung CH»; getrennt mit dem Strich der Vorlage, maskiert
    (``a4.joined``). ◄◄"""
    parts = [zero_part(ln), pieces_part(held), *extension_parts(ln)]
    if money.needs_customs(ln.kind, ln.tax_code):
        parts += [say("Zolltarif {code}", code=ln.hs_code) if ln.hs_code else "",
                  say("Ursprung {country}", country=ln.origin) if ln.origin else ""]
    return a4.joined(parts)


def tax_line(row: dict[str, Any], code: str) -> tuple[str, str]:
    """►► **Die Zeile der Steuer je Satz** – «MWST Normalsatz 8.1 % auf 1'000.00», auf jedem Papier dieselbe. ◄◄"""
    return (say("MWST {word} {rate} % auf {net}", word=say(row["word"]), rate=f"{Decimal(row['rate']):.1f}",
                net=_shown(row["net"], code)), _shown(row["tax"], code))


def law_notes(rows: list[dict[str, Any]]) -> list[str]:
    """Die Pflichtsätze der Steuercodes (``money.CODES``), jeder einmal."""
    return list(dict.fromkeys(say(r["note"]) for r in rows if r.get("note")))


def _sums(d: Draft) -> tuple[list[tuple[str, str]], list[str]]:
    code = d.voucher.currency
    sums = [(say("Netto"), _shown(d.sums["net"], code))]
    notes = law_notes(d.split)
    for row in d.split:
        sums.append(tax_line(row, code))
    # Die Offerte ist kein Geldereignis und trägt keinen Kurs (ihr Entwurf hat kein ``fx``).
    rate = getattr(d, "fx", None)
    kurs = rate_notes(d.voucher, rate, d.rows) if rate is not None else []
    return sums, notes + place_notes(d.split, d.bill, d.voucher) + kurs


def rate_notes(voucher: Voucher, rate: Optional[fx.Fx], rows: list[dict[str, Any]],
               chf: Optional[list[tuple[Decimal, Decimal]]] = None) -> list[str]:
    """►► **Unter den Summen eines Papiers in Fremdwährung** (E5b-1, §2.3): die Kurszeile und je Satz «MWST 8.1 %
    in CHF 76.14» – aus denselben Franken, die die Geldzeilen bekommen (``chf``, sonst ``fx.chf_lines``). ◄◄"""
    return fx.paper_notes(voucher.currency, rate, rows, chf if chf is not None else fx.chf_lines(rate, rows))


def place_notes(split: list[dict[str, Any]], bill: dict[str, Any], voucher: Voucher) -> list[str]:
    """Was der Ort der Leistung ausser den Pflichtsätzen der Codes auf das Papier setzt (``vat_place.notes``)."""
    return [say(x) for x in vat_place.notes((r["code"] for r in split), beleg.place_of(bill, voucher))]


def _creditor(company: Any) -> dict[str, Any]:
    seat = address.of_company(company)
    return {"name": sites.legal_name(company) or "",
            "street": seat["street1"] if seat["street1"] != address.DASH else None,
            "zip": seat["zip"] or None, "city": seat["city"] or None, "country": seat["country"]}


def _received(d: Draft) -> tuple[list[tuple[str, str]], str]:
    """Unter dem Total: «Abzüglich» je frühere Anzahlungs- und Teilrechnung (Art, Nr., Datum, Netto und
    MWST je Satz – R61), «Bereits erhalten» je Quittung (Nr., Datum, Steuer je Satz, R65) und «Noch zu
    bezahlen» – ohne beides nichts. Was die Quittung nicht auswies (``payments.shows_tax``), steht auch hier nicht."""
    from . import payments
    code = d.voucher.currency
    rows: list[tuple[str, str]] = []
    for e in getattr(d, "earlier", []):
        rows.append((say("Abzüglich {word} {number} vom {day}", word=say(e["word"]), number=e["number"],
                         day=clock.day(e["day"])),
                     "−" + _shown(e["gross"], code)))
        for x in e["rows"]:
            rows.append((say("darin netto {word} {rate} %", word=say(x["word"]), rate=f"{Decimal(x['rate']):.1f}"),
                         _shown(x["net"], code)))
            rows.append(_tax_in(x, code))
    for r in d.received:
        rows.append((say("Bereits erhalten: Quittung {number} vom {day}", number=r["number"], day=clock.day(r["day"])),
                     "−" + _shown(r["gross"], code)))
        rows += [_tax_in(x, code) for x in r["rows"] if payments.shows_tax(r["day"])]
    # Ersetzt sie eine andere: was seit der alten ohne Quittung bezahlt bzw. zurückbezahlt wurde.
    paid = (d.gross if isinstance(d, Part) else d.own) - sum((r["gross"] for r in d.received), Decimal(0)) - d.rest
    if paid > 0:
        rows.append((say("Bereits bezahlt"), "−" + _shown(paid, code)))
    elif paid < 0:
        rows.append((say("Zurückbezahlt"), _shown(-paid, code)))
    return rows, (_shown(d.rest, code) if rows else "")


def _tax_in(x: dict[str, Any], code: str) -> tuple[str, str]:
    return (say("darin MWST {word} {rate} %", word=say(x["word"]), rate=f"{Decimal(x['rate']):.1f}"),
            _shown(x["tax"], code))


def _payslip(d: Any, company: Any, number: Optional[str]) -> Optional[a4.Payslip]:
    """Der Zahlteil – nur über einen positiven Betrag (nach Vorauszahlungen der Rest) und wo er gelten
    kann; in der Vorschau ohne Code und ohne Referenz (es gibt noch keine Nummer)."""
    creditor, gross, code = _creditor(company), d.rest, d.voucher.currency
    iban = getattr(company, "iban", None)
    if gross <= 0 or qrbill.problem(iban=iban, currency=code, amount=gross, creditor=creditor):
        return None
    debtor = {"name": d.bill.get("name") or "", "street": d.bill.get("street"), "street_nr": "",
              "zip": d.bill.get("zip"), "city": d.bill.get("city"), "country": d.bill.get("country")}
    if number is None:
        ref = say(NO_NUMBER)
        qr = f'<div style="padding:30% 6%;text-align:center">QR-Code: {ref}</div>'
    else:
        ref = qrbill.reference(number)
        qr = qrbill.svg(qrbill.payload(iban=iban or "", creditor=creditor, amount=gross,
                                       currency=code, debtor=debtor, number=number,
                                       message=say("Rechnung {number}", number=number)))
    plain = "".join((iban or "").split()).upper()
    return a4.Payslip(
        iban=" ".join(plain[i:i + 4] for i in range(0, len(plain), 4)),
        creditor=[qrbill.typed(x) for x in (creditor["name"], creditor.get("street"),
                                            " ".join(x for x in (creditor.get("zip"), creditor.get("city")) if x))],
        # Der Zahlende steht nur da, wo er auch im Code steht (vollständige Anschrift, erlaubte Zeichen) – sonst
        # das leere Feld «Zahlbar durch (Name/Adresse)».
        debtor=[qrbill.typed(x) for x in (d.bill.get("name"), *beleg.address_lines(d.bill))] if qrbill.payer(debtor) else [],
        reference=" ".join(ref[i:i + 4] for i in range(0, len(ref), 4)) if number else ref,
        currency=code, amount=_shown(gross, code).replace("'", " "),
        info=say("Rechnung {number}", number=number or say(NO_NUMBER)), qr_svg=qr)


def sender_of(company: Any) -> list[str]:
    """Die Fusszeile eines Papiers: Name, Strasse, PLZ Ort, UID – eine Zeile (Rechnung, Quittung);
    getrennt mit dem Strich der Vorlage (``a4.joined``)."""
    seat = address.of_company(company)
    return [x for x in (sites.legal_name(company) or "", seat.get("street1") or "",
                        " ".join(y for y in (seat.get("zip"), seat.get("city")) if y),
                        beleg.uid(sites.uid_of(company))) if x and x != address.DASH]


def thread_of(db: Session, order: Order, voucher: Optional[Voucher]) -> list[tuple[str, str]]:
    """►► **Der rote Faden eines Papiers am Auftrag** (Inhaber 20.12.2026) – unter Nummer und Datum:
    der Auftrag und, wo es eine gibt, die angenommene Offerte; aus einer
    Wiederholung dazu der erste Auftrag, den die Partei kennt (E15). ◄◄"""
    from . import loops, offers
    refs = [(say("Auftrag"), objects.obj_nr(order.object_id))]
    root = loops.root_of(db, order)
    if root.id != order.id:
        refs.append((say("Mietvertrag") if order.loop_to else say("Wiederholung von"), objects.obj_nr(root.object_id)))
        voucher = beleg.voucher_of(db, root)
    yes = offers.acceptance_of(db, voucher)
    if yes is not None:
        refs.append((say("Offerte"), offers.number_of(db, yes.offer_id) or ""))
    return refs


def final_lead(earlier: list[dict[str, Any]]) -> str:
    """►► **Die fette erste Zeile der Schlussrechnung** (B2: gross steht «Rechnung») – «Schlussrechnung –
    abzüglich Anzahlungsrechnung <Nr>, …»; ohne frühere Rechnungen keine. ◄◄"""
    if not earlier:
        return ""
    return say("Schlussrechnung – abzüglich {papers}", papers=", ".join(f"{say(e['word'])} {e['number']}" for e in earlier))


def _replaces(d: Draft) -> str:
    """Ersetzt sie eine andere: «Ersetzt die Rechnung <Nr> vom <Datum>.» (``services/replacing``)."""
    if d.replaces is None:
        return ""
    number, day = d.replaces
    return say("Ersetzt die Rechnung {number} vom {day}.", number=number, day=clock.day(day))


@beleg.spoken
def paper(db: Session, d: Draft, number: Optional[str]) -> str:
    """►►► **Das Papier der Rechnung** – ``number`` ``None`` = Vorschau. Dieselbe Funktion für
    Vorschau und Freigabe: was man sieht, ist, was gestellt wird. Die Proforma-Rechnung (A4) zeigt je
    Position den Wert für den Zoll, darunter «Wert für Zollzwecke» und den Satz «Ohne Berechnung …» – ohne
    MWST-Zeilen und ohne Zahlteil. ◄◄◄"""
    company = sites.require_own(db, d.order.company_object_id)
    code = d.voucher.currency
    from . import finish
    held = finish.line_pieces(db, [ln.id for ln in d.lines])
    lines = [a4.Line(qty=beleg.qty(ln),
                     name=ln.text, sub=customs_sub(ln, held.get(ln.id, [])),
                     price=_shown(money.customs_unit(ln) if d.proforma else ln.price, code),
                     amount=_shown(money.line_net(ln.quantity, money.customs_unit(ln) if d.proforma else ln.price,
                                                  code), code))
             for ln in d.lines]
    doc = a4.Doc(word=say(ART if d.earlier else d.word), number=number or say(NO_NUMBER), to=beleg.addressee(d.bill),
                 day=clock.day(d.doc_date), refs=thread_of(db, d.order, d.voucher), facts=_facts(d),
                 lead=". ".join(x for x in (final_lead(d.earlier), _replaces(d)) if x), lines=lines, currency=code, sender=sender_of(company))
    if d.proforma:
        doc.columns = (say("Wert je Einheit"), say("Wert"))
        doc.total_label = say(papers.PROFORMA_TOTAL)
        doc.total = _shown(money.customs_total(d.lines, code), code)
        doc.notes = [say(money.PROFORMA_NOTE), *place_notes(d.rows, d.bill, d.voucher)]
        return a4.render(doc)
    doc.sums, doc.notes = _sums(d)
    doc.received, doc.rest = _received(d)
    doc.total = _shown(d.sums["gross"], code)
    doc.payslip = _payslip(d, company, number)
    return a4.render(doc)


# ---------------------------------------------------------------------------
# Vorschau und Freigabe
# ---------------------------------------------------------------------------

def preview(db: Session, order_nr: int, service: ServiceIn) -> dict[str, Any]:
    """►► **Die Rechnung, wie sie freigegeben würde** – ohne Nummer; zieht und speichert nichts. ◄◄"""
    d = _draft(db, order_nr, service)
    return {"word": d.word, "number": None,
            "html": paper(db, d, None), "gross": d.sums["gross"],
            "period": periods.booking_period(db, d.voucher.company_object_id, d.doc_date),
            "document_object_id": None, "journal_no": None}


def release(db: Session, actor: Optional[UserProfile], order_nr: int,
            service: ServiceIn) -> tuple[MoneyEvent, Document]:
    """►►► **Rechnung stellen** – Nummer, Papier, Dokument, Geldereignis, Geldzeilen in EINER
    Transaktion (R1, R5, R59). Die Periode ist die des Belegdatums, ist sie geschlossen, die
    nächste offene (R66); das Tor T13 hält, was dennoch in eine geschlossene fiele. Nach Anzahlungs-
    oder Teilrechnungen sind die Geldzeilen je Satz ``ganz − Σ frühere`` (R61). Geprüft wird unter der
    Sperre des Belegs (``money.lock``) – zwei gleichzeitige sehen einander. ◄◄◄"""
    if actor is not None:
        policy.require(actor, "money.issue")
    beleg.lock(db, beleg.order_of(db, order_nr))
    return book(db, actor, _draft(db, order_nr, service))


def book(db: Session, actor: Optional[UserProfile], d: Draft) -> tuple[MoneyEvent, Document]:
    """Die zusammengetragene Rechnung buchen (``release``, ``replacing.release``) – nur mit IBAN, solange sie Geld fordert."""
    seller.assert_payable(sites.require_own(db, d.voucher.company_object_id), d.rest)
    return _issue(db, actor, d.order, d.voucher, kind=money.INVOICE,
                  art=d.word if d.earlier or d.proforma else ART, bill=d.bill,
                  html_of=lambda number: paper(db, d, number), doc_date=d.doc_date,
                  service=(d.service_from, d.service_to), rows=d.rows, gross=d.gross, rate=d.fx,
                  facts=dict(reference_facts(d.reference)))


def _issue(db: Session, actor: Optional[UserProfile], order: Order, voucher: Voucher, *, kind: str,
           art: str, bill: dict[str, Any], html_of: Callable[[str], str], doc_date: date,
           service: tuple[Optional[date], Optional[date]], rows: list[dict[str, str]],
           gross: Decimal, credits: Optional[MoneyEvent] = None, reason: Optional[str] = None,
           facts: Optional[dict[str, str]] = None, rate: Optional[fx.Fx] = None,
           chf: Optional[list[tuple[Decimal, Decimal]]] = None) -> tuple[MoneyEvent, Document]:
    """►► **Eine Rechnung jeder Art buchen – die EINE Stelle** (Schluss, Anzahlung, Teil, Stornogebühr –
    und die Gutschrift, E5a): Journalnummer unter Sperre, Periode, T13, Nummer, Papier mit genau dieser
    Nummer, Dokument im Feld ``money.invoice`` bzw. ``money.credit`` (Anzahlung, Teil, Gebühr, Gutschrift
    je mit eigenem Teil, ``part_of``), Geldereignis (die Gutschrift mit ihrer Rechnung ``credits`` und dem
    Grund), je Steuercode eine Zeile mit ihren Franken, Ereignis ``money.<Art>``. In Fremdwährung trägt es den
    Kurs ``rate``, mit dem auch das Papier rechnete (E5b-1, W4: ``fx.freeze``, die Gutschrift den ihrer Rechnung);
    ``chf`` = die Franken je Zeile, wo sie feststehen (die Gutschrift, die den Rest nimmt: ``credits.francs``) – fehlt er, scheitert das Ereignis an der Datenbank (``ck_money_events_rate``), nie still. ◄◄"""
    company = voucher.company_object_id
    jno = journal.next_number(db, company)            # sperrt das Journal der Gesellschaft
    period = periods.booking_period(db, company, doc_date)
    gates.require("T13", periods.closed_until(db, company), period)
    nr = objects.next_object_id(db, "document")
    number = objects.obj_nr(nr)
    party = order.party_object_id
    word = ART if kind == money.INVOICE else art
    doc, _ = documents.file(
        db, raw=html_of(number).encode("utf-8"), filename=f"{art}-{number}.html", mime="text/html",
        art=art, name=f"{art} {number} {bill.get('name') or objects.obj_nr(party)}",
        source="invoice", actor=actor, object_id=nr,
        refs=[documents.RefIn(object_id=order.object_id,
                              field=CREDIT_FIELD if kind == money.CREDIT else FIELD,
                              part=part_of(kind, number, again=kind == money.INVOICE and bool(beleg.issued(db, voucher)))),
              documents.RefIn(object_id=party)],
        facts={word: number, "Auftrag": objects.obj_nr(order.object_id), **(facts or {}),
               "Total": f"{voucher.currency} {_shown(gross, voucher.currency)}"})
    event = MoneyEvent(journal_no=jno, company_object_id=company, kind=kind,
                       party_object_id=party, voucher_id=voucher.id, document_id=doc.id,
                       doc_date=doc_date, tax_point=doc_date, period=period,
                       currency=voucher.currency, service_from=service[0], service_to=service[1],
                       rate=rate.rate if rate else None, rate_source=rate.source if rate else None,
                       rate_date=rate.day if rate else None,
                       credits_id=credits.id if credits is not None else None, reason=reason,
                       created_by=actor.id if actor is not None else None)
    db.add(event)
    db.flush()
    for row, (net_chf, tax_chf) in zip(rows, chf if chf is not None else fx.chf_lines(rate, rows)):
        db.add(MoneyLine(money_event_id=event.id, tax_code=row["code"],
                         rate=Decimal(row["rate"]), net=Decimal(row["net"]),
                         tax=Decimal(row["tax"]), net_chf=net_chf, tax_chf=tax_chf))
    db.flush()
    payload: dict[str, Any] = {"document": nr, "journal_no": jno, "period": period.isoformat()}
    if credits is not None:
        payload["credits"] = credits.id
    log.event(db, f"money.{kind}", order.object_id, payload)
    return event, doc


def part_of(kind: str, number: str, *, again: bool = False) -> Optional[str]:
    """Der Teil des Papiers am Auftrag – die Schlussrechnung ohne (wie E2), eine, die sie ersetzt (``again``), Anzahlung, Teil, Gebühr und
    Gutschrift je ``money:<Art>-<Nummer>``, so stehen alle Papiere eines Auftrags nebeneinander."""
    return None if kind == money.INVOICE and not again else f"money:{kind}-{number}"


def issued_out(db: Session, event: MoneyEvent) -> dict[str, Any]:
    """Eine gestellte Rechnung, wie der Abschnitt sie zeigt – aus dem Geldereignis."""
    doc = reading.one("document", "row", event.document_id, lambda ids: {
        d.id: d for d in db.query(Document).filter(Document.id.in_(ids))}) if event.document_id else None
    rows = beleg.event_lines(db, [event.id])[event.id]
    gross = sum((ln.net + ln.tax for ln in rows), Decimal(0))
    word = (doc.art if doc is not None and event.kind == money.INVOICE
            else money.EVENT_WORDS.get(event.kind, "Rechnung"))
    return {"kind": event.kind, "word": word, "number": objects.obj_nr(doc.object_id) if doc is not None else None,
            "document_object_id": doc.object_id if doc is not None else None,
            "journal_no": event.journal_no, "doc_date": event.doc_date,
            "period": event.period, "gross": f"{gross:.2f}"}


# ---------------------------------------------------------------------------
# Anmeldungen: das Papier ist eingefroren, die Mail trägt es
# ---------------------------------------------------------------------------

def _frozen(db: Session, doc: Document) -> Optional[str]:
    """R60: das Papier eines Geldereignisses (Rechnung, Gutschrift, Quittung) wird nie abgelöst und nie
    gelöscht."""
    event = (db.query(MoneyEvent).filter(MoneyEvent.document_id == doc.id)
             .order_by(MoneyEvent.booking_no.desc()).first())
    if event is None:
        return None
    kind = event.kind
    if kind == money.REFUND:
        return (f"Die Gutschrift zur Quittung {objects.obj_nr(doc.object_id)} gehört zu einer Rückzahlung – "
                f"ihr Papier wird nie abgelöst und nie gelöscht.")
    undone = db.query(MoneyEvent.id).filter(MoneyEvent.reverses_id == event.id).first() is not None
    if kind == money.SUPPLIER_INVOICE:
        return (f"Die Lieferantenrechnung {objects.obj_nr(doc.object_id)} ist {'gegengebucht' if undone else 'gebucht'} – ihr "
                f"Papier wird nie abgelöst und nie gelöscht; falsch Gebuchtes wird gegengebucht und neu gebucht. Ist das "
                f"Papier selbst falsch, braucht es eine Gutschrift des Lieferanten.")
    if kind == money.IMPORT:
        return (f"Die Einfuhr aus {objects.obj_nr(doc.object_id)} ist {'gegengebucht' if undone else 'gebucht'} – ihr "
                f"Papier wird nie abgelöst und nie gelöscht; falsch Gebuchtes wird gegengebucht und neu gebucht, zu "
                f"einer Berichtigung des BAZG wird die neue Verfügung abgelegt und gebucht.")
    if kind == money.CREDIT:
        return (f"Die Gutschrift {objects.obj_nr(doc.object_id)} ist gestellt – ihr Papier wird nie "
                f"abgelöst und nie gelöscht; falsch gutgeschrieben wird mit einer neuen Rechnung.")
    if kind not in money.INVOICE_KINDS:
        return (f"Die {doc.art} {objects.obj_nr(doc.object_id)} gehört zu einer Buchung – ihr Papier "
                f"wird nie abgelöst und nie gelöscht; falsch Erfasstes wird gegengebucht.")
    return (f"Die {doc.art} {objects.obj_nr(doc.object_id)} ist gestellt – ihr Papier wird nie "
            f"abgelöst und nie gelöscht; korrigiert wird mit einer Gutschrift.")


def paper_for_mail(db: Session, actor: UserProfile, order_nr: int, data: Any,
                   preview_only: bool) -> Any:
    """«Freigeben und senden»: freigeben und das Papier zurückgeben – in der Vorschau der Mail
    nur ein Papier ohne Nummer, das nie gespeichert wird (kein Dokument, keine Nummer). ``data.paper``
    sagt, welches: Rechnung (Vorgabe), Offerte, Anzahlungs- oder Teilrechnung (E4); Gutschrift, Storno
    (alle seine Papiere) und Mahnung (E5a). Auch die Vorschau nur für den, der sie stellen darf."""
    policy.require(actor, "money.issue")
    kind = getattr(data, "paper", "invoice") or "invoice"
    if kind in ("credit", "cancel"):
        from . import credits
        return credits.paper_for_mail(db, actor, order_nr, data, preview_only)
    if kind == "replace":
        from . import replacing
        return replacing.paper_for_mail(db, actor, order_nr, data, preview_only)
    if kind == "reminder":
        from . import reminders
        return reminders.paper_for_mail(db, actor, order_nr, data, preview_only)
    if kind == "offer":
        from . import offers
        return offers.paper_for_mail(db, actor, order_nr, data, preview_only)
    if kind in money.EARLIER_KINDS:
        if not preview_only:
            return part_release(db, actor, order_nr, kind, data)[1]
        _part_draft(db, order_nr, kind, data)  # dieselben Abweisungen wie die Freigabe
        return Document(object_id=None, art=money.EVENT_WORDS[kind], name=NO_NUMBER,
                        mime="text/html", source="invoice", viewers=None)
    if not preview_only:
        return release(db, actor, order_nr, data)[1]
    _draft(db, order_nr, data)                 # dieselben Abweisungen wie die Freigabe
    return Document(object_id=None, art=ART, name=NO_NUMBER, mime="text/html",
                    source="invoice", viewers=None)


# ---------------------------------------------------------------------------
# E4: Anzahlungs- und Teilrechnung
# ---------------------------------------------------------------------------

@dataclass
class Part:
    """Eine Anzahlungs- bzw. Teilrechnung – zusammengetragen, noch ohne Nummer."""

    order: Order
    voucher: Voucher
    kind: str
    bill: dict[str, Any]
    rows: list[dict[str, str]]
    total: Decimal
    gross: Decimal
    doc_date: date
    service_from: Optional[date]
    service_to: Optional[date]
    percent: Optional[int]
    offer: Optional[str]
    #: Die Quittungen (R65), die diese Rechnung anrechnet (``credited``) – «Bereits erhalten».
    received: list[dict[str, Any]] = field(default_factory=list)
    #: Der Kurs (E5b-1) – in CHF ``None``.
    fx: Optional[fx.Fx] = None
    reference: str = ""

    @property
    def rest(self) -> Decimal:
        """Der Zahlteil: die Anzahlung bzw. Teilrechnung minus die hier angerechneten Quittungen."""
        return self.gross - sum((r["gross"] for r in self.received), Decimal(0))


def part_problem(db: Session, order: Order, voucher: Optional[Voucher], kind: str,
                 day: date, service: Optional[ServiceIn] = None) -> Optional[str]:
    """►► **Warum «Anzahlungsrechnung» bzw. «Teilrechnung» nicht geht** – oder ``None``: nicht nach der
    Schlussrechnung, mit Positionen, was jede Rechnung braucht (``_common_problem``, mit dem
    Leistungszeitraum ``service``), die Anzahlung erst nach der Zusage – steht in der Fassung «Offerte
    und Zusage» oder «… und Anzahlung», auch die Teilrechnung; bei «… und Anzahlung» ist die erste
    Rechnung die Anzahlung –, kein Satzwechsel zu einer früheren, und es ist noch etwas zu stellen. Den
    Betrag prüft ``money.part_problem``. ◄◄"""
    nr = objects.obj_nr(order.object_id)
    word = money.EVENT_WORDS[kind]
    gone = beleg.cancelled_problem(db, order, voucher)
    if gone:
        return gone
    if beleg.issued(db, voucher):
        return f"Der Auftrag {nr} ist verrechnet – nach der Schlussrechnung kommt keine {word}."
    rows = beleg.lines_of(db, voucher)
    if voucher is None or not rows:
        return f"Der Auftrag {nr} hat keine Position – eine Rechnung braucht mindestens eine."
    content = beleg.content_of(db, order)
    problem = gates.check("T7", content, [beleg.line_dict(ln) for ln in rows]) or \
        _common_problem(db, order, voucher, rows, day, service) or \
        seller_problem(db, voucher, rows, day, service)[1]
    if problem:
        return problem
    from . import offers
    before = tpl.money_before(content)
    if offers.acceptance_of(db, voucher) is None and (kind == money.DEPOSIT or before != "nothing"):
        return f"Eine {word} kommt nach der Zusage – zuerst die Offerte annehmen lassen."
    if kind == money.PARTIAL and before == tpl.DEPOSIT and not any(
            e.kind == money.DEPOSIT for e in beleg.counted(db, voucher)):
        return (f"Bei «{tpl.WORDS['billing'][tpl.DEPOSIT]}» ist die erste Rechnung nach der Zusage die "
                "Anzahlung – zuerst die Anzahlungsrechnung stellen.")
    if billable(db, voucher) <= 0:
        return f"Am Auftrag {nr} ist das ganze Total schon gestellt."
    return switch_problem(db, voucher, rows, _span(service, day)[1], word) or \
        fx.rate_problem(db, voucher.currency, day)


def billable(db: Session, voucher: Optional[Voucher]) -> Decimal:
    """Was Anzahlung und Teilrechnungen noch stellen dürfen: Total (brutto, heute) − frühere."""
    if voucher is None:
        return Decimal(0)
    from . import payments
    total = Decimal(money.totals(payments.positions(db, voucher, clock.today()), voucher.currency)["gross"])
    return total - sum((e["gross"] for e in earlier(db, voucher)), Decimal(0))


def _part_draft(db: Session, order_nr: int, kind: str, data: Any) -> Part:
    """Alles, was die Anzahlungs- bzw. Teilrechnung braucht – oder die Abweisung mit ihrem Satz."""
    from . import offers, payments
    if kind not in money.EARLIER_KINDS:
        raise Invalid(f"«{kind}» ist keine Anzahlungs- oder Teilrechnung.", field="paper")
    order = beleg.order_of(db, order_nr)
    voucher = beleg.voucher_of(db, order)
    day = clock.today()
    service = data if kind == money.PARTIAL else ServiceIn()
    why = part_problem(db, order, voucher, kind, day, service)
    if why:
        _part_refuse(db, order, voucher, kind, why, day, service)
    assert voucher is not None
    first, last = _span(service, day)
    split = payments.positions(db, voucher, last)
    total = Decimal(money.totals(split, voucher.currency)["gross"])
    amount = payments.amount_of(data.amount) if getattr(data, "amount", None) else None
    percent = data.percent
    if kind == money.DEPOSIT and percent is None and amount is None:      # die Anzahlung der Offerte (D4)
        percent, amount = offers.deposit_of(db, order, voucher)
    before = earlier(db, voucher)
    gross = money.part_amount(total, total - billable(db, voucher), percent=percent,
                              amount=amount, currency=voucher.currency)
    had: dict[str, tuple[Decimal, Decimal]] = {}
    for e in before:
        for r in e["rows"]:
            g, t = had.get(r["code"], (Decimal(0), Decimal(0)))
            had[r["code"]] = (g + Decimal(r["net"]) + Decimal(r["tax"]), t + Decimal(r["tax"]))
    rows = money.allocate_part(gross, split, had, voucher.currency)
    current = offers.acceptance_of(db, voucher)
    return Part(order=order, voucher=voucher, kind=kind, bill=beleg.billing(db, order),
                rows=rows, total=total, gross=gross, doc_date=day,
                service_from=service.service_from, service_to=service.service_to,
                percent=percent, offer=offers.number_of(db, current.offer_id) if current else None,
                received=credited(db, voucher, gross), fx=fx.freeze(db, voucher.currency, day),
                reference=reference_of(data))


def _part_refuse(db: Session, order: Order, voucher: Optional[Voucher], kind: str, why: str,
                 day: date, service: ServiceIn) -> None:
    """Die Abweisung einer Anzahlungs- bzw. Teilrechnung – mit Code bzw. Feld, wo es eins gibt (T7 mit
    seinem Code ``gate_T7``)."""
    beleg.assert_not_cancelled(db, None, voucher)
    if beleg.issued(db, voucher):
        raise Conflict(why, code="issued")
    if voucher is not None:
        rows = beleg.lines_of(db, voucher)
        gates.require("T7", beleg.content_of(db, order), [beleg.line_dict(ln) for ln in rows])
        field = common_field(db, order, voucher, why)
        if field:
            raise Invalid(why, field=field)
        _assert_seller(db, voucher, day, service, why)
        if rows and why == switch_problem(db, voucher, rows, _span(service, day)[1],
                                          money.EVENT_WORDS[kind]):
            raise Invalid(why, field="service_to")
        fx.assert_rate(db, voucher.currency, day)
    raise Invalid(why)


@beleg.spoken
def part_paper(db: Session, p: Part, number: Optional[str]) -> str:
    """►► **Das Papier einer Anzahlungs- bzw. Teilrechnung** – gross «Rechnung», die Art als fette erste
    Zeile mit dem Bezug auf die Offerte (B2), der Betrag je Satz mit Steuer, der Zahlteil; dieselbe Funktion
    für Vorschau und Freigabe. ◄◄"""
    company = sites.require_own(db, p.order.company_object_id)
    code = p.voucher.currency
    facts: list[tuple[str, str]] = []
    if p.service_from is not None:
        facts.append((say("Leistungszeitraum"), f"{clock.day(p.service_from)} – "
                                                f"{clock.day(p.service_to or p.service_from)}"))
    facts.append((say("Zahlbar bis"), clock.day(p.doc_date + timedelta(days=p.voucher.due_days))))
    if p.bill.get("uid"):
        facts.append((say("Ihre UID"), beleg.uid(p.bill["uid"])))
    facts += reference_line(p.reference)
    share = f"{p.percent} % " if p.percent else ""
    what = say("Anzahlung") if p.kind == money.DEPOSIT else say("Teilrechnung")
    lead = say("{what} {share}auf das Total von {total}", what=what, share=share, total=f"{code} {_shown(p.total, code)}")
    if p.offer:
        lead += " " + say("gemäss Offerte {number}", number=p.offer)
    sums = [(say("Netto {word} {rate} %", word=say(r["word"]), rate=f"{Decimal(r['rate']):.1f}"), _shown(r["net"], code))
            for r in p.rows]
    sums += [tax_line(r, code) for r in p.rows]
    notes = law_notes(p.rows)
    notes += place_notes(p.rows, p.bill, p.voucher) + rate_notes(p.voucher, p.fx, p.rows)
    received, rest = _received(p)
    doc = a4.Doc(word=say(ART), number=number or say(NO_NUMBER), to=beleg.addressee(p.bill),
                 day=clock.day(p.doc_date), refs=thread_of(db, p.order, p.voucher), facts=facts,
                 lead=lead, currency=code, sums=sums,
                 notes=notes, total=_shown(p.gross, code), received=received, rest=rest,
                 payslip=_payslip(p, company, number), sender=sender_of(company))
    return a4.render(doc)


def part_preview(db: Session, order_nr: int, kind: str, data: Any) -> dict[str, Any]:
    """Die Anzahlungs- bzw. Teilrechnung, wie sie freigegeben würde – ohne Nummer; nichts gespeichert."""
    p = _part_draft(db, order_nr, kind, data)
    return {"word": money.EVENT_WORDS[kind], "number": None, "html": part_paper(db, p, None),
            "gross": cur.money(p.gross, p.voucher.currency),
            "period": periods.booking_period(db, p.voucher.company_object_id, p.doc_date),
            "document_object_id": None, "journal_no": None}


def part_twin_question(db: Session, p: Part) -> Optional[str]:
    """►► **Ist das dieselbe Rechnung noch einmal?** ◄◄ – dieselbe Art mit demselben Betrag am selben Beleg, höchstens
    ``payments.NEAR_DAYS`` her und nicht ganz gutgeschrieben: die Rückfrage, sonst ``None``. (Bauart
    ``payments.twin_question``.)"""
    from . import payments
    twin = next((e for e in reversed(earlier(db, p.voucher)) if e["kind"] == p.kind and e["gross"] == p.gross
                 and abs((p.doc_date - e["day"]).days) <= payments.NEAR_DAYS), None)
    if twin is None:
        return None
    return (f"Vielleicht schon gestellt: die {twin['word']} {twin['number']} vom {clock.day(twin['day'])} über denselben "
            "Betrag. Ist es eine weitere?")


def part_release(db: Session, actor: Optional[UserProfile], order_nr: int, kind: str,
                 data: Any) -> tuple[MoneyEvent, Document]:
    """►►► **Anzahlungs- bzw. Teilrechnung stellen** – wie die Rechnung (``_issue``): Journalnummer,
    Periode, T13, Papier, Geldereignis ``deposit`` · ``partial`` mit den Zeilen je Satz. Geprüft (Betrag
    ≤ Rest) wird unter der Sperre des Belegs (``money.lock``) – zwei gleichzeitige sehen einander. **Dieselbe noch
    einmal fragt nach** (``part_twin_question``, 409 ``ask``) – ausser mit ``sure``. ◄◄◄"""
    if actor is not None:
        policy.require(actor, "money.issue")
    beleg.lock(db, beleg.order_of(db, order_nr))
    p = _part_draft(db, order_nr, kind, data)
    ask = None if data.sure else part_twin_question(db, p)
    if ask:
        raise Conflict(ask, code="ask", field="sure")
    seller.assert_payable(sites.require_own(db, p.voucher.company_object_id), p.rest)
    return _issue(db, actor, p.order, p.voucher, kind=kind, art=money.EVENT_WORDS[kind], bill=p.bill,
                  html_of=lambda number: part_paper(db, p, number), doc_date=p.doc_date,
                  service=(p.service_from, p.service_to), rows=p.rows, gross=p.gross, rate=p.fx,
                  facts=dict(reference_facts(p.reference)))


documents.FROZEN.append(_frozen)
sending.INVOICE.append(paper_for_mail)
