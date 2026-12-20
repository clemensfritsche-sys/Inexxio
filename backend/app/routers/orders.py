"""Aufträge (Neubau E2, ``services/orders``) – Anlegen ist Freigeben (R24)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core.auth import require_employee
from ..core.database import DB
from ..domain import template as tpl
from ..models import Order, UserProfile
from ..schemas.common import NamedRef
from ..schemas.process import OrderIn, OrderOut, OrderPatch
from ..services import money as beleg
from ..services import offers, orders, record_labels, sites
from ..services.objects import version_nr

router = APIRouter(prefix="/api/v1/erp", tags=["orders"])


def view(db: Session, order: Order, *, detail: bool = True) -> OrderOut:
    """Der Auftrag, wie man ihn sieht – Partei, Gesellschaft, Vorlage mit Fassung, Termine; einzeln
    dazu das Schloss von T2 (in der Liste nicht – keine Abfrage je Zeile)."""
    version, found = orders.version_of(db, order)
    ids = [order.party_object_id, order.company_object_id, order.belongs_to]
    names = record_labels.labels(db, [i for i in ids if i])

    def ref(oid: int) -> NamedRef:
        rec = names.get(oid)
        return NamedRef(object_id=oid, name=rec.name if rec else "")

    firm = beleg.firm_of(db, order) if detail else None
    why = beleg.buyer_problem(db, order) if detail else None

    return OrderOut(
        object_id=order.object_id, title=order.title,
        party=ref(order.party_object_id), company=ref(order.company_object_id),
        template=NamedRef(object_id=found.object_id, name=version.name), version=version.n,
        business=order.business,
        firm=NamedRef(object_id=firm.object_id, name=sites.legal_name(firm) or "") if firm else None,
        may_buyer=detail and why is None, why_buyer=why,
        version_nr=version_nr(found.object_id, version.n),
        invoices_at_end=tpl.invoices_at_end(version.content),
        not_before=order.not_before, due=order.due,
        belongs_to=ref(order.belongs_to) if order.belongs_to else None,
        created_at=order.created_at,
        lock=offers.order_lock(db, order) if detail else None)


@router.get("/orders", response_model=list[OrderOut])
def list_orders(q: str = Query("", max_length=200, description="Nummer oder Titel (Teil)."),
                db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Die Aufträge, der jüngste zuerst – mit ``q`` nur, was Nummer oder Titel trifft."""
    return [view(db, o, detail=False) for o in orders.listing(db, q)]


@router.post("/orders", response_model=OrderOut, status_code=201)
def create_order(body: OrderIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Einen Auftrag nach einer freigegebenen Fassung einer Vorlage anlegen – Anlegen ist Freigeben."""
    return view(db, orders.create(db, actor, body.model_dump(exclude_unset=True)))


@router.get("/orders/{object_id}", response_model=OrderOut)
def get_order(object_id: int, db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Ein Auftrag mit Partei, Gesellschaft, Vorlage und Fassung, Terminen."""
    return view(db, orders.get(db, object_id))


@router.patch("/orders/{object_id}", response_model=OrderOut)
def update_order(object_id: int, body: OrderPatch, db: Session = DB,
                 _: UserProfile = Depends(require_employee)):
    """Titel, Termine oder «für die Firma · privat» eines Auftrags ändern – die Fassung bleibt (R24)."""
    found = orders.get(db, object_id)
    return view(db, orders.update(db, found, body.model_dump(exclude_unset=True)))
