"""Das Stück (Neubau E9, Migration 234; Zielbild Fassung 9 R2, R6–R8, R12–R15, R17, R18, R25).

* ``Piece`` – ein Stück: eigene Objektnummer (R2, nie ein Suffix), Artikel und Fassung, nach der es entstand (R25),
  Inhalt, Los, Herkunft. append-only (ausser der Bezeichnung) – was sich ändert, ist eine neue Zeile in den Tabellen
  darunter.
* ``PieceMove`` – wo es liegt (R13): der Halter, eine Zeile je Ort. Der Ort jetzt ist die jüngste.
* ``PieceMark`` – gesperrt · aufgehoben · verschrottet · gab es nie · zurückgenommen (R6, R7), je mit Grund.
* ``PieceOwner`` – «Gehört»: wem es ab einem Tag gehört, solange es bei uns liegt.
* ``OrderPiece`` – ein Stück in einem Auftrag, in höchstens einem laufenden (R8).
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import UniqueConstraint, text, BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base
from ..domain import tag
from .base import TimestampMixin


class Piece(Base, TimestampMixin):
    __tablename__ = "pieces"
    __table_args__ = (
        CheckConstraint("content > 0", name="ck_pieces_content"),
        CheckConstraint("version_n >= 1", name="ck_pieces_version"),
        CheckConstraint("origin IN ('supplier', 'customer', 'found', 'made', 'split', 'removed')", name="ck_pieces_origin"),
        CheckConstraint("CASE WHEN parent_id IS NULL THEN origin <> 'split' ELSE origin IN ('split', 'customer') END", name="ck_pieces_split"),
        Index("ix_pieces_parent", "parent_id", postgresql_where="parent_id IS NOT NULL"),
        CheckConstraint("origin <> 'found' OR length(btrim(coalesce(reason, ''))) > 0", name="ck_pieces_found_reason"),
        CheckConstraint("origin <> 'customer' OR party_object_id IS NOT NULL", name="ck_pieces_customer_party"),
        Index("ix_pieces_article", "article_object_id"),
        Index("ix_pieces_line", "voucher_line_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    object_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    article_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: Die Fassung «Nr-n» des Artikels, nach der das Stück entstand – eine Tatsache (R25).
    version_n: Mapped[int] = mapped_column(Integer, nullable=False)
    #: Der Inhalt beim Entstehen, in der Einheit des Artikels (1 bei einem Stück, 6 m bei einer Stange …).
    content: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    #: «Los / Charge-Nr.» des Lieferanten (R12).
    lot: Mapped[Optional[str]] = mapped_column(String(100))
    #: Woher: ``supplier`` (vom Lieferanten) · ``customer`` (vom Kunden, bleibt seins) · ``found`` (gefunden).
    origin: Mapped[str] = mapped_column(String(10), nullable=False)
    #: Die Gesellschaft, bei der es eingeht – ihr gehört es (R15), ausser es kam vom Kunden.
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: Lieferant bzw. Kunde (Person oder Firma).
    party_object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    #: Die Ware-Zeile der Lieferantenrechnung – daraus der Einstand (E6-2); leer = «ohne Preis».
    voucher_line_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("voucher_lines.id", ondelete="RESTRICT"))
    reason: Mapped[Optional[str]] = mapped_column(Text)
    #: E13: ein Teil eines anderen Stücks (Herkunft ``split``, vom Stück eines Kunden ``customer``) – der Rest bleibt im Mutterstück.
    parent_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("pieces.id", ondelete="RESTRICT"))
    #: Wie es heisst («Halle 2, 5 t»), frei und jederzeit änderbar (``log.CHANGEABLE``).
    designation: Mapped[Optional[str]] = mapped_column(String(120))
    #: Die sechs Zeichen neben der Nummer auf dem Schild (``domain/tag``) – nie geändert.
    tag_code: Mapped[str] = mapped_column(String(6), nullable=False, default=tag.new_code)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class PieceMove(Base, TimestampMixin):
    __tablename__ = "piece_moves"
    __table_args__ = (
        Index("ix_piece_moves_piece", "piece_id", "id"),
        Index("ix_piece_moves_holder", "holder_object_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    piece_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("pieces.id", ondelete="RESTRICT"), nullable=False)
    #: Wer es hält: ein anderes Stück (Lagerfach, Gestell, Maschine), eine Person oder eine Firma.
    holder_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: Mit Ziel-Scan bestätigt.
    scanned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    #: Warum es zum Kunden ging, obwohl etwas dagegen sprach (``going_out.by_hand``).
    reason: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class PieceMark(Base, TimestampMixin):
    __tablename__ = "piece_marks"
    __table_args__ = (
        CheckConstraint("kind IN ('blocked', 'released', 'scrapped', 'void', 'restored', 'cleared')", name="ck_piece_marks_kind"),
        CheckConstraint("length(btrim(reason)) > 0", name="ck_piece_marks_reason"),
        Index("ix_piece_marks_piece", "piece_id", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    piece_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("pieces.id", ondelete="RESTRICT"), nullable=False)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    #: Mit welcher Marke zusammen gesperrt (eine Dose und was davon abgeteilt ist): EINE Sperre, ein Rückruf. Leer = allein.
    #: An «released»: die Sperre ist für einen Auftrag gelöst (gegriffen), nicht aufgehoben (``pieces.standing``).
    with_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("piece_marks.id", ondelete="RESTRICT"))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class RecallNote(Base, TimestampMixin):
    """►► **«Kunde informiert»** (Migration 301, U137) – zu welcher Sperre (``mark_id``: die erste Marke am Stück; oder die Fassung
    eines Artikels), welcher Kunde und was er davon hatte (``things``: Nummern der Stücke, bei Material vor Ort des Auftrags).
    Zurücknehmen ist eine neue Zeile (``undoes_id``). append-only. ◄◄"""

    __tablename__ = "recall_notes"
    __table_args__ = (
        CheckConstraint("(mark_id IS NULL) = (article_object_id IS NOT NULL AND version_n IS NOT NULL)", name="ck_recall_notes_block"),
        CheckConstraint("(undoes_id IS NULL AND how IN ('phone', 'mail', 'site')) OR (undoes_id IS NOT NULL AND how IS NULL)",
                        name="ck_recall_notes_how"),
        Index("ix_recall_notes_mark", "mark_id"),
        Index("ix_recall_notes_article", "article_object_id", "version_n"),
        Index("uq_recall_notes_undoes", "undoes_id", unique=True),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    mark_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("piece_marks.id", ondelete="RESTRICT"))
    article_object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    version_n: Mapped[Optional[int]] = mapped_column(Integer)
    #: Die Firma, sonst die Person.
    customer_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    things: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), nullable=False)
    how: Mapped[Optional[str]] = mapped_column(String(10))
    note: Mapped[Optional[str]] = mapped_column(Text)
    undoes_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("recall_notes.id", ondelete="RESTRICT"))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class PieceOwner(Base, TimestampMixin):
    """►► **«Gehört»** (Migration 296): ab ``day`` und weiter gehört das Stück diesem, obwohl wir es verkaufen oder brauchen dürfen;
    leer = uns. An einem Tag gilt die jüngste Zeile, deren Tag nicht danach liegt (``services/piece_owner``). ◄◄"""

    __tablename__ = "piece_owners"
    __table_args__ = (Index("ix_piece_owners_piece", "piece_id", "id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    piece_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("pieces.id", ondelete="RESTRICT"), nullable=False)
    owner_object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    day: Mapped[date] = mapped_column(Date, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class OrderPiece(Base, TimestampMixin):
    __tablename__ = "order_pieces"
    __table_args__ = (
        Index("uq_order_pieces_running", "piece_id", unique=True, postgresql_where="released_at IS NULL"),
        Index("ix_order_pieces_order", "order_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False)
    piece_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("pieces.id", ondelete="RESTRICT"), nullable=False)
    #: Warum ein gesperrtes Stück gegriffen wurde (R17).
    reason: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
    released_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    released_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class OrderFinish(Base, TimestampMixin):
    """►► **Der Schluss je Stück** (E13, Migration 239; R41, T5, T6): ``good`` → ``stock`` (ins Lager) · ``customer``
    (zum Kunden – ``day`` ist das Lieferdatum); ``blocked`` → ``stay`` (bleibt) · ``back`` (zurück zum Kunden). Ohne
    Stück (``piece_id`` leer) gilt die Zeile für den Auftrag. Zurücknehmen ist eine neue Zeile ``undone``
    (``undoes_id``). ``returned`` (Migration 293): das gelieferte Stück kam zurück – ab da gehört es wieder uns.
    append-only. ◄◄"""

    __tablename__ = "order_finishes"
    __table_args__ = (
        CheckConstraint("outcome IN ('good', 'blocked', 'undone', 'returned')", name="ck_order_finishes_outcome"),
        CheckConstraint("target IN ('stock', 'customer', 'stay', 'back', 'none')", name="ck_order_finishes_target"),
        CheckConstraint("(outcome = 'undone') = (undoes_id IS NOT NULL)", name="ck_order_finishes_undo"),
        Index("ix_order_finishes_order", "order_id", "id"),
        Index("ix_order_finishes_piece", "piece_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False)
    piece_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("pieces.id", ondelete="RESTRICT"))
    outcome: Mapped[str] = mapped_column(String(10), nullable=False)
    target: Mapped[str] = mapped_column(String(10), nullable=False)
    #: Wohin es ging (Lagerplatz, Person des Auftrags) – leer bei «bleibt».
    holder_object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    #: Der Tag des Schlusses – bei «zum Kunden» das Lieferdatum.
    day: Mapped[date] = mapped_column(Date, nullable=False)
    scanned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reason: Mapped[Optional[str]] = mapped_column(Text)
    undoes_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("order_finishes.id", ondelete="RESTRICT"))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class PieceRemoval(Base, TimestampMixin):
    """►► **Der Ausbau** (E14, Migration 240; W15, R11, R16): in Auftrag ``order_id`` kam ``piece_id`` aus dem Gerät
    ``carrier_id`` – aus einer Entnahme (``use_id``, Menge) oder als nie erfasstes Teil. ``returned``: ein ganz
    verbautes Stück kommt mit seiner Nummer zurück (sein Rest ist wieder da). ``ours``: wem es ab jetzt gehört – es
    folgt dem Gerät. append-only. ◄◄"""

    __tablename__ = "piece_removals"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_piece_removals_quantity"),
        CheckConstraint("carrier_id <> piece_id", name="ck_piece_removals_self"),
        CheckConstraint("NOT returned OR use_id IS NOT NULL", name="ck_piece_removals_returned"),
        Index("ix_piece_removals_order", "order_id"),
        Index("ix_piece_removals_carrier", "carrier_id"),
        Index("ix_piece_removals_piece", "piece_id"),
        Index("ix_piece_removals_use", "use_id", postgresql_where="use_id IS NOT NULL"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False)
    carrier_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("pieces.id", ondelete="RESTRICT"), nullable=False)
    piece_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("pieces.id", ondelete="RESTRICT"), nullable=False)
    use_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("step_uses.id", ondelete="RESTRICT"))
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    ours: Mapped[bool] = mapped_column(Boolean, nullable=False)
    returned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class PieceAsset(Base, TimestampMixin):
    """►► **Eine Anlage** (E14): was ein Betriebsmittel kostete und ab wann es abgeschrieben wird (``in``, auch eine
    spätere Investition), sein Abgang (``out``, ``value`` = Nettoerlös) – append-only; berichtigt wird mit
    ``replaces_id``, entfernt mit ``void``. Beträge und Buchwert sind abgeleitet (``domain/assets``). ◄◄"""

    __tablename__ = "piece_assets"
    __table_args__ = (
        CheckConstraint("kind IN ('in', 'out', 'void')", name="ck_piece_assets_kind"),
        CheckConstraint("kind <> 'in' OR (asset_class IS NOT NULL AND rate > 0 AND value > 0)",
                        name="ck_piece_assets_in"),
        CheckConstraint("kind <> 'void' OR replaces_id IS NOT NULL", name="ck_piece_assets_void"),
        CheckConstraint("value >= 0 AND (opening IS NULL OR opening BETWEEN 0 AND value)",
                        name="ck_piece_assets_value"),
        Index("ix_piece_assets_piece", "piece_id"),
        Index("uq_piece_assets_replaces", "replaces_id", unique=True, postgresql_where=text("replaces_id IS NOT NULL")),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    piece_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("pieces.id", ondelete="RESTRICT"), nullable=False)
    kind: Mapped[str] = mapped_column(String(8), nullable=False)
    asset_class: Mapped[Optional[str]] = mapped_column(String(16))
    #: In Betrieb ab, Stichtag des Anfangsbestands bzw. Tag des Abgangs.
    day: Mapped[date] = mapped_column(Date, nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    #: Prozent vom Anschaffungswert im Jahr.
    rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2))
    #: Buchwert am Stichtag – nur beim Anfangsbestand.
    opening: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2))
    reason: Mapped[Optional[str]] = mapped_column(Text)
    replaces_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("piece_assets.id", ondelete="RESTRICT"))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class AssetBooking(Base, TimestampMixin):
    """Was ein Geldereignis «Abschreibung» je Stück gebucht hat – eingefroren, sobald ein Monat abgeschlossen ist."""

    __tablename__ = "asset_bookings"
    __table_args__ = (UniqueConstraint("money_event_id", "piece_id", name="uq_asset_bookings"),
                      Index("ix_asset_bookings_piece", "piece_id"))

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    money_event_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"), nullable=False)
    piece_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("pieces.id", ondelete="RESTRICT"), nullable=False)
    depreciation: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    #: Der Buchwert, der mit dem Abgang ausgebucht ist.
    retired: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=0)
