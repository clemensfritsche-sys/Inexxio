"""►►► **Die Bestätigung einer Zusage und einer Unterschrift über den Link** – EINE Stelle. ◄◄◄

Wer den Link einer Mail öffnet, nimmt eine Offerte an oder unterschreibt. Gleich danach geht eine Mail an die Adresse, die bei
uns an der Partei steht (nie an eine, die auf der Seite genannt wurde): was, welche Nummer, unter welchem Namen, wann – und der
Satz, sich zu melden, wenn es nicht stimmt. Es ist eine Mail, kein Papier, und sie trägt keinen Link.

* **Genau einmal**: sie entsteht im selben Zug wie die Tatsache, und die gibt es je Offerte bzw. Unterzeichner einmal.
* **In ihrer Sprache** (``user_profiles.language``).
* **Sie hält nichts auf**: ohne E-Mail geht keine hinaus, und scheitert sie, gilt die Zusage bzw. Unterschrift trotzdem
  (eigener Sicherungspunkt, Meldung ``core/report``).
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from ..core import clock, report
from . import mail_link, outbox, people

ACCEPTED, SIGNED = "accepted", "signed"

SUBJECT = {
    ACCEPTED: {"de": "Ihre Zusage zur Offerte {nr}", "fr": "Votre acceptation de l’offre {nr}",
               "en": "Your acceptance of quotation {nr}", "it": "La Sua accettazione dell’offerta {nr}"},
    SIGNED: {"de": "Ihre Unterschrift auf dem Dokument {nr}", "fr": "Votre signature du document {nr}",
             "en": "Your signature on document {nr}", "it": "La Sua firma sul documento {nr}"},
}
TEXT = {
    ACCEPTED: {
        "de": "Guten Tag\n\nDie Offerte {nr} ist angenommen, am {day} um {time} Uhr (Schweizer Zeit), unter dem Namen {name}.",
        "fr": "Bonjour\n\nL’offre {nr} a été acceptée le {day} à {time} (heure suisse), sous le nom de {name}.",
        "en": "Hello\n\nQuotation {nr} was accepted on {day} at {time} (Swiss time), under the name {name}.",
        "it": "Buongiorno\n\nL’offerta {nr} è stata accettata il {day} alle {time} (ora svizzera), con il nome {name}."},
    SIGNED: {
        "de": "Guten Tag\n\nDas Dokument {nr} ({art}) ist unterschrieben, am {day} um {time} Uhr (Schweizer Zeit), unter dem Namen {name}.",
        "fr": "Bonjour\n\nLe document {nr} ({art}) a été signé le {day} à {time} (heure suisse), sous le nom de {name}.",
        "en": "Hello\n\nDocument {nr} ({art}) was signed on {day} at {time} (Swiss time), under the name {name}.",
        "it": "Buongiorno\n\nIl documento {nr} ({art}) è stato firmato il {day} alle {time} (ora svizzera), con il nome {name}."},
}
#: Der letzte Absatz – derselbe für beides.
WRONG = {
    "de": "Stimmt das nicht, melden Sie sich bitte gleich bei uns. Eine Antwort auf diese E-Mail genügt.",
    "fr": "Si ce n’est pas exact, contactez-nous sans tarder. Il suffit de répondre à cet e-mail.",
    "en": "If this is not correct, please contact us right away. Simply reply to this email.",
    "it": "Se non è corretto, ci contatti subito. Basta rispondere a questa e-mail.",
}


def send(db: Session, what: str, *, channel: str, to: Optional[int], nr: str, name: str, at: datetime, about: list[int],
         art: str = "", viewers: Optional[list[int]] = None) -> None:
    """►►► **Die Bestätigung hinausschicken** ◄◄◄ – an die Person ``to``, vom Postfach ``channel``; ``viewers`` ist das Schloss des
    Dokuments, um das es geht (dann gilt es auch für die Mail)."""
    who = people.by_object_id(db, to) if to is not None else None
    if who is None or not people.is_email((who.email or "").strip()):
        return
    lang = mail_link.language_of(db, [who.object_id]) or "de"
    day, _, time = clock.stamp(at).partition(" ")
    lead = TEXT[what][lang].format(nr=nr, art=art, day=day, time=time, name=name) + "\n\n" + WRONG[lang]
    try:
        with db.begin_nested():
            msg = outbox.deliver(db, channel=channel, to=[who.object_id], subject=SUBJECT[what][lang].format(nr=nr), lead=lead,
                                 lang=lang, about=about)
            if viewers is not None:
                msg.viewers = list(viewers)
    except Exception as exc:  # noqa: BLE001 – die Zusage bzw. Unterschrift gilt, auch ohne Mail
        report.error(f"Bestätigung zu {nr} nicht gesendet ({type(exc).__name__}) – bitte der Person selbst schreiben.")
