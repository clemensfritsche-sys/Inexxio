"""Die Mappe zur Konformität an einem Stück (``services/conformity``). Schreiben ist nie ein Vorschlag der KI
(``handgriff._routes``): einordnen, beantworten und bestätigen tut ein Mensch."""

from typing import Any, Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..core import clock
from ..core.auth import require_employee
from ..core.database import DB
from ..domain import conformity as dk
from ..models import CompanySettings, ConformityEntry, Piece, UserProfile
from ..schemas.common import NamedRef
from ..schemas.conformity import CaseIn, ConformityOut, DataIn, EntryOut, PointIn, PointOut, TakeOverIn
from ..services import conformity, finish_papers, pieces, record_labels, sites, versions

router = APIRouter(prefix="/api/v1/erp/pieces/{object_id}/conformity", tags=["conformity"])


def _entry(e: Optional[ConformityEntry], names: dict[int, Any], again: bool = False) -> Optional[EntryOut]:
    if e is None:
        return None
    who = names.get(e.created_by or 0)
    return EntryOut(by=who.name if who else None, at=e.created_at, confirmed=e.confirmed, from_piece=e.from_piece,
                    again=again or not e.confirmed)


def _norms(db: Session, found: Piece) -> list[str]:
    """Was am Artikel steht und eine Norm mit Ausgabe ist – die Vorbelegung."""
    v = versions.by_n(db, found.article_object_id, found.version_n)
    return [x for x in ((v.content or {}).get("conformity") or [] if v is not None else []) if dk.norm_problem(x) is None]


def _view(db: Session, found: Piece) -> ConformityOut:
    got = conformity.folder(db, found)
    ke = finish_papers.conformity_of(db, found)
    firm: Optional[CompanySettings] = sites.by_object_id(db, found.company_object_id)
    signer = finish_papers.signer_of(db, firm)
    docs = {nr for r in got.rows if r.entry for nr in r.entry.value.get("documents") or []}
    names = record_labels.labels(db, docs | {e.created_by for e in got.entries.values() if e.created_by})
    points = []
    for r in got.rows:
        value = dict(r.entry.value) if r.entry else {}
        value.pop("basis", None)
        named = [NamedRef(object_id=nr, name=names[nr].name if nr in names else "") for nr in value.pop("documents", [])]
        points.append(PointOut(key=r.point.key, word=r.point.word, hint=r.point.hint, must=r.point.must, draft=r.point.draft,
                               documents=named, problem=r.problem, entry=_entry(r.entry, names, r.again), **value))
    case, data = got.value("case"), got.value("data")
    return ConformityOut(
        paper=got.paper.kind, sentence=got.paper.sentence, case=CaseIn(**case) if case else None,
        case_entry=_entry(got.entries.get("case"), names), data=DataIn(**data) if data else None,
        data_entry=_entry(got.entries.get("data"), names), points=points, missing=len(got.missing), state=ke.state,
        paper_doc=ke.number, locked=conformity.frozen_problem(db, found),
        alone=got.paper.kind == "own" and conformity.alone(db, got, signer.object_id if signer else None),
        asks_before=clock.today() < dk.LAW_FROM,
        order=pieces.running_order(db, found.object_id), norms=_norms(db, found) if data is None else [])


@router.get("", response_model=ConformityOut)
def read_conformity(object_id: int, db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Die Mappe zur Konformität eines Stücks: Einordnung, Angaben, je Punkt die Dokumente und was fehlt."""
    return _view(db, pieces.get(db, object_id))


@router.put("/case", response_model=ConformityOut)
def set_case(object_id: int, body: CaseIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Einordnen, was das Stück ist."""
    found = pieces.get(db, object_id)
    conformity.set_case(db, actor, found, body.model_dump())
    return _view(db, found)


@router.put("/data", response_model=ConformityOut)
def set_data(object_id: int, body: DataIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Die Angaben der Maschine."""
    found = pieces.get(db, object_id)
    conformity.set_data(db, actor, found, body.model_dump())
    return _view(db, found)


@router.put("/points/{point}", response_model=ConformityOut)
def set_point(object_id: int, point: str, body: PointIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Einen Punkt der Mappe beantworten."""
    found = pieces.get(db, object_id)
    conformity.set_point(db, actor, found, point, body.model_dump())
    return _view(db, found)


@router.post("/confirm/{point}", response_model=ConformityOut)
def confirm(object_id: int, point: str, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Eine übernommene Antwort für dieses Stück bestätigen."""
    found = pieces.get(db, object_id)
    conformity.confirm(db, actor, found, point)
    return _view(db, found)


@router.post("/take-over", response_model=ConformityOut)
def take_over(object_id: int, body: TakeOverIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Antworten von einem anderen Stück übernehmen – jede ist danach zu bestätigen."""
    found = pieces.get(db, object_id)
    conformity.take_over(db, actor, found, pieces.get(db, body.source))
    return _view(db, found)
