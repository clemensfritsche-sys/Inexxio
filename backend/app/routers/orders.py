"""Aufträge (Neubau E2, ``services/orders``) – Anlegen ist Freigeben (R24)."""

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core import reading
from ..core.auth import require_employee
from ..core.database import DB
from ..domain import money, order_states
from ..domain import template as tpl
from ..models import Document, Order, UserProfile
from ..schemas.common import NamedRef
from ..schemas.process import InquiryDraftOut, InquiryLineOut, OrderIn, OrderOut, OrderPatch, PartyOrderOut, SubOrderOut
from ..services import money as beleg
from ..services import loops, offers, order_status, orders, record_labels, removals, sites, steps, wishes
from ..services import order_next  # noqa: F401 – meldet die Aufgaben am Geld und an den Stücken an
from ..services.objects import version_nr

router = APIRouter(prefix="/api/v1/erp", tags=["orders"])


def view(db: Session, order: Order, *, detail: bool = True, state: Optional[str] = None) -> OrderOut:
    """Der Auftrag, wie man ihn sieht – Partei, Gesellschaft, Vorlage mit Fassung, Termine; einzeln
    dazu das Schloss von T2 (in der Liste nicht – keine Abfrage je Zeile). ``state`` gibt die Liste mit, einzeln
    liest es ``order_status``."""
    version = beleg.version_of(db, order.version_id)
    ids = [order.party_object_id, order.company_object_id, order.belongs_to]
    names = record_labels.known(db, [i for i in ids if i])

    def ref(oid: int) -> NamedRef:
        rec = names.get(oid)
        return NamedRef(object_id=oid, name=rec.name if rec else "")

    firm = beleg.firm_of(db, order) if detail else None
    why = beleg.buyer_problem(db, order) if detail else None

    more = _more(db, order) if detail else {}
    return OrderOut(
        object_id=order.object_id, title=order.title,
        party=ref(order.party_object_id), company=ref(order.company_object_id),
        template=NamedRef(object_id=version.thing_object_id, name=version.name), version=version.n,
        business=order.business,
        firm=NamedRef(object_id=firm.object_id, name=sites.legal_name(firm) or "") if firm else None,
        may_buyer=detail and why is None, why_buyer=why,
        version_nr=version_nr(version.thing_object_id, version.n),
        billing=tpl.billing(version.content),
        not_before=order.not_before, due=order.due,
        belongs_to=ref(order.belongs_to) if order.belongs_to else None,
        loop=_loop(db, order) if detail else None, loop_on=order.loop_on, **(_rent(db, order) if detail else {}),
        created_at=order.created_at, state=order_status.of(db, [order])[order.id] if detail else state,
        lock=offers.order_lock(db, order) if detail else None, **more)


def _rent(db: Session, order: Order) -> dict[str, Any]:
    span = loops.rent_period(db, order)
    return {} if span is None else {"rent_from": span[0], "rent_to": span[1]}


def _loop(db: Session, order: Order) -> Optional[NamedRef]:
    if order.loop_order_id is None:
        return None
    root = db.get(Order, order.loop_order_id)
    return NamedRef(object_id=root.object_id, name=root.title or orders.version_of(db, root)[0].name)


def _more(db: Session, order: Order) -> dict[str, Any]:
    """Was dazugehört, wofür er läuft, woraus ausgebaut wurde (E14) – nur einzeln."""
    parts = []
    children = orders.children(db, order.object_id)
    states = order_status.of(db, children)
    for o in children:
        done, total = steps.load(db, o).prog.count()
        parts.append(SubOrderOut(object_id=o.object_id, title=o.title or orders.version_of(db, o)[0].name, done=done,
                                 total=total, state=states[o.id], due=o.due))
    doc = db.get(Document, order.deadline_document_id) if order.deadline_document_id else None
    device = removals.device_of(db, order)
    return {"parts": parts, "deadline": NamedRef(object_id=doc.object_id, name=doc.name or doc.art) if doc else None,
            "device": NamedRef(object_id=device.object_id, name=record_labels.labels(db, [device.object_id])[
                device.object_id].name) if device else None}


@router.get("/orders", response_model=list[OrderOut])
def list_orders(q: str = Query("", max_length=200, description=(
                    "Ein Teil von Nummer oder Titel, oder die Person: ihr Name, ihre Firma, ihr Ort, ihr Telefon.")),
                limit: int = Query(200, ge=1, le=200, description="Höchstens so viele."),
                offset: int = Query(0, ge=0, description="Ab dem wievielten."),
                db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Die Aufträge, der jüngste zuerst – mit ``q`` nur, was Nummer, Titel oder Person trifft (Nummer und Titel zuerst)."""
    found = orders.listing(db, q, limit, offset)
    with reading.once():
        beleg.expect(found)
        reading.expect("record", (i for o in found for i in (o.party_object_id, o.company_object_id, o.belongs_to) if i))
        states = order_status.of(db, found)
        return [view(db, o, detail=False, state=states[o.id]) for o in found]


@router.get("/records/{object_id}/orders", response_model=list[PartyOrderOut])
def party_orders(object_id: int, db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Die Aufträge eines Kunden (Person oder Firma) mit Positionen, Preisen, Total und Zustand – höchstens 50, der jüngste zuerst."""
    found = orders.of_party(db, object_id)
    states, names = order_status.of(db, found), record_labels.labels(db, [o.party_object_id for o in found])
    return [_party_order(db, o, states[o.id], names[o.party_object_id].name) for o in found]


def _party_order(db: Session, o: Order, state: Optional[str], who: str) -> PartyOrderOut:
    voucher = beleg.voucher_of(db, o)
    lines = beleg.lines_of(db, voucher)
    return PartyOrderOut(
        object_id=o.object_id, name=o.title or orders.version_of(db, o)[0].name, created_at=o.created_at, due=o.due,
        party=NamedRef(object_id=o.party_object_id, name=who), state=order_states.word(state),
        currency=voucher.currency if voucher else None, net=sum(money.line_net(ln.quantity, ln.price, voucher.currency) for ln in lines) if lines else None,
        lines=[f"{ln.quantity.normalize():f} {ln.unit} {ln.text}, {ln.price}" for ln in lines])


@router.post("/orders", response_model=OrderOut, status_code=201)
def create_order(body: OrderIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Einen Auftrag nach einer freigegebenen Fassung einer Vorlage anlegen – Anlegen ist Freigeben."""
    return view(db, orders.create_by_hand(db, actor, body.model_dump(exclude_unset=True)))


@router.get("/inquiries/{message_id}/order", response_model=InquiryDraftOut)
def inquiry_draft(message_id: int, db: Session = DB, user: UserProfile = Depends(require_employee)):
    """Der Entwurf eines Auftrags aus einer Anfrage der Website – Person, Titel, Position; angelegt wird nichts."""
    d = wishes.draft(db, message_id, user)
    return InquiryDraftOut(party=d.party, title=d.title, template=d.template, text=d.text,
                           lines=[InquiryLineOut(text=ln.text, price=ln.price, article=ln.article) for ln in d.lines])


@router.get("/orders/{object_id}", response_model=OrderOut)
def get_order(object_id: int, db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Ein Auftrag mit Partei, Gesellschaft, Vorlage und Fassung, Terminen."""
    return view(db, orders.get(db, object_id))


@router.patch("/orders/{object_id}", response_model=OrderOut)
def update_order(object_id: int, body: OrderPatch, db: Session = DB,
                 _: UserProfile = Depends(require_employee)):
    """Titel, Termine, «gehört zu» oder «für die Firma · privat» eines Auftrags ändern – die Fassung bleibt (R24)."""
    found = orders.get(db, object_id)
    return view(db, orders.update(db, found, body.model_dump(exclude_unset=True)))
