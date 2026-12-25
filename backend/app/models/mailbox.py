"""►►► **Ein verbundenes Postfach** (CRM Schritt 3, ``services/mailbox``). ◄◄◄

Je Kanal höchstens ein aktives: ``c<Objektnummer>`` – das Postfach einer eigenen Gesellschaft, seine Adresse ist
ihre Kontakt-E-Mail – oder ``u<Objektnummer>``, das persönliche einer Person im ERP, unter ihrer eigenen
E-Mail. Gmail ist das Postfach; hier steht nur der Schlüssel dorthin und der Stand des Abgleichs. Was über einen
Absender entschieden ist («immer», «nie»), steht in ``MailSender``.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Boolean, DateTime, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base
from .base import SoftDeleteMixin, TimestampMixin


class Mailbox(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "mailboxes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    #: Die Adresse, die Google beim Verbinden genannt hat – klein geschrieben.
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    #: Wer verbunden hat (Objektnummer) – zugleich der Absender einer Mail, die direkt in
    #: Gmail geschrieben wurde.
    owner_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: Der Refresh-Token, **verschlüsselt** (``services/mailbox._seal``).
    token: Mapped[str] = mapped_column(Text, nullable=False)
    #: Bis wohin abgeglichen ist (Gmail ``historyId``).
    history_id: Mapped[Optional[str]] = mapped_column(String(32))
    #: Warum der Abgleich nicht geht (z. B. «Verbindung abgelaufen») – leer = in Ordnung.
    problem: Mapped[Optional[str]] = mapped_column(Text)
    synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    #: **Bis wann Gmail neue Mails selbst meldet** (Push, ``mailbox.watch``) – höchstens sieben
    #: Tage, der Takt erneuert sie vorher. Leer oder vorbei = ohne Push.
    watch_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        Index("uq_mailboxes_channel", "channel", unique=True,
              postgresql_where=text("is_active")),
    )


class MailSender(Base, TimestampMixin):
    """►► **Über einen Absender entschieden** – je Postfach und genauer Adresse: immer ins ERP (``keep``) oder nie. ◄◄
    Gilt vor der Regel des Filters (``mail_parse.belongs``); eine neue Entscheidung ersetzt die alte."""

    __tablename__ = "mail_senders"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    keep: Mapped[bool] = mapped_column(Boolean, nullable=False)
    #: Wer entschied (Objektnummer).
    decided_by: Mapped[int] = mapped_column(BigInteger, nullable=False)

    __table_args__ = (Index("uq_mail_senders", "channel", "address", unique=True),)
