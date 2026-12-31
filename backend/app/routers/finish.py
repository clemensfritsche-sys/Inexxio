"""Der Schluss eines Auftrags (Neubau E13, ``services/finish`` · ``finish_papers`` · ``proofs``)."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..core import clock
from ..core.auth import require_employee
from ..core.database import DB
from ..models import UserProfile
from ..schemas.common import NamedRef
from ..schemas.finish import (ClaimOut, CompanyFinishOut, ConformityIn, FinishIn, FinishOut, FinishUndoIn, PieceIn, ProofConfirmIn,
                              ProofRuleIn, ProofRulesIn, ProtocolIn, ShortIn, SignerIn)
from ..schemas.money import MoneyOut
from ..services import finish, finish_papers, money, orders, proofs, sites

router = APIRouter(prefix="/api/v1/erp", tags=["finish"])


@router.get("/orders/{object_id}/finish", response_model=FinishOut)
def read_finish(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Der Schluss eines Auftrags: je Stück der Stand, wohin es kann und warum nicht, die Papiere, die Befunde."""
    return finish.view(db, actor, orders.get(db, object_id))


@router.post("/orders/{object_id}/finish", response_model=FinishOut)
def do_finish(object_id: int, body: FinishIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Ein Stück abschliessen – gut dorthin, wo die Vorlage es will, gesperrt bleibt es oder geht zum Kunden zurück;
    ohne Scan mit Grund."""
    order = orders.get(db, object_id)
    finish.finish(db, actor, order, body.piece, body.target, holder=body.holder, scanned=body.scanned,
                  reason=body.reason, risk=body.risk)
    return finish.view(db, actor, order)


@router.post("/orders/{object_id}/finish/{finish_id}/undo", response_model=FinishOut)
def undo_finish(object_id: int, finish_id: int, body: FinishUndoIn, db: Session = DB,
                actor: UserProfile = Depends(require_employee)):
    """Einen Schluss zurücknehmen – mit Grund; nur, solange das Stück auf keiner Position und keinem Lieferschein
    steht und die Schlussrechnung nicht gestellt ist."""
    order = orders.get(db, object_id)
    finish.undo(db, actor, order, finish_id, body.reason)
    return finish.view(db, actor, order)


@router.post("/orders/{object_id}/finish/delivery", response_model=FinishOut)
def make_delivery(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Den Lieferschein erstellen – über die gelieferten Stücke, die auf keinem stehen."""
    order = orders.get(db, object_id)
    finish_papers.make_delivery(db, actor, order)
    return finish.view(db, actor, order)


@router.post("/orders/{object_id}/finish/protocol", response_model=FinishOut)
def make_protocol(object_id: int, body: ProtocolIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Prüfprotokolle erstellen – je Stück, das durch jeden Schritt ist, ein eigenes, auch am Stück; mit «gültig bis»
    löst es die bisherige Frist ab."""
    order = orders.get(db, object_id)
    finish_papers.make_protocol(db, actor, order, [r.model_dump() for r in body.rows])
    return finish.view(db, actor, order)


@router.post("/orders/{object_id}/finish/conformity", response_model=FinishOut)
def make_conformity(object_id: int, body: ConformityIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Die Konformitätserklärung eines Stücks erstellen – in der gewählten Sprache, mit einem Block für die bevollmächtigte Person; sie gilt
    erst unterschrieben."""
    order = orders.get(db, object_id)
    finish_papers.make_conformity(db, actor, order, body.piece, body.language)
    return finish.view(db, actor, order)


@router.post("/orders/{object_id}/proofs/{fact_id}/confirm", response_model=FinishOut)
def confirm_proof(object_id: int, fact_id: int, body: ProofConfirmIn, db: Session = DB,
                  actor: UserProfile = Depends(require_employee)):
    """Einen Befund ohne Nachweis bestätigen – eine Person mit gültigem Nachweis (nie, wer es machte) oder der Admin,
    mit Grund."""
    order = orders.get(db, object_id)
    proofs.confirm(db, actor, order, fact_id, body.reason)
    return finish.view(db, actor, order)


@router.post("/orders/{object_id}/lines/{line_id}/pieces", response_model=MoneyOut)
def add_line_piece(object_id: int, line_id: int, body: PieceIn, db: Session = DB,
                   actor: UserProfile = Depends(require_employee)):
    """Ein geliefertes Stück auf eine Position – nie gesperrt, höchstens auf einer, die Menge reicht; bis zur
    Schlussrechnung."""
    finish.assign(db, actor, orders.get(db, object_id), line_id, body.piece)
    return money.view(db, object_id, actor)


@router.delete("/orders/{object_id}/lines/{line_id}/pieces/{piece}", response_model=MoneyOut)
def drop_line_piece(object_id: int, line_id: int, piece: int, db: Session = DB,
                    actor: UserProfile = Depends(require_employee)):
    """Ein Stück von einer Position nehmen – bis zur Schlussrechnung."""
    finish.remove(db, actor, orders.get(db, object_id), line_id, piece)
    return money.view(db, object_id, actor)


@router.post("/orders/{object_id}/lines/{line_id}/delivered", response_model=MoneyOut)
def bill_delivered(object_id: int, line_id: int, body: ShortIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Nur das Gelieferte verrechnen: die Position zählt danach, was gut geliefert und ihr zugeordnet ist (18 statt 20); ist von
    ihr nichts geliefert, fällt sie weg, solange sonst etwas zu verrechnen bleibt – auch
    nach der Zusage, mit Grund, erst wenn jedes Stück abgeschlossen ist, bis zur Schlussrechnung."""
    finish.bill_delivered(db, actor, orders.get(db, object_id), line_id, body.reason)
    return money.view(db, object_id, actor)


def _company(db: Session, object_id: int) -> CompanyFinishOut:
    firm = sites.require_own(db, object_id)
    signer = finish_papers.signer_of(db, firm) if firm.conformity_signer_object_id else None
    otherwise = finish_papers.signer_of(db, None)
    return CompanyFinishOut(rules=[ProofRuleIn(skill=k, art=v) for k, v in proofs.rules_of(firm).items()],
                            signer=firm.conformity_signer_object_id,
                            signer_name=signer.display_name if signer else None,
                            signer_default=NamedRef(object_id=otherwise.object_id, name=otherwise.display_name) if otherwise else None,
                            signer_function=firm.conformity_signer_function)


@router.get("/companies/{object_id}/finish", response_model=CompanyFinishOut)
def read_company_finish(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Die Fähigkeiten mit Nachweis und wer Konformitätserklärungen unterschreibt – an einer eigenen Gesellschaft."""
    return _company(db, object_id)


@router.put("/companies/{object_id}/finish/proofs", response_model=CompanyFinishOut)
def set_proof_rules(object_id: int, body: ProofRulesIn, db: Session = DB,
                    actor: UserProfile = Depends(require_employee)):
    """Welche Fähigkeit einen Nachweis braucht und welche Art von Dokument ihn trägt – nur der Admin."""
    proofs.set_rules(db, actor, object_id, [r.model_dump() for r in body.rules])
    return _company(db, object_id)


@router.put("/companies/{object_id}/finish/signer", response_model=CompanyFinishOut)
def set_signer(object_id: int, body: SignerIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Wer Konformitätserklärungen unterschreibt – nur der Admin; leer = der Admin."""
    finish_papers.set_signer(db, actor, object_id, body.person, body.function)
    return _company(db, object_id)


@router.get("/companies/{object_id}/claims", response_model=list[ClaimOut])
def read_claims(object_id: int, year: Optional[int] = Query(None, ge=2000, le=2100), db: Session = DB,
                actor: UserProfile = Depends(require_employee)):
    """Die Garantiefälle eines Jahres an einer eigenen Gesellschaft – Auftrag, Stück, Tag, Stunden des Auftrags."""
    sites.require_own(db, object_id)
    return finish.claims(db, object_id, year or clock.today().year)
