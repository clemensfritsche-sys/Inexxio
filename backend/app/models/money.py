"""Beleg und Geldereignis (Neubau E2, Migration 217; Zielbild Fassung 9 §6, R58–R68).

* ``Voucher`` – der Beleg: eine Partei, eine Richtung, **genau ein Ort** (Auftrag ODER eigene
  Gesellschaft mit Kostenart, R58 – Check), keine eigene Nummer (Abschnitt «Geld»).
* ``VoucherLine`` – eine Position (Leistung oder Ware) mit Steuercode (``domain/money``); Preis 0 nur
  mit Grund (R68, T7). Soft-Delete, solange nichts gestellt ist – gestellt ist eingefroren im
  Geldereignis und im Papier.
* ``MoneyEvent`` · ``MoneyLine`` – das Geldereignis in fester Form (L7, R64) mit Journalnummer je
  Gesellschaft (R5) und Beträgen je Steuercode; **append-only**.
* E3: eine Zahlung trägt ihren Weg (``method``) und die Referenz der Bank (``reference``, eindeutig je
  Gesellschaft), eine Gegenbuchung ihr Original (``reverses_id``, eindeutig), Ausbuchung und
  Gegenbuchung den Grund (``reason``) – Migration 218.
* E4 (Migration 219): die Eigentumswahl am Beleg (``ownership``), die Offerte (``Offer``) und die Zusage
  (``Acceptance``, genau eine je Beleg) – beide **append-only**.
* E5 Runde 2 (Migration 224): die Anzahlung an der Offerte (``deposit_percent`` · ``deposit_amount``) und
  die Ablehnung einer Offerte (``Rejection``, genau eine je Offerte) – **append-only**.
* ``Period`` – «abgeschlossen bis» je Gesellschaft (R66, T13); **append-only**.
* E6-1 (Migration 229): der Ausgabe-Beleg (``out``) am Auftrag oder an der Gesellschaft mit Kostenart, die
  Position «Kosten» (``cost``), die Lieferantenrechnung mit Nummer und Fälligkeit (``due_on``).
* E6-2 (Migration 230): die Position «Bezugskosten» (``landed``), jede Position einer Lieferantenrechnung zeigt auf
  ihr Geldereignis (``money_event_id``).
* E5a (Migration 222): die Gutschrift zeigt auf ihre Rechnung (``credits_id``), je Position, was sie
  mindert (``CreditLine``), der Storno eines Belegs (``Cancellation``, genau einer) und die Mahnung
  (``Reminder``, eine je Rechnung und Stufe) – alle **append-only**.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (BigInteger, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric,
                        SmallInteger, String, Text, UniqueConstraint, text)
from sqlalchemy.orm import Mapped, mapped_column

from ..core.database import Base
from .base import SoftDeleteMixin, TimestampMixin


class Voucher(Base, TimestampMixin):
    __tablename__ = "vouchers"
    __table_args__ = (
        CheckConstraint("(order_id IS NULL) <> (cost_kind IS NULL)", name="ck_vouchers_one_place"),
        CheckConstraint("direction IN ('in', 'out')", name="vouchers_direction_check"),
        CheckConstraint("due_days >= 0", name="vouchers_due_days_check"),
        CheckConstraint("ownership IN ('party', 'us')", name="vouchers_ownership_check"),
        CheckConstraint("language IN ('de', 'fr', 'en', 'it')", name="vouchers_language_check"),
        CheckConstraint("incoterm IN ('EXW', 'FCA', 'CPT', 'CIP', 'DAP', 'DPU', 'DDP', 'FAS', 'FOB', 'CFR', "
                        "'CIF')", name="vouchers_incoterm_check"),
        CheckConstraint("assembly IN ('deliver', 'attach', 'build', 'install')", name="vouchers_assembly_check"),
        Index("uq_vouchers_order_party", "order_id", "party_object_id", "direction", unique=True,
              postgresql_where=text("order_id IS NOT NULL")),
        # E6-1 (Migration 229): eine Einnahme hängt immer am Auftrag; an der Gesellschaft je Lieferant und
        # Kostenart genau ein Beleg.
        CheckConstraint("direction = 'out' OR order_id IS NOT NULL", name="ck_vouchers_in_order"),
        Index("uq_vouchers_company_party_kind", "company_object_id", "party_object_id", "cost_kind", unique=True,
              postgresql_where=text("order_id IS NULL")),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("orders.id", ondelete="RESTRICT"))
    #: Unsere Gesellschaft, die den Beleg stellt (bzw. an der er hängt, mit ``cost_kind``).
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    cost_kind: Mapped[Optional[str]] = mapped_column(String(60))
    party_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: ``in`` = Einnahme (wir stellen), ``out`` = Ausgabe (ab E6).
    direction: Mapped[str] = mapped_column(String(10), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    due_days: Mapped[int] = mapped_column(Integer, nullable=False)
    #: Die Sprache der Papiere an die Partei (``domain/tongue``, Migration 272) – ausgestellte bleiben, wie sie sind.
    language: Mapped[str] = mapped_column(String(2), nullable=False, default="de", server_default="de")
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
    #: Wohin das Eigentum an der Ware geht (R15): ``party`` · ``us``; leer = nicht gewählt.
    ownership: Mapped[Optional[str]] = mapped_column(String(10))
    #: Die Lieferbedingung (Incoterms 2020, ``domain/incoterms``) mit benanntem Ort – leer erlaubt (G, 225).
    incoterm: Mapped[Optional[str]] = mapped_column(String(3))
    incoterm_place: Mapped[Optional[str]] = mapped_column(String(100))
    #: Die Montage ausserhalb der Schweiz (``domain/vat_place.ASSEMBLY``): ``deliver`` · ``attach`` ·
    #: ``build`` · ``install``; leer = nicht gewählt.
    assembly: Mapped[Optional[str]] = mapped_column(String(10))


class VoucherLine(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "voucher_lines"
    __table_args__ = (
        Index("ix_voucher_lines_voucher", "voucher_id"),
        CheckConstraint("kind IN ('service', 'goods', 'work', 'cost', 'landed')", name="voucher_lines_kind_check"),
        # E6-2 (Migration 230): die Position einer Lieferantenrechnung kennt ihr Geldereignis (Kurs je Rechnung).
        Index("ix_voucher_lines_event", "money_event_id"),
        # Eine Lieferantenrechnung über mehrere Aufträge (Migration 258).
        Index("ix_voucher_lines_order", "order_id", postgresql_where="order_id IS NOT NULL"),
        CheckConstraint("work_place IN ('workshop', 'site')", name="voucher_lines_work_place_check"),
        CheckConstraint("kind = 'work' OR work_place IS NULL", name="ck_voucher_lines_work_place"),
        CheckConstraint("zero_reason IN ('garantie', 'kulanz', 'muster', 'geschenk')",
                        name="voucher_lines_zero_reason_check"),
        # E5b-2 (Migration 228): Zollangaben nur an einer Ware.
        CheckConstraint("origin ~ '^[A-Z]{2}$'", name="ck_voucher_lines_origin"),
        CheckConstraint("customs_value >= 0", name="ck_voucher_lines_customs_value"),
        CheckConstraint("kind = 'goods' OR (hs_code IS NULL AND origin IS NULL AND customs_value IS NULL)",
                        name="ck_voucher_lines_customs_goods"),
        # E10b (Migration 236): die Garantieverlängerung – Stück und Monate, beide oder keins.
        CheckConstraint("(warranty_piece_object_id IS NULL) = (warranty_months IS NULL)",
                        name="ck_voucher_lines_warranty"),
        CheckConstraint("warranty_months BETWEEN 1 AND 120", name="ck_voucher_lines_warranty_months"),
        Index("ix_voucher_lines_warranty_piece", "warranty_piece_object_id",
              postgresql_where="warranty_piece_object_id IS NOT NULL"),
        # E13 (Migration 239): der Garantiefall zeigt auf das Ursprungs-Stück.
        Index("ix_voucher_lines_claim_piece", "claim_piece_object_id",
              postgresql_where="claim_piece_object_id IS NOT NULL"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    voucher_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("vouchers.id", ondelete="RESTRICT"), nullable=False)
    pos: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    text: Mapped[str] = mapped_column(String(500), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    #: Die Einheit aus der festen Liste (``domain/money.UNITS``, Zeichen wie auf dem Papier).
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    #: Netto je Einheit in der Währung des Belegs.
    price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    tax_code: Mapped[str] = mapped_column(String(20), nullable=False)
    zero_reason: Mapped[Optional[str]] = mapped_column(String(20))
    #: Der Ort der Arbeit (``domain/vat_place.WORK_PLACES``) – nur bei ``work``; Pflicht erst mit Bezug zum Ausland.
    work_place: Mapped[Optional[str]] = mapped_column(String(10))
    #: E5b-2: die Zolltarifnummer in der einen Form («8431.10», ``domain/hs``) – nur an einer Ware.
    hs_code: Mapped[Optional[str]] = mapped_column(String(10))
    #: E5b-2: das Ursprungsland der Ware (ISO-2) – ohne Vorbelegung.
    origin: Mapped[Optional[str]] = mapped_column(String(2))
    #: E5b-2: der Zollwert je Einheit in der Währung des Belegs – gebraucht nur bei Preis 0.
    customs_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2))
    #: E6-2: die Lieferantenrechnung, mit der die Position gebucht ist (nur am Beleg ``out``) – ihr Kurs macht die
    #: Franken der Position (Einstand).
    money_event_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"))
    #: Zu welchem Auftrag die Position einer Lieferantenrechnung gehört (Kosten, Einstand) – leer: zu dem ihres Belegs. Bezahlt
    #: und gebucht wird die Rechnung am Beleg; nur die Zuordnung der Kosten lässt sich ändern (``expenses.move_line``).
    order_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("orders.id", ondelete="RESTRICT"))
    #: E10b: die Garantieverlängerung – das Stück, dessen Garantie diese Position verlängert …
    warranty_piece_object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    #: … und um wie viele Monate (1–120).
    warranty_months: Mapped[Optional[int]] = mapped_column(Integer)
    #: E13: der Garantiefall – das Ursprungs-Stück einer Position mit Preis 0 und Grund «Garantie».
    claim_piece_object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    #: Welcher Artikel verkauft ist (Migration 293) – freiwillig, nur an einer Ware; steht auf keinem Papier.
    article_object_id: Mapped[Optional[int]] = mapped_column(BigInteger)


class VoucherLinePiece(Base, TimestampMixin, SoftDeleteMixin):
    """►► **Ein Stück an einer Position** (E13, Migration 239; R62, T5): nur gut zum Kunden geliefert, nie
    gesperrt; wieder weg nur bis zur Schlussrechnung. ◄◄"""

    __tablename__ = "voucher_line_pieces"
    __table_args__ = (
        Index("uq_voucher_line_pieces", "line_id", "piece_id", unique=True, postgresql_where="is_active"),
        Index("ix_voucher_line_pieces_piece", "piece_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    line_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("voucher_lines.id", ondelete="RESTRICT"),
                                         nullable=False)
    piece_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("pieces.id", ondelete="RESTRICT"), nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class MoneyEvent(Base, TimestampMixin):
    __tablename__ = "money_events"
    __table_args__ = (
        UniqueConstraint("company_object_id", "journal_no", name="uq_money_events_journal"),
        Index("ix_money_events_voucher", "voucher_id"),
        CheckConstraint("journal_no >= 1", name="money_events_journal_no_check"),
        CheckConstraint(
            "kind IN ('invoice', 'deposit', 'partial', 'final', 'credit', 'fee', 'payment', 'refund', "
            "'writeoff', 'overpayment', 'offset', 'supplier_invoice', 'import', 'payroll', "
            "'payment_file', 'expenses', 'depreciation', 'bank', 'takeover', 'vat', 'rebook')", name="money_events_kind_check"),
        CheckConstraint("extract(day FROM period) = 1", name="money_events_period_check"),
        CheckConstraint("currency = 'CHF' OR (rate IS NOT NULL AND rate_source IS NOT NULL "
                        "AND rate_date IS NOT NULL)", name="ck_money_events_rate"),
        CheckConstraint("kind NOT IN ('invoice', 'deposit', 'partial', 'final', 'credit', 'fee') "
                        "OR document_id IS NOT NULL", name="ck_money_events_paper"),
        CheckConstraint("service_from IS NULL OR service_to IS NULL OR service_from <= service_to",
                        name="ck_money_events_service"),
        # E3 (Migration 218): Zahlung mit Weg, Gegenbuchung mit Original, Grund wo Pflicht.
        CheckConstraint("method IN ('bank', 'cash', 'card', 'online', 'private')",
                        name="money_events_method_check"),
        CheckConstraint("kind <> 'payment' OR method IS NOT NULL",
                        name="ck_money_events_payment_method"),
        CheckConstraint("(kind = 'offset') = (reverses_id IS NOT NULL)", name="ck_money_events_offset"),
        CheckConstraint("kind NOT IN ('writeoff', 'offset', 'credit') "
                        "OR length(btrim(coalesce(reason, ''))) > 0", name="ck_money_events_reason"),
        # E5a (Migration 222): die Gutschrift zeigt auf ihre Rechnung, die Rückzahlung trägt ihren Weg.
        CheckConstraint("kind <> 'credit' OR credits_id IS NOT NULL", name="ck_money_events_credit"),
        # E5 Runde 2 (Migration 223): eine Rückzahlung zur Quittung zeigt auf deren Zahlung und trägt
        # genau dann ihr Papier «Gutschrift zur Quittung».
        CheckConstraint("credits_id IS NULL OR kind IN ('credit', 'refund')", name="ck_money_events_credits_kind"),
        CheckConstraint("kind <> 'refund' OR (credits_id IS NULL) = (document_id IS NULL)",
                        name="ck_money_events_refund_paper"),
        CheckConstraint("kind <> 'refund' OR method IS NOT NULL", name="ck_money_events_refund_method"),
        Index("ix_money_events_credits", "credits_id"),
        # E5b-1 (Migration 227): woher der Kurs kommt – das Monatsmittel, die Bank, die Karte.
        CheckConstraint("rate_source IS NULL OR rate_source IN ('ESTV-Monatsmittel', 'Bank', 'Karte', 'Kasse')",
                        name="ck_money_events_rate_source"),
        Index("uq_money_events_reference", "company_object_id", "reference", unique=True,
              postgresql_where=text("reference IS NOT NULL")),
        # E6-1 (Migration 229): die Lieferantenrechnung trägt Dokument, Nummer und Fälligkeit; die Nummer ist
        # eindeutig je Gesellschaft und Lieferant.
        CheckConstraint("kind NOT IN ('supplier_invoice', 'import') OR (document_id IS NOT NULL AND "
                        "supplier_number IS NOT NULL AND due_on IS NOT NULL)", name="ck_money_events_bill"),
        Index("uq_money_events_supplier_number", "company_object_id", "party_object_id", "supplier_number",
              "booking_no", unique=True, postgresql_where=text("kind IN ('supplier_invoice', 'import')")),
        # E6-3 (Migration 231): die Zahlungsreferenz einer Lieferantenrechnung – nicht eindeutig (zweimal dieselbe
        # vom Lieferanten: die Bankdatei ordnet dann nicht zu).
        CheckConstraint("pay_reference IS NULL OR kind = 'supplier_invoice'", name="ck_money_events_pay_reference"),
        Index("ix_money_events_pay_reference", "company_object_id", "pay_reference",
              postgresql_where=text("pay_reference IS NOT NULL")),
        # E6-3, Befund der Prüfung: die Zahlung einer Belastung zeigt auf die Lieferantenrechnung, die sie bezahlt.
        CheckConstraint("pays_id IS NULL OR kind = 'payment'", name="ck_money_events_pays"),
        # Migration 246: ein Papier steht in genau einem Geldereignis; nur nach der Gegenbuchung (Einfuhr, seit 299 auch
        # die Lieferantenrechnung) bucht es neu.
        Index("uq_money_events_document", "document_id", "booking_no", unique=True),
        CheckConstraint("booking_no = 1 OR (booking_no > 1 AND kind IN ('supplier_invoice', 'import', 'takeover', 'expenses'))", name="ck_money_events_booking_no"),
        Index("ix_money_events_pays", "pays_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    #: Lückenlos je Gesellschaft (R5) – vergeben nur von ``services/journal`` unter Sperre.
    journal_no: Mapped[int] = mapped_column(Integer, nullable=False)
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    party_object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    payer_object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    voucher_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("vouchers.id", ondelete="RESTRICT"))
    #: Das Papier (Rechnung, Gutschrift: genau ihres, 1:1 – eindeutig; nur eine Einfuhr kann es nach ihrer
    #: Gegenbuchung ein weiteres Mal buchen, ``booking_no``).
    document_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("documents.id", ondelete="RESTRICT"))
    #: Die wievielte Buchung dieses Papiers bzw. dieser Nummer – 1, nach einer Gegenbuchung 2 … (Migration 246).
    booking_no: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1, server_default=text("1"))
    doc_date: Mapped[date] = mapped_column(Date, nullable=False)
    tax_point: Mapped[date] = mapped_column(Date, nullable=False)
    #: Buchungsperiode: der erste Tag des Monats (R66).
    period: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 6))
    rate_source: Mapped[Optional[str]] = mapped_column(String(40))
    rate_date: Mapped[Optional[date]] = mapped_column(Date)
    service_from: Mapped[Optional[date]] = mapped_column(Date)
    service_to: Mapped[Optional[date]] = mapped_column(Date)
    supplier_number: Mapped[Optional[str]] = mapped_column(String(60))
    #: E6-1: die Fälligkeit einer Lieferantenrechnung (Pflicht dort, Migration 229).
    due_on: Mapped[Optional[date]] = mapped_column(Date)
    #: E6-3: die Zahlungsreferenz einer Lieferantenrechnung (QRR oder RF…, kompakt – ``domain/pay_reference``);
    #: über sie findet eine Belastung der Bankdatei ihre Rechnung.
    pay_reference: Mapped[Optional[str]] = mapped_column(String(35))
    #: Der Weg einer Zahlung (``domain/money.METHODS``) – ``online`` bucht nur der Zahlungsdienst.
    method: Mapped[Optional[str]] = mapped_column(String(10))
    #: Referenz der Bank bzw. Kennung des Zahlungsdienstes – eindeutig je Gesellschaft.
    reference: Mapped[Optional[str]] = mapped_column(String(80))
    #: Die Gegenbuchung zeigt auf ihr Original – je Original genau eine (eindeutig).
    reverses_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"), unique=True)
    #: Der Grund – Pflicht an Ausbuchung, Gegenbuchung und Gutschrift.
    reason: Mapped[Optional[str]] = mapped_column(String(200))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
    #: Die Gutschrift zeigt auf genau eine Rechnung desselben Belegs (E5a, G1); eine Rückzahlung mit
    #: Papier auf die Zahlung, deren Quittung sie korrigiert (Migration 223).
    credits_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"))
    #: E6-3: die Lieferantenrechnung desselben Belegs, die diese Zahlung bezahlt (eine Belastung der Bankdatei mit
    #: ihrer Referenz) – ihr zuerst angerechnet, der Rest der Reihe nach (``expenses.bills_of``).
    pays_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"))


class MoneyLine(Base, TimestampMixin):
    __tablename__ = "money_lines"
    __table_args__ = (UniqueConstraint("money_event_id", "tax_code", name="uq_money_lines_code"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    money_event_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"), nullable=False)
    tax_code: Mapped[str] = mapped_column(String(20), nullable=False)
    #: Der Satz in Prozent, eingefroren (gilt nach Leistungsdatum, R63).
    rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    net: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    tax: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    #: In Franken, eingefroren mit dem Kurs des Ereignisses (E5b-1, W5); in CHF gleich ``net``/``tax``.
    net_chf: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    tax_chf: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)


class FxRate(Base, TimestampMixin):
    """Der Kurs einer Währung für einen Monat (E5b-1, W3) – append-only; die jüngste Zeile je Währung und
    Monat gilt (``services/fx.rate_of``). ``rate`` = Franken für eine Einheit der Währung."""
    __tablename__ = "fx_rates"
    __table_args__ = (
        Index("ix_fx_rates_currency_month", "currency", "month", "id"),
        CheckConstraint("currency <> 'CHF'", name="ck_fx_rates_currency"),
        CheckConstraint("extract(day FROM month) = 1", name="ck_fx_rates_month"),
        CheckConstraint("rate > 0", name="ck_fx_rates_rate"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    #: Der Monat (immer der 1.).
    month: Mapped[date] = mapped_column(Date, nullable=False)
    rate: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    source: Mapped[str] = mapped_column(String(40), nullable=False, default="ESTV-Monatsmittel",
                                        server_default="ESTV-Monatsmittel")
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class Period(Base, TimestampMixin):
    __tablename__ = "periods"
    __table_args__ = (Index("ix_periods_company", "company_object_id", "closed_until"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    company_object_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    closed_until: Mapped[date] = mapped_column(Date, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class Offer(Base, TimestampMixin):
    """Die Offerte eines Belegs (E4) – ihr Papier, ihr Fingerabdruck, «gültig bis», die Anzahlung (D4); die
    jüngste gilt."""
    __tablename__ = "offers"
    __table_args__ = (
        Index("ix_offers_voucher", "voucher_id"),
        CheckConstraint("deposit_percent BETWEEN 1 AND 100", name="offers_deposit_percent_check"),
        CheckConstraint("deposit_amount > 0", name="offers_deposit_amount_check"),
        CheckConstraint("deposit_percent IS NULL OR deposit_amount IS NULL", name="ck_offers_deposit_one"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    voucher_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("vouchers.id", ondelete="RESTRICT"), nullable=False)
    #: Das Papier – die Offertnummer ist seine Objektnummer.
    document_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="RESTRICT"), nullable=False, unique=True)
    #: Die Prüfsumme der Positionen und der Eigentumswahl (``domain/money.fingerprint``).
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    valid_until: Mapped[date] = mapped_column(Date, nullable=False)
    gross: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
    #: Die AGB, die das Papier nennt (Satz mit Fassung und Link, Inhaber 20.12.2026) – das Dokument im
    #: Feld ``company.agb`` der Gesellschaft bei der Freigabe; leer, wenn sie keine hatte. Die Zusage
    #: gilt genau einer Offerte – so steht fest, welche Fassung galt.
    terms_document_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="RESTRICT"))
    #: ►► **Die Anzahlung, die die Offerte nennt** (E5 Runde 2, D4) – ein Anteil in Prozent ODER ein Betrag
    #: brutto; beides leer: keine Anzahlung (bzw. eine Offerte vor Migration 224 – sie liest den Anteil
    #: ihrer Fassung). Teil des Fingerabdrucks; die Anzahlungsrechnung übernimmt sie vorbelegt. ◄◄
    deposit_percent: Mapped[Optional[int]] = mapped_column(Integer)
    deposit_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2))


class Acceptance(Base, TimestampMixin):
    """Die Zusage zu einer Offerte (E4) – genau eine je Beleg; append-only."""
    __tablename__ = "acceptances"
    __table_args__ = (
        CheckConstraint("length(btrim(name)) > 0", name="acceptances_name_check"),
        CheckConstraint("via IN ('link', 'mail', 'phone', 'letter', 'site')",
                        name="acceptances_via_check"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    voucher_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("vouchers.id", ondelete="RESTRICT"), nullable=False, unique=True)
    offer_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("offers.id", ondelete="RESTRICT"), nullable=False, unique=True)
    #: Wer zusagt – wie er sich nennt (per Link Pflicht) bzw. wie das Büro ihn erfasst.
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    person_object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    #: Wie: ``link`` (auf /dokument) · ``mail`` · ``phone`` · ``letter`` · ``site`` (vor Ort).
    via: Mapped[str] = mapped_column(String(10), nullable=False)
    #: Die unterschriebene Bestellung, wenn es eine gibt.
    document_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="RESTRICT"))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class Rejection(Base, TimestampMixin):
    """Die Ablehnung einer Offerte (E5 Runde 2, D5) – genau eine je Offerte; danach keine Zusage zu ihr
    (und umgekehrt, unter der Sperre des Belegs). Der Grund ist freiwillig; append-only. Der Auftrag
    bleibt – nie automatisch storniert."""
    __tablename__ = "offer_rejections"
    __table_args__ = (
        Index("ix_offer_rejections_voucher", "voucher_id"),
        CheckConstraint("length(btrim(name)) > 0", name="offer_rejections_name_check"),
        CheckConstraint("via IN ('link', 'mail', 'phone', 'letter', 'site')",
                        name="offer_rejections_via_check"),
        CheckConstraint("reason IN ('price', 'date', 'competitor', 'postponed', 'other')",
                        name="offer_rejections_reason_check"),
        CheckConstraint("length(note) <= 500", name="offer_rejections_note_check"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    voucher_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("vouchers.id", ondelete="RESTRICT"), nullable=False)
    offer_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("offers.id", ondelete="RESTRICT"), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    person_object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    via: Mapped[str] = mapped_column(String(10), nullable=False)
    #: Der Grund (freiwillig): ``price`` · ``date`` · ``competitor`` · ``postponed`` · ``other``.
    reason: Mapped[Optional[str]] = mapped_column(String(20))
    #: Ein freier Satz dazu (freiwillig, höchstens 500 Zeichen).
    note: Mapped[Optional[str]] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class Withdrawal(Base, TimestampMixin):
    """Der Widerruf einer Zusage, die über den Link kam (``domain/withdrawal``, Richtlinie 2011/83/EU Art. 11a) –
    genau einer je Zusage, append-only. Er löst nichts aus: das Büro prüft, storniert und zahlt zurück."""
    __tablename__ = "withdrawals"
    __table_args__ = (
        Index("ix_withdrawals_voucher", "voucher_id"),
        CheckConstraint("length(btrim(name)) > 0", name="withdrawals_name_check"),
        CheckConstraint("lang IN ('de', 'fr', 'en', 'it')", name="withdrawals_lang_check"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    voucher_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("vouchers.id", ondelete="RESTRICT"), nullable=False)
    acceptance_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("acceptances.id", ondelete="RESTRICT"), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    person_object_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    #: Die Erklärung im Wortlaut, in der Sprache der Seite (``lang``).
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    lang: Mapped[str] = mapped_column(String(2), nullable=False)
    #: Der Eingang.
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CreditLine(Base, TimestampMixin):
    """Was eine Gutschrift «je Position» an einer Position mindert (E5a) – Menge (leer: ein Betrag)
    und Netto; append-only."""
    __tablename__ = "credit_lines"
    __table_args__ = (
        Index("ix_credit_lines_event", "money_event_id"),
        Index("ix_credit_lines_line", "voucher_line_id"),
        CheckConstraint("quantity IS NULL OR quantity > 0", name="credit_lines_quantity_check"),
        CheckConstraint("net > 0", name="credit_lines_net_check"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    money_event_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"), nullable=False)
    voucher_line_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("voucher_lines.id", ondelete="RESTRICT"), nullable=False)
    quantity: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 3))
    net: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)


class Cancellation(Base, TimestampMixin):
    """Der Storno eines Belegs (E5a) – genau einer je Beleg, mit Grund (intern) und der Rechnung der
    Stornogebühr, wenn es eine gibt; append-only (kein Zurück, S5)."""
    __tablename__ = "cancellations"
    __table_args__ = (
        CheckConstraint("length(btrim(reason)) > 0", name="cancellations_reason_check"),
        CheckConstraint("fee_kind IN ('remuneration', 'damages')", name="cancellations_fee_kind_check"),
        CheckConstraint("(fee_event_id IS NULL) = (fee_kind IS NULL)", name="ck_cancellations_fee_kind"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    voucher_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("vouchers.id", ondelete="RESTRICT"), nullable=False, unique=True)
    reason: Mapped[str] = mapped_column(String(200), nullable=False)
    fee_event_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"), unique=True)
    #: Der Rechtsgrund der Gebühr (Migration 223, ``domain/money.FEE_KINDS``): Entgelt · Schadenersatz.
    fee_kind: Mapped[Optional[str]] = mapped_column(String(20))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class Reminder(Base, TimestampMixin):
    """Eine Mahnung (E5a) – je Rechnung und Stufe (1–3) eine Zeile, ihr Papier, der offene Betrag
    und die neue Frist; kein Geldereignis; append-only."""
    __tablename__ = "reminders"
    __table_args__ = (
        UniqueConstraint("money_event_id", "level", name="uq_reminders_level"),
        CheckConstraint("level BETWEEN 1 AND 3", name="reminders_level_check"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    money_event_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"), nullable=False)
    level: Mapped[int] = mapped_column(Integer, nullable=False)
    document_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("documents.id", ondelete="RESTRICT"), nullable=False, unique=True)
    open_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    pay_until: Mapped[date] = mapped_column(Date, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)


class ReminderPause(Base, TimestampMixin):
    """«Nicht mahnen bis» an einer Rechnung – die jüngste Zeile gilt, eine ohne Tag hebt sie auf; append-only."""
    __tablename__ = "reminder_pauses"
    __table_args__ = (
        CheckConstraint("until IS NULL OR length(btrim(coalesce(reason, ''))) > 0", name="reminder_pauses_reason_check"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    money_event_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("money_events.id", ondelete="RESTRICT"), nullable=False, index=True)
    until: Mapped[Optional[date]] = mapped_column(Date)
    reason: Mapped[Optional[str]] = mapped_column(String(200))
    created_by: Mapped[Optional[int]] = mapped_column(BigInteger)
