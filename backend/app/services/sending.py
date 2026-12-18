"""►►► **Senden – Dokumente gehen in einer Mail hinaus** (Änderungsakte U20, Durchlauf 2,
``docs/konzept/senden-bauplan.md``). ◄◄◄

Es gibt EINE Eingabe: die Mail an einer Person (``communication.create``). Was sie hinausträgt,
sagt sie selbst:

* ``documents`` – Dokumente, die schon da sind. Sie stehen als «Betrifft» an der Mail, die Mail
  bekommt ihren Link und den einen Knopf («… ansehen», ``mail_link``).
* ``voucher`` – eine Handlung am Beleg, die ein Papier ausgibt (Offerte, Rechnung, Mahnung …).
  Sie läuft in derselben Anfrage (das Papier liegt ab); die neuen Papiere gehen in
  diese Mail. Gibt sie Papiere an mehrere Parteien aus (eine Offerte an zwei Kunden), trägt diese
  Mail die ihrer Empfänger, jedes andere bekommt seine gewöhnliche Mail
  (``voucher_docs.mail_paper``) – nie geht eins still verloren.

**Vertraulich** geht nur, wenn alle Empfänger im Schloss stehen (``send_problem`` ↔
``assert_send``); die Mail erbt das Schloss. **Um eine Unterschrift gebeten** wird, wer einen
Unterschriftsblock auf dem Papier hat und die Mail bekommt (``signing.ask``).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Callable, Optional

from sqlalchemy.orm import Session

from ..domain.errors import Invalid, NotFound
from ..models import Document, Message, UserProfile
from . import mail_layout as layout

#: Wie viele Dokumente eine Mail höchstens trägt.
MAX_DOCUMENTS = 20


def _recipients(roles: dict[str, list[int]]) -> list[int]:
    return list(dict.fromkeys(i for r in ("to", "cc", "bcc") for i in roles.get(r, [])))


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


#: Die Handlung am Beleg und ihre Papiere (``MessageIn.voucher``) – angemeldet vom Beleg
#: (``services/kern``); ohne Anmeldung gibt es keine.
PAPERS: list[Callable[[Session, Any, UserProfile, dict[str, list[int]]], list[Document]]] = []


def voucher_papers(db: Session, act: Any, actor: UserProfile,
                   roles: dict[str, list[int]]) -> list[Document]:
    """►► **Die Handlung am Beleg – und ihre Papiere für diese Mail** (angemeldet in
    ``PAPERS``). ◄◄"""
    if not PAPERS:
        raise Invalid("Papiere eines Belegs gehen hier nicht hinaus.", field="voucher")
    return [d for fn in PAPERS for d in fn(db, act, actor, roles)]


def lock_of(docs: list[Document]) -> Optional[list[int]]:
    """Das Schloss, das die Mail von ihren Dokumenten erbt – wer ALLE sehen darf; offen, wenn
    keins abgeschlossen ist."""
    locked = [set(d.viewers) for d in docs if d.viewers is not None]
    if not locked:
        return None
    return sorted(set.intersection(*locked))


def attach(db: Session, msg: Message, docs: list[Document],
           roles: dict[str, list[int]]) -> layout.Extra:
    """►► **Die Mail trägt ihre Dokumente** – Link, Bitte um Unterschrift an wen ein Block auf
    dem Papier steht, und das Dokument hängt an seinen Empfängern. Gibt den Knopf zurück. ◄◄"""
    from . import a4, documents, mail_link, signing
    token = mail_link.new_token()
    mail_link.attach(db, msg, token)
    who = _recipients(roles)
    for doc in docs:
        if doc.mime == "text/html":
            raw = documents.raw_of(db, doc)
            blocks = set(a4.signers_on(raw.decode("utf-8", "replace"))) if raw else set()
            signing.ask(db, doc, [i for i in who if i in blocks])
        documents.add_refs(db, doc, [documents.RefIn(object_id=i)
                                     for i in [*roles.get("to", []), *roles.get("cc", [])]])
    word = docs[0].art if len(docs) == 1 else None
    return replace(layout.Extra(), action=mail_link.button(token, docs, word))
