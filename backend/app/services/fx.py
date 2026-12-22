"""►►► **Der Kurs – je Währung und Monat** (E5b-1, Bau-Soll ``docs/konzept/neubau/e5b-e6-ausland-ausgaben.md``
§2, W3–W4, D1). ◄◄◄

* ``entry_problem`` ↔ ``assert_entry`` · ``enter`` – den Kurs eines Monats eintragen (nur der Admin,
  ``policy`` «money.rate»): > 0, höchstens sechs Nachkommastellen, der Monat höchstens der nächste. Eine
  Berichtigung ist eine neue Zeile (``fx_rates`` ist append-only) – **die jüngste je Währung und Monat gilt**.
* ``rate_of`` – der geltende Kurs am Tag (der Monat des Tages); ``rate_problem`` ↔ ``assert_rate`` – fehlt er,
  hält jedes Geldereignis in Fremdwährung mit Satz (W3a); ``latest_before`` – der Rückfall des Zahlungsdienstes.
* ``freeze`` – **die EINE Hilfe, die einen Kurs an ein Geldereignis heftet** (W4): ``Fx`` mit Kurs, Quelle und
  Datum, in CHF ``None``. ``Fx.lines`` rechnet je Zeile die Franken (``money.to_chf`` bzw. ``spread_chf``).
* Die Aufgabe ``money-rate:<Währung>:<JJJJ-MM>`` (§2.4) am Betreiber, Teil ``geld``, nur der Admin.
* ``view`` – die letzten zwölf Monate je Währung für den Teil «Kurse» am Betreiber.

Rechnen tut hier nichts: umgerechnet wird nur in ``domain/money`` (``to_chf``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..core import clock
from ..domain import accounts, money, policy
from ..domain import currency as cur
from ..domain.errors import Conflict, Invalid
from ..models import BankAccount, BankLine, FxRate, LedgerClosing, LedgerPost, UserProfile, Voucher
from . import sites, tasks

#: Die Stelle am Betreiber (``data-todo``) – der Abschnitt «Geld».
PART = "geld"
#: Wie viele Monate «Kurse» je Währung zeigt.
SHOWN_MONTHS = 12
#: Ab diesem Tag des Vormonats ist der Kurs des nächsten Monats eine Aufgabe (ESTV publiziert um den 25.).
DUE_DAY = 25


def month_of(day: date) -> date:
    """Der Monat eines Tages – sein Erster (so steht er in ``fx_rates.month``)."""
    return day.replace(day=1)


def _next_month(day: date) -> date:
    return (month_of(day) + timedelta(days=32)).replace(day=1)


def month_words(month: date) -> str:
    """«März 2027»."""
    return f"{clock.MONTHS[month.month - 1]} {month.year}"


# ---------------------------------------------------------------------------
# Eintragen
# ---------------------------------------------------------------------------

def _rate_value(value: Any) -> Optional[Decimal]:
    try:
        return Decimal(str(value).strip().replace("'", "").replace("’", ""))
    except (InvalidOperation, ValueError):
        return None


def entry_problem(currency: str, month: date, rate: Any, today: Optional[date] = None
                  ) -> Optional[tuple[str, str]]:
    """►► **Was an einem Kurs nicht passt** – (Feld, Satz) oder ``None``: eine Währung ausser CHF, ein Monat
    (der Erste) höchstens der nächste, ein Kurs über 0 mit höchstens sechs Nachkommastellen. ◄◄"""
    if currency == money.HOME_CURRENCY or currency not in cur.CURRENCIES:
        return "currency", (f"«{currency}» – ein Kurs gilt für eine fremde Währung: "
                            + ", ".join(c for c in cur.CURRENCIES if c != money.HOME_CURRENCY) + ".")
    if month.day != 1:
        return "month", f"Ein Kurs gilt für einen Monat – der Erste, nicht der {month:%d.%m.%Y}."
    limit = _next_month(today or clock.today())
    if month > limit:
        return "month", (f"Eingetragen wird höchstens der Kurs für {month_words(limit)} – "
                         f"nicht für {month_words(month)}.")
    value = _rate_value(rate)
    if value is None or not value.is_finite() or value <= 0:
        return "rate", f"Der Kurs ist eine Zahl über 0 (Franken für 1 {currency}) – nicht «{rate}»."
    if -value.as_tuple().exponent > money.RATE_PLACES:
        return "rate", f"Ein Kurs hat höchstens {money.RATE_PLACES} Nachkommastellen – «{rate}» hat mehr."
    if value >= 1000:
        return "rate", f"Ein Kurs von {value} Franken für 1 {currency} ist ein Tippfehler."
    return None


def assert_entry(currency: str, month: date, rate: Any) -> Decimal:
    """Dieselbe Regel als Tor; gibt den Kurs als Zahl zurück."""
    problem = entry_problem(currency, month, rate)
    if problem:
        raise Invalid(problem[1], field=problem[0])
    return Decimal(str(rate).strip().replace("'", "").replace("’", ""))


def assert_unwritten(db: Session, currency: str, month: date) -> None:
    """Mit dem Kurs eines festgeschriebenen Monats ist das EUR-Konto gebucht – er bleibt, wie er ist."""
    if currency == "EUR" and db.query(LedgerPost.id).join(LedgerClosing, LedgerClosing.id == LedgerPost.closing_id).filter(
            LedgerClosing.month == month, LedgerPost.account == accounts.BANK_EUR).first() is not None:
        raise Conflict(f"Der {month_words(month)} ist mit diesem Kurs festgeschrieben – er lässt sich nicht mehr ändern. "
                       f"Einen Unterschied gleicht der nächste Monat von selbst aus.", code="posted", field="rate")


def enter(db: Session, actor: UserProfile, *, currency: str, month: date, rate: Any) -> FxRate:
    """►► **Den Kurs eines Monats eintragen** – nur der Admin; eine Berichtigung ist eine neue Zeile. ◄◄"""
    policy.require(actor, "money.rate")
    currency = (currency or "").strip().upper()
    value = assert_entry(currency, month, rate)
    assert_unwritten(db, currency, month)
    row = FxRate(currency=currency, month=month, rate=value, source=money.ESTV, created_by=actor.id)
    db.add(row)
    db.flush()
    return row


# ---------------------------------------------------------------------------
# Lesen und anheften
# ---------------------------------------------------------------------------

def rate_of(db: Session, currency: str, day: date) -> Optional[FxRate]:
    """►► **Der geltende Kurs am Tag** – die jüngste Zeile für die Währung und den Monat des Tages. ◄◄"""
    return (db.query(FxRate).filter(FxRate.currency == currency, FxRate.month == month_of(day))
            .order_by(FxRate.id.desc()).first())


def latest_before(db: Session, currency: str, day: date) -> Optional[FxRate]:
    """Der jüngste Kurs eines früheren Monats – nur der Rückfall des Zahlungsdienstes (D4)."""
    return (db.query(FxRate).filter(FxRate.currency == currency, FxRate.month < month_of(day))
            .order_by(FxRate.month.desc(), FxRate.id.desc()).first())


def missing_words(currency: str, day: date) -> str:
    """Der Satz, wenn der Kurs fehlt (W3a)."""
    return (f"Kurs {currency} {month_words(month_of(day))} fehlt – der Admin trägt ihn ein "
            f"({money.ESTV}).")


def rate_problem(db: Session, currency: str, day: date) -> Optional[str]:
    """►► **Fehlt der Kurs für ein Geldereignis in Fremdwährung?** (W3a) – in CHF nie. ◄◄"""
    if currency == money.HOME_CURRENCY or rate_of(db, currency, day) is not None:
        return None
    return missing_words(currency, day)


def assert_rate(db: Session, currency: str, day: date) -> None:
    """Dieselbe Regel als Tor – 409 ``rate``."""
    problem = rate_problem(db, currency, day)
    if problem:
        raise Conflict(problem, code="rate")


@dataclass(frozen=True)
class Fx:
    """►► **Der Kurs eines Geldereignisses** – eingefroren mit ihm (W4). ``chf`` = der Franken-Betrag der Bank
    (Quelle «Bank» · «Karte»): dann summieren die Zeilen genau auf ihn. ◄◄"""

    rate: Decimal
    source: str
    day: date
    chf: Optional[Decimal] = None

    def lines(self, rows: list[dict[str, Any]]) -> list[tuple[Decimal, Decimal]]:
        """Je Zeile (Netto, Steuer) in Franken – ``money.spread_chf`` mit Betrag, sonst ``to_chf``."""
        if self.chf is not None:
            return money.spread_chf(rows, self.chf, self.rate)
        return money.chf_rows(rows, self.rate)


def chf_lines(fx: Optional[Fx], rows: list[dict[str, Any]]) -> list[tuple[Decimal, Decimal]]:
    """Die Franken je Zeile – in CHF die Beträge selbst (EINE Stelle für jeden Schreiber)."""
    if fx is None:
        return money.chf_rows(rows, None)
    return fx.lines(rows)


def freeze(db: Session, currency: str, day: date) -> Optional[Fx]:
    """►►► **Der Monatskurs für ein Geldereignis am Tag** – in CHF ``None``; fehlt er, der Halt (W3a). ◄◄◄"""
    if currency == money.HOME_CURRENCY:
        return None
    assert_rate(db, currency, day)
    row = rate_of(db, currency, day)
    return Fx(Decimal(row.rate), money.ESTV, row.month)


def of_event(event: Any) -> Optional[Fx]:
    """Der Kurs, den ein Ereignis trägt (Gutschrift: der ihrer Rechnung; Gegenbuchung: der des Originals)."""
    if event is None or event.rate is None:
        return None
    return Fx(Decimal(event.rate), event.rate_source, event.rate_date)


def given(amount: Decimal, chf: Decimal, source: str, day: date) -> Fx:
    """Der Kurs aus einem Franken-Betrag (Bank, Karte am Terminal): CHF ÷ Betrag, die Zeilen genau auf ``chf``."""
    return Fx(money.bank_rate(chf, amount), source, day, chf=Decimal(chf))


def paper_notes(currency: str, fx: Optional[Fx], rows: list[dict[str, Any]],
                chf: list[tuple[Decimal, Decimal]]) -> list[str]:
    """►► **Was ein Papier in Fremdwährung unter den Summen sagt** (§2.3): die Kurszeile, je Satz mit Steuer
    «MWST 8.1 % in CHF 76.14» – aus den Franken, wie sie gebucht werden. ◄◄"""
    if fx is None or currency == money.HOME_CURRENCY:
        return []
    return [money.rate_line(currency, fx.rate, fx.source, fx.day)] + money.chf_tax_lines(rows, [t for _, t in chf])


# ---------------------------------------------------------------------------
# Aufgabe und Ansicht
# ---------------------------------------------------------------------------

def _open_currencies(db: Session) -> dict[str, date]:
    """Je fremde Währung der Monat, seit dem ein Bankkonto in ihr läuft oder ein offener Beleg in ihr besteht (nicht beglichen, nicht
    storniert) – EINE Abfrage über die Belege, der Saldo je Beleg aus ``payments.balance_of``."""
    from . import money as beleg
    from . import payments
    since: dict[str, date] = {}
    for v in (db.query(Voucher).filter(Voucher.currency != money.HOME_CURRENCY)
              .order_by(Voucher.id)):
        if v.currency in since and since[v.currency] <= month_of(clock.local_day(v.created_at)):
            continue
        if beleg.cancellation_of(db, v) is not None or payments.balance_of(db, v).state == "settled":
            continue
        since[v.currency] = min(since.get(v.currency, date.max), month_of(clock.local_day(v.created_at)))
    # Ein laufendes Konto in fremder Währung braucht jeden Monat seinen Kurs (Buchhaltung 3).
    for code, first in (db.query(BankAccount.currency, func.min(BankLine.booked_on)).join(BankLine, BankLine.account_id == BankAccount.id)
                        .filter(BankAccount.is_active, BankAccount.closed_on.is_(None), BankAccount.currency != money.HOME_CURRENCY)
                        .group_by(BankAccount.currency)):
        since[code] = min(since.get(code, date.max), month_of(first))
    return since


def due_months(db: Session, today: Optional[date] = None) -> list[tuple[str, date]]:
    """►► **Welche Kurse fehlen** (§2.4): je Währung mit offenem Beleg jeder Monat seit dem ältesten offenen
    Beleg bis heute, ab dem 25. dazu der nächste – ohne Altersfilter: ein fehlender Kurs bleibt eine Aufgabe,
    bis er da ist. ◄◄"""
    today = today or clock.today()
    out = []
    for currency, first in sorted(_open_currencies(db).items()):
        last = _next_month(today) if today.day >= DUE_DAY else month_of(today)
        have = {r.month for r in db.query(FxRate.month).filter(FxRate.currency == currency,
                                                              FxRate.month >= first)}
        month = first
        while month <= last:
            if month not in have:
                out.append((currency, month))
            month = _next_month(month)
    return out


def _tasks(db: Session) -> list[tasks.Task]:
    operator = sites.find_operator(db)
    if operator is None or operator.object_id is None:
        return []
    out = []
    for currency, month in due_months(db):
        since = (month - timedelta(days=1)).replace(day=DUE_DAY)
        out.append(tasks.Task(key=f"money-rate:{currency}:{month:%Y-%m}", object_id=operator.object_id,
                              part=PART, competence=None, since=tasks.start_of(since), rule="admin"))
    return out


tasks.source(lambda db, staff, now: _tasks(db))


def currencies_in_use(db: Session) -> list[str]:
    """Die fremden Währungen, die an Belegen vorkommen oder einen Kurs haben – sonst EUR."""
    found = {c for (c,) in db.query(Voucher.currency).filter(Voucher.currency != money.HOME_CURRENCY).distinct()}
    found |= {c for (c,) in db.query(FxRate.currency).distinct()}
    return sorted(found or {"EUR"})


def view(db: Session, today: Optional[date] = None) -> dict[str, Any]:
    """►► **Die Kurse für den Teil «Kurse»** – je Währung die letzten zwölf Monate (der nächste dazu, sobald
    er eingetragen werden kann), je Monat der geltende Kurs und wie oft er berichtigt wurde. ◄◄"""
    today = today or clock.today()
    last = _next_month(today)
    months = [last]
    while len(months) < SHOWN_MONTHS + 1:
        months.append((months[-1] - timedelta(days=1)).replace(day=1))
    out = []
    for currency in currencies_in_use(db):
        rows = (db.query(FxRate).filter(FxRate.currency == currency, FxRate.month >= months[-1])
                .order_by(FxRate.id).all())
        by_month: dict[date, list[FxRate]] = {}
        for r in rows:
            by_month.setdefault(r.month, []).append(r)
        out.append({"currency": currency, "months": [
            {"month": m, "words": month_words(m),
             "rate": money.rate_shown(by_month[m][-1].rate) if m in by_month else None,
             "corrected": max(len(by_month.get(m, [])) - 1, 0),
             "entered": by_month[m][-1].created_at if m in by_month else None}
            for m in months]})
    return {"currencies": out, "next": last, "source": money.ESTV,
            "hint": money.RATE_SOURCES[money.ESTV]}
