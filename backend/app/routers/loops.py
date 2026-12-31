"""Wiederholung, Miete und «Ware fehlt» (Neubau E15, ``services/loops`` · ``supply``)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..core.auth import require_employee
from ..core.database import DB
from ..models import Order, UserProfile
from ..schemas.common import NamedRef
from ..schemas.loop import LoopDeviceOut, LoopEndIn, LoopIn, LoopOut, LoopReasonIn, LoopSkipIn, OrderDropIn, OrderedIn, SupplyOut
from ..services import loops, orders, record_labels, supply

router = APIRouter(prefix="/api/v1/erp", tags=["loops"])


def _view(db: Session, order: Order) -> LoopOut:
    got = loops.view(db, order)
    held = got.pop("devices", [])
    names = record_labels.labels(db, [d["piece"].object_id for d in held])
    return LoopOut(**got, devices=[LoopDeviceOut(
        piece=NamedRef(object_id=d["piece"].object_id, name=names[d["piece"].object_id].name), since=d["since"])
        for d in held])


@router.get("/orders/{object_id}/loop", response_model=LoopOut)
def read_loop(object_id: int, db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Die Wiederholung eines Auftrags bzw. der Mietvertrag: Takt, Termine, wann der nächste entsteht und warum."""
    return _view(db, orders.get(db, object_id))


@router.post("/orders/{object_id}/loop", response_model=LoopOut, status_code=201)
def start_loop(object_id: int, body: LoopIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Einen Auftrag wiederholen (Lieferabo, Wartung, eigene Arbeit ohne Rechnung; mit einer Position «Vermietung» ein Mietvertrag)."""
    order = orders.get(db, object_id)
    loops.start(db, actor, order, every=body.every, first=body.first_on, until=body.until)
    return _view(db, order)


@router.post("/orders/{object_id}/loop/next", response_model=LoopOut, status_code=201)
def next_loop(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Den nächsten Auftrag einer Wiederholung jetzt anlegen, auch wenn es früh ist oder Ware fehlt."""
    order = orders.get(db, object_id)
    loops.create_next(db, actor, order)
    return _view(db, order)


@router.post("/orders/{object_id}/loop/skip", response_model=LoopOut)
def skip_loop(object_id: int, body: LoopSkipIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Den nächsten Termin einer Wiederholung auslassen, mit Grund (nie bei einer Miete)."""
    order = orders.get(db, object_id)
    loops.skip(db, actor, order, body.on, body.reason)
    return _view(db, order)


@router.post("/orders/{object_id}/loop/end", response_model=LoopOut)
def end_loop(object_id: int, body: LoopEndIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Eine Wiederholung oder Miete kündigen zum Datum, mit Grund; was schon angelegt ist, bleibt."""
    order = orders.get(db, object_id)
    loops.end(db, actor, order, body.on, body.reason)
    return _view(db, order)


@router.post("/orders/{object_id}/loop/keep", response_model=LoopOut)
def keep_loop(object_id: int, body: LoopReasonIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Trotz Mahnung weiterliefern bzw. weitervermieten, mit Grund – gilt bis zur nächsten Mahnung."""
    order = orders.get(db, object_id)
    loops.keep(db, actor, order, body.reason)
    return _view(db, order)


@router.get("/articles/{object_id}/supply", response_model=SupplyOut)
def read_supply(object_id: int, db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Was von einem Artikel für die nächsten Wiederholungen fehlt, bis wann bestellen, was unterwegs ist."""
    return supply.view(db, object_id)


@router.post("/articles/{object_id}/ordered", response_model=SupplyOut, status_code=201)
def mark_ordered(object_id: int, body: OrderedIn, db: Session = DB, _: UserProfile = Depends(require_employee)):
    """«Bestellt»: eine Menge ist unterwegs – die Meldung ruht, bis sie da sein müsste."""
    supply.ordered(db, object_id, body.quantity)
    return supply.view(db, object_id)


@router.post("/articles/{object_id}/ordered/{order_id}/drop", response_model=SupplyOut)
def drop_ordered(object_id: int, order_id: int, body: OrderDropIn, db: Session = DB,
                 _: UserProfile = Depends(require_employee)):
    """«Kommt nicht mehr»: was von einer Bestellung noch fehlt, ist nicht mehr unterwegs – mit Grund."""
    supply.drop(db, object_id, order_id, body.reason)
    return supply.view(db, object_id)
