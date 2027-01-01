"""►►► **Offerte und Zusage** (Neubau E4; Soll ``docs/konzept/neubau/e4-offerte-schluss.md``; R15, R45,
Tor T2). ◄◄◄

* ``offer_problem`` · ``preview`` · ``release`` – **«Offerte stellen»** wie die Rechnung: das Papier
  «Offerte» als Dokument (Offertnummer = Objektnummer) im Feld ``money.offer`` am Auftrag, Positionen,
  Total je Satz, «gültig bis», Zahlungsbedingung, bei ``deposit`` der Satz zur Anzahlung. Keine Buchung,
  keine Journalnummer. Die Offerte trägt den **Fingerabdruck** der Positionen und der Eigentumswahl
  (``money.fingerprint``); **eine neue löst die alte ab** (``documents.replace``).
* ``state_of`` – ob sich eine Offerte annehmen lässt (``money.offer_state``: angenommen · ersetzt ·
  verändert · abgelaufen · offen) – EINE Regel für Link, Hand, Seite und Abschnitt
  (``accept_problem`` ↔ ``assert_accept``).
* ``accept_by_link`` · ``accept_by_hand`` – **die Zusage, genau einmal je Beleg** (eindeutiger Index,
  append-only): Ereignis ``money.accepted`` (mit den AGB der Offerte), eine Notiz an der Partei.
* **AGB** (Inhaber 20.12.2026): die Offerte hängt keine AGB-Seiten an, sie nennt sie in einem Satz mit
  Fassung und Link (``agb_of``) und hält das Dokument fest (``offers.terms_document_id``, append-only) –
  die Zusage gilt genau einer Offerte, also belegt sie, welche Fassung galt. Danach sind Positionen und
  Eigentumswahl eingefroren (``services/money.edit_problem``).
* **Die Anzahlung der Offerte** (E5 Runde 2, D4): bei der Verrechnung mit Anzahlung nennt die Offerte sie –
  vorbelegt mit dem Anteil der Fassung, wahlweise als Betrag (``money.offer_deposit_problem`` ↔
  ``assert_offer_deposit``), festgehalten an der Offerte und Teil ihres Fingerabdrucks; die
  Anzahlungsrechnung übernimmt sie vorbelegt (``deposit_of``).
* ``reject_by_link`` · ``reject_by_hand`` – **die Ablehnung, genau einmal je Offerte** (D5, eindeutiger
  Index, append-only; ``reject_problem`` ↔ ``assert_reject``): danach keine Zusage mehr, und nach einer
  Zusage keine Ablehnung. Von aussen eine offene Nachricht an uns (= Aufgabe), von Hand eine Notiz; der
  Auftrag bleibt.
* ``public`` – was ``/dokument`` zu einer Offerte zeigt (annehmbar oder warum nicht, mit Telefon).
* ``view`` – der Teil «Offerte, Zusage, Anzahlung, Stufe, T2» im Abschnitt «Geld».
* ``stage`` – die Stufe der Verrechnung: was als Nächstes zu stellen ist. Dieselbe Funktion für den Hauptknopf
  (``view``) und die Aufgabe ``money-next`` (``services/order_next``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock, locks, reading
from ..domain import currency as cur
from ..domain import countries, gates, incoterms, money, policy, tongue
from ..domain import template as tpl
from ..domain.errors import Conflict, Forbidden, Invalid
from ..domain.tongue import say
from ..models import Acceptance, Document, Message, Offer, Order, Rejection, UserProfile, Voucher
from . import a4, documents, legal, log, objects, people, record_labels, sites
from . import money as beleg

#: Die Art des Dokuments und das Pflichtfeld am Auftrag.
ART = "Offerte"
FIELD = "money.offer"
#: Die Stelle am Auftrag (``data-todo``) – der Abschnitt «Geld».
PART = "geld"


# ---------------------------------------------------------------------------
# Lesen
# ---------------------------------------------------------------------------

def offers_of(db: Session, voucher: Optional[Voucher]) -> list[Offer]:
    """Die Offerten eines Belegs, jüngste zuerst – die erste gilt."""
    if voucher is None:
        return []
    def many(ids: list[int]) -> dict[int, list[Offer]]:
        rows = db.query(Offer).filter(Offer.voucher_id.in_(ids)).order_by(Offer.id.desc()).all()
        reading.expect("offer", (o.id for o in rows))
        return reading.grouped(rows, "voucher_id")

    return list(reading.one("voucher", "offers", voucher.id, many) or [])


def current(db: Session, voucher: Optional[Voucher]) -> Optional[Offer]:
    """Die jüngste Offerte eines Belegs – nur sie lässt sich annehmen."""
    found = offers_of(db, voucher)
    return found[0] if found else None


def acceptance_of(db: Session, voucher: Optional[Voucher]) -> Optional[Acceptance]:
    """Die Zusage eines Belegs – höchstens eine."""
    if voucher is None:
        return None
    return reading.one("voucher", "accepted", voucher.id, lambda ids: {
        a.voucher_id: a for a in db.query(Acceptance).filter(Acceptance.voucher_id.in_(ids))})


def agreed(db: Session, voucher: Optional[Voucher]) -> bool:
    """►► **Gibt es die Zusage?** – die eigene, oder bei einem Auftrag aus einer Wiederholung die der Wurzel: sie trägt
    die ganze Kette, je Termin gibt es nur die Rechnung (E15, Zielbild 6.5). ◄◄"""
    if acceptance_of(db, voucher) is not None:
        return True
    if voucher is None or voucher.order_id is None:
        return False
    order = db.get(Order, voucher.order_id)
    if order is None or order.loop_order_id is None:
        return False
    root = reading.cached(("order", order.loop_order_id), lambda: db.get(Order, order.loop_order_id))
    return acceptance_of(db, beleg.voucher_of(db, root)) is not None


def number_of(db: Session, offer_id: int) -> Optional[str]:
    """Die Offertnummer – die Objektnummer ihres Papiers."""
    row = (db.query(Document.object_id).join(Offer, Offer.document_id == Document.id)
           .filter(Offer.id == offer_id).first())
    return objects.obj_nr(row[0]) if row else None


def rejection_of(db: Session, offer: Offer) -> Optional[Rejection]:
    """Die Ablehnung einer Offerte – höchstens eine."""
    return reading.one("offer", "rejected", offer.id, lambda ids: {
        r.offer_id: r for r in db.query(Rejection).filter(Rejection.offer_id.in_(ids))})


def deposit_pair(offer: Offer) -> tuple[Optional[int], Optional[Decimal]]:
    """Die Anzahlung, die eine Offerte nennt – (Prozent, Betrag)."""
    return offer.deposit_percent, offer.deposit_amount


def fingerprint_of(db: Session, voucher: Voucher,
                   deposit: Optional[tuple[Optional[int], Optional[Decimal]]] = None, *, before: bool = False,
                   delivery: bool = True) -> str:
    """Der Fingerabdruck des Belegs, wie er jetzt ist: Positionen, Eigentumswahl, Zahlungsfrist, die
    Anschrift der Partei, wie sie aufs Papier kommt (``money.addressee``), und die Steuercodes mit ihrem
    Satz von heute – dazu die Anzahlung der Offerte (``deposit``, D4) und die Wiederholung (E15). ``before`` ist
    die Form bis zum 22.12.2026: ihr fehlte wie dem Papier die erste Zeile der Anschrift; ohne ``delivery`` die bis zum
    29.12.2026: ihr fehlte wie dem Papier die Lieferbedingung (``same``). In der neuen Form steht sie immer, auch leer –
    sonst liesse sich nach der Offerte still eine setzen."""
    from . import loops, payments
    rows = beleg.lines_of(db, voucher)
    bill = beleg.billing_of(db, voucher)
    # Immer deutsch: die Sprache des Papiers gehört nicht zum Vereinbarten, ihr Wechsel verändert keine Offerte.
    with tongue.speaking(tongue.SOURCE):
        to = beleg.addressee({**bill, "address": bill["address"][1:]}) if before else [WHOLE, *beleg.addressee(bill)]
        loop = loops.words(db, db.get(Order, voucher.order_id)) if voucher.order_id is not None else None
    return money.fingerprint(
        ({"kind": ln.kind, "text": ln.text, "quantity": ln.quantity, "unit": ln.unit,
          "price": ln.price, "tax_code": ln.tax_code, "zero_reason": ln.zero_reason} for ln in rows),
        voucher.ownership, voucher.currency, due_days=voucher.due_days,
        to=[*(_CODES.get(x, x) for x in to), bill.get("uid") or ""],
        codes=payments.positions(db, voucher, clock.today()), deposit=deposit, loop=loop,
        delivery=(incoterms.sentence(voucher.incoterm, voucher.incoterm_place) or "")
        if delivery and not before else None)


#: Die Marke der neuen Form im Fingerabdruck: so ist ein neuer nie gleich einem alten.
WHOLE = "ganze Anschrift"
#: Im Fingerabdruck steht das Land als Code, auf dem Papier mit Namen: so gilt eine Offerte von vorher weiter.
_CODES = {name: code for code, name in countries.NAMES.items()}


def same(db: Session, offer: Offer, voucher: Voucher) -> bool:
    """►► **Ist der Beleg noch, wie ihn die Offerte zeigt?** – auch für eine Offerte, die vor der Korrektur der
    Anschrift oder ohne die Lieferbedingung hinausging: sie gilt weiter, solange sich an dem, was auf ihr steht, nichts
    änderte. ◄◄"""
    pair = deposit_pair(offer)
    return any(offer.fingerprint == fingerprint_of(db, voucher, pair, **form)
               for form in ({}, {"delivery": False}, {"before": True}))


def state_of(db: Session, offer: Offer, voucher: Optional[Voucher] = None) -> str:
    """►► **Die Lage einer Offerte** (``money.offer_state``) – angenommen, abgelehnt, ersetzt, verändert,
    abgelaufen oder ``open``. ◄◄"""
    voucher = voucher or db.get(Voucher, offer.voucher_id)
    yes = acceptance_of(db, voucher)
    latest = current(db, voucher)
    return money.offer_state(accepted=yes is not None and yes.offer_id == offer.id,
                             rejected=rejection_of(db, offer) is not None,
                             current=latest is not None and latest.id == offer.id and yes is None,
                             same=same(db, offer, voucher),
                             valid_until=offer.valid_until, today=clock.today(),
                             cancelled=beleg.cancellation_of(db, voucher) is not None)


def offer_valid(db: Session, voucher: Optional[Voucher]) -> bool:
    """Gibt es eine gültige Offerte ohne Zusage (die Stufe «offeriert»)?"""
    found = current(db, voucher)
    return found is not None and state_of(db, found, voucher) == "open"


# ---------------------------------------------------------------------------
# Offerte stellen
# ---------------------------------------------------------------------------

@dataclass
class Draft:
    """Was eine Offerte braucht – zusammengetragen, noch ohne Nummer."""

    order: Order
    voucher: Voucher
    bill: dict[str, Any]
    lines: list[Any]
    split: list[dict[str, str]]
    sums: dict[str, str]
    doc_date: date
    valid_until: date
    #: Die Anzahlung, die die Offerte nennt (D4) – Prozent oder Betrag brutto; beides leer: keine.
    deposit_percent: Optional[int] = None
    deposit_amount: Optional[Decimal] = None

    @property
    def gross(self) -> Decimal:
        return Decimal(self.sums["gross"])

    @property
    def deposit(self) -> Optional[Decimal]:
        """Der Betrag der Anzahlung brutto – ``None``: keine."""
        return money.offer_deposit(self.deposit_percent, self.deposit_amount, self.gross,
                                   self.voucher.currency)


def offer_problem(db: Session, order: Order, voucher: Optional[Voucher]) -> Optional[str]:
    """►► **Warum «Offerte stellen» nicht geht** – oder ``None``: keine Zusage und keine Rechnung,
    Positionen, Preis 0 nur mit Grund, Eigentumswahl bei Ware, was jede Rechnung braucht (Hauswährung,
    Codes nach Anschrift, kein Minus). ◄◄"""
    from . import invoices
    nr = objects.obj_nr(order.object_id)
    gone = beleg.cancelled_problem(db, order, voucher)
    if gone:
        return gone
    if order.loop_order_id is not None:
        root = db.get(Order, order.loop_order_id)
        return (f"Der Auftrag {nr} gehört zur Wiederholung von {objects.obj_nr(root.object_id)} – eine Offerte gibt es "
                "nur dort.")
    if acceptance_of(db, voucher) is not None:
        return f"Der Auftrag {nr} ist zugesagt – eine neue Offerte gibt es nicht; ein Nachtrag ist ein neuer Auftrag."
    if beleg.billed(db, voucher):
        return f"Am Auftrag {nr} ist schon eine Rechnung gestellt – eine Offerte gibt es nicht mehr."
    rows = beleg.lines_of(db, voucher)
    if voucher is None or not rows:
        return f"Der Auftrag {nr} hat keine Position – eine Offerte braucht mindestens eine."
    zero = next((why for ln in rows if (why := money.zero_problem(beleg.line_dict(ln)))), None)
    return zero or invoices._common_problem(db, order, voucher, rows, clock.today(), None)


def _valid_until(value: Optional[date], day: date) -> date:
    if value is None:
        return day + timedelta(days=money.OFFER_DAYS)
    if value < day:
        raise Invalid(f"«Gültig bis» liegt in der Vergangenheit ({clock.day(value)}).",
                      field="valid_until")
    return value


def _draft(db: Session, order_nr: int, valid_until: Optional[date], *,
           deposit_percent: Optional[int] = None, deposit_amount: Optional[str] = None) -> Draft:
    """Alles, was die Offerte braucht – oder die Abweisung mit dem Satz von ``offer_problem``. Die
    Anzahlung (D4): ohne Angabe der Anteil der Fassung, sonst Prozent oder Betrag, geprüft von
    ``money.assert_offer_deposit``."""
    order = beleg.order_of(db, order_nr)
    voucher = beleg.voucher_of(db, order)
    why = offer_problem(db, order, voucher)
    if why:
        beleg.assert_not_cancelled(db, order, voucher)
        if beleg.edit_problem(db, order, voucher):
            raise Conflict(why, code="issued")
        from . import invoices
        raise Invalid(why, field=invoices.common_field(db, order, voucher, why) if voucher is not None else None)
    assert voucher is not None
    day = clock.today()
    rows = beleg.lines_of(db, voucher)
    split = money.split([(ln.tax_code, money.line_net(ln.quantity, ln.price, voucher.currency))
                         for ln in rows], voucher.currency, day)
    d = Draft(order=order, voucher=voucher, bill=beleg.billing(db, order),
              lines=rows, split=split, sums=money.totals(split, voucher.currency), doc_date=day,
              valid_until=_valid_until(valid_until, day))
    content = beleg.content_of(db, order)
    with_deposit = tpl.billing(content) == tpl.DEPOSIT
    amount = None
    if deposit_amount is not None and str(deposit_amount).strip():
        from . import payments
        try:
            amount = payments.amount_of(deposit_amount)
        except Invalid as exc:
            raise Invalid(exc.detail, field="deposit_amount") from None
    percent = deposit_percent
    if with_deposit and percent is None and amount is None:
        percent = tpl.deposit_percent(content)
    money.assert_offer_deposit(deposit=with_deposit, percent=percent, amount=amount, gross=d.gross,
                               currency=voucher.currency)
    d.deposit_percent, d.deposit_amount = percent, amount
    return d


def _terms(d: Draft) -> str:
    days = d.voucher.due_days
    return say("sofort nach Rechnung") if days == 0 else say("{days} Tage nach Rechnung", days=days)


def _after(db: Session, d: Draft) -> str:
    """Was unter dem Total steht: die Anzahlung (D4) und wie man annimmt – das Datum «gültig bis» steht
    nur einmal, in den Angaben oben (D3). Wer keine E-Mail hat, bekommt keinen Link – dann nennt ihn das Papier nicht."""
    code = d.voucher.currency
    out = ""
    amount = d.deposit
    if amount is not None:
        share = f" {d.deposit_percent} %" if d.deposit_percent else ""
        out += "<p>" + say("Anzahlung{share} nach Zusage ({amount}), der Rest mit der Schlussrechnung.", share=share,
                           amount=f"{code} {cur.shown(amount, code)}") + "</p>"
    party = people.by_object_id(db, d.order.party_object_id)
    if party is not None and not party.email:
        return out + "<p>" + say("Annehmen oder ablehnen können Sie die Offerte bis zu diesem Datum schriftlich.") + "</p>"
    return out + "<p>" + say("Annehmen oder ablehnen können Sie die Offerte bis zu diesem Datum über den Link in "
                             "unserer Mail oder schriftlich.") + "</p>"


@beleg.spoken
def paper(db: Session, d: Draft, number: Optional[str]) -> str:
    """►►► **Das Papier der Offerte** – ``number`` ``None`` = Vorschau; dieselbe Funktion für Vorschau
    und Freigabe. Die Eigentumswahl steht nicht darauf (R15). ◄◄◄"""
    from . import invoices, loops
    company = sites.require_own(db, d.order.company_object_id)
    code = d.voucher.currency
    facts = [(say("Gültig bis"), clock.day(d.valid_until)), (say("Zahlungsbedingung"), _terms(d))]
    term = incoterms.sentence(d.voucher.incoterm, d.voucher.incoterm_place)
    if term:
        facts.append((say(incoterms.LABEL), term))
    again = loops.words(db, d.order)
    if again:
        facts.append((say("Wiederholung"), again))
    if d.bill.get("uid"):
        facts.append((say("Ihre UID"), beleg.uid(d.bill["uid"])))
    sums, notes = invoices._sums(d)  # type: ignore[arg-type] – dieselben Summen wie die Rechnung
    lines = [a4.Line(qty=beleg.qty(ln),
                     name=ln.text, sub=a4.joined([invoices.zero_part(ln), *invoices.extension_parts(ln)]),
                     price=cur.shown(ln.price, code),
                     amount=cur.shown(money.line_net(ln.quantity, ln.price, code), code))
             for ln in d.lines]
    doc = a4.Doc(word=say(ART), number=number or say(invoices.NO_NUMBER),
                 to=beleg.addressee(d.bill), day=clock.day(d.doc_date),
                 refs=[(say("Auftrag"), objects.obj_nr(d.order.object_id))], facts=facts, lines=lines,
                 currency=code, sums=sums, notes=notes, total=cur.shown(d.gross, code),
                 after=_after(db, d), sender=invoices.sender_of(company), agb=agb_of(agb_document(db, d)))
    return a4.render(doc)


def agb_document(db: Session, d: Draft) -> Optional[Document]:
    """►► **Die AGB, die diese Offerte nennt** – das Dokument im Feld ``company.agb`` der stellenden
    Gesellschaft, wie es jetzt gilt (``None``: sie hat keine). Mit der Offerte festgehalten
    (``offers.terms_document_id``) – so belegt die Zusage, welche Fassung galt. ◄◄"""
    return legal.document_of(db, sites.require_own(db, d.order.company_object_id), legal.AGB)


def agb_of(doc: Optional[Document]) -> Optional[a4.Agb]:
    """Der Satz auf dem Papier: die Fassung (gültig ab), der Link auf die Seite ``/agb`` und, dass die Haftung
    begrenzt ist (die Ziffer steht nur fest, wenn die AGB aus der Vorlage stammen)."""
    if doc is None:
        return None
    return a4.Agb(day=clock.day(legal.valid_from_of(doc)), url=legal.page_url(legal.AGB),
                  liability=legal.template_day(doc) is not None)


def preview(db: Session, order_nr: int, valid_until: Optional[date], *,
            deposit_percent: Optional[int] = None, deposit_amount: Optional[str] = None) -> dict[str, Any]:
    """►► **Die Offerte, wie sie freigegeben würde** – ohne Nummer; nichts gespeichert. ◄◄"""
    d = _draft(db, order_nr, valid_until, deposit_percent=deposit_percent, deposit_amount=deposit_amount)
    return {"word": ART, "number": None, "html": paper(db, d, None),
            "gross": cur.money(d.gross, d.voucher.currency), "period": d.doc_date.replace(day=1),
            "document_object_id": None, "journal_no": None}


def release(db: Session, actor: UserProfile, order_nr: int, valid_until: Optional[date], *,
            deposit_percent: Optional[int] = None,
            deposit_amount: Optional[str] = None) -> tuple[Offer, Document]:
    """►►► **Offerte stellen** – Nummer, Papier, Dokument im Feld ``money.offer`` am Auftrag (und an der
    Partei), die Zeile ``offers`` mit Fingerabdruck; eine frühere Offerte wird abgelöst
    (``documents.replace``: sie hängt an der neuen). Keine Buchung. Geprüft unter der Sperre des
    Belegs (``money.lock``): eine Offerte nach der anderen, nie neben einer Zusage. ◄◄◄"""
    policy.require(actor, "money.issue")
    beleg.lock(db, beleg.order_of(db, order_nr))
    d = _draft(db, order_nr, valid_until, deposit_percent=deposit_percent, deposit_amount=deposit_amount)
    before = current(db, d.voucher)
    nr = objects.next_object_id(db, "document")
    number = objects.obj_nr(nr)
    party = d.order.party_object_id
    agb = agb_document(db, d)
    doc, _ = documents.file(
        db, raw=paper(db, d, number).encode("utf-8"), filename=f"Offerte-{number}.html",
        mime="text/html", art=ART, name=f"{ART} {number} {d.bill.get('name') or objects.obj_nr(party)}",
        source="offer", actor=actor, object_id=nr, refs=[documents.RefIn(object_id=party)],
        facts={"Offerte": number, "Auftrag": objects.obj_nr(d.order.object_id),
               "Gültig bis": clock.day(d.valid_until),
               "Total": f"{d.voucher.currency} {cur.shown(d.gross, d.voucher.currency)}",
               **({"Anzahlung": f"{d.voucher.currency} {cur.shown(d.deposit, d.voucher.currency)}"}
                  if d.deposit is not None else {})})
    documents.set_field(db, document_object_id=nr, object_id=d.order.object_id, part=None, field=FIELD)
    if before is not None:
        old = db.get(Document, before.document_id)
        documents.replace(db, doc, old.object_id, actor)
    pair = (d.deposit_percent, d.deposit_amount)
    row = Offer(voucher_id=d.voucher.id, document_id=doc.id, fingerprint=fingerprint_of(db, d.voucher, pair),
                valid_until=d.valid_until, gross=d.gross, created_by=actor.id,
                terms_document_id=agb.id if agb is not None else None,
                deposit_percent=d.deposit_percent, deposit_amount=d.deposit_amount)
    db.add(row)
    db.flush()
    log.event(db, "money.offer", d.order.object_id,
              {"document": nr, "valid_until": d.valid_until.isoformat(),
               "agb": agb.object_id if agb is not None else None,
               "replaces": objects.obj_nr(db.get(Document, before.document_id).object_id)
               if before is not None else None})
    return row, doc


def paper_for_mail(db: Session, actor: UserProfile, order_nr: int, data: Any,
                   preview_only: bool) -> Document:
    """«Freigeben und senden» der Offerte – in der Vorschau der Mail nur ein Papier ohne Nummer."""
    from . import invoices
    deposit = {"deposit_percent": getattr(data, "percent", None),
               "deposit_amount": getattr(data, "amount", None)}
    if not preview_only:
        return release(db, actor, order_nr, getattr(data, "valid_until", None), **deposit)[1]
    _draft(db, order_nr, getattr(data, "valid_until", None), **deposit)
    return Document(object_id=None, art=ART, name=invoices.NO_NUMBER, mime="text/html",
                    source="offer", viewers=None)


# ---------------------------------------------------------------------------
# Die Zusage
# ---------------------------------------------------------------------------

def offer_of_document(db: Session, doc: Document) -> Optional[Offer]:
    """Die Offerte zu ihrem Papier – ``None``, wenn das Dokument keine ist."""
    if doc.id is None:
        return None
    return db.query(Offer).filter(Offer.document_id == doc.id).first()


def accept_problem(db: Session, offer: Offer) -> Optional[tuple[str, str]]:
    """►► **Warum sich diese Offerte nicht annehmen lässt** – (Code, Satz) oder ``None``. Nur die
    jüngste, unveränderte, nicht abgelaufene Offerte ohne Zusage; der Satz nennt den Grund, die
    Nachfolgerin und das Telefon. ◄◄"""
    voucher = db.get(Voucher, offer.voucher_id)
    state = state_of(db, offer, voucher)
    if state == "open":
        return None
    nr = number_of(db, offer.id)
    company = sites.by_object_id(db, voucher.company_object_id)
    phone = getattr(company, "phone", None)
    call = f" Bitte rufen Sie uns an: {phone}." if phone else ""
    if state == "accepted":
        yes = acceptance_of(db, voucher)
        return state, f"Die Offerte {nr} ist schon angenommen (von {yes.name} am {clock.day(yes.at)})."
    if state == "rejected":
        no = rejection_of(db, offer)
        return state, f"Die Offerte {nr} ist abgelehnt (von {no.name} am {clock.day(no.at)}).{call}"
    if state == "superseded":
        latest = current(db, voucher)
        yes = acceptance_of(db, voucher)
        newer = number_of(db, latest.id) if latest is not None and latest.id != offer.id else None
        if newer is None and yes is not None:
            newer = number_of(db, yes.offer_id)
        return state, f"Die Offerte {nr} ist ersetzt durch {newer or 'eine neuere'}.{call}"
    if state == "cancelled":
        return state, f"Der Auftrag ist storniert – die Offerte {nr} lässt sich nicht mehr annehmen.{call}"
    if state == "changed":
        return state, f"Die Offerte {nr} gilt nicht mehr – sie wird neu gestellt.{call}"
    return state, f"Die Offerte {nr} ist am {clock.day(offer.valid_until)} abgelaufen.{call}"


def assert_accept(db: Session, offer: Offer) -> None:
    """Dieselbe Regel als Tor – 409 mit Code (``accepted`` · ``rejected`` · ``superseded`` · ``changed`` ·
    ``expired``) und Satz."""
    why = accept_problem(db, offer)
    if why:
        raise Conflict(why[1], code=why[0])


def given_name(value: Any, what: str = "nehmen Sie die Offerte an") -> str:
    name = " ".join(str(value or "").split())
    if not name:
        raise Invalid(f"Ihr Name fehlt – mit ihm {what}.", field="name")
    if len(name) > 200:
        raise Invalid(f"Der Name ist zu lang ({len(name)} Zeichen, höchstens 200).", field="name")
    if "://" in name:
        raise Invalid("Hier steht nur Ihr Name, keine Internetadresse.", field="name")
    return name


def _accept(db: Session, actor: Optional[UserProfile], offer: Offer, *, name: str,
            person: Optional[int], via: str, document: Optional[Document]) -> Acceptance:
    """►►► **Die Zusage – die EINE Stelle**: unter der Sperre des Belegs geprüft (``assert_accept``),
    genau eine je Beleg (eindeutiger Index), Ereignis ``money.accepted``, eine Notiz an der Partei. ◄◄◄"""
    voucher = db.get(Voucher, offer.voucher_id)
    locks.xact(db, locks.JOURNAL, voucher.company_object_id)      # dieselbe wie ``money.lock``
    assert_accept(db, offer)
    nr = number_of(db, offer.id)
    row = Acceptance(voucher_id=voucher.id, offer_id=offer.id, name=name, person_object_id=person,
                     via=via, document_id=document.id if document is not None else None,
                     at=clock.utcnow(), created_by=actor.id if actor is not None else None)
    db.add(row)
    db.flush()
    place = beleg_place(db, voucher)
    agb = db.get(Document, offer.terms_document_id) if offer.terms_document_id else None
    log.event(db, "money.accepted", place, {"offer": nr, "via": via, "name": name,
                                            "agb": agb.object_id if agb is not None else None})
    from .communication import write
    sender = actor.object_id if actor is not None else voucher.company_object_id
    note = Message(sender_object_id=sender, channel="intern", subject=f"Offerte {nr}",
                   body=f"Offerte {nr} über {voucher.currency} {cur.money(offer.gross, voucher.currency)} angenommen von {name} "
                        f"({money.ACCEPT_WAYS[via]}).",
                   at=clock.utcnow(), created_by=actor.id if actor is not None else None)
    write(db, note, {"to": [], "cc": [], "bcc": [], "about": [voucher.party_object_id, place]})
    return row


def beleg_place(db: Session, voucher: Voucher) -> int:
    """Wo der Beleg steht – der Auftrag (sonst die Gesellschaft)."""
    order = db.get(Order, voucher.order_id) if voucher.order_id else None
    return order.object_id if order is not None else voucher.company_object_id


def link_problem(db: Session, offer: Offer, login: Optional[UserProfile]) -> Optional[str]:
    """►► **Warum diese Person über den Link nicht für die Kundschaft handelt** – Satz oder ``None``. ◄◄ Wer
    angemeldet und Personal ist, trägt eine Zusage oder Ablehnung am Auftrag ein (mit Weg und Namen, im Log als
    das Personal) – ausser die Offerte geht an sie selbst. Ohne Anmeldung und für jede Kundin ändert sich nichts."""
    if not policy.is_staff(login):
        return None
    voucher = db.get(Voucher, offer.voucher_id)
    if login.object_id == voucher.party_object_id:
        return None
    return (f"Du bist als Personal angemeldet – was die Kundschaft zur Offerte {number_of(db, offer.id)} sagt, trägst "
            f"du am Auftrag {objects.obj_nr(beleg_place(db, voucher))} ein.")


def assert_link(db: Session, offer: Offer, login: Optional[UserProfile]) -> None:
    """Dieselbe Regel als Tor (403 ``staff``)."""
    why = link_problem(db, offer, login)
    if why:
        raise Forbidden(why, code="staff")


def accept_by_link(db: Session, doc: Document, *, name: Any, person: Optional[int],
                   login: Optional[UserProfile] = None) -> Acceptance:
    """►► **«Zahlungspflichtig annehmen»** auf ``/dokument`` – wer den Link hat, mit seinem Namen (Pflicht);
    angemeldetes Personal nie für die Kundschaft (``assert_link``). ◄◄ Die Partei des Belegs bekommt gleich eine
    Bestätigung an ihre hinterlegte Adresse (``acknowledge``)."""
    from ..domain import communication as dc
    from . import acknowledge
    offer = offer_of_document(db, doc)
    if offer is None:
        raise Conflict(f"Das Dokument {objects.obj_nr(doc.object_id)} ist keine Offerte.",
                       code="not_offer")
    assert_link(db, offer, login)
    row = _accept(db, None, offer, name=given_name(name), person=person, via=money.LINK, document=None)
    voucher = db.get(Voucher, offer.voucher_id)
    acknowledge.send(db, acknowledge.ACCEPTED, channel=dc.company(voucher.company_object_id), to=voucher.party_object_id,
                     nr=number_of(db, offer.id), name=row.name, at=row.at, about=[beleg_place(db, voucher), doc.object_id],
                     viewers=doc.viewers)
    return row


def accept_by_hand(db: Session, actor: UserProfile, order_nr: int, data: Any) -> Acceptance:
    """►► **«Zusage erfassen»** im ERP – wer (vorbelegt die Partei), wie (Mail · Telefon · Brief · vor
    Ort), optional ein Dokument. **Jedes Personal**: ein mündliches Ja hält fest, wer es hört; gestellt wird die
    Offerte weiterhin nur vom Büro (``money.issue``). ◄◄"""
    policy.require(actor, "erp")
    order = beleg.order_of(db, order_nr)
    voucher = beleg.voucher_of(db, order)
    offer = current(db, voucher)
    if offer is None:
        raise Conflict(f"Am Auftrag {objects.obj_nr(order_nr)} gibt es keine Offerte – zuerst eine "
                       f"stellen.", code="no_offer")
    if data.via not in money.ACCEPT_WAYS or data.via == money.LINK:
        raise Invalid(f"«{data.via}» ist kein Weg einer Zusage von Hand.", field="via")
    person = data.person if data.person is not None else order.party_object_id
    if people.by_object_id(db, person) is None:
        raise Invalid(f"{objects.obj_nr(person)} ist keine Person.", field="person")
    doc = None
    if data.document is not None:
        doc = documents.readable(db, data.document, actor)
        documents.add_refs(db, doc, [documents.RefIn(object_id=order.object_id)])
    return _accept(db, actor, offer, name=given_name(data.name), person=person, via=data.via, document=doc)


# ---------------------------------------------------------------------------
# Die Ablehnung (E5 Runde 2, D5)
# ---------------------------------------------------------------------------

def reject_problem(db: Session, offer: Offer) -> Optional[tuple[str, str]]:
    """►► **Warum sich diese Offerte nicht ablehnen lässt** – (Code, Satz) oder ``None``: nie eine
    angenommene (und keine, deren Beleg zugesagt ist), nie zweimal, keine ersetzte und keine an einem
    stornierten Auftrag; eine abgelaufene oder bei uns veränderte schon (``money.REJECTABLE``). ◄◄"""
    state = state_of(db, offer)
    if state in money.REJECTABLE:
        return None
    nr = number_of(db, offer.id)
    if state == "rejected":
        no = rejection_of(db, offer)
        return state, f"Die Offerte {nr} ist schon abgelehnt (von {no.name} am {clock.day(no.at)})."
    if state == "accepted" or acceptance_of(db, db.get(Voucher, offer.voucher_id)) is not None:
        return "accepted", f"Die Offerte {nr} ist angenommen – ablehnen lässt sie sich nicht mehr."
    if state == "cancelled":
        return state, f"Der Auftrag ist storniert – die Offerte {nr} lässt sich nicht mehr ablehnen."
    return state, f"Die Offerte {nr} ist durch eine neuere ersetzt – sie lässt sich nicht mehr ablehnen."


def assert_reject(db: Session, offer: Offer) -> None:
    """Dieselbe Regel als Tor – 409 mit Code (``rejected`` · ``accepted`` · ``cancelled`` ·
    ``superseded``) und Satz."""
    why = reject_problem(db, offer)
    if why:
        raise Conflict(why[1], code=why[0])


def _reason(reason: Any, note: Any) -> tuple[Optional[str], Optional[str]]:
    """Der freiwillige Grund – ein Schlüssel aus ``money.REJECT_REASONS`` und ein freier Satz (nie gekürzt)."""
    if reason is not None and reason not in money.REJECT_REASONS:
        raise Invalid(f"«{reason}» ist kein Grund. Möglich: "
                      + ", ".join(f"{k} ({w})" for k, w in money.REJECT_REASONS.items()) + ".", field="reason")
    text_ = " ".join(str(note or "").split()) or None
    if text_ is not None and len(text_) > money.REJECT_NOTE_MAX:
        raise Invalid(f"Der Satz ist zu lang ({len(text_)} Zeichen, höchstens {money.REJECT_NOTE_MAX}).",
                      field="note")
    return reason, text_


def _reject(db: Session, actor: Optional[UserProfile], offer: Offer, *, name: str, person: Optional[int],
            via: str, reason: Any, note: Any) -> Rejection:
    """►►► **Die Ablehnung – die EINE Stelle**: unter der Sperre des Belegs geprüft (``assert_reject``),
    genau eine je Offerte (eindeutiger Index), Ereignis ``money.rejected``. Von aussen eine **offene
    Nachricht an uns** von der Person (Betreff «Offerte <Nr>» – das Anliegen, eine Aufgabe), von Hand eine
    Notiz. Der Auftrag bleibt – nie automatisch storniert. ◄◄◄"""
    why, text_ = _reason(reason, note)
    voucher = db.get(Voucher, offer.voucher_id)
    locks.xact(db, locks.JOURNAL, voucher.company_object_id)      # dieselbe wie ``money.lock``
    assert_reject(db, offer)
    nr = number_of(db, offer.id)
    row = Rejection(voucher_id=voucher.id, offer_id=offer.id, name=name, person_object_id=person, via=via,
                    reason=why, note=text_, at=clock.utcnow(),
                    created_by=actor.id if actor is not None else None)
    db.add(row)
    db.flush()
    place = beleg_place(db, voucher)
    log.event(db, "money.rejected", place, {"offer": nr, "via": via, "name": name, "reason": why})
    words = money.reject_words(why, text_)
    body = f"Offerte {nr} abgelehnt von {name} ({money.ACCEPT_WAYS[via]})" + (f" – {words}" if words else "") + "."
    from ..domain import communication as dc
    from .communication import write
    if actor is None:                                  # von aussen: eine offene Nachricht an uns
        msg = Message(sender_object_id=person or voucher.party_object_id,
                      channel=dc.company(voucher.company_object_id), subject=f"Offerte {nr}", body=body,
                      at=clock.utcnow(), created_by=None, inbound=True)
        write(db, msg, {"to": [], "cc": [], "bcc": [], "about": [place]})
        return row
    note_ = Message(sender_object_id=actor.object_id, channel="intern", subject=f"Offerte {nr}", body=body,
                    at=clock.utcnow(), created_by=actor.id)
    write(db, note_, {"to": [], "cc": [], "bcc": [], "about": [voucher.party_object_id, place]})
    return row


def reject_by_link(db: Session, doc: Document, *, name: Any, person: Optional[int], reason: Any = None,
                   note: Any = None, login: Optional[UserProfile] = None) -> Rejection:
    """►► **«Offerte ablehnen»** auf ``/dokument`` – wer den Link hat, mit seinem Namen; der Grund ist
    freiwillig. ◄◄"""
    offer = offer_of_document(db, doc)
    if offer is None:
        raise Conflict(f"Das Dokument {objects.obj_nr(doc.object_id)} ist keine Offerte.", code="not_offer")
    assert_link(db, offer, login)
    voucher = db.get(Voucher, offer.voucher_id)
    return _reject(db, None, offer, name=given_name(name, "lehnen Sie die Offerte ab"),
                   person=person or voucher.party_object_id, via=money.LINK, reason=reason, note=note)


def reject_by_hand(db: Session, actor: UserProfile, order_nr: int, data: Any) -> Rejection:
    """►► **«Ablehnung erfassen»** im ERP – die aktuelle Offerte: wer (vorbelegt die Partei), wie, der
    freiwillige Grund; jedes Personal, wie die Zusage. ◄◄"""
    policy.require(actor, "erp")
    order = beleg.order_of(db, order_nr)
    offer = current(db, beleg.voucher_of(db, order))
    if offer is None:
        raise Conflict(f"Am Auftrag {objects.obj_nr(order_nr)} gibt es keine Offerte.", code="no_offer")
    if data.via not in money.ACCEPT_WAYS or data.via == money.LINK:
        raise Invalid(f"«{data.via}» ist kein Weg einer Ablehnung von Hand.", field="via")
    person = data.person if data.person is not None else order.party_object_id
    if people.by_object_id(db, person) is None:
        raise Invalid(f"{objects.obj_nr(person)} ist keine Person.", field="person")
    return _reject(db, actor, offer, name=given_name(data.name, "lehnt die Person die Offerte ab"), person=person,
                   via=data.via, reason=data.reason, note=data.note)


def _frozen(db: Session, doc: Document) -> Optional[str]:
    """Eine angenommene Offerte wird nie abgelöst und nie gelöscht – sie ist die Grundlage der Zusage."""
    if doc.id is None:
        return None
    offer = offer_of_document(db, doc)
    if offer is None or db.query(Acceptance.id).filter(Acceptance.offer_id == offer.id).first() is None:
        return None
    return (f"Die Offerte {objects.obj_nr(doc.object_id)} ist angenommen – ihr Papier wird nie "
            f"abgelöst und nie gelöscht; ein Nachtrag ist ein neuer Auftrag.")


documents.FROZEN.append(_frozen)


def _terms_kept(db: Session, doc: Document) -> Optional[str]:
    """Die AGB, mit denen eine Offerte hinausging, belegen, was galt – auch wenn das Feld längst eine neue Fassung trägt."""
    if doc.id is None or db.query(Offer.id).filter(Offer.terms_document_id == doc.id).first() is None:
        return None
    return f"Mit dem Dokument {objects.obj_nr(doc.object_id)} ging eine Offerte hinaus. Es belegt, welche AGB galten."


documents.KEPT.append(_terms_kept)


# ---------------------------------------------------------------------------
# Was die Seite /dokument zeigt
# ---------------------------------------------------------------------------

def public(db: Session, doc: Document, login: Optional[UserProfile] = None) -> Optional[dict[str, Any]]:
    """►► **Was ``/dokument`` zu einer Offerte zeigt** – ``None``, wenn das Dokument keine ist: Zustand
    (``open`` = «Zahlungspflichtig annehmen»), Nummer, Total, gültig bis, wer und wann angenommen, die
    Nachfolgerin, das Telefon der Gesellschaft – die Wörter sagt die Seite in ihrer Sprache. ◄◄"""
    offer = offer_of_document(db, doc)
    if offer is None:
        return None
    voucher = db.get(Voucher, offer.voucher_id)
    state = state_of(db, offer, voucher)
    yes = acceptance_of(db, voucher)
    mine = yes is not None and yes.offer_id == offer.id
    latest = current(db, voucher)
    newer = number_of(db, latest.id) if state == "superseded" and latest and latest.id != offer.id \
        else None
    company = sites.by_object_id(db, voucher.company_object_id)
    from . import withdrawal
    why = accept_problem(db, offer)
    no = rejection_of(db, offer)
    staff = link_problem(db, offer, login)
    return {"state": state, "staff": staff, "order": beleg_place(db, voucher) if staff else None, "number": objects.obj_nr(doc.object_id),
            "gross": cur.money(offer.gross, voucher.currency), "currency": voucher.currency,
            "valid_until": offer.valid_until, "accepted_by": yes.name if mine else None,
            "accepted_at": yes.at if mine else None, "replaced_by": newer,
            "rejected_by": no.name if no is not None else None,
            "rejected_at": no.at if no is not None else None,
            "may_reject": staff is None and reject_problem(db, offer) is None,
            "reasons": list(money.REJECT_REASONS),
            "withdrawal": withdrawal.public(db, offer, login),
            "phone": getattr(company, "phone", None), "why": why[1] if why else None}


# ---------------------------------------------------------------------------
# Was der Abschnitt «Geld» zeigt (E4)
# ---------------------------------------------------------------------------

def _offers_out(db: Session, voucher: Optional[Voucher]) -> list[dict[str, Any]]:
    from . import unsent
    found = offers_of(db, voucher)
    papers = {d.id: d.object_id for d in db.query(Document).filter(
        Document.id.in_([o.document_id for o in found]))} if found else {}
    out = []
    for i, o in enumerate(found):
        state = state_of(db, o, voucher)
        amount = money.offer_deposit(o.deposit_percent, o.deposit_amount, o.gross, voucher.currency)
        no = rejection_of(db, o)
        out.append({"number": objects.obj_nr(papers[o.document_id]),
                    "document_object_id": papers[o.document_id], "valid_until": o.valid_until,
                    "doc_date": clock.local_day(o.created_at) if o.created_at else None,
                    "gross": cur.money(o.gross, voucher.currency), "state": state,
                    "why": None if state == "open" else money.OFFER_STATES[state],
                    "current": i == 0, "ask": state == "open" and bool(unsent.asks(db, papers[o.document_id])),
                    "deposit_percent": o.deposit_percent,
                    "deposit": cur.money(amount, voucher.currency) if amount is not None else None,
                    "rejection": _rejection_out(db, no) if no is not None else None})
    return out


def _rejection_out(db: Session, no: Rejection) -> dict[str, Any]:
    return {"name": no.name, "recorded_by": people.name_by_id(db, no.created_by), "via": no.via, "via_word": money.ACCEPT_WAYS.get(no.via, no.via),
            "reason": no.reason, "note": no.note, "at": no.at}


def deposit_of(db: Session, order: Order, voucher: Optional[Voucher]) -> tuple[Optional[int], Optional[Decimal]]:
    """►► **Die Anzahlung, die die Anzahlungsrechnung übernimmt** (D4) – die der angenommenen Offerte
    (Prozent oder Betrag), bei einer Offerte vor Migration 224 der Anteil der Fassung. ◄◄"""
    yes = acceptance_of(db, voucher)
    offer = db.get(Offer, yes.offer_id) if yes is not None else None
    if offer is not None and (offer.deposit_percent is not None or offer.deposit_amount is not None):
        return offer.deposit_percent, offer.deposit_amount
    return tpl.deposit_percent(beleg.content_of(db, order)), None


def _acceptance_out(db: Session, voucher: Optional[Voucher]) -> Optional[dict[str, Any]]:
    yes = acceptance_of(db, voucher)
    if yes is None:
        return None
    who = yes.person_object_id
    named = record_labels.labels(db, [who]).get(who) if who else None
    doc = db.get(Document, yes.document_id) if yes.document_id else None
    offer = db.get(Offer, yes.offer_id)
    agb = db.get(Document, offer.terms_document_id) if offer.terms_document_id else None
    from . import withdrawal
    gone = withdrawal.of(db, yes)
    return {"withdrawn_at": gone.at if gone is not None else None,
            "withdrawn_by": gone.name if gone is not None else None,
            "offer": number_of(db, yes.offer_id), "name": yes.name, "recorded_by": people.name_by_id(db, yes.created_by),
            "agb_object_id": agb.object_id if agb is not None else None,
            "agb_valid_from": legal.valid_from_of(agb) if agb is not None else None,
            "person": {"object_id": who, "name": named.name if named else None} if who else None,
            "via": yes.via, "via_word": money.ACCEPT_WAYS.get(yes.via, yes.via), "at": yes.at,
            "document_object_id": doc.object_id if doc is not None else None}


def view(db: Session, order: Order, voucher: Optional[Voucher], viewer: Optional[UserProfile]) -> dict[str, Any]:
    """►► **Offerte, Zusage, Anzahlung, Stufe, Eigentum und T2** – für den Abschnitt «Geld». ◄◄"""
    from . import invoices, order_next
    today = clock.today()
    content = beleg.content_of(db, order)
    final = bool(beleg.issued(db, voucher))
    work = invoices.work_state(db, voucher)
    gate = money.work_problem(content, **work)
    who = policy.problem(viewer, "money.issue")      # wer es tut – erst, wenn sonst nichts fehlt
    missing = offer_problem(db, order, voucher)
    why_offer = missing or who
    latest = current(db, voucher)
    hand = viewer is not None and policy.may(viewer, "erp")
    why_accept = (None if latest is not None and accept_problem(db, latest) is None
                  else (accept_problem(db, latest)[1] if latest is not None else "Es gibt keine Offerte."))
    why_dep = invoices.part_problem(db, order, voucher, money.DEPOSIT, today) or who
    why_part = invoices.part_problem(db, order, voucher, money.PARTIAL, today) or who
    rows = beleg.lines_of(db, voucher)
    choice = tpl.billing(content)
    why_reject = reject_problem(db, latest)[1] if latest is not None and reject_problem(db, latest) \
        else (None if latest is not None else "Es gibt keine Offerte.")
    gone = beleg.cancellation_of(db, voucher)
    nxt = None if gone is not None else stage_of(db, order, voucher)
    if nxt == "offer" and missing is not None:
        nxt = None                                   # der Knopf ginge nicht – sein Satz steht statt dessen da
    dep_percent, dep_amount = deposit_of(db, order, voucher)
    return {"stage": money.stage(final=final, accepted=work["accepted"],
                                 offer_valid=offer_valid(db, voucher), cancelled=gone is not None),
            "ownership": voucher.ownership if voucher is not None else None,
            "needs_ownership": money.GOODS in money.owned_kinds(rows),
            "may_own": voucher is None or beleg.edit_problem(db, order, voucher) is None,
            "offers": _offers_out(db, voucher), "acceptance": _acceptance_out(db, voucher),
            "work": gate, "billing": choice,
            "may_offer": why_offer is None, "why_offer": why_offer,
            "may_accept": hand and why_accept is None, "why_accept": why_accept,
            "may_reject": hand and why_reject is None, "why_reject": why_reject,
            "reject_reasons": dict(money.REJECT_REASONS),
            "may_deposit": why_dep is None, "why_deposit": why_dep,
            "deposit_percent": dep_percent,
            "deposit_amount": cur.money(dep_amount, voucher.currency) if dep_amount is not None else None,
            "offer_deposit_percent": tpl.deposit_percent(content),
            "may_partial": why_part is None, "why_partial": why_part,
            "billable": cur.money(max(invoices.billable(db, voucher), Decimal(0)),
                                  voucher.currency if voucher is not None else money.HOME_CURRENCY),
            "next": nxt, "waits": order_next.standing(db, order).waits if nxt == "invoice" else None}


def stage_of(db: Session, order: Order, voucher: Optional[Voucher]) -> Optional[str]:
    """``stage`` für diesen Auftrag – gelesen von «Als Nächstes» und der Aufgabe (``order_next``)."""
    from . import withdrawal
    events = beleg.counted(db, voucher)
    return stage(choice=tpl.billing(beleg.content_of(db, order)), accepted=agreed(db, voucher),
                 has_deposit=any(e.kind == money.DEPOSIT for e in events),
                 final=bool(beleg.issued(db, voucher)), offer=standing_of(db, voucher),
                 free=beleg.free(db, voucher), gratis=beleg.gratis(db, voucher),
                 withdrawn=withdrawal.of(db, acceptance_of(db, voucher)) is not None)


def stage(*, choice: Optional[str], accepted: bool, has_deposit: bool, final: bool, offer: Optional[str],
          free: bool = False, gratis: bool = False, withdrawn: bool = False) -> Optional[str]:
    """►►► **Die Stufe der Verrechnung** – EINE Funktion für Knopf und Aufgabe: Offerte stellen → (wartet auf die
    Zusage) → Anzahlungsrechnung (bei ``deposit``) → Rechnung stellen. ◄◄◄ Bei «keine Rechnung» keine (T7, D1).
    ``offer``: wie die jüngste Offerte dasteht (``standing_of``) – ``None``: es gibt keine. Hat die Kundschaft
    widerrufen, ist nur noch der Storno dran, auch nach der Rechnung. Ist alles gratis, gibt es nichts anzuzahlen und
    (ausser für den Zoll) nichts zu verrechnen."""
    if withdrawn:
        return "cancel"
    if final or choice in (None, tpl.NONE):
        return None
    if not accepted and (choice in (tpl.OFFER, tpl.DEPOSIT) or offer == "open"):
        return "accept" if offer == "open" else "offer"
    if choice == tpl.DEPOSIT and not has_deposit and not free:
        return "deposit"
    return None if gratis else "invoice"


def standing_of(db: Session, voucher: Optional[Voucher]) -> Optional[str]:
    """Wie die jüngste Offerte dasteht (``state_of``) – ``None``: es gibt keine."""
    found = current(db, voucher)
    return state_of(db, found, voucher) if found is not None else None


def called_off(db: Session, order: Order) -> Optional[str]:
    """An diesem Auftrag ist nichts mehr zu tun und zu entscheiden: «Storniert am …» (E5a, S3), widerrufen der Weg – sonst ``None``."""
    from . import withdrawal
    voucher = beleg.voucher_of(db, order)
    gone = beleg.cancellation_of(db, voucher)
    if gone is not None:
        return beleg.cancelled_words(gone)
    if withdrawal.of(db, acceptance_of(db, voucher)) is not None:
        return "Die Kundschaft hat widerrufen, zuerst stornieren."
    return None


def order_lock(db: Session, order: Order) -> Optional[str]:
    """Das Schloss oben am Auftrag – storniert oder widerrufen (``called_off``), sonst der Satz von T2, solange er gilt
    (``None``: offen)."""
    from . import invoices
    gone, voucher = called_off(db, order), beleg.voucher_of(db, order)
    return gone or gates.check("T2", beleg.content_of(db, order), **invoices.work_state(db, voucher))

