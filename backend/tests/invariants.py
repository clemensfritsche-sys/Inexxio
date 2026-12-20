"""**Die Invarianten — über den GESAMTEN Bestand, nicht über ein Szenario.**

Ein Szenariotest prüft, was jemand sich ausgedacht hat. Eine Invariante prüft, was
**wahr sein muss** — auch in den Fällen, an die niemand gedacht hat.

Jede Prüfung gibt die **Verstösse** zurück, nicht True/False: eine Verletzung ohne Nennung des
betroffenen Datensatzes ist eine Meldung, mit der niemand etwas anfangen kann. Geprüft wird
gegen die *Tabellen* (unabhängiges SQL), nicht gegen die Ableitung, die geprüft werden soll.

**Ein Prüfwerkzeug, kein Teil der App** – darum steht es unter ``tests/``. Die Invarianten des
alten Prozess-Kerns (I01–I15) sind mit ihm gegangen (E1); es bleiben der Lohn (I16) und das
Geld des Neubaus (I17 Journal lückenlos, I18 Rechnungspapier ↔ Geldereignis; E3: I19 Saldo,
I20 Referenz einmal, I21 Gegenbuchung einmal).
"""

from dataclasses import dataclass, field
from typing import Callable, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

#: Wie viele Verstösse eine Prüfung höchstens aufzählt. Ein Deckel, der **ausgewiesen**
#: wird – eine Liste, die stumm bei 20 aufhört, sieht aus wie die ganze Wahrheit.
LIMIT = 20


@dataclass
class Check:
    key: str
    title: str
    rule: str
    fn: Callable[[Session], list[str]]


@dataclass
class Finding:
    check: Check
    violations: list[str] = field(default_factory=list)
    truncated: bool = False

    @property
    def ok(self) -> bool:
        return not self.violations


CHECKS: list[Check] = []


def _check(key: str, title: str, rule: str):
    def deco(fn):
        CHECKS.append(Check(key=key, title=title, rule=rule, fn=fn))
        return fn
    return deco


#: Die Spalten der Jahreslisten, die je Person die Summe der Abrechnungen sind (d3 §4.4 Nr. 1).
_YEAR_SQL = text("""
    SELECT s.company_object_id, extract(year FROM s.month)::int AS y, s.person_object_id,
           sum((s.slip->'sums'->>'ahv_due')::numeric)  AS ahv_due,
           sum((s.slip->'sums'->>'allowance')::numeric) AS allowance,
           sum((s.slip->'sums'->>'ahv_base')::numeric) AS ahv_base,
           sum((s.slip->'sums'->>'alv_base')::numeric) AS alv_base,
           sum((s.slip->'sums'->>'uvg_due')::numeric)  AS uvg_due,
           sum((s.slip->'sums'->>'uvg_base')::numeric) AS uvg_base
      FROM wage_slips s
     WHERE NOT EXISTS (SELECT 1 FROM wage_slips n WHERE n.replaces_id = s.id)
     GROUP BY 1, 2, 3 ORDER BY 1, 2, 3
""")


@_check("I16", "Jede Jahresliste ist die Summe der Abrechnungen, auf den Rappen",
        "d3 §4.4 – je Gesellschaft, Jahr und Person: AHV-pflichtig, Freibetrag, AHV-, ALV-, "
        "UVG-Lohn und BU-Lohn der AHV- und Suva-Liste = Σ der gültigen Abrechnungen (SQL).")
def i16(db: Session) -> list[str]:
    from decimal import Decimal

    from app.services import payroll_year

    out: list[str] = []
    by: dict[tuple[int, int], dict[int, dict]] = {}
    for r in db.execute(_YEAR_SQL).mappings():
        by.setdefault((r["company_object_id"], r["y"]), {})[r["person_object_id"]] = dict(r)
    for (company, year), people in by.items():
        ahv = payroll_year.year_list(db, company, year, "ahv").data
        suva = payroll_year.year_list(db, company, year, "suva").data
        if ahv is None or suva is None:
            out.append(f"Gesellschaft {company} {year}: keine Liste trotz Abrechnungen")
            continue
        listed = {r["number"]: r for r in ahv["rows"]}
        insured = {r["number"]: r for r in suva["rows"]}
        for person, want in people.items():
            cols = [("ahv", listed.get(person), k, k) for k in
                    ("ahv_due", "allowance", "ahv_base", "alv_base")]
            cols += [("suva", insured.get(person), k, v) for k, v in
                     (("uvg_due", "uvg_due"), ("bu", "uvg_base"))]
            missing: set[str] = set()
            for lst, row, col, src in cols:
                if row is None:         # je Liste einmal melden, die andere Liste trotzdem prüfen
                    if lst not in missing and (lst == "suva" or want["ahv_base"] or want["allowance"]):
                        out.append(f"Gesellschaft {company} {year}: Person {person} fehlt in {lst}")
                    missing.add(lst)
                    continue
                if Decimal(row[col]) != want[src]:
                    out.append(f"Gesellschaft {company} {year} Person {person}: {lst}.{col} "
                               f"{row[col]} ≠ Σ {want[src]}")
        if len(out) > LIMIT:
            break
    return out


@_check("I17", "Die Journalnummer ist je Gesellschaft lückenlos, ab 1",
        "R5 – je Gesellschaft sind die Journalnummern der Geldereignisse genau 1 … n (SQL).")
def i17(db: Session) -> list[str]:
    rows = db.execute(text("""
        SELECT company_object_id, count(*) AS n, min(journal_no) AS lo, max(journal_no) AS hi
          FROM money_events GROUP BY 1 HAVING min(journal_no) <> 1 OR max(journal_no) <> count(*)
          ORDER BY 1""")).mappings()
    return [f"Gesellschaft {r['company_object_id']}: {r['n']} Ereignisse, Nummern "
            f"{r['lo']}–{r['hi']}" for r in rows]


@_check("I18", "Rechnungspapier und Geldereignis gehören 1:1 zusammen",
        "R1/R59 – jedes Dokument im Feld «money.invoice» hat genau ein Geldereignis, und jede "
        "Rechnung (Geldereignis «invoice», «deposit», «partial») hat ihr Papier mit diesem Feld (SQL).")
def i18(db: Session) -> list[str]:
    papers = db.execute(text("""
        SELECT d.object_id FROM documents d
          JOIN document_refs r ON r.document_id = d.id AND r.field = 'money.invoice'
         WHERE NOT EXISTS (SELECT 1 FROM money_events e WHERE e.document_id = d.id)
         ORDER BY 1""")).scalars()
    events = db.execute(text("""
        SELECT e.id FROM money_events e
         WHERE e.kind IN ('invoice', 'deposit', 'partial') AND NOT EXISTS (
               SELECT 1 FROM document_refs r WHERE r.document_id = e.document_id
                  AND r.field = 'money.invoice')
         ORDER BY 1""")).scalars()
    return ([f"Rechnungspapier {nr} ohne Geldereignis" for nr in papers]
            + [f"Geldereignis {i}: Rechnung ohne Papier im Feld «money.invoice»" for i in events])


@_check("I19", "Der Saldo eines Belegs ist die Summe seiner Geldzeilen",
        "E3 – je Beleg mit Rechnung: Σ (Rechnung jeder Art + behalten − Zahlung − Ausbuchung, Gegenbuchung wie "
        "ihr Original) der Zeilen brutto (SQL) = offen aus ``domain/money.balance``.")
def i19(db: Session) -> list[str]:
    from decimal import Decimal

    from app.models import Voucher
    from app.services import payments

    rows = db.execute(text("""
        SELECT e.voucher_id, sum(CASE coalesce(o.kind, e.kind)
                 WHEN 'invoice' THEN 1 WHEN 'deposit' THEN 1 WHEN 'partial' THEN 1
                 WHEN 'overpayment' THEN 1
                 WHEN 'payment' THEN -1 WHEN 'writeoff' THEN -1 ELSE 0 END
               * coalesce(l.net + l.tax, 0)) AS open
          FROM money_events e
          LEFT JOIN money_events o ON o.id = e.reverses_id
          LEFT JOIN money_lines l ON l.money_event_id = e.id
         WHERE e.voucher_id IN (SELECT voucher_id FROM money_events
                                 WHERE kind IN ('invoice', 'deposit', 'partial'))
         GROUP BY 1 ORDER BY 1""")).mappings()
    out = []
    for r in rows:
        got = payments.balance_of(db, db.get(Voucher, r["voucher_id"])).open
        if got != Decimal(r["open"]):
            out.append(f"Beleg {r['voucher_id']}: Saldo {got} ≠ Σ Zeilen {r['open']}")
    return out


@_check("I20", "Eine Referenz gehört zu genau einer Zahlung je Gesellschaft",
        "E3 – dieselbe Gutschrift zweimal eingelesen bucht nichts doppelt (SQL).")
def i20(db: Session) -> list[str]:
    rows = db.execute(text("""
        SELECT company_object_id, reference, count(*) AS n FROM money_events
         WHERE reference IS NOT NULL GROUP BY 1, 2 HAVING count(*) > 1 ORDER BY 1, 2""")).mappings()
    return [f"Gesellschaft {r['company_object_id']}: Referenz «{r['reference']}» {r['n']}-mal"
            for r in rows]


@_check("I21", "Eine Gegenbuchung je Original – und keine Gegenbuchung einer Gegenbuchung",
        "E3 – je Zahlung, Ausbuchung, Überzahlung höchstens eine Gegenbuchung (SQL).")
def i21(db: Session) -> list[str]:
    twice = db.execute(text("""
        SELECT reverses_id, count(*) AS n FROM money_events WHERE reverses_id IS NOT NULL
         GROUP BY 1 HAVING count(*) > 1 ORDER BY 1""")).mappings()
    wrong = db.execute(text("""
        SELECT e.id, o.kind FROM money_events e JOIN money_events o ON o.id = e.reverses_id
         WHERE o.kind NOT IN ('payment', 'writeoff', 'overpayment') ORDER BY 1""")).mappings()
    return ([f"Geldereignis {r['reverses_id']}: {r['n']} Gegenbuchungen" for r in twice]
            + [f"Gegenbuchung {r['id']} hebt eine «{r['kind']}» auf" for r in wrong])


@_check("I22", "Σ Steuer aller Rechnungen eines Belegs = Steuer der Gesamtleistung je Satz",
        "R61 – je Beleg mit Schlussrechnung: Σ Netto und Σ Steuer der Zeilen aller Rechnungen (Anzahlung, "
        "Teil, Schluss) je Steuercode = die Aufteilung der Positionen am Steuertag der Schlussrechnung "
        "(``domain/money.split``), auf den Rappen.")
def i22(db: Session) -> list[str]:
    from decimal import Decimal

    from app.domain import money
    from app.models import Voucher, VoucherLine

    finals = db.execute(text("""
        SELECT e.voucher_id, e.tax_point FROM money_events e
         WHERE e.kind = 'invoice' AND EXISTS (
               SELECT 1 FROM money_events d WHERE d.voucher_id = e.voucher_id
                  AND d.kind IN ('deposit', 'partial'))
         ORDER BY 1""")).mappings().all()
    out = []
    for f in finals:
        voucher = db.get(Voucher, f["voucher_id"])
        lines = (db.query(VoucherLine).filter(VoucherLine.voucher_id == voucher.id,
                                              VoucherLine.is_active.is_(True)).all())
        whole = {r["code"]: (Decimal(r["net"]), Decimal(r["tax"])) for r in money.split(
            [(ln.tax_code, money.line_net(ln.quantity, ln.price, voucher.currency)) for ln in lines],
            voucher.currency, f["tax_point"])}
        got = {r["tax_code"]: (r["net"], r["tax"]) for r in db.execute(text("""
            SELECT l.tax_code, sum(l.net) AS net, sum(l.tax) AS tax FROM money_lines l
              JOIN money_events e ON e.id = l.money_event_id
             WHERE e.voucher_id = :v AND e.kind IN ('invoice', 'deposit', 'partial')
             GROUP BY 1"""), {"v": voucher.id}).mappings()}
        for code in sorted(set(whole) | set(got)):
            want = whole.get(code, (Decimal(0), Decimal(0)))
            have = got.get(code, (Decimal(0), Decimal(0)))
            if want != have:
                out.append(f"Beleg {voucher.id}, Satz {code}: Rechnungen netto/Steuer "
                           f"{have[0]}/{have[1]} ≠ Gesamtleistung {want[0]}/{want[1]}")
    return out


def run(db: Session, *, only: Optional[set[str]] = None) -> list[Finding]:
    """Alle Invarianten fahren. **Rein lesend** – sie prüfen, sie reparieren nie."""
    out: list[Finding] = []
    for check in CHECKS:
        if only and check.key not in only:
            continue
        found = check.fn(db)
        out.append(Finding(check=check, violations=found[:LIMIT],
                           truncated=len(found) > LIMIT))
    return out
