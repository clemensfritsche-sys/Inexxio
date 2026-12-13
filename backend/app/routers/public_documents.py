"""**Die Seite einer Mail nach aussen** – über ihren Link, ohne Anmeldung (``services/mail_link``).
EINE Seite für jede Mail mit Dokumenten: wer den Link hat, sieht die Dokumente dieser Mail – eins
oder mehrere. Je Dokument handelt die Person, für die der Link ist (``mail_link.person``):
unterschreiben oder ablehnen, wenn sie als Unterzeichner verlangt ist; ist es ein **Papier eines
Belegs** (Offerte, Rechnung …), annehmen oder ablehnen, wenn sie die Partei ist – mit denselben
Verben wie im ERP (``voucher_docs.public_act``, ``can`` ist die Tür). **Bezahlen** kann jeder mit
dem Link. Ist keins mehr da: 410 mit einem Satz."""

from typing import Any, Optional

from fastapi import APIRouter
from sqlalchemy.orm import Session

from ..core.actor import public
from ..core.database import DB
from ..models import Document, MailLink, Order
from ..schemas.documents import DeclineIn, PublicMail, SignIn
from ..schemas.process import PaymentSetup
from ..services import log, mail_link, signing, stripe_pay, voucher_docs
from ..domain.errors import Conflict, NotFound

router = APIRouter(prefix="/api/v1/public/document", tags=["public"])


def _one(db: Session, doc: Document, person: Optional[int]) -> dict[str, Any]:
    """Ein Dokument der Seite – und, bei einem Papier eines Belegs, der Vorgang (dann zeigt sie
    das aktuelle Papier dieser Partei)."""
    out = signing.view(db, doc, person)
    found = voucher_docs.deal_of(db, doc)
    if found is not None:
        deal = voucher_docs.public_view(db, *found, person)
        out["html"] = deal.pop("html")
        out["deal"] = deal
    return out


def _page(db: Session, link: MailLink) -> dict[str, Any]:
    person = mail_link.person(db, link)
    docs = signing.usable(db, mail_link.documents(db, link))
    return {"documents": [_one(db, d, person) for d in docs], "person": person}


def _doc(db: Session, link: MailLink, nr: int) -> Document:
    """Das Dokument ``nr`` – nur, wenn die Mail es nennt."""
    doc = next((d for d in mail_link.documents(db, link) if d.object_id == nr), None)
    if doc is None:
        raise NotFound("Dieses Dokument gehört nicht zu diesem Link.")
    return doc


@router.get("/{token}", response_model=PublicMail, dependencies=[public("link")])
def view(token: str, db: Session = DB):
    """Die Seite einer Mail – **geöffnet** steht im Log (``document.viewed``, je Dokument, mit
    der Person des Links)."""
    link = mail_link.by_token(db, token)
    out = _page(db, link)
    for d in out["documents"]:
        log.event(db, "document.viewed", d["object_id"], {"person": out["person"]},
                  table="mail_links", row=link.id)
    db.flush()
    return out


@router.post("/{token}/{nr}/sign", response_model=PublicMail, dependencies=[public("link")])
def sign(token: str, nr: int, data: SignIn, db: Session = DB):
    """**Unterschreiben** – endgültig."""
    link = mail_link.by_token(db, token)
    signing.sign(db, _doc(db, link, nr), mail_link.person(db, link), data.image)
    db.flush()
    return _page(db, link)


@router.post("/{token}/{nr}/decline", response_model=PublicMail, dependencies=[public("link")])
def decline(token: str, nr: int, data: DeclineIn, db: Session = DB):
    """**Die Unterschrift ablehnen** – mit Grund; danach unterschreibt niemand mehr."""
    link = mail_link.by_token(db, token)
    signing.decline(db, _doc(db, link, nr), mail_link.person(db, link), data.reason)
    db.flush()
    return _page(db, link)


def _deal(db: Session, link: MailLink, nr: int):
    found = voucher_docs.deal_of(db, _doc(db, link, nr))
    if found is None:
        raise Conflict("Dieses Dokument ist kein Angebot und keine Rechnung.")
    return found


@router.post("/{token}/{nr}/agree", response_model=PublicMail, dependencies=[public("link")])
def agree(token: str, nr: int, db: Session = DB):
    """**Die Offerte annehmen** – als die Partei; die Auftragsbestätigung geht hinaus."""
    link = mail_link.by_token(db, token)
    voucher_docs.public_act(db, *_deal(db, link, nr), "agree", mail_link.person(db, link))
    db.flush()
    return _page(db, link)


@router.post("/{token}/{nr}/reject", response_model=PublicMail, dependencies=[public("link")])
def reject(token: str, nr: int, db: Session = DB):
    """**Die Offerte ablehnen** – als die Partei."""
    link = mail_link.by_token(db, token)
    voucher_docs.public_act(db, *_deal(db, link, nr), "reject", mail_link.person(db, link))
    db.flush()
    return _page(db, link)


@router.post("/{token}/{nr}/payment", response_model=PaymentSetup, dependencies=[public("link")])
def payment(token: str, nr: int, db: Session = DB):
    """**Mit Karte bezahlen** – die Zahlungsabsicht über den offenen Betrag; jeder mit dem Link.
    Gebucht wird erst, wenn der Zahlungsdienst es meldet."""
    link = mail_link.by_token(db, token)
    row, rec = _deal(db, link, nr)
    if "pay_online" not in voucher_docs.public_view(db, row, rec)["actions"]:
        raise Conflict("Hier ist nichts mit Karte zu bezahlen.")
    order = db.query(Order).filter(Order.id == row.order_id).first()
    return PaymentSetup(**stripe_pay.prepare(db, row=row, order=order,
                                             viewer=voucher_docs.party_user(db, rec)))
