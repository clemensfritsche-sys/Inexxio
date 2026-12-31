"""Termine und Woche, Fristen, Ausbau, Kosten und Anlagen (Neubau E14, ``services/planning`` · ``deadlines`` ·
``removals`` · ``costing`` · ``assets``)."""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core.auth import require_admin, require_employee
from ..core.database import DB
from ..domain import assets as da
from ..domain import policy
from ..models import UserProfile
from ..schemas.common import NamedRef
from ..schemas.planning import (AssetIn, AssetOut, AssetRowOut, CostOut, DateIn, DeadlineOut, DropDeadlineIn, InsideOut,
                                NextCheckOut, RegisterOut, ResultOut, RetireIn, StepDateOut, VoidIn, WeekOut)
from ..services import assets, costing, deadlines, orders, people, pieces, planning, record_labels, removals, versions

router = APIRouter(prefix="/api/v1/erp", tags=["planning"])


# ─── Termine ────────────────────────────────────────────────────────────────────────────────────────

def _dates(db: Session, object_id: int) -> list[StepDateOut]:
    order = orders.get(db, object_id)
    rows = planning.dates_of(db, [order.id])[order.id]
    names = record_labels.labels(db, {p for r in rows.values() for p in r.people})
    by = people.names(db, {r.created_by for r in rows.values() if r.created_by})
    return [StepDateOut(step=n, day=r.day, until=r.until, reason=r.reason, by=by.get(r.created_by) if r.created_by else None,
                        people=[NamedRef(object_id=p, name=names[p].name if p in names else None) for p in r.people])
            for n, r in sorted(rows.items())]


@router.get("/orders/{object_id}/dates", response_model=list[StepDateOut])
def read_dates(object_id: int, db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Die Termine eines Auftrags, je Schritt höchstens einer."""
    return _dates(db, object_id)


@router.put("/orders/{object_id}/steps/{n}/date", response_model=list[StepDateOut])
def set_date(object_id: int, n: int, body: DateIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Den Termin eines offenen Schritts setzen, ändern oder (ohne Tag) entfernen – er ordnet nur, gesperrt
    wird nichts. Mit `reason` heisst er «Ich muss warten»: worauf, und weiter am `day`."""
    planning.set_date(db, actor, orders.get(db, object_id), n, day=body.day, until=body.until, people_nrs=body.people,
                      reason=body.reason)
    return _dates(db, object_id)


@router.get("/week", response_model=WeekOut)
def read_week(day: Optional[date] = Query(None, description="Ein Tag der Woche; leer = heute."), db: Session = DB,
              _: UserProfile = Depends(require_employee)):
    """Die Woche: je Tag die geplanten Schritte mit Hinweisen, wer fehlt, was fertig sein soll."""
    return planning.week(db, day)


# ─── Fristen ────────────────────────────────────────────────────────────────────────────────────────

@router.get("/deadlines/{object_id}", response_model=list[DeadlineOut])
def read_deadlines(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Die Fristen an einem Stück, einer Person oder einer Firma – aus den Dokumenten mit «gültig bis»."""
    return deadlines.view(db, actor, object_id)


@router.post("/deadlines/{object_id}/drop", response_model=list[DeadlineOut])
def drop_deadline(object_id: int, body: DropDeadlineIn, db: Session = DB,
                  actor: UserProfile = Depends(require_employee)):
    """Eine Frist erledigen – abgelöst durch ein neues Papier (`by`), oder nicht mehr erinnern mit Grund; nur für dieses
    «gültig bis»."""
    deadlines.drop(db, actor, object_id, body.document, body.reason, body.by)
    return deadlines.view(db, actor, object_id)


@router.get("/pieces/{object_id}/next-check", response_model=NextCheckOut)
def next_check(object_id: int, day: Optional[date] = Query(None, description="Geprüft am; leer = heute."),
               db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Was das Prüfintervall des Artikels als nächstes «gültig bis» vorschlägt."""
    return deadlines.proposal(db, pieces.get(db, object_id), day)


@router.get("/pieces/{object_id}/inside", response_model=list[InsideOut])
def read_inside(object_id: int, db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Was laut ERP noch in einem Gerät steckt – daraus wählt man beim Ausbau."""
    rows = removals.inside(db, pieces.get(db, object_id))
    names = record_labels.labels(db, [x.source.object_id for x in rows])
    out = []
    for x in rows:
        v = versions.by_n(db, x.source.article_object_id, x.source.version_n)
        nr = x.source.object_id
        out.append(InsideOut(use=x.use.id, piece=NamedRef(object_id=nr, name=names[nr].name if nr in names else None),
                             quantity=x.left, unit=str((v.content or {}).get("unit") or "") if v else "",
                             whole=x.left == x.use.quantity == x.source.content))
    return out


# ─── Kosten und Anlagen – nur der Admin ─────────────────────────────────────────────────────────────

@router.get("/orders/{object_id}/costs", response_model=CostOut, openapi_extra=policy.PRIVATE_ROUTE)
def read_costs(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Was ein Auftrag kostet und was bleibt – mit allen, die zu ihm gehören."""
    return costing.of_order(db, actor, object_id)


@router.get("/companies/{object_id}/result", response_model=ResultOut, openapi_extra=policy.PRIVATE_ROUTE)
def read_result(object_id: int, year: Optional[int] = Query(None, ge=2026, le=2100, description="Das Jahr; leer = dieses."),
                db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Das Jahr einer eigenen Gesellschaft: Umsatz, Kosten, was bleibt, und die Zeit ohne Auftrag."""
    return costing.result(db, actor, object_id, year)


@router.get("/companies/{object_id}/assets", response_model=RegisterOut, openapi_extra=policy.PRIVATE_ROUTE)
def read_register(object_id: int, day: Optional[date] = Query(None, description="Der Stichtag; leer = heute."),
                  db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Das Verzeichnis der Anlagen einer eigenen Gesellschaft an einem Stichtag."""
    return assets.register(db, actor, object_id, day)


def _asset(db: Session, actor: UserProfile, object_id: int) -> AssetOut:
    got = assets.view(db, actor, pieces.get(db, object_id))
    rows = [AssetRowOut(id=r.id, asset_class=r.asset_class, word=da.CLASSES[r.asset_class].word, day=r.day,
                        value=r.value, rate=r.rate, opening=r.opening, reason=r.reason) for r in got.pop("rows")]
    return AssetOut(rows=rows, **got)


@router.get("/pieces/{object_id}/asset", response_model=AssetOut, openapi_extra=policy.PRIVATE_ROUTE)
def read_asset(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Die Anlage an einem Betriebsmittel: Anschaffung, Buchwert, Abschreibung, Abgang."""
    return _asset(db, actor, object_id)


@router.post("/pieces/{object_id}/asset", response_model=AssetOut, openapi_extra=policy.PRIVATE_ROUTE)
def enter_asset(object_id: int, body: AssetIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Eine Anschaffung oder Investition als Anlage eintragen oder berichtigen."""
    assets.enter(db, actor, pieces.get(db, object_id), body.model_dump())
    return _asset(db, actor, object_id)


@router.post("/pieces/{object_id}/asset/retire", response_model=AssetOut, openapi_extra=policy.PRIVATE_ROUTE)
def retire_asset(object_id: int, body: RetireIn, db: Session = DB, actor: UserProfile = Depends(require_admin)):
    """Den Abgang einer Anlage eintragen (verkauft, eingetauscht, verloren) – verschrottet geht sie von selbst ab."""
    assets.retire(db, actor, pieces.get(db, object_id), body.day, body.proceeds, body.replaces)
    return _asset(db, actor, object_id)


@router.post("/pieces/{object_id}/asset/{row_id}/void", response_model=AssetOut, openapi_extra=policy.PRIVATE_ROUTE)
def void_asset(object_id: int, row_id: int, body: VoidIn, db: Session = DB,
               actor: UserProfile = Depends(require_admin)):
    """Einen Eintrag einer Anlage entfernen – mit Grund."""
    assets.void(db, actor, pieces.get(db, object_id), row_id, body.reason)
    return _asset(db, actor, object_id)
