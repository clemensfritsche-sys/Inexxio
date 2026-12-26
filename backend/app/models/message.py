"""►►► **Die Nachricht** – das einzige Objekt der Kommunikation (CRM Schritt 2). ◄◄◄

Keine Objektnummer (eine technische Id genügt – man druckt kein Etikett für eine Mail),
kein Status, kein Typ. Was sie ist, sagen ihre Angaben; ob sie offen ist, ist eine
**Ableitung** (``services/communication``). Nach dem Speichern wird nichts mehr geändert
– die Geschichte bleibt, wie sie war; weg kommt eine Nachricht nur per Soft-Delete. Einzige
Ausnahme ist das **Schloss** (``viewers``, ``services/viewers``): wer sie sehen darf.

* ``message_parties`` – An · Cc · Bcc · Betrifft, je Datensatz eine Zeile (``object_id``:
  An/Cc/Bcc sind immer Personen, «Betrifft» darf **jeder Datensatz** sein – die Notiz am
  Auftrag, am Artikel, am Dokument).
* ``group_id`` · ``newsletter`` – die Versandart (Mail · Rundschreiben · Newsletter).

Was zusammengehört, sagt der **Betreff** (``domain.topic``) – ein «Antwort auf» gibt es
nicht. Das **Anliegen** steht als Spalte ``topic`` da (mit Index), damit «offen» eine
Abfrage ist und nicht ein Lauf über alles. Keine zweite Wahrheit: es folgt aus dem Betreff,
gesetzt an EINER Stelle (``_topic``, bei jeder Zuweisung des Betreffs), und ein Betreff
ändert sich nach dem Speichern nie.
"""

from datetime import datetime
from typing import Optional

from typing import Any

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, validates

from ..core.database import Base
from ..domain.communication import topic as _topic_of
from .base import SoftDeleteMixin, TimestampMixin, utcnow


class Message(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    #: Wer schreibt (Objektnummer der Person). Bei einer E-Mail von uns der Mitarbeiter,
    #: der sie über den Kanal schickt.
    sender_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    #: Schlüssel im Katalog (``domain/communication.CHANNELS``).
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    subject: Mapped[Optional[str]] = mapped_column(String(255))
    #: **Das Anliegen** – der Betreff in Normalform (``domain.topic``). Nie von Hand gesetzt:
    #: ``_topic`` schreibt es mit dem Betreff. Ohne Betreff ``""`` (auch das ist ein Anliegen).
    topic: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    body: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    #: **Das Zitat** einer abgeholten Mail – was unter dem Text stand (bei einer Weiterleitung die
    #: eigentliche Sache); zugeklappt an der Mail, die KI liest es mit (``mail_parse.text_and_quote``).
    quote: Mapped[Optional[str]] = mapped_column(Text)
    #: **Was der Kunde auf der Website gewählt hat** – nur an einer Anfrage (``services/wishes``): ``{product, choice}`` ·
    #: ``{part, price}`` · ``{}`` = nur Text. Leer = keine Anfrage der Website.
    wish: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB(none_as_null=True))
    #: Der Zeitpunkt der Nachricht – darf in der Zukunft liegen (Erinnerung, später senden).
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                         default=utcnow, index=True)
    #: Wer sie erfasst hat (``user_profiles.id``) – nicht zwingend der Absender.
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
    #: ►►► **Das Schloss** (``services/viewers``): wer sie sehen darf – Objektnummern von
    #: Personal. Leer = offen; der Admin sieht immer. ◄◄◄
    viewers: Mapped[Optional[list[int]]] = mapped_column(ARRAY(BigInteger), nullable=True)
    #: ►►► **Nur diese Personen** (``services/viewers``): die Mail ging allein an persönliche Adressen – niemand
    #: sonst sieht sie, auch kein weiterer Admin. Leer = das Haus. «Für alle öffnen» leert es. ◄◄◄
    personal: Mapped[Optional[list[int]]] = mapped_column(ARRAY(BigInteger), nullable=True)
    #: Stand das Haus (info@) im «An»? Sonst gehört die Aufgabe, wer von uns dort steht (``communication.asked``).
    to_house: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    #: ►►► **Kam sie von aussen zu uns?** ◄◄◄ Die Richtung ist eine Tatsache der Nachricht,
    #: nicht der Person: schreibt ein Mitarbeiter von seiner privaten Adresse an das
    #: Postfach, kam die Mail von aussen; schickt die Gesellschaft selbst (Bestätigung,
    #: Beleg), ging sie hinaus. Gesetzt, wenn sie entsteht – «offen», «beantwortet» und die
    #: Seite im Verlauf lesen nur sie.
    inbound: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False,
                                          server_default="false")

    # ── Postfach (CRM Schritt 3, ``services/mailbox``) ─────────────────────────────
    #: Der ``Message-ID``-Kopf – weltweit eindeutig, also die Dublettensperre über alle
    #: Postfächer (dieselbe Mail an info@ **und** in Cc an einen Mitarbeiter ist EINE). Wo sie in
    #: Gmail liegt, sagt ``MessageCopy``.
    rfc_id: Mapped[Optional[str]] = mapped_column(String(255))
    #: **Muss noch hinaus** – gesetzt beim Anlegen einer Mail an aussen, gelöscht beim
    #: Versand. Eine geplante Mail wartet hier, bis ihr Zeitpunkt da ist.
    outgoing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False,
                                           server_default="false")
    #: Anhänge: nur Name und Grösse – die Datei bleibt in Gmail.
    attachments: Mapped[Optional[list[Any]]] = mapped_column(JSONB)
    #: **Die Mail, wie sie hinausging** (``services/mail_layout``) – ein Beleg behält, was
    #: auf ihm stand. Leer = sie wird beim Versand aus Text und Absender gebaut.
    html: Mapped[Optional[str]] = mapped_column(Text)
    # ── Versandart (``domain.DELIVERIES``) ─────────────────────────────────────────
    #: ►►► **Was zusammen geschrieben wurde** – ein Rundschreiben oder ein Newsletter ist
    #: je Empfänger eine eigene Nachricht (so steht im Verlauf, was hinausging, Wort für
    #: Wort, samt Anrede); alle zeigen auf die erste. Leer = eine gewöhnliche Mail. ◄◄◄
    group_id: Mapped[Optional[int]] = mapped_column(BigInteger, index=True)
    #: **Werbung** – geht nur an eine Person mit Einwilligung und trägt den Abmeldelink.
    newsletter: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False,
                                             server_default="false")

    __table_args__ = (
        Index("uq_messages_rfc_id", "rfc_id", unique=True,
              postgresql_where=text("rfc_id IS NOT NULL")),
        # «offen» fragt je Anliegen nach späteren Nachrichten (``communication.answered``).
        Index("ix_messages_topic_at", "topic", "at"),
    )

    @validates("subject")
    def _topic(self, _key: str, subject: Optional[str]) -> Optional[str]:
        """**Die eine Stelle, die das Anliegen setzt** – mit dem Betreff, jedes Mal."""
        self.topic = _topic_of(subject)
        return subject


class MessageParty(Base):
    __tablename__ = "message_parties"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    message_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("messages.id"), nullable=False, index=True)
    #: Der Datensatz (Objektnummer). An/Cc/Bcc: eine Person; «Betrifft»: jeder Datensatz.
    object_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    #: ``to`` · ``cc`` · ``bcc`` · ``about``.
    role: Mapped[str] = mapped_column(String(5), nullable=False)


class MessageCopy(Base, TimestampMixin):
    """►► **Wo eine Mail in Gmail liegt** – je Postfach eine Zeile: dieselbe Mail an info@ und an eine persönliche
    Adresse ist EINE Nachricht an zwei Orten. ◄◄ Der Text bleibt in Gmail; hier steht, wie man sie dort wiederfindet."""

    __tablename__ = "message_copies"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    message_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("messages.id"), nullable=False, index=True)
    #: Das Postfach (``c<Gesellschaft>`` · ``u<Person>``).
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    gmail_id: Mapped[str] = mapped_column(String(64), nullable=False)
    thread_id: Mapped[Optional[str]] = mapped_column(String(64))
    #: **In diesem Postfach als gelesen markiert** – erledigt im ERP heisst gelesen in Gmail, genau einmal
    #: (``mailbox._mark_read``).
    read_marked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")

    __table_args__ = (
        Index("uq_message_copies_gmail", "channel", "gmail_id", unique=True),
        Index("ix_message_copies_thread", "channel", "thread_id"),
    )


class MailLink(Base, TimestampMixin):
    """►► **Der Link einer Mail** – je Mail höchstens einer, **ohne Ablauf** (Änderungsakte U20).
    Er öffnet die Seite mit den Dokumenten der Mail (ihre Parteien mit Rolle ``about``). ◄◄"""

    __tablename__ = "mail_links"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    message_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("messages.id", ondelete="CASCADE"), unique=True, nullable=False)
