"""**Die Seite einer Mail nach aussen** – über ihren Link (``services/mail_link``). EINE Seite für
jede Mail mit Dokumenten: wer den Link hat, sieht ihre offenen Dokumente – eins oder mehrere; ein
**vertrauliches** nur, wer angemeldet im Schloss steht (``mail_link.opens``), sonst bittet die Seite
um die Anmeldung (``login``). Je Dokument handelt, wer auf der Seite ist (``mail_link.acting``):
unterschreiben oder ablehnen, wenn sie als Unterzeichner verlangt ist; eine offene Rechnung **online mit
Karte bezahlen** (``stripe_pay``: ``pay`` je Dokument, ``…/pay`` → das Zahlfeld auf der Seite, ``…/pay/{session}``
der Stand nach der Rückkehr; gebucht wird durch den Webhook oder die Rückkehr, je nachdem, was zuerst kommt); eine Offerte **annehmen** (``offers.accept_by_link``, Name Pflicht;
angemeldetes Personal nie für die Kundschaft, ``offers.link_problem``) und den Vertrag **widerrufen**, wo das Gesetz es
verlangt (``services/withdrawal``). Ist keins mehr
da: 410 mit einem Satz."""

from typing import Any, Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..core.actor import public
from ..core.auth import maybe_user
from ..core.database import DB
from ..models import Document, UserProfile
from ..schemas.documents import DeclineIn, PayIn, PayOut, PayStateOut, PublicMail, SignIn
from ..schemas.money import AcceptLinkIn, RejectLinkIn, WithdrawLinkIn
from ..services import credits, log, mail_link, offers, people, replacing, signing, stripe_pay, visitor, withdrawal
from ..domain.errors import NotFound, TooMany

router = APIRouter(prefix="/api/v1/public/document", tags=["public"])

#: Versuche einer Zusage je Link und Stunde – wie die anderen öffentlichen Türen (``services/visitor``).
ACCEPT_LIMIT = 10


def _one(db: Session, doc: Document, person: Optional[int],
         login: Optional[UserProfile] = None) -> dict[str, Any]:
    """Ein Dokument der Seite – mit seinen Unterschriften, wer handelt, ob es online bezahlt
    werden kann (``stripe_pay.offer``), bei einer gutgeschriebenen Rechnung was noch offen ist
    (``credits.credit_note``) und, bei einer Offerte, ob sie sich annehmen lässt (``offers.public``)."""
    return {**signing.view(db, doc, person), "pay": stripe_pay.offer(db, doc),
            "credit_note": credits.credit_note(db, doc), "replaced": replacing.is_replaced(db, doc), "offer": offers.public(db, doc, login)}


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
    return {"documents": [_one(db, d, seen.person, seen.login) for d in seen.docs], "person": seen.person,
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
    """**Unterschreiben** – endgültig; die Person bekommt gleich eine Bestätigung per Mail."""
    seen = _Seen(db, token, login)
    signing.sign_by_link(db, seen.link, seen.doc(nr), seen.person, data.image)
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


@router.post("/{token}/{nr}/pay", response_model=PayOut, dependencies=[public("link")])
def pay(token: str, nr: int, data: Optional[PayIn] = None, db: Session = DB,
        login: Optional[UserProfile] = LOGIN):
    """**Mit Karte bezahlen** – das Zahlfeld des Zahlungsdienstes auf dieser Seite, über den offenen
    Betrag einer Rechnung (``stripe_pay.checkout``); gebucht wird erst, was beim Dienst bezahlt ist."""
    seen = _Seen(db, token, login)
    lang = (data.lang if data else None) or "de"
    out = stripe_pay.checkout(db, seen.doc(nr), back=mail_link.url(token, lang), lang=lang)
    db.flush()
    return out


@router.post("/{token}/{nr}/pay/{session}", response_model=PayStateOut, dependencies=[public("link")])
def paid(token: str, nr: int, session: str, db: Session = DB, login: Optional[UserProfile] = LOGIN):
    """**Wie steht die Bezahlung?** – nach der Rückkehr vom Zahlfeld, gelesen beim Dienst; ist sie bezahlt
    und noch nicht gebucht, wird sie gebucht (``stripe_pay.returned``)."""
    seen = _Seen(db, token, login)
    return {"state": stripe_pay.returned(db, seen.doc(nr), session)}


@router.post("/{token}/{nr}/accept", response_model=PublicMail, dependencies=[public("link")])
def accept(token: str, nr: int, data: AcceptLinkIn, db: Session = DB,
           login: Optional[UserProfile] = LOGIN):
    """**Zahlungspflichtig annehmen** – mit dem eigenen Namen; genau einmal je Auftrag, nur die aktuelle,
    unveränderte und nicht abgelaufene Offerte (``offers.accept_problem``)."""
    busy = "Zu viele Versuche in kurzer Zeit – bitte später noch einmal oder rufen Sie uns an."
    if not visitor.allow_link("accept", token, ACCEPT_LIMIT):
        raise TooMany(busy)
    seen = _Seen(db, token, login)                 # ein erfundener Link endet hier (404) …
    if not visitor.allow_all("accept"):            # … und zählt nicht über alle Links
        raise TooMany(busy)
    offers.accept_by_link(db, seen.doc(nr), name=data.name, person=seen.person, login=seen.login)
    db.flush()
    return _page(db, seen)


@router.post("/{token}/{nr}/refuse", response_model=PublicMail, dependencies=[public("link")])
def reject(token: str, nr: int, data: RejectLinkIn, db: Session = DB,
           login: Optional[UserProfile] = LOGIN):
    """**Offerte ablehnen** – mit dem eigenen Namen, der Grund freiwillig; genau einmal je Offerte, nie nach
    der Zusage (``offers.reject_problem``). Bei uns wird daraus eine offene Nachricht."""
    busy = "Zu viele Versuche in kurzer Zeit – bitte später noch einmal oder rufen Sie uns an."
    if not visitor.allow_link("reject", token, ACCEPT_LIMIT):
        raise TooMany(busy)
    seen = _Seen(db, token, login)
    if not visitor.allow_all("reject"):
        raise TooMany(busy)
    offers.reject_by_link(db, seen.doc(nr), name=data.name, person=seen.person, reason=data.reason,
                          note=data.note, login=seen.login)
    db.flush()
    return _page(db, seen)


@router.post("/{token}/{nr}/withdraw", response_model=PublicMail, dependencies=[public("link")])
def withdraw(token: str, nr: int, data: WithdrawLinkIn, db: Session = DB,
             login: Optional[UserProfile] = LOGIN):
    """**Vertrag widerrufen** («Widerruf bestätigen») – mit dem eigenen Namen, genau einmal; der Eingang wird sofort
    per Mail bestätigt (``withdrawal.withdraw``). Gebremst nur je Link: ein Ansturm auf andere Links hält keine Frist auf."""
    if not visitor.allow_link("withdraw", token, ACCEPT_LIMIT):
        raise TooMany("Zu viele Versuche in kurzer Zeit – bitte später noch einmal oder schreiben Sie uns.")
    seen = _Seen(db, token, login)
    withdrawal.withdraw(db, seen.doc(nr), name=data.name, lang=data.lang, login=seen.login)
    db.flush()
    return _page(db, seen)
