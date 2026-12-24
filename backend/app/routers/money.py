"""Geld am Auftrag (Neubau E2 · E3 · E4 · E5a) – Positionen, Rechnung stellen, Zahlungen und Ausgleich, Perioden,
offene Posten und die Bankdatei der Gesellschaft (``services/money`` · ``invoices`` · ``payments`` ·
``periods`` · ``bank_file``)."""

from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from ..core.auth import require_admin, require_employee
from ..core.database import DB
from ..models import UserProfile
from ..core import clock
from ..schemas.money import (
    AbroadIn, AcceptIn, RejectIn, BankFileOut, CancelIn, CardRefundIn, ConfirmIn, CancelOut, CancelPreviewOut, CreditIn, IssuedOut, KeepIn, LineIn,
    LinePatch, MoneyOut, OfferIn, OpenItemsOut, OwnershipIn, PaperOut, PartIn, PauseIn, PaymentIn, PeriodIn,
    PeriodOut, CurrencyIn, LanguageIn, RateIn, RatesOut, RefundIn, ReminderIn, ReplaceIn, ReplacePreviewOut, ReverseIn, ServiceIn, TermsIn, WriteOffIn,
)
from ..domain import camt
from ..services import bank_file, credits, expenses, fx, invoices, ledger_close, money, offers, payments, periods, reminders, replacing, sites, stripe_pay
from ..services import place  # noqa: F401 – meldet Aufgaben und das Feld «Ausfuhrnachweis» an

router = APIRouter(prefix="/api/v1/erp", tags=["money"])


@router.get("/orders/{object_id}/money", response_model=MoneyOut)
def money_of(object_id: int, db: Session = DB, user: UserProfile = Depends(require_employee)):
    """Der Abschnitt «Geld» eines Auftrags: Positionen, Summen je Steuersatz, gestellte Rechnungen, ob «Rechnung stellen» geht (sonst der Satz, warum), Saldo mit Zustand und die Geldereignisse."""
    return money.view(db, object_id, user)


@router.post("/orders/{object_id}/lines", response_model=MoneyOut)
def add_line(object_id: int, data: LineIn, db: Session = DB,
             user: UserProfile = Depends(require_employee)):
    """Eine Position (Leistung oder Ware, Preis netto in CHF) an den Beleg des Auftrags – solange keine Rechnung gestellt ist."""
    money.add_line(db, object_id, data)
    return money.view(db, object_id, user)


@router.patch("/orders/{object_id}/lines/{line_id}", response_model=MoneyOut)
def change_line(object_id: int, line_id: int, data: LinePatch, db: Session = DB,
                user: UserProfile = Depends(require_employee)):
    """Eine Position des Auftrags ändern – nur, was mitkommt; solange keine Rechnung gestellt ist."""
    money.change_line(db, object_id, line_id, data)
    return money.view(db, object_id, user)


@router.delete("/orders/{object_id}/lines/{line_id}", response_model=MoneyOut)
def drop_line(object_id: int, line_id: int, db: Session = DB,
              user: UserProfile = Depends(require_employee)):
    """Eine Position des Auftrags entfernen – solange keine Rechnung gestellt ist."""
    money.drop_line(db, object_id, line_id)
    return money.view(db, object_id, user)


@router.patch("/orders/{object_id}/money", response_model=MoneyOut)
def set_terms(object_id: int, data: TermsIn, db: Session = DB,
              user: UserProfile = Depends(require_employee)):
    """Die Zahlungsfrist des Belegs eines Auftrags setzen – solange keine Rechnung gestellt ist."""
    money.set_terms(db, object_id, data.due_days)
    return money.view(db, object_id, user)


@router.post("/orders/{object_id}/invoice/preview", response_model=PaperOut,
             openapi_extra={"x-draft": True})
def invoice_preview(object_id: int, data: ServiceIn, db: Session = DB,
                    _: UserProfile = Depends(require_employee)):
    """Die Rechnung eines Auftrags als Papier, wie sie freigegeben würde – ohne Nummer; nichts gespeichert, keine Nummer gezogen."""
    return invoices.preview(db, object_id, data)


@router.post("/orders/{object_id}/invoice", response_model=IssuedOut)
def invoice_release(object_id: int, data: ServiceIn, db: Session = DB,
                    user: UserProfile = Depends(require_employee)):
    """Rechnung stellen: Nummer, Papier (Dokument «Rechnung» am Auftrag) und Geldereignis in einem Zug – ohne Mail; senden geht über eine Mail mit «invoice»."""
    event, _doc = invoices.release(db, user, object_id, data)
    return invoices.issued_out(db, event)


@router.put("/orders/{object_id}/money/ownership", response_model=MoneyOut)
def set_ownership(object_id: int, data: OwnershipIn, db: Session = DB,
                  user: UserProfile = Depends(require_employee)):
    """Die Eigentumswahl am Beleg des Auftrags setzen (Ware geht an die Partei oder bleibt bei uns) – Pflicht, sobald eine Position Ware ist; bis zur Zusage oder Rechnung änderbar."""
    money.set_ownership(db, object_id, data.ownership)
    return money.view(db, object_id, user)


@router.put("/orders/{object_id}/money/currency", response_model=MoneyOut)
def set_currency(object_id: int, data: CurrencyIn, db: Session = DB,
                 user: UserProfile = Depends(require_employee)):
    """Die Währung des Auftrags setzen (CHF oder EUR) – vorbelegt aus dem Land der Rechnungsanschrift, änderbar bis zum ersten Papier; die Preise bleiben Zahlen, sie werden nicht umgerechnet."""
    money.set_currency(db, object_id, data.currency)
    return money.view(db, object_id, user)


@router.put("/orders/{object_id}/money/language", response_model=MoneyOut)
def set_language(object_id: int, data: LanguageIn, db: Session = DB,
                 user: UserProfile = Depends(require_employee)):
    """Die Sprache der Papiere und Mails eines Auftrags an die Partei setzen (Offerte, Rechnung, Gutschrift, Mahnung, Quittung) – vorbelegt mit der Sprache der Person, jederzeit änderbar; was ausgestellt ist, bleibt, wie es ist."""
    money.set_language(db, object_id, data.language)
    return money.view(db, object_id, user)


@router.put("/orders/{object_id}/money/abroad", response_model=MoneyOut)
def set_abroad(object_id: int, data: AbroadIn, db: Session = DB,
               user: UserProfile = Depends(require_employee)):
    """Lieferbedingung (Incoterm mit Ort) und Montage im Ausland am Beleg des Auftrags setzen – daraus folgt der Steuercode jeder Ware und Arbeit; bis zur Zusage oder Rechnung änderbar."""
    money.set_abroad(db, object_id, incoterm=data.incoterm, incoterm_place=data.incoterm_place,
                     assembly=data.assembly)
    return money.view(db, object_id, user)


@router.post("/orders/{object_id}/money/offer/preview", response_model=PaperOut,
             openapi_extra={"x-draft": True})
def offer_preview(object_id: int, data: OfferIn, db: Session = DB,
                  _: UserProfile = Depends(require_employee)):
    """Die Offerte eines Auftrags als Papier, wie sie freigegeben würde – ohne Nummer; nichts gespeichert."""
    return offers.preview(db, object_id, data.valid_until, deposit_percent=data.deposit_percent,
                          deposit_amount=data.deposit_amount)


@router.post("/orders/{object_id}/money/offer", response_model=MoneyOut)
def offer_release(object_id: int, data: OfferIn, db: Session = DB,
                  user: UserProfile = Depends(require_employee)):
    """Offerte stellen: Nummer, Papier (Dokument «Offerte» am Auftrag) und Fingerabdruck der Positionen – ohne Mail; eine frühere Offerte wird abgelöst; senden geht über eine Mail mit «invoice» und `paper` 'offer'."""
    offers.release(db, user, object_id, data.valid_until, deposit_percent=data.deposit_percent,
                   deposit_amount=data.deposit_amount)
    return money.view(db, object_id, user)


@router.post("/orders/{object_id}/money/accept", response_model=MoneyOut)
def offer_accept(object_id: int, data: AcceptIn, db: Session = DB,
                 user: UserProfile = Depends(require_employee)):
    """Die Zusage zur aktuellen Offerte von Hand erfassen (wer, wie – Mail, Telefon, Brief, vor Ort –, optional ein Dokument als Beleg) – genau einmal je Auftrag."""
    offers.accept_by_hand(db, user, object_id, data)
    return money.view(db, object_id, user)


@router.post("/orders/{object_id}/money/reject", response_model=MoneyOut)
def offer_reject(object_id: int, data: RejectIn, db: Session = DB,
                 user: UserProfile = Depends(require_employee)):
    """Die Ablehnung der aktuellen Offerte von Hand erfassen (wer, wie, der Grund freiwillig) – genau einmal je Offerte; danach keine Zusage zu ihr, der Auftrag bleibt."""
    offers.reject_by_hand(db, user, object_id, data)
    return money.view(db, object_id, user)


@router.post("/orders/{object_id}/money/payments", response_model=MoneyOut)
def payment_record(object_id: int, data: PaymentIn, db: Session = DB,
                   user: UserProfile = Depends(require_employee)):
    """Eine Zahlung zum Auftrag erfassen (Betrag brutto, Valuta, Weg, Zahler, Referenz) – nach der Rechnung verteilt nach ihren Sätzen, vorher eine Vorauszahlung mit Quittung."""
    voucher = payments.voucher_for_order(db, object_id)
    payments.record(db, user, voucher, day=data.day or clock.today(), amount=payments.amount_of(data.amount),
                    method=data.method, payer=data.payer, reference=data.reference,
                    chf=payments.chf_of(data.chf), sure=data.sure)
    return money.view(db, object_id, user)


@router.post("/orders/{object_id}/money/writeoff", response_model=MoneyOut)
def payment_write_off(object_id: int, data: WriteOffIn, db: Session = DB,
                      user: UserProfile = Depends(require_employee)):
    """Den offenen Rest der Rechnung des Auftrags ausbuchen – je Steuersatz, mit Grund (Skonto, Rundung, Kulanz, Uneinbringlich)."""
    voucher = payments.voucher_for_order(db, object_id)
    payments.write_off(db, user, voucher, day=data.day or clock.today(), reason=data.reason)
    return money.view(db, object_id, user)


@router.post("/orders/{object_id}/money/keep", response_model=MoneyOut)
def payment_keep(object_id: int, data: KeepIn, db: Session = DB,
                 user: UserProfile = Depends(require_employee)):
    """Eine Überzahlung am Auftrag behalten – das Zuviel wird Entgelt, je Steuersatz."""
    voucher = payments.voucher_for_order(db, object_id)
    payments.keep_overpayment(db, user, voucher, day=data.day or clock.today())
    return money.view(db, object_id, user)


@router.post("/orders/{object_id}/money/credit/preview", response_model=PaperOut,
             openapi_extra={"x-draft": True})
def credit_preview(object_id: int, data: CreditIn, db: Session = DB,
                   user: UserProfile = Depends(require_employee)):
    """Die Gutschrift zu einer Rechnung des Auftrags als Papier, wie sie freigegeben würde (ganze Rechnung, je Position oder Betrag je Satz, mit Grund) – ohne Nummer; nichts gespeichert."""
    return credits.preview(db, user, object_id, data)


@router.post("/orders/{object_id}/money/credit", response_model=IssuedOut)
def credit_release(object_id: int, data: CreditIn, db: Session = DB,
                   user: UserProfile = Depends(require_employee)):
    """Gutschrift stellen: zu genau einer Rechnung des Auftrags, nie mehr als gestellt – Nummer, Papier (Dokument «Gutschrift» am Auftrag) und Geldereignis in einem Zug; ohne Mail (senden über eine Mail mit `paper` 'credit')."""
    event, _doc = credits.release(db, user, object_id, data)
    return invoices.issued_out(db, event)


@router.post("/orders/{object_id}/money/replace/preview", response_model=ReplacePreviewOut,
             openapi_extra={"x-draft": True})
def replace_preview(object_id: int, data: ReplaceIn, db: Session = DB,
                    user: UserProfile = Depends(require_employee)):
    """Die Papiere einer ersetzten Rechnung, wie sie entstünden (die neue Rechnung und die Gutschrift), mit der alten und der neuen Anschrift – ohne Nummer; nichts gespeichert."""
    return replacing.preview(db, user, object_id, data)


@router.post("/orders/{object_id}/money/replace", response_model=CancelOut)
def replace_release(object_id: int, data: ReplaceIn, db: Session = DB,
                    user: UserProfile = Depends(require_employee)):
    """Eine Rechnung ersetzen, wenn Anschrift, Firma oder privat oder die Referenz des Kunden nicht stimmt: ganze Gutschrift und neue Rechnung mit denselben Positionen, Preisen und Kurs in einem Zug, bezahlt bleibt bezahlt – ohne Mail (senden über eine Mail mit `paper` 'replace')."""
    docs = replacing.release(db, user, object_id, data)
    return {"documents": [d.object_id for d in docs], "money": money.view(db, object_id, user)}


@router.post("/orders/{object_id}/money/cancel/preview", response_model=CancelPreviewOut,
             openapi_extra={"x-draft": True})
def cancel_preview(object_id: int, data: CancelIn, db: Session = DB,
                   user: UserProfile = Depends(require_employee)):
    """Die Papiere eines Storno, wie sie entstünden (je Rechnung mit Rest eine Gutschrift, dazu die Rechnung «Stornogebühr») – ohne Nummer; nichts gespeichert."""
    return credits.cancel_preview(db, user, object_id, data)


@router.post("/orders/{object_id}/money/cancel", response_model=CancelOut)
def cancel_release(object_id: int, data: CancelIn, db: Session = DB,
                   user: UserProfile = Depends(require_employee)):
    """Den Auftrag stornieren: jede Rechnung mit Rest wird ganz gutgeschrieben, auf Wunsch eine Rechnung «Stornogebühr», danach keine Offerte, Rechnung oder Position mehr – in einem Zug, nicht zurückzunehmen; ohne Mail (senden über eine Mail mit `paper` 'cancel')."""
    docs = credits.cancel(db, user, object_id, data)
    return {"documents": [d.object_id for d in docs], "money": money.view(db, object_id, user)}


@router.post("/orders/{object_id}/money/refunds", response_model=MoneyOut)
def refund_record(object_id: int, data: RefundIn, db: Session = DB,
                  user: UserProfile = Depends(require_employee)):
    """Eine Rückzahlung erfassen – nur bei «überzahlt», höchstens die Überzahlung (Betrag brutto, Tag, Weg, Empfänger, Referenz); eine Kartenzahlung online erstattet der Zahlungsdienst, das ERP bucht sie selbst."""
    voucher = payments.voucher_for_order(db, object_id)
    payments.refund(db, user, voucher, day=data.day or clock.today(), amount=payments.amount_of(data.amount),
                    method=data.method, payee=data.payee, reference=data.reference,
                    chf=payments.chf_of(data.chf))
    return money.view(db, object_id, user)


@router.post("/orders/{object_id}/money/card-refunds", response_model=MoneyOut)
def card_refund(object_id: int, data: CardRefundIn, db: Session = DB,
                user: UserProfile = Depends(require_employee)):
    """Eine Kartenzahlung mit Karte erstatten (ganz oder teilweise) über den Zahlungsdienst – gebucht wird die Rückzahlung erst, wenn er es meldet; bis dahin steht sie als «ausgelöst»; derselbe Schlüssel erstattet nie zweimal."""
    voucher = payments.voucher_for_order(db, object_id)
    stripe_pay.card_refund(db, user, voucher, payment=data.payment, amount=payments.amount_of(data.amount),
                           key=data.key)
    return money.view(db, object_id, user)


@router.post("/orders/{object_id}/money/reminder/preview", response_model=PaperOut,
             openapi_extra={"x-draft": True})
def reminder_preview(object_id: int, data: ReminderIn, db: Session = DB,
                     _: UserProfile = Depends(require_employee)):
    """Die nächste Mahnung zu einer überfälligen Rechnung des Auftrags als Papier (Stufe 1–3, offener Betrag, neue Frist, Zahlteil) – ohne Nummer; nichts gespeichert."""
    return reminders.preview(db, object_id, data)


@router.post("/orders/{object_id}/money/reminder", response_model=MoneyOut)
def reminder_release(object_id: int, data: ReminderIn, db: Session = DB,
                     user: UserProfile = Depends(require_employee)):
    """Die nächste Mahnung zu einer überfälligen Rechnung stellen – ein Papier (Dokument der Stufe am Auftrag), kein Geldereignis; Stufe n erst nach der Frist von Stufe n−1, höchstens drei; ohne Mail (senden über eine Mail mit `paper` 'reminder')."""
    reminders.release(db, user, object_id, data)
    return money.view(db, object_id, user)


@router.post("/orders/{object_id}/money/reminder/pause", response_model=MoneyOut)
def reminder_pause(object_id: int, data: PauseIn, db: Session = DB,
                   user: UserProfile = Depends(require_employee)):
    """«Nicht mahnen bis»: eine offene Rechnung des Auftrags bis und mit einem Tag nicht mahnen und nicht betreiben, mit Grund (Zahlungsvereinbarung, Reklamation, Konkurs); ohne Tag wird wieder gemahnt."""
    reminders.pause(db, user, object_id, data)
    return money.view(db, object_id, user)


@router.post("/orders/{object_id}/money/{kind}/preview", response_model=PaperOut,
             openapi_extra={"x-draft": True})
def part_preview(object_id: int, kind: Literal["deposit", "partial"], data: PartIn, db: Session = DB,
                 _: UserProfile = Depends(require_employee)):
    """Die Anzahlungs- ('deposit') bzw. Teilrechnung ('partial') als Papier, wie sie freigegeben würde – ohne Nummer; nichts gespeichert."""
    return invoices.part_preview(db, object_id, kind, data)


@router.post("/orders/{object_id}/money/{kind}", response_model=IssuedOut)
def part_release(object_id: int, kind: Literal["deposit", "partial"], data: PartIn, db: Session = DB,
                 user: UserProfile = Depends(require_employee)):
    """Anzahlungs- ('deposit') bzw. Teilrechnung ('partial') stellen: ein Anteil des Totals (Prozent oder Betrag brutto), Nummer, Papier und Geldereignis in einem Zug – ohne Mail."""
    event, _doc = invoices.part_release(db, user, object_id, kind, data)
    return invoices.issued_out(db, event)


@router.post("/money/events/{event_id}/confirm", response_model=MoneyOut)
def payment_confirm(event_id: int, data: ConfirmIn, db: Session = DB,
                    user: UserProfile = Depends(require_employee)):
    """Eine Zahlung oder Rückzahlung der Partei per Mail bestätigen – ohne Papier und ohne MWST, genau einmal (ein zweites Mal mit `again`)."""
    event = payments.event_by_id(db, event_id)
    expenses.assert_sale(payments.voucher_of_event(db, event))
    payments.confirm(db, user, event, again=data.again)
    return money.view(db, payments.place_of(db, payments.voucher_of_event(db, event)), user)


@router.post("/money/events/{event_id}/reverse", response_model=MoneyOut)
def payment_reverse(event_id: int, data: ReverseIn, db: Session = DB,
                    user: UserProfile = Depends(require_employee)):
    """Eine falsch erfasste Zahlung, Ausbuchung oder Überzahlung gegenbuchen – genau einmal, mit Grund; eine Online-Zahlung nie von Hand."""
    expenses.assert_sale(payments.voucher_of_event(db, payments.event_by_id(db, event_id)))
    event = payments.reverse(db, user, event_id, reason=data.reason)
    return money.view(db, payments.place_of(db, payments.voucher_of_event(db, event)), user)


@router.get("/companies/{object_id}/open-items", response_model=OpenItemsOut)
def open_items(object_id: int, after: Optional[str] = None, db: Session = DB,
               _: UserProfile = Depends(require_employee)):
    """Offene Posten einer eigenen Gesellschaft: je Rechnung, die noch offen ist, Partei, Datum, fällig und offen – die ältesten fälligen zuerst, 30 je Seite (`after` = `next` der vorigen Seite)."""
    return payments.open_items(db, object_id, after=after)


@router.get("/rates", response_model=RatesOut)
def rates_of(db: Session = DB, _: UserProfile = Depends(require_admin)):
    """Die Kurse je Währung (ESTV-Monatsmittel): die letzten zwölf Monate und der nächste – nur der Admin."""
    return fx.view(db)


@router.post("/rates", response_model=RatesOut)
def rate_enter(data: RateIn, db: Session = DB, user: UserProfile = Depends(require_admin)):
    """Den Kurs einer Währung für einen Monat eintragen (ESTV-Monatsmittel, Franken für 1 Einheit) – eine Berichtigung ist ein neuer Eintrag, der jüngste gilt; nur der Admin."""
    fx.enter(db, user, currency=data.currency, month=data.month, rate=data.rate)
    return fx.view(db)


@router.get("/companies/{object_id}/periods", response_model=PeriodOut)
def period_of(object_id: int, db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Bis wann die Bücher einer eigenen Gesellschaft abgeschlossen sind."""
    sites.require_own(db, object_id)
    return PeriodOut(company=object_id, closed_until=periods.closed_until(db, object_id))


@router.post("/companies/{object_id}/periods", response_model=PeriodOut)
def period_close(object_id: int, data: PeriodIn, db: Session = DB,
                 user: UserProfile = Depends(require_admin)):
    """Die Bücher einer eigenen Gesellschaft bis zum Ende eines Monats abschliessen – nur vorwärts, nur der Admin."""
    ledger_close.close(db, user, object_id, data.until)
    return PeriodOut(company=object_id, closed_until=periods.closed_until(db, object_id))


#: Die Bankdatei – ein Feld der Form.
BANK_FILE = File(..., description=f"Die Bankdatei: camt.054 (Gutschriftsanzeige) oder camt.053 "
                                  f"(Kontoauszug) als XML, höchstens {camt.MAX_BYTES // 1024 // 1024} MB.")


def _read(file: UploadFile) -> bytes:
    """Höchstens eine Grenze mehr als erlaubt lesen – der Rest wird nie geladen."""
    return file.file.read(camt.MAX_BYTES + 1)


@router.post("/companies/{object_id}/bank-file/preview", response_model=BankFileOut,
             openapi_extra={"x-draft": True})
def bank_file_preview(object_id: int, file: UploadFile = BANK_FILE, db: Session = DB,
                      user: UserProfile = Depends(require_employee)):
    """Eine Bankdatei (camt.054/camt.053) einer eigenen Gesellschaft lesen: je Gutschrift zugeordnet (Rechnung, Partei, offen), schon erfasst oder ohne Zuordnung mit Grund – nichts gespeichert."""
    return bank_file.preview(db, user, object_id, _read(file))


@router.post("/companies/{object_id}/bank-file", response_model=BankFileOut)
def bank_file_book(object_id: int, file: UploadFile = BANK_FILE,
                   also: list[str] = Form(default_factory=list, description="Die `key` der Zeilen «vielleicht schon "
                                          "erfasst» (`maybe`), die trotzdem gebucht werden; leer = keine davon."),
                   db: Session = DB,
                   user: UserProfile = Depends(require_employee)):
    """Eine Bankdatei übernehmen: jede zugeordnete Gutschrift als Zahlung (Überweisung, Referenz der Bank) buchen und die Datei als Dokument «Bankauszug» an die Gesellschaft legen – dieselbe Datei zweimal bucht nichts doppelt."""
    return bank_file.book(db, user, object_id, _read(file), file.filename, also)
