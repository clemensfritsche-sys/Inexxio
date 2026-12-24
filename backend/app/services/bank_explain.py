"""►►► **Jede Bankzeile erklären** (Buchhaltung 2b, Soll ``docs/konzept/buchhaltung-start.md`` C1–C6). ◄◄◄

Eine Zeile ist **erklärt**, wenn die Bankdatei daraus eine Zahlung buchte (dieselbe Referenz im Journal) oder ein Mensch sagte,
was sie ist (``bank_explanations``). Alles andere ist «zu klären» – EINE Abfrage ``open_lines`` für Ansicht, Aufgabe und Abschluss.

* ``explain`` – ein Wort: **verknüpfen**, was schon im Journal steht (Zahlung, Lohnlauf: nie zweimal gebucht) · eine Rechnung
  bezahlen (``payments.record``, dieselbe Stelle wie von Hand) · Kartenauszahlung und Übertrag · eine freie Buchung mit Wort.
* ``undo`` – zurücknehmen mit Grund: was dabei gebucht wurde, wird gegengebucht, das Original bleibt.
* **Vorgeschlagen** wird höchstens eines je Zeile (``Pool.suggest``), in fester Reihenfolge; gebucht wird nur, was ein Mensch
  bestätigt. Betrag und Name genügen für einen Vorschlag, nie für eine Buchung.
* **Lohn**: die Zeilen einer Lohndatei sind EINE Zeile «Lohnlauf», ohne Namen.
* ``pockets`` – was neben der Bank liegt, abgeleitet: Kasse, Kartengeld unterwegs, Kreditkarte, privat Bezahltes, Restkaufpreis.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from functools import cached_property
from typing import Any, Iterable, Optional

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from ..core import clock, reading
from ..domain import bank as rules
from ..domain import bank_words as bw
from ..domain import currency as cur
from ..domain import money, policy
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import (BankAccount, BankExplanation, BankLine, BankStatement, CompanySettings, Document, Log, MoneyEvent, UserProfile, Voucher,
                      WageSlip)
from . import bank, documents, expenses, fx, journal, objects, payments, record_labels, sites, takeover, tasks

D = Decimal
#: Die Stelle an der Gesellschaft (``data-todo``).
PART = "bank"

#: Eine Erklärung gilt: nicht zurückgenommen, und keine der Zahlungen, auf die sie nur zeigt, ist gegengebucht.
_VALID = f"""x.undoes_id IS NULL AND NOT EXISTS (SELECT 1 FROM bank_explanations u WHERE u.undoes_id = x.id)
  AND NOT (x.word IN ('{bw.PAYMENT}', '{bw.PAYROLL}', '{bw.INVOICE}')
           AND EXISTS (SELECT 1 FROM money_events o WHERE o.reverses_id = ANY (x.event_ids)))"""

#: ►►► **Die Zeilen ohne Erklärung** – die EINE Abfrage. ◄◄◄
_OPEN_SQL = text(f"""
SELECT l.id, l.account_id, a.company_object_id AS company, l.booked_on, l.amount, a.currency
  FROM bank_lines l JOIN bank_accounts a ON a.id = l.account_id AND a.is_active
 WHERE (CAST(:company AS bigint) IS NULL OR a.company_object_id = :company)
   AND NOT EXISTS (SELECT 1 FROM money_events e WHERE e.company_object_id = a.company_object_id AND e.reference = l.key
                      AND NOT EXISTS (SELECT 1 FROM money_events o WHERE o.reverses_id = e.id))
   AND NOT EXISTS (SELECT 1 FROM bank_explanations x WHERE x.line_ids @> ARRAY[l.id] AND {_VALID})
 ORDER BY l.booked_on, l.id""")

_VALID_SQL = text(f"SELECT x.id FROM bank_explanations x WHERE x.company_object_id = :company AND {_VALID} ORDER BY x.id")

_OF_EVENTS_SQL = text(f"SELECT x.id FROM bank_explanations x WHERE x.event_ids && CAST(:events AS bigint[]) AND {_VALID}")

#: Jede Zahlung und Rückzahlung mit ihrem Betrag, wie ihn die Bank sieht (Minus = hinaus) – ohne gegengebuchte.
_MOVES_SQL = text("""
SELECT e.id, e.kind, e.method, e.doc_date, e.currency, e.rate_source, e.party_object_id AS party, e.payer_object_id AS payer, e.journal_no,
       e.reference, v.direction, v.order_id,
       (CASE WHEN (v.direction = 'in') = (e.kind = 'payment') THEN 1 ELSE -1 END) * sum(m.net + m.tax) AS gross,
       (CASE WHEN (v.direction = 'in') = (e.kind = 'payment') THEN 1 ELSE -1 END) * sum(m.net_chf + m.tax_chf) AS chf
  FROM money_events e JOIN vouchers v ON v.id = e.voucher_id JOIN money_lines m ON m.money_event_id = e.id
 WHERE e.company_object_id = :company AND e.kind IN ('payment', 'refund')
   AND NOT EXISTS (SELECT 1 FROM money_events o WHERE o.reverses_id = e.id)
 GROUP BY e.id, v.id ORDER BY e.doc_date, e.id""")


def open_lines(db: Session, company: Optional[int] = None) -> list[Any]:
    return list(db.execute(_OPEN_SQL, {"company": company}).mappings())


def explanations(db: Session, company: int) -> list[BankExplanation]:
    """Die geltenden Erklärungen einer Gesellschaft."""
    ids = [i for (i,) in db.execute(_VALID_SQL, {"company": company})]
    return db.query(BankExplanation).filter(BankExplanation.id.in_(ids)).order_by(BankExplanation.id).all() if ids else []


def explained_keys(db: Session, company: int, keys: Iterable[str]) -> set[str]:
    """Welche dieser Buchungen der Bank ein Mensch schon erklärt hat – die Bankdatei bucht sie nicht noch einmal."""
    rows = db.query(BankLine.id, BankLine.key).join(BankAccount, BankAccount.id == BankLine.account_id).filter(
        BankAccount.company_object_id == company, BankAccount.is_active, BankLine.key.in_(list(keys))).all()
    if not rows:
        return set()
    done = {i for x in explanations(db, company) for i in x.line_ids}
    return {k for i, k in rows if i in done}


def banked(db: Session, company: int) -> dict[int, set[str]]:
    """Je Zahlung, die in einer erklärten Bankzeile steckt, die Schlüssel dieser Zeilen – auch die, die selbst keine Referenz trägt."""
    said = [x for x in explanations(db, company) if x.event_ids]
    keys = dict(db.query(BankLine.id, BankLine.key).filter(BankLine.id.in_({i for x in said for i in x.line_ids})).all()) if said else {}
    out: dict[int, set[str]] = {}
    for x in said:
        for i in x.event_ids:
            out.setdefault(i, set()).update(keys[n] for n in x.line_ids if n in keys)
    return out


def used_keys(db: Session, company: int, reference: str) -> list[str]:
    """Die Schlüssel mit dieser Referenz der Bank, die schon eine Zahlung oder eine erklärte Bankzeile tragen."""
    same = payments.same_reference
    booked = [k for (k,) in db.query(MoneyEvent.reference).filter(MoneyEvent.company_object_id == company, same(MoneyEvent.reference, reference))]
    lines = [k for (k,) in db.query(BankLine.key).join(BankAccount, BankAccount.id == BankLine.account_id).filter(
        BankAccount.company_object_id == company, BankAccount.is_active, BankLine.reversal.is_(False), same(BankLine.key, reference))]
    return sorted({*booked, *explained_keys(db, company, lines)})


# ---------------------------------------------------------------------------
# Was zur Wahl steht
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PayFile:
    """Eine Zahlungsdatei der Löhne: ihr Geldereignis, der Tag, die Auszahlungen (nur Beträge, keine Namen)."""

    event: int
    day: date
    word: str
    payouts: tuple[Decimal, ...]


class Pool:
    """►► **Was im Journal auf eine Bankzeile wartet** – einmal gelesen, für jede Zeile gefragt. ◄◄"""

    def __init__(self, db: Session, company: int) -> None:
        self.db, self.company = db, company
        self.explained = explanations(db, company)
        self.open = {r["id"]: r for r in open_lines(db, company)}

    @cached_property
    def covered(self) -> set[int]:
        """Die Zahlungen, die ihre Bankzeile schon haben."""
        return {i for x in self.explained for i in x.event_ids} | {i for (i,) in self.db.execute(text(
            "SELECT e.id FROM money_events e JOIN bank_accounts a ON a.company_object_id = e.company_object_id AND a.is_active "
            "JOIN bank_lines l ON l.account_id = a.id AND l.key = e.reference WHERE e.company_object_id = :c"), {"c": self.company})}

    @cached_property
    def moves(self) -> list[Any]:
        return list(self.db.execute(_MOVES_SQL, {"company": self.company}).mappings())

    @cached_property
    def names(self) -> dict[int, Any]:
        found = {m["party"] for m in self.moves} | {i["party"] for i in self.invoices}
        return record_labels.labels(self.db, {p for p in found if p})

    def name(self, party: Optional[int]) -> str:
        return self.names[party].name or "" if party in self.names else ""

    @cached_property
    def transfers_in_journal(self) -> list[Any]:
        """Überweisungen von Hand, die noch keine Bankzeile haben."""
        return [m for m in self.moves if m["method"] == "bank" and m["id"] not in self.covered]

    @cached_property
    def cards(self) -> list[Any]:
        """Kartenzahlungen der Kundschaft (online und am Terminal), die noch nicht ausbezahlt sind."""
        return [m for m in self.moves if m["direction"] == "in" and m["method"] in ("card", money.ONLINE)
                and m["id"] not in self.covered]

    @cached_property
    def pay_files(self) -> list[PayFile]:
        found = {e.document_id: e for e in self.db.query(MoneyEvent).filter(
            MoneyEvent.company_object_id == self.company, MoneyEvent.kind == "payment_file") if e.id not in self.covered}
        if not found:
            return []
        numbers = dict(self.db.query(Document.object_id, Document.id).filter(Document.id.in_(found)).all())
        out = []
        for row in self.db.query(Log).filter(Log.event == "pay.file", Log.object_id == self.company).order_by(Log.id):
            event = found.get(numbers.get(row.payload["document"]))
            if event is not None:
                slips = self.db.query(WageSlip).filter(WageSlip.id.in_(row.payload["slips"])).all()
                out.append(PayFile(event.id, event.doc_date, _pay_word(row.payload["month"]),
                                   tuple(D(str(s.slip["payout"])) for s in slips)))
        return out

    @cached_property
    def invoices(self) -> list[dict[str, Any]]:
        """Was noch zu bezahlen ist: offene Rechnungen an Kunden (Plus) und von Lieferanten (Minus)."""
        out = [{"voucher": r["voucher"], "bill": None, "number": objects.obj_nr(r["invoice"]), "party": r["party"],
                "day": r["doc_date"], "currency": r["currency"], "open": D(r["open"])}
               for r in payments.open_rows(self.db, self.company)]
        return out + [{"voucher": v.id, "bill": b["id"], "number": b["number"], "party": v.party_object_id, "day": b["doc_date"],
                       "currency": v.currency, "open": -D(b["open"])} for v, b in expenses.open_bills(self.db, self.company)] + [
            {"voucher": v.id, "bill": None, "number": None, "party": v.party_object_id, "day": clock.today(), "currency": v.currency,
             "open": left} for v, left in expenses.credits_left(self.db, self.company)]

    @cached_property
    def habits(self) -> dict[tuple[str, bool], list[tuple[Decimal, BankExplanation]]]:
        """«Wie letztes Mal»: Empfänger und Richtung → die freien Buchungen mit ihrem Betrag, die jüngste zuletzt."""
        free = {i: x for x in self.explained if x.word in bw.WORDS for i in x.line_ids}
        if not free:
            return {}
        rows = self.db.query(BankLine.id, BankLine.party, BankLine.amount).filter(BankLine.id.in_(free), BankLine.party.isnot(None))
        out: dict[tuple[str, bool], list[tuple[Decimal, BankExplanation]]] = defaultdict(list)
        for i, p, a in rows.order_by(BankLine.booked_on, BankLine.id):
            out[_same(p), a > 0].append((a, free[i]))
        return out

    # ─── Der Vorschlag ──────────────────────────────────────────────────────────────────────────────

    def payroll_of(self, line: BankLine, day_lines: list[BankLine]) -> Optional[tuple[PayFile, list[int]]]:
        """►► **Gehört diese Zeile zu einer Lohndatei?** ◄◄ Dann diese Datei und alle ihre Zeilen. Der Betrag entscheidet, bei
        gleichen Beträgen (jeden Monat derselbe Lohn) die jüngste, die am Tag der Buchung schon ausgeführt war – eine von
        später nur, wenn keine passt."""
        if line.amount > 0:
            return None
        entries: dict[str, list[tuple[int, Decimal]]] = defaultdict(list)
        for x in day_lines:
            if x.booked_on == line.booked_on and x.account_id == line.account_id and x.amount < 0 and x.id in self.open:
                entries[x.entry].append((x.id, x.amount))
        near = [f for f in self.pay_files if -bw.NEAR_DAYS <= (line.booked_on - f.day).days <= bw.PAYROLL_DAYS]
        for f in sorted(near, key=lambda f: (f.day > line.booked_on, abs((f.day - line.booked_on).days), f.event)):
            hit = bw.payroll_lines(f.payouts, entries)
            if hit and line.id in hit:
                return f, hit
        return None

    def suggest(self, line: BankLine, currency: str) -> Optional[dict[str, Any]]:
        """►►► **Höchstens ein Vorschlag je Zeile** – schon erfasst | von der Bank storniert | offene Rechnung | zurückgekommen |
        Kartenauszahlung | anderes Konto | wie letztes Mal (der Lohnlauf davor, ``payroll_of``). ◄◄◄ Nennt die Bank einen anderen Namen
        als die Zahlung oder Rechnung, kommt diese zuletzt und sagt es (``other_name``): derselbe Betrag allein ist oft Zufall."""
        by_hand, bill = self._by_hand(line, currency), self._bill(line, currency)
        sure = [h for h in (by_hand, bill) if h is not None and not h["other_name"]]
        back = self._returned(line)
        if back is not None and line.reversal and by_hand not in sure:
            return back
        return next(iter(sure), None) or back or self._between(line, currency) or self._like_last(line) or by_hand or bill

    def _by_hand(self, line: BankLine, currency: str) -> Optional[dict[str, Any]]:
        """Eine Überweisung, die schon von Hand erfasst ist."""
        near = [m for m in self.transfers_in_journal if _value(m, currency) == line.amount
                and abs((m["doc_date"] - line.booked_on).days) <= bw.NEAR_DAYS]
        if not near:
            return None
        best = min(near, key=lambda m: (self.other_name(line, m["party"]), abs((m["doc_date"] - line.booked_on).days), m["id"]))
        return _hint(bw.PAYMENT, self.move_words(best), events=[best["id"]], other_name=self.other_name(line, best["party"]))

    def _bill(self, line: BankLine, currency: str) -> Optional[dict[str, Any]]:
        """Die eine offene Rechnung mit diesem Betrag – von mehreren die eine mit dem Namen der Bankzeile; sonst alle offenen einer
        Partei, die zusammen genau aufgehen."""
        due = [i for i in self.invoices if i["currency"] == currency and i["open"] == line.amount]
        groups = [[i] for i in due] or self._one_party(line.amount, currency)
        named = [g for g in groups if line.party and not self.other_name(line, g[0]["party"])]
        found = named if len(named) == 1 else groups
        if len(found) != 1:
            return None
        rows = found[0]
        return _hint(bw.INVOICE, self.invoice_words(rows[0]) if len(rows) == 1 else self.group_words(rows),
                     pays=[_pay(i) for i in rows], other_name=self.other_name(line, rows[0]["party"]))

    def _returned(self, line: BankLine) -> Optional[dict[str, Any]]:
        """Der Betrag einer früheren Zeile kommt zurück: die Bank nennt es Storno, oder eine Gutschrift trägt denselben Namen. (Eine
        Belastung nur mit Storno – sonst ist sie eher eine Rückzahlung an die Kundschaft.)"""
        found = [x for x in self.returns(line) if line.reversal or line.amount > 0 and bw.same_name(line.party, x.party)]
        best = next((x for x in found if bw.same_name(line.party, x.party)), found[0] if found else None)
        if best is None:
            return None
        return _hint(bw.RETURNED, f"die Zeile vom {clock.day(best.booked_on)}. Was damit bezahlt war, ist danach wieder offen",
                     line=best.id)

    def _between(self, line: BankLine, currency: str) -> Optional[dict[str, Any]]:
        """Die Kartenauszahlung oder die Gegenzeile auf dem anderen Konto."""
        guess = bw.payout_guess([(m["id"], _value(m, currency)) for m in self.cards if m["doc_date"] <= line.booked_on
                                 and _value(m, currency) is not None], line.amount) if line.amount > 0 else None
        if guess:
            fee = sum((_value(m, currency) for m in self.cards if m["id"] in guess), D(0)) - line.amount
            return _hint(bw.PAYOUT, f"{len(guess)} Kartenzahlung{'en' if len(guess) > 1 else ''}, Gebühr {cur.shown(fee, currency)}",
                         events=guess)
        other = next((r for r in self.counterparts(line, currency) if r["currency"] == currency and r["amount"] == -line.amount
                      and abs((r["booked_on"] - line.booked_on).days) <= bw.NEAR_DAYS), None)
        return _hint(bw.TRANSFER, "", line=other["id"]) if other is not None else None

    def _like_last(self, line: BankLine) -> Optional[dict[str, Any]]:
        """►► **Wie letztes Mal** ◄◄ – die jüngste freie Buchung derselben Partei, deren Betrag dazu passt: von derselben Bank kommen
        Gebühr und Darlehensrate. War der Betrag ein anderer, steht er dabei."""
        if not line.party:
            return None
        fits = [(a, x) for a, x in self.habits.get((_same(line.party), line.amount > 0), []) if bw.like_last(a, line.amount)]
        if not fits:
            return None
        before, last = next((f for f in reversed(fits) if f[0] == line.amount), fits[-1])
        about = "wie letztes Mal" if before == line.amount else f"wie letztes Mal, damals {cur.shown(abs(before), money.HOME_CURRENCY)}"
        return _hint(last.word, about, note=last.note)

    def other_name(self, line: BankLine, party: Optional[int]) -> bool:
        """Nennt die Bank jemand anderen? Ohne Namen auf der Zeile weiss man es nicht."""
        return bool(line.party) and not bw.same_name(line.party, self.name(party))

    def _one_party(self, amount: Decimal, currency: str) -> list[list[dict[str, Any]]]:
        """Je Partei ihre offenen Rechnungen, wenn sie zusammen genau diesen Betrag ergeben."""
        of: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for i in self.invoices:
            if i["number"] is not None and i["currency"] == currency and (i["open"] > 0) == (amount > 0):
                of[i["party"]].append(i)
        found = [rows for rows in of.values() if len(rows) > 1 and sum((i["open"] for i in rows), D(0)) == amount]
        return [sorted(rows, key=lambda i: (i["day"], i["voucher"])) for rows in found]

    def returns(self, line: BankLine) -> list[BankLine]:
        """►► **Welche Zeile hier zurückkommt** ◄◄ – auf demselben Konto, derselbe Betrag in der Gegenrichtung, höchstens
        ``RETURN_DAYS`` davor, noch offen oder als eine Zahlung oder ein freies Wort erklärt; die jüngste zuerst. (Lohn, Übertrag und
        Kartenauszahlung nehmen mehrere Zeilen oder Zahlungen zusammen; Lohn hat sein eigenes Wort.)"""
        rows = self.db.query(BankLine).filter(
            BankLine.account_id == line.account_id, BankLine.amount == -line.amount, BankLine.id != line.id,
            BankLine.booked_on <= line.booked_on, BankLine.booked_on >= line.booked_on - timedelta(days=bw.RETURN_DAYS)).order_by(
            BankLine.booked_on.desc(), BankLine.id.desc()).all()
        said = {i: x.word for x in self.explained for i in x.line_ids}
        return [x for x in rows if said.get(x.id, bw.INVOICE) in (bw.INVOICE, bw.PAYMENT, *bw.WORDS)]

    def counterparts(self, line: BankLine, currency: str) -> list[Any]:
        """Offene Zeilen auf einem anderen eigenen Konto in der Gegenrichtung."""
        return [r for r in self.open.values() if r["account_id"] != line.account_id and (r["amount"] > 0) != (line.amount > 0)]

    def fee(self, x: BankExplanation, amount: Decimal, currency: str) -> Optional[Decimal]:
        """Was der Kartendienst an einer erklärten Auszahlung behielt."""
        if x.word != bw.PAYOUT:
            return None
        return sum((_value(m, currency) or D(0) for m in self.moves if m["id"] in x.event_ids), D(0)) - amount

    def move_words(self, m: Any) -> str:
        word = money.EVENT_WORDS[m["kind"]]
        return f"{word} vom {clock.day(m['doc_date'])}{f', {self.name(m['party'])}' if m['party'] else ''}"

    def invoice_words(self, i: dict[str, Any]) -> str:
        if i["number"] is None:
            return f"Rückzahlung von {self.name(i['party'])}, zu viel bezahlt"
        return f"{'Lieferantenrechnung' if i['bill'] else 'Rechnung'} {i['number']}, {self.name(i['party'])}"

    def group_words(self, rows: list[dict[str, Any]]) -> str:
        word = "Lieferantenrechnungen" if rows[0]["bill"] else "Rechnungen"
        return f"{word} {', '.join(str(i['number']) for i in rows)}, {self.name(rows[0]['party'])}"


def _pay(i: dict[str, Any]) -> dict[str, Any]:
    return {"voucher": i["voucher"], "bill": i["bill"]}


def _hint(word: str, about: str, **more: Any) -> dict[str, Any]:
    return {"word": word, "label": bw.word_of(word), "about": about, "events": [], "pays": [], "line": None,
            "note": None, "other_name": False, **more}


def _pay_word(month: str) -> str:
    year, m = (int(x) for x in month.split("-"))
    return f"Löhne {clock.MONTHS[m - 1]} {year}"


def _same(party: Optional[str]) -> str:
    return " ".join((party or "").casefold().split())


def _value(m: Any, currency: str) -> Optional[Decimal]:
    """Was diese Zahlung auf einem Konto in ``currency`` bewegt – in Franken ihre Franken, sonst nur in derselben Währung."""
    if currency == money.HOME_CURRENCY:
        return D(m["chf"])
    return D(m["gross"]) if m["currency"] == currency else None


# ---------------------------------------------------------------------------
# Erklären
# ---------------------------------------------------------------------------

@dataclass
class Ask:
    """Was der Mensch gewählt hat (``schemas.bank.ExplainIn``)."""

    word: str
    events: list[int]
    #: Die Rechnungen, die die Zeile bezahlt (``voucher`` · ``bill``) – der Reihe nach.
    pays: list[dict[str, Any]] = field(default_factory=list)
    #: Mehr bezahlt als offen, und das ist so gemeint: der Rest bleibt als Guthaben an der letzten Rechnung.
    over: bool = False
    line: Optional[int] = None
    amount: Optional[str] = None
    note: Optional[str] = None
    document: Optional[int] = None


@dataclass
class _Job:
    db: Session
    actor: UserProfile
    company: CompanySettings
    account: BankAccount
    line: BankLine
    ask: Ask
    pool: Pool


def explain(db: Session, actor: UserProfile, object_id: int, line_id: int, ask: Ask) -> BankExplanation:
    """►►► **Sagen, was diese Bankzeile ist** – genau einmal, unter der Sperre des Journals. ◄◄◄"""
    policy.require(actor, "bank")
    company = sites.require_own(db, object_id)
    bank.lock(db, company.object_id)
    line, account = _line(db, company.object_id, line_id)
    pool = Pool(db, company.object_id)
    if line.id not in pool.open:
        raise Conflict("Diese Bankzeile ist schon erklärt – bitte neu laden.", code="explained")
    note = (ask.note or "").strip() or None
    if note and len(note) > bw.NOTE_MAX:
        raise Invalid(f"Der Satz ist zu lang (höchstens {bw.NOTE_MAX} Zeichen).", field="note")
    doc = takeover.paper(db, actor, ask.document) if ask.document else None
    job = _Job(db, actor, company, account, line, ask, pool)
    how = {bw.PAYMENT: _payment, bw.PAYROLL: _payroll, bw.INVOICE: _invoice, bw.PAYOUT: _payout, bw.TRANSFER: _transfer,
           bw.RETURNED: _returned}
    lines, events, event = how[ask.word](job) if ask.word in how else _free(job, note)
    row = BankExplanation(company_object_id=company.object_id, word=ask.word, line_ids=lines, event_ids=events,
                          money_event_id=event.id if event is not None else None, document_id=doc.id if doc else None, note=note,
                          created_by=actor.id)
    db.add(row)
    db.flush()
    return row


_Done = tuple[list[int], list[int], Optional[MoneyEvent]]


def _line(db: Session, company: int, line_id: int) -> tuple[BankLine, BankAccount]:
    row = (db.query(BankLine, BankAccount).join(BankAccount, BankAccount.id == BankLine.account_id).filter(
        BankLine.id == line_id, BankAccount.company_object_id == company, BankAccount.is_active).one_or_none())
    if row is None:
        raise NotFound(f"Die Bankzeile «{line_id}» gibt es bei dieser Gesellschaft nicht.")
    return row[0], row[1]


def _book(job: _Job, rate: Optional[fx.Fx], currency: Optional[str] = None) -> MoneyEvent:
    """Das Geldereignis «Bankbuchung» am Tag der Bankzeile – sein Betrag steht an der Zeile."""
    more = {"rate": rate.rate, "rate_source": rate.source, "rate_date": rate.day} if rate else {}
    return journal.event(job.db, job.actor, job.company.object_id, money.BANK_ENTRY, job.line.booked_on,
                         currency=currency or job.account.currency, **more)


def _free(job: _Job, note: Optional[str]) -> _Done:
    bw.assert_word(job.ask.word, job.line.amount, note)
    return [job.line.id], [], _book(job, fx.freeze(job.db, job.account.currency, job.line.booked_on))


def _chosen(job: _Job, among: list[Any]) -> tuple[list[int], Decimal, bool]:
    """Die gewählten Zahlungen: ihre Summe in der Währung des Kontos, und ob eine in fremder Währung dabei ist."""
    wanted, there = list(dict.fromkeys(job.ask.events)), {m["id"]: m for m in among}
    if not wanted:
        raise Invalid("Welche Zahlung ist es? Mindestens eine wählen.", field="events")
    if any(i not in there for i in wanted):
        raise Conflict("Eine der gewählten Zahlungen steht nicht mehr zur Wahl – bitte neu laden.", code="stale", field="events")
    values = [_value(there[i], job.account.currency) for i in wanted]
    if any(v is None for v in values):
        raise Invalid(f"Eine der gewählten Zahlungen ist nicht in {job.account.currency}.", field="events")
    foreign = any(there[i]["currency"] != job.account.currency for i in wanted)
    return wanted, sum((v for v in values if v is not None), D(0)), foreign


def _payment(job: _Job) -> _Done:
    """C1: schon von Hand erfasst – verknüpft, nichts gebucht."""
    ids, total, foreign = _chosen(job, job.pool.transfers_in_journal)
    why = bw.links_problem(total, job.line.amount, job.account.currency, foreign=foreign)
    if why:
        raise Invalid(why, field="events")
    return [job.line.id], ids, None


def _payroll(job: _Job) -> _Done:
    """C3: die Zeilen einer Lohndatei – zusammen eine Erklärung."""
    found = job.pool.payroll_of(job.line, _day_lines(job.db, job.line))
    if found is None:
        raise Invalid("Zu dieser Bankzeile passt keine Zahlungsdatei der Löhne: der Betrag muss stimmen, und die Datei darf "
                      f"höchstens {bw.PAYROLL_DAYS} Tage älter sein.", field="word")
    return found[1], [found[0].event], None


def _day_lines(db: Session, line: BankLine) -> list[BankLine]:
    return db.query(BankLine).filter(BankLine.account_id == line.account_id, BankLine.booked_on == line.booked_on).all()


def _wanted(job: _Job) -> list[dict[str, Any]]:
    """Die gewählten Rechnungen – offen, in der Richtung der Zeile, mehrere nur in der Währung des Kontos."""
    there = {(i["voucher"], i["bill"]): i for i in job.pool.invoices}
    keys = list(dict.fromkeys((p["voucher"], p["bill"]) for p in job.ask.pays))
    if not keys or any(k not in there for k in keys):
        raise Invalid("Welche Rechnung ist es? Eine offene wählen.", field="pays")
    found = [there[k] for k in keys]
    if any((i["open"] > 0) != (job.line.amount > 0) for i in found):
        raise Invalid("Eine Rechnung an Kunden bezahlt eine Gutschrift, die eines Lieferanten eine Belastung.", field="pays")
    if len(found) > 1 and any(i["number"] is None or i["currency"] != job.account.currency for i in found):
        raise Invalid(f"Mehrere Rechnungen zusammen gehen nur in {job.account.currency}, der Währung des Kontos, und ohne die "
                      f"Rückzahlung eines Lieferanten.", field="pays")
    return found


def _paid_amounts(job: _Job, currency: str) -> tuple[Decimal, Optional[Decimal]]:
    """Was die Zeile bezahlt: der Betrag in der Währung der Rechnung und in Fremdwährung seine Franken."""
    line, home, there = job.line, money.HOME_CURRENCY, job.account.currency
    if currency != there:
        if there != home:
            raise Invalid(f"Die Rechnung ist in {currency}, das Konto in {there} – die Zahlung von Hand erfassen und dann "
                          f"verknüpfen.", field="pays")
        if not (job.ask.amount or "").strip():
            raise Invalid(f"Wie viel {currency} sind damit bezahlt?", field="amount")
        return payments.amount_of(job.ask.amount), abs(line.amount)
    if there != home:
        return abs(line.amount), money.to_chf(abs(line.amount), fx.freeze(job.db, there, line.booked_on).rate)
    return abs(line.amount), None


def _invoice(job: _Job) -> _Done:
    """►► **Die Zeile bezahlt eine oder mehrere offene Rechnungen** – der Reihe nach gefüllt, gebucht über ``payments.record`` wie von
    Hand. ◄◄ Die Referenz der Bank trägt die erste Zahlung; alle zusammen gehören zu dieser Erklärung."""
    db, line = job.db, job.line
    found = _wanted(job)
    code = found[0]["currency"]
    amount, chf = _paid_amounts(job, code)
    parts, why = bw.fill(amount, [abs(i["open"]) for i in found], [i["number"] for i in found], code, over=job.ask.over)
    if why:
        raise Invalid(why[1], field=why[0])
    francs = money.spread(chf, parts) if chf is not None else [None] * len(parts)
    key = line.key if payments.reference_problem(db, job.company.object_id, line.key) is None else None
    events = []
    for n, (i, part, in_chf) in enumerate(zip(found, parts, francs)):
        voucher = db.get(Voucher, i["voucher"])
        same: dict[str, Any] = {"day": line.value_on, "amount": part, "method": "bank", "reference": key if n == 0 else None,
                                "source": payments.BANK_FILE, "chf": in_chf}
        if i["number"] is None:
            events.append(payments.refund(db, job.actor, voucher, payee=voucher.party_object_id, **same).id)
        else:
            bill = expenses.open_bill(db, voucher, i["bill"]) if i["bill"] else None
            events.append(payments.record(db, job.actor, voucher, pays=bill, **same).id)
    return [line.id], events, None


def _payout(job: _Job) -> _Done:
    """C4: was der Kartendienst auszahlt – die Gebühr ist der Unterschied."""
    ids, total, foreign = _chosen(job, job.pool.cards)
    values = [_value(m, job.account.currency) for m in job.pool.cards if m["id"] in ids]
    why = bw.fee_problem(total, job.line.amount, job.account.currency, foreign=foreign,
                         came=sum((v for v in values if v is not None and v > 0), D(0)))
    if why:
        raise Invalid(why, field="events")
    return [job.line.id], ids, _book(job, fx.freeze(job.db, job.account.currency, job.line.booked_on))


def _transfer(job: _Job) -> _Done:
    """Von einem eigenen Konto aufs andere – beide Zeilen zusammen, ein Geldereignis."""
    other = next((r for r in job.pool.counterparts(job.line, job.account.currency) if r["id"] == job.ask.line), None)
    if other is None:
        raise Invalid("Die Gegenbuchung auf dem anderen Konto fehlt – zuerst dessen Kontoauszug einlesen, dann beide Zeilen "
                      "zusammen erklären.", field="line")
    here, there = abs(job.line.amount), abs(other["amount"])
    if other["currency"] == job.account.currency:
        if here != there:
            raise Invalid(f"Die Beträge der beiden Zeilen sind verschieden: {cur.shown(here, other['currency'])} und "
                          f"{cur.shown(there, other['currency'])}.", field="line")
        return [job.line.id, other["id"]], [], _book(job, fx.freeze(job.db, other["currency"], job.line.booked_on))
    home = job.account.currency == money.HOME_CURRENCY
    chf, abroad = (here, there) if home else (there, here)
    code = other["currency"] if home else job.account.currency
    month = fx.rate_of(job.db, code, job.line.booked_on)
    why = money.bank_rate_problem(abroad, chf, D(month.rate) if month is not None else None, code)
    if why:
        raise Invalid(why, field="line")
    return [job.line.id, other["id"]], [], _book(job, fx.given(abroad, chf, money.BANK, job.line.booked_on), code)


def _returned(job: _Job) -> _Done:
    """►► **Der Betrag kam zurück** ◄◄ (IBAN falsch, Konto geschlossen, Lastschrift abgelehnt): die erste Zeile und diese gehören
    zusammen. Was die erste bezahlte, wird gegengebucht – die Rechnung ist wieder offen."""
    db, line = job.db, job.line
    first = next((x for x in job.pool.returns(line) if x.id == job.ask.line), None)
    if first is None:
        raise Invalid(f"Welche Zahlung kam zurück? Eine Zeile mit demselben Betrag auf demselben Konto wählen, höchstens "
                      f"{bw.RETURN_DAYS} Tage davor.", field="line")
    why = f"Von der Bank zurückgekommen am {clock.day(line.booked_on)}"
    said = next((x for x in job.pool.explained if first.id in x.line_ids), None)
    paid = db.query(MoneyEvent).filter(
        MoneyEvent.company_object_id == job.company.object_id, MoneyEvent.reference == first.key,
        MoneyEvent.kind.in_([money.PAYMENT, money.REFUND])).all() if said is None else []
    if said is not None:
        _undo(db, job.actor, said, why, payment=True)
        paid = [db.get(MoneyEvent, i) for i in said.event_ids] if said.word == bw.PAYMENT else []
    for e in paid:
        if not db.query(MoneyEvent.id).filter(MoneyEvent.reverses_id == e.id).first():
            payments.reverse(db, job.actor, e.id, reason=why)
    return [first.id, line.id], [], _book(job, fx.freeze(db, job.account.currency, line.booked_on))


# ---------------------------------------------------------------------------
# Zurücknehmen
# ---------------------------------------------------------------------------

def undo(db: Session, actor: UserProfile, object_id: int, explanation_id: int, reason: str) -> None:
    """►► **«Zurücknehmen»** – mit Grund: die Buchung bzw. die Zahlung, die dabei entstand, wird gegengebucht, die Zeile ist wieder
    «zu klären». ◄◄"""
    policy.require(actor, "bank")
    company = sites.require_own(db, object_id)
    bank.lock(db, company.object_id)
    row = next((x for x in explanations(db, company.object_id) if x.id == explanation_id), None)
    if row is None:
        raise NotFound("Diese Erklärung gibt es nicht (mehr) – bitte neu laden.")
    why = (reason or "").strip()
    if not why:
        raise Invalid("Warum? Der Grund gehört dazu.", field="reason")
    if len(why) > bw.NOTE_MAX:
        raise Invalid(f"Der Grund ist zu lang (höchstens {bw.NOTE_MAX} Zeichen).", field="reason")
    _undo(db, actor, row, why, payment=True)


def _undo(db: Session, actor: UserProfile, row: BankExplanation, reason: str, *, payment: bool) -> None:
    if row.money_event_id is not None:
        journal.offset(db, actor, db.get(MoneyEvent, row.money_event_id), "Erklärung der Bankzeile zurückgenommen")
    db.add(BankExplanation(company_object_id=row.company_object_id, word=row.word, line_ids=row.line_ids, event_ids=[],
                           note=reason, undoes_id=row.id, created_by=actor.id))
    db.flush()
    # Erst jetzt gilt die Erklärung nicht mehr – solange hält sie jede ihrer Zahlungen fest (``_held``).
    if row.word == bw.INVOICE and payment:
        for i in row.event_ids:
            payments.reverse(db, actor, i, reason=reason)


def forget_account(db: Session, actor: UserProfile, account: BankAccount) -> None:
    """Das Konto wird entfernt: seine Zeilen zählen nicht mehr, also auch keine Erklärung – was sie buchte, wird gegengebucht;
    eine bezahlte Rechnung bleibt bezahlt (neu eingelesen, erkennt die Bankdatei sie an der Referenz). Eine Zeile über mehrere
    Rechnungen erkennt sie so nicht wieder – deren Zahlungen werden gegengebucht und danach neu verteilt."""
    mine = {i for (i,) in db.query(BankLine.id).filter(BankLine.account_id == account.id)}
    for row in explanations(db, account.company_object_id):
        if mine & set(row.line_ids):
            _undo(db, actor, row, "Bankkonto entfernt", payment=len(row.event_ids) > 1)


bank.ON_REMOVE.append(forget_account)


def _held(db: Session, event: MoneyEvent) -> Optional[str]:
    """Eine Kartenzahlung, die in einer erklärten Auszahlung steckt (ihre Gebühr rechnet mit ihr) – und eine von mehreren
    Zahlungen aus einer Bankzeile (einzeln aufgehoben, wäre die Zeile nur noch halb erklärt)."""
    # Nur die Erklärungen der gefragten Zahlungen (in einem Lesedurchgang zusammen) – alle zu laden dauerte mit den Jahren Minuten.
    def many(ids: list[int]) -> dict[int, BankExplanation]:
        said = [i for (i,) in db.execute(_OF_EVENTS_SQL, {"events": ids})]
        rows = db.query(BankExplanation).filter(BankExplanation.id.in_(said)) if said else []
        return {i: x for x in rows for i in x.event_ids}
    mine = reading.one("event", "explained", event.id, many)
    if mine is not None and mine.word == bw.INVOICE and len(mine.event_ids) > 1:
        return (f"Diese Zahlung (Journal Nr. {event.journal_no}) ist eine von {len(mine.event_ids)} aus derselben Bankzeile – "
                f"unter «Bank» die Erklärung zurücknehmen und neu verteilen.")
    if mine is not None and mine.word == bw.PAYOUT:
        return (f"Diese Zahlung (Journal Nr. {event.journal_no}) steckt in einer Kartenauszahlung – zuerst dort unter «Bank» die "
                f"Erklärung zurücknehmen.")
    return None


payments.HELD.append(_held)


def _frozen(db: Session, doc: Document) -> Optional[str]:
    held = db.query(BankExplanation.id).filter(BankExplanation.document_id == doc.id).first()
    return "Dieses Papier ist der Beleg einer Bankzeile – es bleibt, wie es ist." if held else None


documents.FROZEN.append(_frozen)


# ---------------------------------------------------------------------------
# Zeigen
# ---------------------------------------------------------------------------

def lines(db: Session, actor: UserProfile, object_id: int, account_id: int, month: str) -> list[dict[str, Any]]:
    """►► **Die Zeilen eines Monats**, die jüngste zuerst – je Zeile, was sie ist, sonst höchstens ein Vorschlag. ◄◄ Ein Lohnlauf ist
    EINE Zeile ohne Namen, gleich wie viele die Bank bucht."""
    policy.require(actor, "bank")
    company = sites.require_own(db, object_id)
    account, rows, booked = bank.month_rows(db, company.object_id, account_id, month)
    pool = Pool(db, company.object_id)
    said = {i: x for x in pool.explained for i in x.line_ids}
    of_account = [x for x, _ in rows]
    papers = dict(db.query(Document.id, Document.object_id).filter(
        Document.id.in_([x.document_id for x in said.values() if x.document_id])).all())
    numbers = dict(db.query(MoneyEvent.id, MoneyEvent.journal_no).filter(
        MoneyEvent.id.in_([i for x in said.values() for i in [x.money_event_id, *x.event_ids] if i])).all())
    out, gone = [], set[int]()
    for x, doc in rows:
        if x.id in gone:
            continue
        row, why = _row(x, doc), said.get(x.id)
        group: list[int] = []
        if why is not None:
            row["explained"] = _said(why, papers, numbers) | {"fee": pool.fee(why, x.amount, account.currency)}
            group = why.line_ids if why.word == bw.PAYROLL else []
        elif x.key in booked and x.id not in pool.open:
            row["journal_no"] = booked[x.key]
        else:
            wages = pool.payroll_of(x, of_account)
            row["open"] = True
            row["suggestion"] = _hint(bw.PAYROLL, wages[0].word) if wages else pool.suggest(x, account.currency)
            group = wages[1] if wages else []
        if group:
            row |= {"amount": sum((y.amount for y in of_account if y.id in group), D(0)), "party": bw.word_of(bw.PAYROLL),
                    "text": None, "reference": None}
            gone |= set(group)
        out.append(row)
    return out


def _row(x: BankLine, doc: int) -> dict[str, Any]:
    return {"id": x.id, "day": x.booked_on, "value_day": x.value_on, "amount": x.amount, "party": x.party, "reference": x.reference,
            "text": x.text, "reversal": x.reversal, "document": doc, "open": False, "journal_no": None, "suggestion": None,
            "explained": None}


def _said(x: BankExplanation, papers: dict[int, int], numbers: dict[int, int]) -> dict[str, Any]:
    ids = [i for i in [x.money_event_id, *x.event_ids] if i]
    return {"id": x.id, "word": x.word, "label": bw.word_of(x.word), "note": x.note, "document": papers.get(x.document_id),
            "journal": [numbers[i] for i in ids if i in numbers]}


def options(db: Session, actor: UserProfile, object_id: int, line_id: int) -> dict[str, Any]:
    """►► **Was zu dieser Zeile zur Wahl steht**: die Wörter ihrer Richtung und was im Journal wartet. ◄◄"""
    policy.require(actor, "bank")
    company = sites.require_own(db, object_id)
    line, account = _line(db, company.object_id, line_id)
    pool, code = Pool(db, company.object_id), account.currency
    moves = lambda rows: [{"id": m["id"], "day": m["doc_date"], "about": pool.move_words(m), "amount": _value(m, code)}  # noqa: E731
                          for m in reversed(rows) if _value(m, code) is not None]
    same_way = [m for m in pool.transfers_in_journal if (m["gross"] > 0) == (line.amount > 0)]
    names = {a.id: f"{rules.ACCOUNTS[a.currency]} {a.iban[-4:]}" for a in bank.accounts_of(db, company.object_id)}
    return {"words": [{"key": k, "word": bw.WORDS[k].word, "hint": bw.WORDS[k].hint, "note": bw.WORDS[k].note}
                      for k in bw.choices(line.amount)],
            "payments": moves(same_way), "cards": moves(pool.cards),
            "payroll": pool.payroll_of(line, _day_lines(db, line)) is not None,
            "invoices": [{"voucher": i["voucher"], "bill": i["bill"], "about": pool.invoice_words(i), "day": i["day"],
                          "open": abs(i["open"]), "currency": i["currency"]}
                         for i in pool.invoices if (i["open"] > 0) == (line.amount > 0)],
            "lines": [{"id": r["id"], "day": r["booked_on"], "about": names[r["account_id"]], "amount": r["amount"],
                       "currency": r["currency"]} for r in reversed(pool.counterparts(line, code))],
            "returns": [{"id": x.id, "day": x.booked_on, "about": x.party or x.text or "Ohne Angabe der Bank", "amount": x.amount}
                        for x in pool.returns(line)]}


def pockets(db: Session, company: int) -> list[dict[str, Any]]:
    """►►► **Was neben der Bank liegt** – alles abgeleitet, nur was es gibt. ◄◄◄ In Franken."""
    pool = Pool(db, company)
    by_word: dict[str, Decimal] = defaultdict(lambda: D(0))
    amounts = dict(db.query(BankLine.id, BankLine.amount).filter(
        BankLine.id.in_([i for x in pool.explained if x.word in bw.WORDS for i in x.line_ids])).all())
    rates = dict(db.query(MoneyEvent.id, MoneyEvent.rate).filter(
        MoneyEvent.id.in_([x.money_event_id for x in pool.explained if x.money_event_id])).all())
    for x in pool.explained:
        if x.word in bw.WORDS:
            rate = rates.get(x.money_event_id)
            value = sum((amounts[i] for i in x.line_ids), D(0))
            by_word[x.word] += money.to_chf(value, rate) if rate else value
    total = lambda rows: sum((D(m["chf"]) for m in rows), D(0))  # noqa: E731
    out = [m for m in pool.moves if m["direction"] == "out"]
    cash = total(m for m in pool.moves if m["method"] == "cash") - by_word["cash"]
    bought = takeover.current(db, company)
    found = [("cash", "Kasse", cash), ("cards", "Kartengeld unterwegs", total(pool.cards)),
             ("credit_card", "Kreditkarte, noch zu bezahlen", -total(m for m in out if m["method"] == "card") + by_word["credit_card"]),
             ("private", "Privat bezahlt, noch zurückzuzahlen",
              -total(m for m in out if m["method"] == money.PRIVATE) + by_word["private_back"]),
             ("takeover", "Kaufpreis des Betriebs, noch offen", (bought.price if bought else D(0)) + by_word["takeover"])]
    # Ein Kauf in Euro ohne den Betrag der Kartenabrechnung steht zum Monatskurs: dann fehlt kein Beleg, nur der Kurs ist ein anderer.
    guessed = -total(m for m in out if m["method"] == "card" and m["rate_source"] == money.ESTV)
    return [{"key": k, "word": w, "amount": v, "warning": _pocket_warning(k, -v, guessed) if v < 0 else None} for k, w, v in found if v]


def _pocket_warning(key: str, over: Decimal, guessed: Decimal) -> str:
    if key == "credit_card" and over <= guessed / 10:
        return ("Vermutlich nur der Kurs: Käufe in fremder Währung stehen hier zum Monatskurs, die Karte rechnete mit ihrem eigenen. "
                "Genau wird es, wenn beim Erfassen unter «Belastet» der Betrag der Kartenabrechnung steht.")
    return {"cash": "Die Kasse ist im Minus: Es ist mehr bar bezahlt, als von der Bank kam. Hat jemand privat bezahlt?",
            "cards": "Es sind mehr Kartenzahlungen erstattet als eingegangen – der Kartendienst belastet den Rest.",
            "credit_card": "Die Bank zahlte mehr an die Kreditkarte, als Käufe erfasst sind – es fehlen Lieferantenrechnungen.",
            "private": "Es ist mehr zurückbezahlt, als privat bezahlt erfasst ist – es fehlen Lieferantenrechnungen.",
            "takeover": "Bezahlt ist mehr als der erfasste Kaufpreis – der Kauf des Betriebs ist noch nicht erfasst."}[key]


def unseen(db: Session, company: int) -> list[dict[str, Any]]:
    """►► **Erfasst, aber nicht auf dem Konto**: Überweisungen von Hand, die seit einer Woche auf dem Auszug stehen müssten. ◄◄"""
    spans = _spans(db, company)
    pool = Pool(db, company)
    if not spans:
        return []
    first, last = min(s for s, _ in spans.values()), max(e for _, e in spans.values())
    return [{"id": m["id"], "day": m["doc_date"], "about": pool.move_words(m), "journal_no": m["journal_no"],
             "amount": D(m["chf"])} for m in pool.transfers_in_journal
            if first <= m["doc_date"] <= last - timedelta(days=bw.NEAR_DAYS)]


def _spans(db: Session, company: int) -> dict[int, tuple[date, date]]:
    return {a: (s, e) for a, s, e in db.query(
        BankStatement.account_id, func.min(BankStatement.start_on), func.max(BankStatement.end_on)).join(
        BankAccount, BankAccount.id == BankStatement.account_id).filter(
        BankAccount.company_object_id == company, BankAccount.is_active).group_by(BankStatement.account_id)}


# ---------------------------------------------------------------------------
# Abschliessen und Aufgaben
# ---------------------------------------------------------------------------

def close_problem(db: Session, company: int, until: date) -> Optional[str]:
    """►►► **Warum die Bücher noch nicht zu können** (C5) – oder ``None``: jeder Auszug bis dahin ist da, ohne Lücke, und jede Zeile
    erklärt. ◄◄◄ Ohne Bankkonto hält nichts."""
    for a in bank.accounts_of(db, company):
        chain = bank.chain_of(db, a)
        name = rules.ACCOUNTS[a.currency]
        if chain is not None and chain.gaps:
            return f"{name}: {chain.gaps[0]}"
        if chain is None and clock.local_day(a.created_at) > until:
            continue
        if a.closed_on is None and not bw.reaches(chain.end if chain else None, until):
            seen = f"reicht bis {clock.day(chain.end)}" if chain else "fehlt noch ganz"
            return f"Der Kontoauszug von {name} {seen} – zuerst den Auszug bis {clock.day(until)} einlesen."
    left = [r for r in open_lines(db, company) if r["booked_on"] <= until]
    if left:
        many = len(left) > 1
        return (f"Bis {clock.day(until)} {'sind' if many else 'ist'} {len(left)} Bankzeile{'n' if many else ''} ohne Erklärung – "
                f"zuerst unter «Bank» sagen, was {'sie sind' if many else 'sie ist'}.")
    return None


def _tasks(db: Session) -> list[tasks.Task]:
    """►► **«Kontoauszug fehlt»** je Konto (ab dem fünften Tag nach dem Monat) und **«Bankzeilen ohne Erklärung»** je Gesellschaft –
    nur der Admin, an der Bank. ◄◄"""
    ends = dict(db.query(BankStatement.account_id, func.max(BankStatement.end_on)).group_by(BankStatement.account_id).all())
    out = []
    for a in db.query(BankAccount).filter(BankAccount.is_active, BankAccount.closed_on.is_(None)).order_by(BankAccount.id):
        month = bw.missing_month(ends.get(a.id), clock.local_day(a.created_at), clock.today())
        if month is not None:
            out.append(_task(f"bank-statement:{a.id}:{month:%Y-%m}", a.company_object_id, month + timedelta(days=bw.STATEMENT_DAYS)))
    oldest: dict[int, date] = {}
    for r in open_lines(db):
        oldest.setdefault(r["company"], r["booked_on"])
    return out + [_task(f"bank-lines:{nr}", nr, day) for nr, day in oldest.items()]


def _task(key: str, company: int, day: date) -> tasks.Task:
    return tasks.Task(key=key, object_id=company, part=PART, competence=None, since=tasks.start_of(day), rule="bank")


tasks.source(lambda db, staff, now: _tasks(db))
