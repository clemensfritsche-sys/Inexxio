"""►►► **«Vertrag widerrufen»** auf ``/dokument`` der angenommenen Offerte – das Soll steht in ``domain/withdrawal``. ◄◄◄

Der Widerruf ist eine **Tatsache** (``withdrawals``, append-only, genau einer je Zusage). Das ERP führt **nichts** selbst
aus: es bestätigt den Eingang per Mail (``outbox``) und legt dem Büro eine offene Nachricht mit den nächsten Schritten
hin. Angemeldetes Personal drückt den Knopf nie für die Kundschaft (``offers.assert_link``)."""

from datetime import date, timedelta
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock, locks, reading
from ..domain import communication as dc
from ..domain import money
from ..domain import withdrawal as dw
from ..domain.errors import Conflict
from ..models import (Acceptance, Document, Message, MoneyEvent, Offer, Order, UserProfile, Voucher, VoucherLine,
                      Withdrawal)
from . import address, documents, finish, legal, log, objects, offers, people, steps
from . import money as beleg


def of(db: Session, yes: Optional[Acceptance]) -> Optional[Withdrawal]:
    """Der Widerruf zu einer Zusage – oder ``None``."""
    if yes is None:
        return None
    rows = reading.one("voucher", "withdrawals", yes.voucher_id, lambda ids: reading.grouped(
        db.query(Withdrawal).filter(Withdrawal.voucher_id.in_(ids)), "voucher_id")) or []
    return next((w for w in rows if w.acceptance_id == yes.id), None)


def _sent(db: Session, order: Order) -> Optional[date]:
    """Der Tag, an dem die **letzte** Ware von uns wegging (Art. 9 Abs. 2: bei mehreren zählt die letzte) – der Schluss
    der Stücke, bei einem Auftrag ohne Stücke der Tag der Leistung auf der Schlussrechnung; ``None``: noch nicht alles."""
    got = steps.load(db, order)
    if got.version is not None and finish.applies(dict(got.version.content or {})):
        gone = [d.day for d in finish.finished_customer(db, order).values()]
        return max(gone) if gone and finish.complete(db, order, got) else None
    bill = (db.query(MoneyEvent).join(Voucher, Voucher.id == MoneyEvent.voucher_id)
            .filter(Voucher.order_id == order.id, MoneyEvent.kind == money.INVOICE)
            .order_by(MoneyEvent.id.desc()).first())
    return (bill.service_to or bill.service_from or bill.doc_date) if bill is not None else None


def _informed(db: Session, offer: Offer) -> bool:
    """Nennen die AGB der Offerte den Knopf (Art. 6 Abs. 1 Bst. h)? Ohne AGB: nein."""
    doc = db.get(Document, offer.terms_document_id) if offer.terms_document_id else None
    if doc is None:
        return False
    raw = documents.raw_of(db, doc) if doc.mime in ("text/html", legal.MARKDOWN) else None
    return dw.BUTTON in (raw.decode("utf-8", "replace") if raw else "") + (doc.text or "")


def period_of(db: Session, offer: Offer, yes: Optional[Acceptance]) -> Optional[dw.Period]:
    """►► **Die Frist dieser Zusage** – ``None``, wo es das Widerrufsrecht nicht gibt: nicht über den Link
    angenommen, für eine Firma, oder die Rechnungsanschrift liegt nicht in der EU oder im EWR. ◄◄ Ein stornierter
    Auftrag ändert nichts daran: der Widerruf entscheidet auch über eine Annullierungsentschädigung."""
    if yes is None or yes.offer_id != offer.id or yes.via != money.LINK:
        return None
    voucher = db.get(Voucher, offer.voucher_id)
    order = db.get(Order, voucher.order_id)
    buyer = beleg.billing(db, order)
    if buyer["business"] or not buyer["country"] or address.iso2(buyer["country"]) not in dw.COUNTRIES:
        return None
    goods = db.query(VoucherLine.id).filter(VoucherLine.voucher_id == voucher.id, VoucherLine.is_active.is_(True),
                                            VoucherLine.kind == "goods").first() is not None
    return dw.period(goods=goods, concluded=clock.local_day(yes.at), sent=_sent(db, order) if goods else None,
                     informed=_informed(db, offer))


def withdraw_problem(db: Session, offer: Offer) -> Optional[tuple[str, str]]:
    """►► **Warum sich dieser Vertrag nicht über die Seite widerrufen lässt** – (Code, Satz) oder ``None``. ◄◄"""
    yes = offers.acceptance_of(db, db.get(Voucher, offer.voucher_id))
    nr = offers.number_of(db, offer.id)
    done = of(db, yes)
    if done is not None and yes.offer_id == offer.id:
        return "withdrawn", f"Der Vertrag zur Offerte {nr} ist schon widerrufen (am {clock.stamp(done.at)})."
    frist = period_of(db, offer, yes)
    if frist is None:
        return "no_right", f"Zur Offerte {nr} gibt es hier keinen Widerruf. Bitte schreiben Sie uns."
    if not frist.open(clock.today()):
        return "too_late", (f"Die Frist für den Widerruf zur Offerte {nr} ist am {clock.day(frist.until)} abgelaufen. "
                            f"Bitte schreiben Sie uns.")
    return None


def assert_withdraw(db: Session, offer: Offer) -> None:
    """Dieselbe Regel als Tor – 409 mit Code und Satz."""
    why = withdraw_problem(db, offer)
    if why:
        raise Conflict(why[1], code=why[0])


def public(db: Session, offer: Offer, login: Optional[UserProfile]) -> Optional[dict[str, Any]]:
    """►► **Was ``/dokument`` dazu zeigt** – der Knopf (``may``), die Erklärung je Sprache und wohin die Bestätigung
    geht (verdeckt); nach dem Widerruf, wann er einging. ``None``: nichts. ◄◄"""
    voucher = db.get(Voucher, offer.voucher_id)
    yes = offers.acceptance_of(db, voucher)
    if yes is None or yes.offer_id != offer.id:
        return None
    done = of(db, yes)
    may = done is None and withdraw_problem(db, offer) is None and offers.link_problem(db, offer, login) is None
    if done is None and not may:
        return None
    who = people.by_object_id(db, voucher.party_object_id)
    return {"may": may, "at": done.at if done is not None else None, "by": done.name if done is not None else None,
            "statement": dw.statements(offers.number_of(db, offer.id), clock.day(yes.at)),
            "mail_to": dw.masked(who.email or "") if who is not None else ""}


def withdraw(db: Session, doc: Document, *, name: Any, lang: Optional[str],
             login: Optional[UserProfile] = None) -> Withdrawal:
    """►►► **«Widerruf bestätigen» – die EINE Stelle.** ◄◄◄ Unter der Sperre des Belegs geprüft (genau einer je
    Zusage), das Ereignis ``money.withdrawn``, die Eingangsbestätigung und die offene Nachricht an uns."""
    offer = offers.offer_of_document(db, doc)
    if offer is None:
        raise Conflict(f"Das Dokument {objects.obj_nr(doc.object_id)} ist keine Offerte.", code="not_offer")
    offers.assert_link(db, offer, login)
    who = offers.given_name(name, "widerrufen Sie den Vertrag")
    voucher = db.get(Voucher, offer.voucher_id)
    locks.xact(db, locks.JOURNAL, voucher.company_object_id)      # dieselbe wie ``money.lock``
    assert_withdraw(db, offer)
    yes = offers.acceptance_of(db, voucher)
    nr, tongue = offers.number_of(db, offer.id), lang if lang in dw.LANGUAGES else "de"
    row = Withdrawal(voucher_id=voucher.id, acceptance_id=yes.id, name=who, person_object_id=voucher.party_object_id,
                     statement=dw.statements(nr, clock.day(yes.at))[tongue], lang=tongue, at=clock.utcnow())
    db.add(row)
    db.flush()
    place = offers.beleg_place(db, voucher)
    log.event(db, "money.withdrawn", place, {"offer": nr, "name": who})
    receipt = _confirm(db, voucher, row, [place, doc.object_id])
    _tell(db, voucher, row, period_of(db, offer, yes), [place, doc.object_id], receipt)
    return row


def _confirm(db: Session, voucher: Voucher, row: Withdrawal, about: list[int]) -> bool:
    """Die Eingangsbestätigung (Art. 11a Abs. 4) – Inhalt, Datum, Uhrzeit. Ihr Betreff ist ein eigener: sie
    beantwortet die offene Nachricht an uns nicht. Ohne E-Mail an der Person geht keine hinaus (``False``)."""
    from . import outbox
    who = people.by_object_id(db, voucher.party_object_id)
    if who is None or not who.email:
        return False
    day, _, time = clock.stamp(row.at).partition(" ")
    outbox.deliver(db, channel=dc.company(voucher.company_object_id), to=[who.object_id], subject=dw.SUBJECT[row.lang],
                   lead=dw.RECEIPT[row.lang].format(name=row.name, day=day, time=time, statement=row.statement),
                   lang=row.lang, about=about)
    return True


def _tell(db: Session, voucher: Voucher, row: Withdrawal, frist: Optional[dw.Period], about: list[int],
          receipt: bool) -> None:
    """Die offene Nachricht an uns – was geschah, die Frist und was zu tun ist. Getan wird es von Hand."""
    from . import loops
    from .communication import write
    order = db.get(Order, voucher.order_id)
    nr = objects.obj_nr(about[1])
    end = f"Die Frist: {frist.why}" + (f" Spätestens am {clock.day(frist.until)} ist sie zu Ende." if frist.until else "")
    todo = ["Prüfen, ob der Widerruf gilt. Nur geliefert und nach Angaben oder Massen gefertigt ist ausgenommen (AGB 12.3). "
            "Mit Montage: im Zweifel gilt der Widerruf.",
            f"Gilt er: den Auftrag {objects.obj_nr(order.object_id)} stornieren, ohne Annullierungsentschädigung.",
            f"Zahlungen zurückzahlen bis {clock.day(clock.local_day(row.at) + timedelta(days=dw.REFUND_DAYS))}. "
            f"Ist die Ware schon geliefert, erst wenn sie oder der Beleg der Rücksendung da ist."]
    if loops.words(db, order):
        todo.append("Die Wiederholung beenden.")
    todo.append(f"{row.name} antworten.")
    if not receipt:
        todo.insert(0, "Den Eingang sofort bestätigen: an der Person steht keine E-Mail, es ging keine Bestätigung hinaus.")
    body = "\n".join([f"{row.name} widerruft den Vertrag zur Offerte {nr}, eingegangen am {clock.stamp(row.at)}.", end, "",
                      "Was zu tun ist (das ERP macht nichts davon selbst):", *(f"{n}. {t}" for n, t in enumerate(todo, 1))])
    msg = Message(sender_object_id=voucher.party_object_id, channel=dc.company(voucher.company_object_id),
                  subject=f"Widerruf Offerte {nr}", body=body, at=clock.utcnow(), created_by=None, inbound=True)
    write(db, msg, {"to": [], "cc": [], "bcc": [], "about": about})
