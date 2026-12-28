"""►►► **Senden – Dokumente gehen in einer Mail hinaus** (Änderungsakte U20, Durchlauf 2,
``docs/history/konzept/senden-bauplan.md``). ◄◄◄

Es gibt EINE Eingabe: die Mail an einer Person (``communication.create``). Was sie hinausträgt,
sagt sie selbst:

* ``documents`` – Dokumente, die schon da sind. Sie stehen als «Betrifft» an der Mail, die Mail
  bekommt ihren Link und den einen Knopf («… ansehen», ``mail_link``).
* ``invoice`` – «Freigeben und senden»: die Rechnung eines Auftrags wird mit der Mail gestellt,
  ihr Papier geht hinaus wie ein Dokument (``invoice_paper``; das Geld meldet sich in ``INVOICE``
  an, dieses Modul kennt es nicht). **In der Vorschau der Mail** (``PREVIEW``) entsteht nur ein
  Papier ohne Nummer – nie ein Dokument, nie eine gezogene Nummer.

**Vertraulich** geht nur, wenn alle Empfänger im Schloss stehen (``send_problem`` ↔
``assert_send``); die Mail erbt das Schloss. **Um eine Unterschrift gebeten** wird, wer einen
Unterschriftsblock auf dem Papier hat und die Mail bekommt (``signing.ask``).
"""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import replace
from typing import Any, Callable, Optional

from sqlalchemy.orm import Session

from ..domain.errors import Invalid, NotFound
from ..models import Document, Message, UserProfile
from . import mail_layout as layout

#: Wie viele Dokumente eine Mail höchstens trägt.
MAX_DOCUMENTS = 20

#: ►► **Nur Vorschau** – gesetzt von ``communication.preview``: was die Mail freigäbe (eine
#: Rechnung), wird nur gezeigt, nie gestellt; es wird keine Nummer gezogen. ◄◄
PREVIEW: ContextVar[bool] = ContextVar("mail_preview", default=False)

#: Wer eine Rechnung mit der Mail stellt: ``(db, actor, auftrag, leistung, nur_vorschau) → Papier``
#: (``services/invoices`` meldet sich an).
INVOICE: list[Callable[..., Any]] = []


def invoice_paper(db: Session, actor: UserProfile, data: Any) -> list[Document]:
    """►► **Die Papiere der Mail** – gestellt mit der Mail (``MessageIn.invoice``); in der Vorschau
    Papiere ohne Nummer, die nirgends gespeichert werden. Meist eins; der Storno (E5a) trägt alle seine
    Papiere (Gutschriften, Rechnung «Stornogebühr») – die Mail heisst wie das erste. ◄◄"""
    if not INVOICE:
        raise Invalid("Rechnungen stellt dieses ERP noch nicht.", field="invoice")
    found = INVOICE[0](db, actor, data.order, data, PREVIEW.get())
    return list(found) if isinstance(found, (list, tuple)) else [found]


def reminded(invoice: Any) -> Optional[str]:
    """Die Nummer der Rechnung, die diese Mail mahnt – sonst ``None``."""
    from .credits import invoices_number
    from . import objects
    about = invoice.reminder if invoice is not None and invoice.paper == "reminder" else None
    return objects.obj_nr(invoices_number(about.invoice)) if about is not None else None


def paper_subject(doc: Document, language: Optional[str] = None, reminds: Optional[str] = None) -> str:
    """►► **Der Betreff einer Mail, die ein Papier stellt** (Inhaber 20.12.2026): das Wort des Papiers
    und seine Nummer – «Rechnung 100000207», «Offerte 100000210»; nie ein getippter Zusatz. Jede Art einer
    Rechnung heisst hier «Rechnung» wie auf dem Papier (B2, ``money.paper_title``). In der Vorschau (noch
    ohne Nummer) nur das Wort. ``language``: die des Belegs. **Eine Mahnung nennt die Rechnung** (``reminds``,
    Inhaber 28.12.2026): «Zahlungserinnerung zur Rechnung 100000207» – die sucht der Kunde. ◄◄"""
    from ..domain import money, tongue
    from . import objects
    with tongue.speaking(language):
        word = tongue.say(money.paper_title(doc.art))
        if reminds:
            return tongue.say("{word} zur Rechnung {invoice}", word=word, invoice=reminds)
    return f"{word} {objects.obj_nr(doc.object_id)}" if doc.object_id else word


def language_at(db: Session, invoice: Any) -> Optional[str]:
    """Die Sprache des Belegs, dessen Papier die Mail stellt (``vouchers.language``)."""
    from . import money as beleg
    voucher = beleg.voucher_of(db, beleg.order_of(db, invoice.order)) if invoice is not None else None
    return voucher.language if voucher is not None else None


def mail_language(db: Session, to: list[int], docs: list[Document], invoice: Any = None) -> str:
    """►► **Die Sprache einer Mail mit Dokumenten** – Text, Kopf, Knopf und Gruss sprechen eine: die des Papiers, das sie
    stellt (der Beleg); sonst die unserer Papiere, die sie trägt, wenn alle dieselbe sprechen; sonst die der
    Empfängerinnen (``mail_link.language_of`` – auch bei einem Scan, dessen Sprache niemand kennt). ◄◄"""
    from ..domain import tongue
    from . import mail_link
    found = language_at(db, invoice)
    if found:
        return tongue.of(found)
    spoken = {tongue.of(d.language) for d in docs if d.language or d.mime == "text/html"}
    return spoken.pop() if len(spoken) == 1 else mail_link.language_of(db, to)


def _recipients(roles: dict[str, list[int]]) -> list[int]:
    return list(dict.fromkeys(i for r in ("to", "cc", "bcc") for i in roles.get(r, [])))


def address_problem(db: Session, roles: dict[str, list[int]]) -> Optional[tuple[str, str]]:
    """►►► **Das eine Tor vor jeder Mail: hat jede Person im An, Cc und Bcc eine E-Mail?** ◄◄◄ ``None``: ja; sonst das
    Feld und der Satz. Gefragt, bevor etwas entsteht (``communication.create`` – alle Empfänger zuerst, vor jeder
    Papiernummer; ``outbox.deliver``), und noch einmal beim Hinausgehen (``mailbox.send``): zwischen Schreiben und
    Senden kann eine Adresse geleert worden sein."""
    for role, word in (("to", "An"), ("cc", "Cc"), ("bcc", "Bcc")):
        ids = roles.get(role) or []
        for u in db.query(UserProfile).filter(UserProfile.object_id.in_(ids)).order_by(UserProfile.id) if ids else ():
            if not u.email:
                return role, (f"«{u.display_name}» hat keine E-Mail. Trag sie an der Person ein oder nimm die Person "
                              f"aus dem «{word}».")
    return None


def assert_address(db: Session, roles: dict[str, list[int]]) -> None:
    problem = address_problem(db, roles)
    if problem:
        raise Invalid(problem[1], field=problem[0])


def send_problem(db: Session, actor: UserProfile, docs: list[Document],
                 roles: dict[str, list[int]]) -> Optional[str]:
    """►► **Warum diese Dokumente nicht in diese Mail dürfen** – ``None``: sie dürfen. ◄◄
    Gelöscht geht nichts hinaus; ein vertrauliches nur, wenn jeder Empfänger im Schloss steht."""
    from . import people
    who = _recipients(roles)
    for doc in docs:
        name = doc.name or doc.art
        if doc.deleted_at is not None:
            return f"«{name}» ist gelöscht – es geht nicht hinaus."
        if doc.viewers is not None:
            outside = [i for i in who if i not in doc.viewers]
            if outside:
                person = people.by_object_id(db, outside[0])
                label = (person.display_name if person else None) or str(outside[0])
                return (f"«{name}» ist vertraulich – «{label}» steht nicht im Schloss. "
                        f"Ohne ihn senden oder das Schloss ändern.")
    return None


def assert_send(db: Session, actor: UserProfile, docs: list[Document],
                roles: dict[str, list[int]]) -> None:
    problem = send_problem(db, actor, docs, roles)
    if problem:
        raise Invalid(problem, field="documents")


def documents_of(db: Session, ids: list[int], actor: UserProfile) -> list[Document]:
    """Die Dokumente aus ``ids`` – jedes, wie die Person es sieht (``documents.readable``)."""
    from . import documents
    if len(ids) > MAX_DOCUMENTS:
        raise Invalid(f"Höchstens {MAX_DOCUMENTS} Dokumente in einer Mail.", field="documents")
    out = []
    for oid in dict.fromkeys(ids):
        try:
            out.append(documents.readable(db, oid, actor))
        except NotFound:
            raise Invalid(f"Dokument «{oid}» gibt es nicht.", field="documents") from None
    return out


def of_the_house(db: Session, docs: list[Document]) -> bool:
    """Ist eines davon ein Papier, das die Gesellschaft stellt (Offerte, Rechnung, Gutschrift, Mahnung)?"""
    from ..models import MoneyEvent, Offer, Reminder, Voucher
    ids = [d.id for d in docs if d.id is not None]
    if not ids:
        return False
    issued = (db.query(MoneyEvent.id).join(Voucher, Voucher.id == MoneyEvent.voucher_id)
              .filter(MoneyEvent.document_id.in_(ids), Voucher.direction == "in"))
    return any(q.first() is not None for q in (
        issued, db.query(Offer.id).filter(Offer.document_id.in_(ids)),
        db.query(Reminder.id).filter(Reminder.document_id.in_(ids))))


def lock_of(docs: list[Document]) -> Optional[list[int]]:
    """Das Schloss, das die Mail von ihren Dokumenten erbt – wer ALLE sehen darf; offen, wenn
    keins abgeschlossen ist."""
    locked = [set(d.viewers) for d in docs if d.viewers is not None]
    if not locked:
        return None
    return sorted(set.intersection(*locked))


def attach(db: Session, msg: Message, docs: list[Document],
           roles: dict[str, list[int]], lang: str) -> layout.Extra:
    """►► **Die Mail trägt ihre Dokumente** – Link, Bitte um Unterschrift an wen ein Block auf
    dem Papier steht, und das Dokument hängt an seinen Empfängern. Gibt den Knopf zurück
    (in der Sprache der Mail, ``mail_language``). ◄◄"""
    from . import a4, documents, mail_link, signing
    token = mail_link.new_token()
    mail_link.attach(db, msg, token)
    who = _recipients(roles)
    for doc in docs:
        if doc.id is None:                    # das Papier einer Vorschau: gibt es nicht
            continue
        if doc.mime == "text/html":
            raw = documents.raw_of(db, doc)
            blocks = set(a4.signers_on(raw.decode("utf-8", "replace"))) if raw else set()
            signing.ask(db, doc, [i for i in who if i in blocks])
        documents.add_refs(db, doc, [documents.RefIn(object_id=i)
                                     for i in [*roles.get("to", []), *roles.get("cc", [])]])
    word = docs[0].art if len(docs) == 1 else None
    return replace(layout.Extra(), action=mail_link.button(token, docs, word, lang))
