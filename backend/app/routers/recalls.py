"""Der Rückruf: wer etwas Gesperrtes draussen hat, und «Kunde informiert» (``services/recall``, U137)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..core.auth import require_employee
from ..core.database import DB
from ..domain import policy
from ..domain import recall as dr
from ..models import CompanySettings, Order, Piece, UserProfile
from ..schemas.common import NamedRef
from ..schemas.recall import InformedIn, InformedUndoIn, RecallClearIn, RecallCustomer, RecallNoteOut, RecallOut, RecallThing
from ..services import people, piece_release, pieces, recall, record_labels

router = APIRouter(prefix="/api/v1/erp", tags=["pieces"])


def view(db: Session, object_id: int, viewer: UserProfile) -> list[RecallOut]:
    """Die Rückrufe an diesem Datensatz; ist er nur betroffen, allein sein Kunde und er."""
    found = [(r, recall.here(r, object_id)) for r in recall.at(db, object_id)]
    shown = [(r, own, [(c, c.things if own else [t for t in c.things if t.object_id == object_id]) for c in r.customers])
             for r, own in found]
    shown = [(r, own, [(c, ts) for c, ts in cs if ts]) for r, own, cs in shown]
    things = [t for *_, cs in shown for _, ts in cs for t in ts]
    orders = {o.id: o for o in db.query(Order).filter(Order.id.in_({t.order for t in things if t.order}))}
    nrs = {c.who for *_, cs in shown for c, _ in cs}
    parties = {t.person for t in things if t.person}
    names = record_labels.labels(db, nrs | parties | {o.object_id for o in orders.values()} | {t.object_id for t in things})
    phones = {i: p for m in (UserProfile, CompanySettings)
              for i, p in db.query(m.object_id, m.phone).filter(m.object_id.in_(nrs | parties)) if p}
    firm = dict(db.query(UserProfile.object_id, UserProfile.company_object_id).filter(UserProfile.object_id.in_(parties)).all())
    who = people.by_ids(db, {c.note.created_by for *_, cs in shown for c, _ in cs if c.note is not None and c.note.created_by})
    rest = pieces.facts_of(db, [t.piece for t in things if t.piece is not None])
    units = pieces.units(db, [t.piece for t in things if t.piece is not None])

    own_piece = db.query(Piece).filter(Piece.object_id == object_id).one_or_none() if any(own and r.block.n is None for r, own, _ in shown) else None
    lift = pieces.clearing(db, viewer, own_piece) if own_piece is not None and policy.may(viewer, piece_release.LIFT) else {}

    def ref(nr: int) -> NamedRef:
        return NamedRef(object_id=nr, name=(names[nr].name or "") if nr in names else "")

    def thing(t: recall.Thing) -> RecallThing:
        left = rest[t.piece.id].rest if t.piece is not None else None
        return RecallThing(object_id=t.object_id, name=ref(t.object_id).name, quantity=left if left != 1 else None,
                           unit=units[t.piece.id] if t.piece is not None else "",
                           order=ref(orders[t.order].object_id) if t.order in orders and t.piece is not None else None, informed=t.informed)

    def customer(c: recall.Customer, ts: list[recall.Thing]) -> RecallCustomer:
        person = next((t.person for t in reversed(ts) if t.person), None)
        n, by = c.note, who.get(c.note.created_by) if c.note is not None else None
        return RecallCustomer(
            customer=ref(c.who), contact=ref(person) if person and person != c.who and firm.get(person) == c.who else None,
            phone=phones.get(c.who) or (phones.get(person) if person else None), things=[thing(t) for t in ts],
            informed=all(t.informed for t in ts),
            note=RecallNoteOut(id=n.id, how=n.how, note=n.note, at=n.created_at,
                               by=NamedRef(object_id=by.object_id, name=people.name(by)) if by else None) if n is not None else None)
    return [RecallOut(block=r.block.key, object_id=r.block.object_id, name=r.block.name, at=r.block.at, reason=r.block.reason, here=own,
                      sentence=dr.sentence(r.count, len(r.customers)), stand=dr.stand(r.done, len(r.customers)),
                      customers=[customer(c, ts) for c, ts in cs], may_clear=r.block.mark_id in lift, clear_problem=lift.get(r.block.mark_id),
                      inform_problem=policy.problem(viewer, "recall.inform"))
            for r, own, cs in shown]


@router.get("/recalls/{object_id}", response_model=list[RecallOut])
def get_recalls(object_id: int, db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Rückruf an einem Stück oder Artikel: wer ausserhalb etwas Gesperrtes davon hat, mit Telefon, und wer schon informiert ist.
    An einem betroffenen Gerät steht, warum. Leer = niemand draussen."""
    return view(db, object_id, viewer)


@router.post("/recalls/{object_id}/informed", response_model=list[RecallOut])
def inform(object_id: int, body: InformedIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Festhalten, dass ein Kunde informiert ist – wie, und freiwillig eine Notiz."""
    recall.inform(db, actor, object_id, body.block, body.customer, body.things, body.how, body.note)
    return view(db, object_id, actor)


@router.post("/recalls/{object_id}/informed/undo", response_model=list[RecallOut])
def undo(object_id: int, body: InformedUndoIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Ein «informiert» aus Versehen zurücknehmen – beides bleibt im Verlauf."""
    recall.undo(db, actor, object_id, body.id)
    return view(db, object_id, actor)


@router.post("/recalls/{object_id}/clear", response_model=list[RecallOut])
def clear(object_id: int, body: RecallClearIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """«Rückruf aufheben»: Fehlalarm, und das Stück ist schon gegriffen oder verschrottet. Nur «Büro» oder der Admin,
    bei Sicherheitsrelevantem die zweite Person."""
    pieces.clear(db, actor, pieces.get(db, object_id), body.reason, int(body.block) if body.block.isdecimal() else 0)
    return view(db, object_id, actor)
