"""**Automatische Mails an eine Adresse** (``services/auto_mail``) – nur gezählt: Art, Prüfsumme der Adresse, Zeitpunkt
(``created_at``). Technisch und ohne Datensatz, nach einem Tag gelöscht (Takt) – darum nicht im Log
(``domain/log.EXEMPT``)."""

from sqlalchemy import BigInteger, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base
from .base import TimestampMixin


class AutoMail(Base, TimestampMixin):
    __tablename__ = "auto_mails"
    __table_args__ = (Index("ix_auto_mails_recipient", "recipient", "kind", "created_at"),
                      Index("ix_auto_mails_created_at", "created_at"))

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    #: ``login`` · ``inquiry`` (``auto_mail.LIMITS``)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    #: Prüfsumme der Adresse (``core/signed.fingerprint``) – nie die Adresse selbst.
    recipient: Mapped[str] = mapped_column(String(32), nullable=False)
