"""**Die Seite einer Mail nach aussen** – über ihren Link (``services/mail_link``). EINE Seite für
jede Mail mit Dokumenten: wer den Link hat, sieht ihre offenen Dokumente – eins oder mehrere; ein
**vertrauliches** nur, wer angemeldet im Schloss steht (``mail_link.opens``), sonst bittet die Seite
um die Anmeldung (``login``). Je Dokument handelt, wer auf der Seite ist (``mail_link.acting``):
unterschreiben oder ablehnen, wenn sie als Unterzeichner verlangt ist; ist es ein **Papier eines
Belegs** (Offerte, Rechnung …), annehmen oder ablehnen, wenn sie die Partei ist – mit denselben
Verben wie im ERP (``voucher_docs.public_act``, ``can`` ist die Tür). **Bezahlen** kann jeder mit
dem Link. Ist keins mehr da: 410 mit einem Satz."""

from typing import Any, Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..core.actor import public
from ..core.auth import maybe_user
from ..core.database import DB
from ..models import Document, Order, UserProfile
from ..schemas.documents import DeclineIn, PublicMail, SignIn
from ..schemas.process import PaymentSetup
from ..services import log, mail_link, people, signing, stripe_pay, voucher_docs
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


#: Wer angemeldet ist – oder niemand (die Seite geht auch ohne).
LOGIN = Depends(maybe_user)


class _Seen:
    """Was der Link für diesen Aufruf ist: die Dokumente, die er öffnet, und wer handelt."""

    def __init__(self, db: Session, token: str, login: Optional[UserProfile]):
        login = login if isinstance(login, UserProfile) else None    # direkt gerufen: niemand
        self.link = mail_link.by_token(db, token)
        everything = signing.usable(db, mail_link.documents(db, self.link))
        self.docs = mail_link.opens(everything, login)
        self.hidden = len(self.docs) < len(everything)
        if not self.docs and login is not None:
            raise NotFound("Diesen Link gibt es nicht.")
        self.person = mail_link.acting(db, self.link, everything, login)
        self.login = login

    def doc(self, nr: int) -> Document:
        """Das Dokument ``nr`` – nur, wenn die Mail es nennt und der Link es öffnet."""
        found = next((d for d in self.docs if d.object_id == nr), None)
        if found is None:
            raise NotFound("Dieses Dokument gehört nicht zu diesem Link.")
        return found


def _page(db: Session, seen: _Seen) -> dict[str, Any]:
    who = people.by_object_id(db, seen.person) if seen.person else None
    return {"documents": [_one(db, d, seen.person) for d in seen.docs], "person": seen.person,
            "person_name": people.name(who) if who else None,
            "login": seen.hidden and seen.login is None}


@router.get("/{token}", response_model=PublicMail, dependencies=[public("link")])
def view(token: str, db: Session = DB, login: Optional[UserProfile] = LOGIN):
    """Die Seite einer Mail – **geöffnet** steht im Log (``document.viewed``, je Dokument, mit
    der Person, die handelt)."""
    seen = _Seen(db, token, login)
    out = _page(db, seen)
    for d in out["documents"]:
        log.event(db, "document.viewed", d["object_id"], {"person": out["person"]},
                  table="mail_links", row=seen.link.id)
    db.flush()
    return out


@router.post("/{token}/{nr}/sign", response_model=PublicMail, dependencies=[public("link")])
def sign(token: str, nr: int, data: SignIn, db: Session = DB,
         login: Optional[UserProfile] = LOGIN):
    """**Unterschreiben** – endgültig."""
    seen = _Seen(db, token, login)
    signing.sign(db, seen.doc(nr), seen.person, data.image)
    db.flush()
    return _page(db, seen)


@router.post("/{token}/{nr}/decline", response_model=PublicMail, dependencies=[public("link")])
def decline(token: str, nr: int, data: DeclineIn, db: Session = DB,
            login: Optional[UserProfile] = LOGIN):
    """**Die Unterschrift ablehnen** – mit Grund; danach unterschreibt niemand mehr."""
    seen = _Seen(db, token, login)
    signing.decline(db, seen.doc(nr), seen.person, data.reason)
    db.flush()
    return _page(db, seen)


def _deal(seen: _Seen, db: Session, nr: int):
    found = voucher_docs.deal_of(db, seen.doc(nr))
    if found is None:
        raise Conflict("Dieses Dokument ist kein Angebot und keine Rechnung.")
    return found


@router.post("/{token}/{nr}/agree", response_model=PublicMail, dependencies=[public("link")])
def agree(token: str, nr: int, db: Session = DB, login: Optional[UserProfile] = LOGIN):
    """**Die Offerte annehmen** – als die Partei; die Auftragsbestätigung geht hinaus."""
    seen = _Seen(db, token, login)
    voucher_docs.public_act(db, *_deal(seen, db, nr), "agree", seen.person)
    db.flush()
    return _page(db, seen)


@router.post("/{token}/{nr}/reject", response_model=PublicMail, dependencies=[public("link")])
def reject(token: str, nr: int, db: Session = DB, login: Optional[UserProfile] = LOGIN):
    """**Die Offerte ablehnen** – als die Partei."""
    seen = _Seen(db, token, login)
    voucher_docs.public_act(db, *_deal(seen, db, nr), "reject", seen.person)
    db.flush()
    return _page(db, seen)


@router.post("/{token}/{nr}/payment", response_model=PaymentSetup, dependencies=[public("link")])
def payment(token: str, nr: int, db: Session = DB, login: Optional[UserProfile] = LOGIN):
    """**Mit Karte bezahlen** – die Zahlungsabsicht über den offenen Betrag; jeder, dem der Link
    das Dokument öffnet. Gebucht wird erst, wenn der Zahlungsdienst es meldet."""
    seen = _Seen(db, token, login)
    row, rec = _deal(seen, db, nr)
    if "pay_online" not in voucher_docs.public_view(db, row, rec)["actions"]:
        raise Conflict("Hier ist nichts mit Karte zu bezahlen.")
    order = db.query(Order).filter(Order.id == row.order_id).first()
    return PaymentSetup(**stripe_pay.prepare(db, row=row, order=order,
                                             viewer=voucher_docs.party_user(db, rec)))
