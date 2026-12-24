"""**Die Invarianten — über den GESAMTEN Bestand, nicht über ein Szenario.**

Ein Szenariotest prüft, was jemand sich ausgedacht hat. Eine Invariante prüft, was
**wahr sein muss** — auch in den Fällen, an die niemand gedacht hat.

Jede Prüfung gibt die **Verstösse** zurück, nicht True/False: eine Verletzung ohne Nennung des
betroffenen Datensatzes ist eine Meldung, mit der niemand etwas anfangen kann. Geprüft wird
gegen die *Tabellen* (unabhängiges SQL), nicht gegen die Ableitung, die geprüft werden soll.

**Ein Prüfwerkzeug, kein Teil der App** – darum steht es unter ``tests/``. Die Invarianten des
alten Prozess-Kerns (I01–I15) sind mit ihm gegangen (E1); es bleiben der Lohn (I16) und das
Geld des Neubaus (I17 Journal lückenlos, I18 Rechnungspapier ↔ Geldereignis; E3: I19 Saldo,
I20 Referenz einmal, I21 Gegenbuchung einmal; E4: I22 Steuer der Gesamtleistung; E5a: I23 Gutschrift ≤
Rechnung, I24 Gutschrift 1:1, I25 = I19 mit Gutschrift, Rückzahlung und Gebühr, I26 storniert = alles
gutgeschrieben bzw. ausgebucht, I27 Mahnstufen, I30 Minderungen ≤ gestellt, I31 Rückzahlungen ≤ Zahlungen, I32 Gutschrift zur Quittung; E5b-1: I29 Kurs,
I33 Franken je Zeile; E5b-2: I28 Ausfuhrnachweis nie still weg; E6-1: I34 ein Ort je Beleg, I35 die
Lieferantenrechnung (und seit E6-2 die Einfuhr) mit Dokument und eindeutiger Nummer; E6-2: I36 Einfuhr und
Bezugsteuer, I37 der Einstand verliert keinen Rappen; E6-3: I38 Zahlungsreferenz gültig; Buchhaltung 2a: I39 der
Kontostand ist die Summe seiner Zeilen; 2b: I40 nichts doppelt erklärt;
3a: I41 Soll gleich Haben und offene Posten; 3b: I42 Festgeschriebenes unverändert; 4: I43 der Jahresabschluss
als eigene Schicht).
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
        "Rechnung (Geldereignis «invoice», «deposit», «partial», «fee») hat ihr Papier mit diesem Feld (SQL).")
def i18(db: Session) -> list[str]:
    papers = db.execute(text("""
        SELECT d.object_id FROM documents d
          JOIN document_refs r ON r.document_id = d.id AND r.field = 'money.invoice'
         WHERE NOT EXISTS (SELECT 1 FROM money_events e WHERE e.document_id = d.id)
         ORDER BY 1""")).scalars()
    events = db.execute(text("""
        SELECT e.id FROM money_events e
         WHERE e.kind IN ('invoice', 'deposit', 'partial', 'fee') AND NOT EXISTS (
               SELECT 1 FROM document_refs r WHERE r.document_id = e.document_id
                  AND r.field = 'money.invoice')
         ORDER BY 1""")).scalars()
    return ([f"Rechnungspapier {nr} ohne Geldereignis" for nr in papers]
            + [f"Geldereignis {i}: Rechnung ohne Papier im Feld «money.invoice»" for i in events])


@_check("I19", "Der Saldo eines Belegs ist die Summe seiner Geldzeilen (mit I25)",
        "E3 – je Beleg mit Rechnung: Σ (Rechnung jeder Art + behalten − Zahlung − Ausbuchung, Gegenbuchung wie "
        "ihr Original) der Zeilen brutto (SQL) = offen aus ``domain/money.balance``; I25 (E5a): dazu "
        "+ Stornogebühr + Rückzahlung − Gutschrift, auch an einem stornierten Beleg; E6-1: an einem Ausgabe-Beleg "
        "+ Lieferantenrechnung.")
def i19(db: Session) -> list[str]:
    from decimal import Decimal

    from app.models import Voucher
    from app.services import payments

    rows = db.execute(text("""
        SELECT e.voucher_id, sum(CASE coalesce(o.kind, e.kind)
                 WHEN 'invoice' THEN 1 WHEN 'deposit' THEN 1 WHEN 'partial' THEN 1
                 WHEN 'fee' THEN 1 WHEN 'overpayment' THEN 1 WHEN 'refund' THEN 1
                 WHEN 'supplier_invoice' THEN 1 WHEN 'import' THEN 1
                 WHEN 'payment' THEN -1 WHEN 'writeoff' THEN -1 WHEN 'credit' THEN -1 ELSE 0 END
               * coalesce(l.net + l.tax, 0)) AS open
          FROM money_events e
          LEFT JOIN money_events o ON o.id = e.reverses_id
          LEFT JOIN money_lines l ON l.money_event_id = e.id
         WHERE e.voucher_id IN (SELECT voucher_id FROM money_events
                                 WHERE kind IN ('invoice', 'deposit', 'partial', 'fee', 'supplier_invoice',
                                                'import')
                                UNION SELECT voucher_id FROM cancellations)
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
        "E3 – je Original höchstens eine Gegenbuchung; aufgehoben wird nur, was sich gegenbuchen lässt (``payments.reverse`` und "
        "die Aufrufer von ``journal.offset``: Spesen, Kauf des Betriebs, Umbuchung, Bankzeile), nie eine Rechnung oder Gutschrift (SQL).")
def i21(db: Session) -> list[str]:
    twice = db.execute(text("""
        SELECT reverses_id, count(*) AS n FROM money_events WHERE reverses_id IS NOT NULL
         GROUP BY 1 HAVING count(*) > 1 ORDER BY 1""")).mappings()
    wrong = db.execute(text("""
        SELECT e.id, o.kind FROM money_events e JOIN money_events o ON o.id = e.reverses_id
         WHERE o.kind NOT IN ('payment', 'writeoff', 'overpayment', 'refund', 'expenses', 'takeover', 'rebook', 'bank') ORDER BY 1""")).mappings()
    return ([f"Geldereignis {r['reverses_id']}: {r['n']} Gegenbuchungen" for r in twice]
            + [f"Gegenbuchung {r['id']} hebt eine «{r['kind']}» auf" for r in wrong])


@_check("I22", "Σ Steuer aller Rechnungen eines Belegs = Steuer der Gesamtleistung je Satz",
        "R61 – je Beleg mit Schlussrechnung (die ersetzte zählt nicht): Σ Netto und Σ Steuer der Zeilen aller Rechnungen (Anzahlung, "
        "Teil – ohne die, die davor ganz gutgeschrieben wurden –, Schluss) je Steuercode = die Aufteilung der Positionen am Steuertag der Schlussrechnung "
        "(``domain/money.split``), auf den Rappen.")
def i22(db: Session) -> list[str]:
    from decimal import Decimal

    from app.domain import money
    from app.models import Voucher, VoucherLine

    finals = db.execute(text("""
        SELECT e.id, e.voucher_id, e.tax_point FROM money_events e
         WHERE e.kind = 'invoice' AND EXISTS (
               SELECT 1 FROM money_events d WHERE d.voucher_id = e.voucher_id
                  AND d.kind IN ('deposit', 'partial'))
           AND NOT EXISTS (                                     -- die ersetzte zählt nicht, ihre Nachfolgerin schon
               SELECT 1 FROM money_events n WHERE n.voucher_id = e.voucher_id AND n.kind = 'invoice' AND n.id > e.id)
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
             WHERE e.voucher_id = :v AND (e.id = :f OR (e.kind IN ('deposit', 'partial') AND e.id < :f
                   -- vor der Schlussrechnung ganz gutgeschrieben: zählt nicht mehr
                   AND (SELECT coalesce(sum(x.net + x.tax), 0) FROM money_lines x WHERE x.money_event_id = e.id)
                       <> (SELECT coalesce(sum(y.net + y.tax), 0) FROM money_lines y JOIN money_events c
                             ON c.id = y.money_event_id WHERE c.kind = 'credit' AND c.credits_id = e.id AND c.id < :f)))
             GROUP BY 1"""), {"v": voucher.id, "f": f["id"]}).mappings()}
        for code in sorted(set(whole) | set(got)):
            want = whole.get(code, (Decimal(0), Decimal(0)))
            have = got.get(code, (Decimal(0), Decimal(0)))
            if want != have:
                out.append(f"Beleg {voucher.id}, Satz {code}: Rechnungen netto/Steuer "
                           f"{have[0]}/{have[1]} ≠ Gesamtleistung {want[0]}/{want[1]}")
    return out


@_check("I23", "Eine Gutschrift nimmt nie mehr, als die Rechnung gestellt hat",
        "G3 – je Rechnung und Steuercode Σ Gutschriften (Netto und Steuer je für sich) ≤ ihre Zeile; je "
        "Position Σ ``credit_lines`` ≤ Menge bzw. Netto (SQL).")
def i23(db: Session) -> list[str]:
    # Von der Gutschrift aus: ein Code, den die Rechnung gar nicht hat, ist gestellt 0 (LEFT JOIN).
    codes = db.execute(text("""
        SELECT c.credits_id AS id, c.tax_code, coalesce(l.net, 0) AS net, coalesce(l.tax, 0) AS tax,
               c.net AS cnet, c.tax AS ctax
          FROM (SELECT g.credits_id, m.tax_code, sum(m.net) AS net, sum(m.tax) AS tax
                  FROM money_events g JOIN money_lines m ON m.money_event_id = g.id
                 WHERE g.kind = 'credit' GROUP BY 1, 2) c
          LEFT JOIN (SELECT money_event_id, tax_code, sum(net) AS net, sum(tax) AS tax
                       FROM money_lines GROUP BY 1, 2) l
                 ON l.money_event_id = c.credits_id AND l.tax_code = c.tax_code
         WHERE c.net > coalesce(l.net, 0) OR c.tax > coalesce(l.tax, 0) ORDER BY 1, 2""")).mappings()
    lines = db.execute(text("""
        SELECT v.id, v.pos, v.quantity, round(v.quantity * v.price, 2) AS net,
               coalesce(sum(c.quantity), 0) AS cq, sum(c.net) AS cn
          FROM credit_lines c JOIN voucher_lines v ON v.id = c.voucher_line_id
         GROUP BY v.id, v.pos, v.quantity, v.price
        HAVING coalesce(sum(c.quantity), 0) > v.quantity OR sum(c.net) > round(v.quantity * v.price, 2)
         ORDER BY 1""")).mappings()
    return ([f"Rechnung (Ereignis {r['id']}), Satz {r['tax_code']}: gutgeschrieben {r['cnet']}/{r['ctax']} > "
             f"gestellt {r['net']}/{r['tax']}" for r in codes]
            + [f"Position {r['pos']} (Id {r['id']}): gutgeschrieben Menge {r['cq']} / netto {r['cn']} > "
               f"{r['quantity']} / {r['net']}" for r in lines])


@_check("I24", "Gutschrift und Papier gehören 1:1 zusammen, zur Rechnung desselben Belegs",
        "G1/G7 – jede «credit» hat genau ein Papier im Feld «money.credit» (nicht gelöscht) und zeigt auf eine "
        "Rechnung jeder Art desselben Belegs; jedes Papier in diesem Feld gehört zu einer Gutschrift oder einer "
        "Rückzahlung zur Quittung (A2, ``credits_id``) (SQL).")
def i24(db: Session) -> list[str]:
    bad = db.execute(text("""
        SELECT e.id FROM money_events e
          LEFT JOIN money_events i ON i.id = e.credits_id
          LEFT JOIN documents d ON d.id = e.document_id
         WHERE e.kind = 'credit' AND (i.id IS NULL OR i.voucher_id IS DISTINCT FROM e.voucher_id
               OR i.kind NOT IN ('invoice', 'deposit', 'partial', 'fee') OR d.id IS NULL
               OR d.deleted_at IS NOT NULL OR NOT EXISTS (
                   SELECT 1 FROM document_refs r WHERE r.document_id = d.id AND r.field = 'money.credit'
                      AND r.is_active))
         ORDER BY 1""")).scalars()
    papers = db.execute(text("""
        SELECT d.object_id FROM documents d
          JOIN document_refs r ON r.document_id = d.id AND r.field = 'money.credit'
         WHERE NOT EXISTS (SELECT 1 FROM money_events e WHERE e.document_id = d.id
                              AND (e.kind = 'credit' OR (e.kind = 'refund' AND e.credits_id IS NOT NULL)))
         ORDER BY 1""")).scalars()
    return ([f"Gutschrift (Ereignis {i}): ohne Papier im Feld «money.credit» oder ohne Rechnung desselben "
             f"Belegs" for i in bad]
            + [f"Papier {nr} im Feld «money.credit» ohne Gutschrift" for nr in papers])


#: Die Ausbuchungen je Beleg und Code, ohne die gegengebuchten (eine Gegenbuchung trägt die Zeilen negativ).
_WRITEOFF_SQL = """
    SELECT e.voucher_id, m.tax_code, sum(m.net) AS net, sum(m.tax) AS tax
      FROM money_events e JOIN money_lines m ON m.money_event_id = e.id
      LEFT JOIN money_events o ON o.id = e.reverses_id
     WHERE coalesce(o.kind, e.kind) = 'writeoff' GROUP BY 1, 2"""


@_check("I26", "Ein stornierter Beleg ist ganz gutgeschrieben bzw. ausgebucht – ausser der Stornogebühr",
        "S2/S3 – je Beleg mit Storno und Steuercode: Σ Rechnungen (ohne «fee») − Σ Gutschriften zu ihnen − Σ "
        "Ausbuchungen ≤ 0, Netto und Steuer je für sich (eine Ausbuchung mindert wie eine Gutschrift); nach "
        "dem Storno keine Rechnung ausser «fee» (SQL).")
def i26(db: Session) -> list[str]:
    open_ = db.execute(text(f"""
        SELECT x.voucher_id, l.tax_code,
               sum(l.net) - coalesce(max(c.net), 0) - coalesce(max(w.net), 0) AS net,
               sum(l.tax) - coalesce(max(c.tax), 0) - coalesce(max(w.tax), 0) AS tax
          FROM cancellations x
          JOIN money_events i ON i.voucher_id = x.voucher_id AND i.kind IN ('invoice', 'deposit', 'partial')
          JOIN money_lines l ON l.money_event_id = i.id
          LEFT JOIN (SELECT g.voucher_id, m.tax_code, sum(m.net) AS net, sum(m.tax) AS tax
                       FROM money_events g JOIN money_lines m ON m.money_event_id = g.id
                       JOIN money_events r ON r.id = g.credits_id AND r.kind <> 'fee'
                      WHERE g.kind = 'credit' GROUP BY 1, 2) c
                 ON c.voucher_id = x.voucher_id AND c.tax_code = l.tax_code
          LEFT JOIN ({_WRITEOFF_SQL}) w ON w.voucher_id = x.voucher_id AND w.tax_code = l.tax_code
         GROUP BY x.voucher_id, l.tax_code
        HAVING sum(l.net) - coalesce(max(c.net), 0) - coalesce(max(w.net), 0) > 0
            OR sum(l.tax) - coalesce(max(c.tax), 0) - coalesce(max(w.tax), 0) > 0
         ORDER BY 1, 2""")).mappings()
    later = db.execute(text("""
        SELECT x.voucher_id, i.id FROM cancellations x
          JOIN money_events i ON i.voucher_id = x.voucher_id AND i.kind IN ('invoice', 'deposit', 'partial')
         WHERE i.created_at > x.created_at ORDER BY 1, 2""")).mappings()
    return ([f"Beleg {r['voucher_id']} storniert, Satz {r['tax_code']}: {r['net']}/{r['tax']} weder "
             f"gutgeschrieben noch ausgebucht" for r in open_]
            + [f"Beleg {r['voucher_id']}: Rechnung (Ereignis {r['id']}) nach dem Storno" for r in later])


@_check("I27", "Mahnstufen der Reihe nach, je nach Ablauf der Frist",
        "M2 – Stufe 1 frühestens am Tag nach «Zahlbar bis» (Rechnungsdatum + Frist des Belegs); Stufe n einer "
        "Rechnung ⇒ Stufe n−1 derselben Rechnung, und Stufe n frühestens am Tag nach der Frist von n−1 (Tag der "
        "Mahnung = Frist − 10); höchstens 3 (SQL).")
def i27(db: Session) -> list[str]:
    from app.domain import money

    rows = db.execute(text("""
        SELECT r.money_event_id, r.level, r.pay_until, p.pay_until AS before FROM reminders r
          LEFT JOIN reminders p ON p.money_event_id = r.money_event_id AND p.level = r.level - 1
         WHERE r.level > 3 OR (r.level > 1 AND (p.id IS NULL
               OR r.pay_until - CAST(:days AS integer) <= p.pay_until))
         ORDER BY 1, 2"""), {"days": money.REMIND_DAYS}).mappings()
    early = db.execute(text("""
        SELECT r.money_event_id, r.pay_until, i.doc_date + v.due_days AS due FROM reminders r
          JOIN money_events i ON i.id = r.money_event_id JOIN vouchers v ON v.id = i.voucher_id
         WHERE r.level = 1 AND r.pay_until - CAST(:days AS integer) <= i.doc_date + v.due_days
         ORDER BY 1"""), {"days": money.REMIND_DAYS}).mappings()
    return ([f"Rechnung (Ereignis {r['money_event_id']}): Stufe {r['level']} (Frist {r['pay_until']}) ohne "
             f"abgelaufene Stufe {r['level'] - 1} (Frist {r['before']})" for r in rows]
            + [f"Rechnung (Ereignis {r['money_event_id']}): Stufe 1 (Frist {r['pay_until']}) vor dem Tag nach "
               f"«Zahlbar bis» {r['due']}" for r in early])


@_check("I30", "Gutschriften und Ausbuchungen mindern nie mehr, als gestellt ist",
        "R60/E5a – je Beleg und Steuercode Σ Gutschriften + Σ Ausbuchungen (ohne gegengebuchte) ≤ Σ Rechnungen "
        "jeder Art, brutto (eine Ausbuchung ist eine Minderung wie eine Gutschrift; sie trägt keine Rechnung, "
        "darum je Beleg). Nur Verkauf: der Skonto beim Lieferanten steht an seinem Beleg (SQL).")
def i30(db: Session) -> list[str]:
    rows = db.execute(text(f"""
        SELECT b.voucher_id, b.tax_code, b.billed, b.credited + coalesce(w.net + w.tax, 0) AS cut
          FROM (SELECT e.voucher_id, m.tax_code,
                       sum(CASE WHEN e.kind IN ('invoice', 'deposit', 'partial', 'fee') THEN m.net + m.tax
                                ELSE 0 END) AS billed,
                       sum(CASE WHEN e.kind = 'credit' THEN m.net + m.tax ELSE 0 END) AS credited
                  FROM money_events e JOIN money_lines m ON m.money_event_id = e.id
                  JOIN vouchers v ON v.id = e.voucher_id AND v.direction = 'in' GROUP BY 1, 2) b
          LEFT JOIN ({_WRITEOFF_SQL}) w ON w.voucher_id = b.voucher_id AND w.tax_code = b.tax_code
         WHERE b.credited + coalesce(w.net + w.tax, 0) > b.billed ORDER BY 1, 2""")).mappings()
    return [f"Beleg {r['voucher_id']}, Satz {r['tax_code']}: gemindert {r['cut']} > gestellt {r['billed']}"
            for r in rows]


@_check("I31", "Zurückbezahlt wird nie mehr, als eingegangen ist",
        "Z1/E5a – je Beleg Σ Rückzahlungen ≤ Σ Zahlungen, brutto, je ohne die gegengebuchten (SQL).")
def i31(db: Session) -> list[str]:
    rows = db.execute(text("""
        SELECT e.voucher_id,
               sum(CASE WHEN coalesce(o.kind, e.kind) = 'payment' THEN m.net + m.tax ELSE 0 END) AS paid,
               sum(CASE WHEN coalesce(o.kind, e.kind) = 'refund' THEN m.net + m.tax ELSE 0 END) AS refunded
          FROM money_events e JOIN money_lines m ON m.money_event_id = e.id
          LEFT JOIN money_events o ON o.id = e.reverses_id
         GROUP BY 1
        HAVING sum(CASE WHEN coalesce(o.kind, e.kind) = 'refund' THEN m.net + m.tax ELSE 0 END)
             > sum(CASE WHEN coalesce(o.kind, e.kind) = 'payment' THEN m.net + m.tax ELSE 0 END)
         ORDER BY 1""")).mappings()
    return [f"Beleg {r['voucher_id']}: zurückbezahlt {r['refunded']} > bezahlt {r['paid']}" for r in rows]


@_check("I32", "Eine Rückzahlung vor der Rechnung korrigiert eine Quittung – mit Papier, nie über sie hinaus",
        "A2 (E5 Runde 2) – eine Rückzahlung mit ``credits_id`` zeigt auf eine Zahlung mit Quittung desselben "
        "Belegs und hat ihr Papier im Feld «money.credit»; je Quittung und Steuercode Σ ihrer Rückzahlungen ≤ "
        "ihre Zeile (Netto und Steuer je für sich); eine Rückzahlung an einem Beleg ohne Rechnung, an dem eine "
        "Quittung steht, hat Papier (SQL).")
def i32(db: Session) -> list[str]:
    bad = db.execute(text("""
        SELECT e.id FROM money_events e
          LEFT JOIN money_events p ON p.id = e.credits_id
          LEFT JOIN documents d ON d.id = e.document_id
         WHERE e.kind = 'refund' AND e.credits_id IS NOT NULL
           AND (p.id IS NULL OR p.kind <> 'payment' OR p.document_id IS NULL
                OR p.voucher_id IS DISTINCT FROM e.voucher_id OR d.id IS NULL OR d.deleted_at IS NOT NULL
                OR NOT EXISTS (SELECT 1 FROM document_refs r WHERE r.document_id = d.id
                                  AND r.field = 'money.credit' AND r.is_active))
         ORDER BY 1""")).scalars()
    over = db.execute(text("""
        SELECT c.credits_id AS id, c.tax_code, coalesce(l.net, 0) AS net, coalesce(l.tax, 0) AS tax,
               c.net AS cnet, c.tax AS ctax
          FROM (SELECT g.credits_id, m.tax_code, sum(m.net) AS net, sum(m.tax) AS tax
                  FROM money_events g JOIN money_lines m ON m.money_event_id = g.id
                 WHERE g.kind = 'refund' AND g.credits_id IS NOT NULL GROUP BY 1, 2) c
          LEFT JOIN money_lines l ON l.money_event_id = c.credits_id AND l.tax_code = c.tax_code
         WHERE c.net > coalesce(l.net, 0) OR c.tax > coalesce(l.tax, 0) ORDER BY 1, 2""")).mappings()
    bare = db.execute(text("""
        SELECT e.id FROM money_events e
         WHERE e.kind = 'refund' AND e.credits_id IS NULL
           AND EXISTS (SELECT 1 FROM money_events p WHERE p.voucher_id = e.voucher_id AND p.kind = 'payment'
                          AND p.document_id IS NOT NULL AND p.id < e.id)
           AND NOT EXISTS (SELECT 1 FROM money_events i WHERE i.voucher_id = e.voucher_id AND i.id < e.id
                              AND i.kind IN ('invoice', 'deposit', 'partial', 'fee'))
         ORDER BY 1""")).scalars()
    return ([f"Rückzahlung (Ereignis {i}): ohne Quittung desselben Belegs oder ohne Papier im Feld "
             f"«money.credit»" for i in bad]
            + [f"Quittung (Ereignis {r['id']}), Satz {r['tax_code']}: zurückbezahlt {r['cnet']}/{r['ctax']} > "
               f"erhalten {r['net']}/{r['tax']}" for r in over]
            + [f"Rückzahlung (Ereignis {i}) vor jeder Rechnung ohne Gutschrift zur Quittung" for i in bare])


@_check("I29", "Ein Geldereignis in Fremdwährung trägt seinen Kurs – den richtigen",
        "E5b-1 §2.6 – jedes Ereignis ≠ CHF hat Kurs, Quelle und Datum; Quelle «ESTV-Monatsmittel» → der Kurs ist "
        "der jüngste aus ``fx_rates`` für Währung und Monat, der vor dem Ereignis eingetragen war; eine Gutschrift "
        "trägt Kurs und Datum ihrer Rechnung, eine Gegenbuchung die ihres Originals; eine Vorauszahlung mit Steuer "
        "nie der Kurs der Bank, die Gutschrift zu ihr trägt ihren (MWSTV 45, SQL).")
def i29(db: Session) -> list[str]:
    bare = db.execute(text("""
        SELECT id, currency FROM money_events
         WHERE currency <> 'CHF' AND (rate IS NULL OR rate_source IS NULL OR rate_date IS NULL) ORDER BY 1""")).all()
    month = db.execute(text("""
        SELECT e.id, e.kind, e.currency, e.rate, e.rate_date,
               (SELECT f.rate FROM fx_rates f WHERE f.currency = e.currency AND f.month = e.rate_date
                   AND f.created_at <= e.created_at ORDER BY f.id DESC LIMIT 1) AS should
          FROM money_events e
         WHERE e.currency <> 'CHF' AND e.rate_source = 'ESTV-Monatsmittel'
           AND e.kind NOT IN ('credit', 'offset')
           AND NOT (e.kind = 'refund' AND e.credits_id IS NOT NULL
                    AND EXISTS (SELECT 1 FROM money_lines l WHERE l.money_event_id = e.id AND l.rate <> 0))
         ORDER BY 1""")).mappings()
    taxed = db.execute(text("""
        SELECT e.id, e.kind, e.rate_source FROM money_events e
         WHERE e.currency <> 'CHF' AND e.kind = 'payment' AND e.document_id IS NOT NULL
           AND e.rate_source <> 'ESTV-Monatsmittel'
           AND EXISTS (SELECT 1 FROM money_lines l WHERE l.money_event_id = e.id AND l.rate <> 0)
         ORDER BY 1""")).mappings()
    inherit = db.execute(text("""
        SELECT e.id, e.kind, o.id AS of_id, e.rate, o.rate AS o_rate, e.rate_date, o.rate_date AS o_date
          FROM money_events e
          JOIN money_events o ON o.id = CASE WHEN e.kind = 'offset' THEN e.reverses_id ELSE e.credits_id END
         WHERE (e.kind IN ('credit', 'offset') OR (e.kind = 'refund' AND EXISTS (
                SELECT 1 FROM money_lines l WHERE l.money_event_id = e.id AND l.rate <> 0)))
           AND (e.rate IS DISTINCT FROM o.rate OR e.rate_date IS DISTINCT FROM o.rate_date
                OR e.rate_source IS DISTINCT FROM o.rate_source) ORDER BY 1""")).mappings()
    return ([f"Ereignis {r.id} in {r.currency}: ohne Kurs, Quelle oder Datum" for r in bare]
            + [f"Ereignis {r['id']} ({r['kind']}): Kurs {r['rate']} ≠ ESTV {r['currency']} "
               f"{r['rate_date']:%m.%Y} {r['should'] if r['should'] is not None else '(fehlte)'}"
               for r in month if r["should"] is None or r["rate"] != r["should"] or r["rate_date"].day != 1]
            + [f"Vorauszahlung {r['id']} mit Steuer: Kurs «{r['rate_source']}» statt ESTV" for r in taxed]
            + [f"Ereignis {r['id']} ({r['kind']}): Kurs {r['rate']} vom {r['rate_date']} ≠ der des Ereignisses "
               f"{r['of_id']} ({r['o_rate']} vom {r['o_date']})" for r in inherit])


@_check("I33", "Jede Geldzeile trägt ihre Franken – gerundet wie der Kurs es sagt",
        "E5b-1 §2.6 – in CHF ``net_chf = net`` und ``tax_chf = tax``; sonst je Betrag round(× Kurs; 0.01) "
        "kaufmännisch (die Gutschrift, die den Rest eines Codes nimmt, bekommt den Rest in Franken – ein ganz "
        "gutgeschriebener Code hebt sich in CHF genau auf); bei Quelle «Bank», «Karte» oder «Kasse» (ein Franken-Betrag) "
        "Σ Netto + Steuer in CHF = round(Σ × "
        "Kurs) – Abweichung höchstens 0.01 je Betrag und die Rundung des Kurses auf sechs Stellen (SQL).")
def i33(db: Session) -> list[str]:
    home = db.execute(text("""
        SELECT l.id FROM money_lines l JOIN money_events e ON e.id = l.money_event_id
         WHERE e.currency = 'CHF' AND (l.net_chf <> l.net OR l.tax_chf <> l.tax) ORDER BY 1""")).scalars()
    estv = db.execute(text("""
        SELECT l.id, l.net, l.tax, l.net_chf, l.tax_chf, e.rate FROM money_lines l
          JOIN money_events e ON e.id = l.money_event_id
         WHERE e.currency <> 'CHF' AND e.rate_source NOT IN ('Bank', 'Karte', 'Kasse') AND e.credits_id IS NULL
           AND (l.net_chf <> round(l.net * e.rate, 2) OR l.tax_chf <> round(l.tax * e.rate, 2))
         ORDER BY 1""")).mappings()
    # Die Gutschrift (D5): je Zeile round(× Kurs der Rechnung) – die eine, die den Rest eines Codes nimmt, weicht
    # höchstens um die Rappen der Gutschriften davor ab; und ist ein Code ganz gutgeschrieben, heben sich Rechnung
    # und Gutschriften in CHF genau auf.
    credit = db.execute(text("""
        SELECT l.id, l.net, l.tax, l.net_chf, l.tax_chf, e.rate FROM money_lines l
          JOIN money_events e ON e.id = l.money_event_id
         WHERE e.credits_id IS NOT NULL AND e.rate_source = 'ESTV-Monatsmittel' AND e.currency <> 'CHF'
           AND greatest(abs(l.net_chf - round(l.net * e.rate, 2)), abs(l.tax_chf - round(l.tax * e.rate, 2)))
               > 0.01 * (SELECT count(*) FROM money_events c WHERE c.credits_id = e.credits_id AND c.kind = e.kind)
         ORDER BY 1""")).mappings()
    whole = db.execute(text("""
        SELECT i.id, l.tax_code, l.net_chf, l.tax_chf, sum(g.net_chf) AS c_net, sum(g.tax_chf) AS c_tax
          FROM money_events i JOIN money_lines l ON l.money_event_id = i.id
          JOIN money_events c ON c.credits_id = i.id AND c.kind IN ('credit', 'refund') AND c.rate = i.rate
          JOIN money_lines g ON g.money_event_id = c.id AND g.tax_code = l.tax_code
         WHERE i.currency <> 'CHF'
         GROUP BY i.id, l.id, l.tax_code, l.net, l.tax, l.net_chf, l.tax_chf
        HAVING sum(g.net) = l.net AND sum(g.tax) = l.tax
           AND (sum(g.net_chf) <> l.net_chf OR sum(g.tax_chf) <> l.tax_chf) ORDER BY 1""")).mappings()
    bank = db.execute(text("""
        SELECT e.id, sum(l.net_chf + l.tax_chf) AS chf, round(sum(l.net + l.tax) * e.rate, 2) AS want,
               count(*) AS n, sum(l.net + l.tax) AS gross FROM money_events e
          JOIN money_lines l ON l.money_event_id = e.id
         WHERE e.currency <> 'CHF' AND e.rate_source IN ('Bank', 'Karte', 'Kasse')
         GROUP BY e.id, e.rate
        HAVING abs(sum(l.net_chf + l.tax_chf) - round(sum(l.net + l.tax) * e.rate, 2))
               > 0.01 * 2 * count(*) + abs(sum(l.net + l.tax)) * 0.0000005 ORDER BY 1""")).mappings()
    return ([f"Zeile {i} in CHF: Franken ≠ Betrag" for i in home]
            + [f"Zeile {r['id']}: {r['net']}/{r['tax']} × {r['rate']} ≠ CHF {r['net_chf']}/{r['tax_chf']}"
               for r in estv]
            + [f"Gutschrift-Zeile {r['id']}: {r['net']}/{r['tax']} × {r['rate']} ≠ CHF {r['net_chf']}/{r['tax_chf']}"
               for r in credit]
            + [f"Rechnung {r['id']} ({r['tax_code']}) ganz gutgeschrieben, in CHF aber {r['net_chf']}/{r['tax_chf']} ≠ "
               f"Σ Gutschriften {r['c_net']}/{r['c_tax']}" for r in whole]
            + [f"Ereignis {r['id']} (Bank): Σ CHF {r['chf']} ≠ {r['want']}" for r in bank])


@_check("I28", "Der Ausfuhrnachweis verschwindet nie still",
        "E5b-2 A5 – jeder Auftrag mit einer gestellten Rechnung, deren Geldzeile ``export`` steht (Netto 0 wie die "
        "Proforma-Rechnung, oder über dem, was ihre Gutschriften zu diesem Code nehmen), der nicht storniert ist "
        "und kein Dokument im Feld ``money.export_proof`` trägt, hat die Aufgabe ``money-export-proof:<Auftrag>`` "
        "(SQL gegen ``place.proof_tasks``).")
def i28(db: Session) -> list[str]:
    from app.services import place
    want = db.execute(text("""
        SELECT DISTINCT o.object_id FROM orders o
          JOIN vouchers v ON v.order_id = o.id
          JOIN money_events e ON e.voucher_id = v.id AND e.kind IN ('invoice', 'deposit', 'partial', 'fee')
          JOIN money_lines l ON l.money_event_id = e.id AND l.tax_code = 'export'
         WHERE NOT EXISTS (SELECT 1 FROM cancellations c WHERE c.voucher_id = v.id)
           AND NOT EXISTS (SELECT 1 FROM document_refs r WHERE r.object_id = o.object_id
                            AND r.field = 'money.export_proof' AND r.is_active)
           AND NOT (l.net > 0 AND l.net <= coalesce((
                 SELECT sum(g.net) FROM money_events c JOIN money_lines g ON g.money_event_id = c.id
                  WHERE c.kind = 'credit' AND c.credits_id = e.id AND g.tax_code = 'export'), 0))
         ORDER BY 1""")).scalars().all()
    have = {t.object_id for t in place.proof_tasks(db)}
    return [f"Auftrag {nr}: Rechnung mit Ausfuhr ohne Nachweis, aber keine Aufgabe «Ausfuhrnachweis»"
            for nr in want if nr not in have]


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


@_check("I34", "Jeder Beleg hat genau einen Ort – Einnahmen am Auftrag, Ausgaben am Auftrag oder mit Kostenart",
        "E6-1 R58 – jeder Beleg ``out`` hängt an einem Auftrag oder an der Gesellschaft mit einer Kostenart aus "
        "``domain/cost_kinds.KINDS`` (auch einer stillgelegten); jeder Beleg ``in`` hängt an einem Auftrag (SQL).")
def i34(db: Session) -> list[str]:
    from app.domain import cost_kinds
    rows = db.execute(text("""
        SELECT id, direction, order_id, cost_kind FROM vouchers
         WHERE (direction = 'in' AND (order_id IS NULL OR cost_kind IS NOT NULL))
            OR (direction = 'out' AND (order_id IS NULL) = (cost_kind IS NULL))
            OR (cost_kind IS NOT NULL AND NOT (cost_kind = ANY(:kinds)))
         ORDER BY 1"""), {"kinds": list(cost_kinds.KINDS)}).mappings()
    return [f"Beleg {r['id']} ({r['direction']}): Auftrag {r['order_id']}, Kostenart «{r['cost_kind']}»"
            for r in rows]


@_check("I35", "Jede Lieferantenrechnung und Einfuhr hat ihr Dokument und eine Nummer, eindeutig je Lieferant",
        "E6-1 L4 · L5, E6-2 L12 – jede ``supplier_invoice`` (bzw. ``import``) zeigt auf ein Dokument, das nicht "
        "gelöscht ist und am Ort im Feld ``money.bill`` (bzw. ``money.import``) steht; ihre Nummer ist je "
        "Gesellschaft und Lieferant eindeutig (SQL).")
def i35(db: Session) -> list[str]:
    bare = db.execute(text("""
        SELECT e.id FROM money_events e
          JOIN vouchers v ON v.id = e.voucher_id
          LEFT JOIN orders o ON o.id = v.order_id
          LEFT JOIN documents d ON d.id = e.document_id
         WHERE e.kind IN ('supplier_invoice', 'import')
           AND (d.id IS NULL OR d.deleted_at IS NOT NULL OR e.supplier_number IS NULL OR NOT EXISTS (
                SELECT 1 FROM document_refs r WHERE r.document_id = d.id AND r.is_active
                   AND r.field = CASE e.kind WHEN 'import' THEN 'money.import' ELSE 'money.bill' END
                   AND r.object_id = coalesce(o.object_id, v.company_object_id)))
         ORDER BY 1""")).scalars()
    # Eine gegengebuchte Einfuhr zählt nicht (22.12.2026): ihr Papier und ihre Nummer sind wieder frei.
    twice = db.execute(text("""
        SELECT company_object_id, party_object_id, supplier_number, count(*) AS n FROM money_events e
         WHERE kind IN ('supplier_invoice', 'import')
           AND NOT EXISTS (SELECT 1 FROM money_events o WHERE o.reverses_id = e.id)
         GROUP BY 1, 2, 3 HAVING count(*) > 1 ORDER BY 1, 2, 3""")).mappings()
    return ([f"Lieferantenrechnung bzw. Einfuhr (Ereignis {i}) ohne ihr Dokument im Feld «money.bill» bzw. "
             f"«money.import» oder ohne Nummer"
             for i in bare]
            + [f"Gesellschaft {r['company_object_id']}, Lieferant {r['party_object_id']}: Nummer "
               f"«{r['supplier_number']}» {r['n']}-mal" for r in twice])


@_check("I36", "Einfuhr und Bezugsteuer: die Einfuhr ist nur Steuer, die Bezugsteuer ist nie gespeichert",
        "E6-2 L12 · L13 · L7 – jede ``import`` hat genau eine Zeile ``import`` mit Netto 0 und Steuer über 0, in "
        "CHF; keine Zeile ``import`` an einem anderen Ereignis; jede Zeile ``acquisition`` hat Steuer 0 (sonst stünde "
        "sie als Schuld im Saldo); Bezugskosten (``landed``) nur an Belegen am Auftrag (SQL).")
def i36(db: Session) -> list[str]:
    imports = db.execute(text("""
        SELECT e.id, e.currency, count(l.id) AS n,
               count(l.id) FILTER (WHERE l.tax_code = 'import' AND l.net = 0 AND l.tax > 0) AS good
          FROM money_events e LEFT JOIN money_lines l ON l.money_event_id = e.id
         WHERE e.kind = 'import' GROUP BY e.id, e.currency
        HAVING e.currency <> 'CHF' OR count(l.id) <> 1
            OR count(l.id) FILTER (WHERE l.tax_code = 'import' AND l.net = 0 AND l.tax > 0) <> 1
         ORDER BY 1""")).mappings()
    stray = db.execute(text("""
        SELECT l.id, e.kind FROM money_lines l JOIN money_events e ON e.id = l.money_event_id
          LEFT JOIN money_events o ON o.id = e.reverses_id
         WHERE l.tax_code = 'import' AND coalesce(o.kind, e.kind) NOT IN ('import', 'payment', 'writeoff', 'overpayment')
         ORDER BY 1""")).mappings()
    taxed = db.execute(text("""
        SELECT l.id, l.tax FROM money_lines l WHERE l.tax_code = 'acquisition' AND l.tax <> 0 ORDER BY 1""")).mappings()
    landed = db.execute(text("""
        SELECT ln.id, ln.voucher_id FROM voucher_lines ln JOIN vouchers v ON v.id = ln.voucher_id
         WHERE ln.kind = 'landed' AND (v.order_id IS NULL OR v.direction <> 'out') ORDER BY 1""")).mappings()
    return ([f"Einfuhr (Ereignis {r['id']}): {r['n']} Zeilen, {r['good']} gültig, Währung {r['currency']}"
             for r in imports]
            + [f"Zeile {r['id']}: Code «import» an einem Ereignis {r['kind']}" for r in stray]
            + [f"Zeile {r['id']}: Bezugsteuer gespeichert ({r['tax']})" for r in taxed]
            + [f"Position {r['id']} (Beleg {r['voucher_id']}): Bezugskosten nicht an einem Ausgabe-Beleg am Auftrag"
               for r in landed])


@_check("I37", "Der Einstand verliert keinen Rappen",
        "E6-2 L14 – je Auftrag mit Ware: Σ Einstand (``expenses.landed_of``) = Σ Netto CHF der Ware + Σ Netto CHF "
        "der Bezugskosten der Lieferantenrechnungen, unabhängig in SQL gerechnet (Netto je Position auf den "
        "Rappen, × Kurs der Rechnung, kaufmännisch gerundet); jede Position eines Ausgabe-Belegs zeigt auf eine "
        "Lieferantenrechnung desselben Belegs.")
def i37(db: Session) -> list[str]:
    from decimal import Decimal

    from app.services import expenses

    rows = db.execute(text("""
        SELECT o.object_id AS nr,
               sum(round(round(ln.quantity * ln.price, 2) * coalesce(e.rate, 1), 2))
                   FILTER (WHERE ln.kind IN ('goods', 'landed')) AS want,
               count(*) FILTER (WHERE ln.kind = 'goods') AS goods
          FROM voucher_lines ln
          JOIN vouchers v ON v.id = ln.voucher_id AND v.direction = 'out'
          JOIN orders o ON o.id = v.order_id
          JOIN money_events e ON e.id = ln.money_event_id
         WHERE ln.kind IN ('goods', 'landed')
           AND o.id NOT IN (SELECT order_id FROM voucher_lines WHERE order_id IS NOT NULL)
           AND o.id NOT IN (SELECT x.order_id FROM vouchers x JOIN voucher_lines y ON y.voucher_id = x.id
                             WHERE y.order_id IS NOT NULL)
         GROUP BY o.object_id HAVING count(*) FILTER (WHERE ln.kind = 'goods') > 0 ORDER BY 1""")).mappings()
    # Eine Position ohne ihre Lieferantenrechnung fiele still aus dem Einstand – und aus der Summe oben (Befund der
    # Prüfung E6-2): jede Position eines Ausgabe-Belegs zeigt auf eine Lieferantenrechnung DESSELBEN Belegs.
    loose = db.execute(text("""
        SELECT ln.id, ln.voucher_id FROM voucher_lines ln
          JOIN vouchers v ON v.id = ln.voucher_id AND v.direction = 'out'
          LEFT JOIN money_events e ON e.id = ln.money_event_id
         WHERE e.id IS NULL OR e.voucher_id <> ln.voucher_id OR e.kind <> 'supplier_invoice'
         ORDER BY 1""")).mappings()
    out = [f"Position {r['id']} (Beleg {r['voucher_id']}): ohne ihre Lieferantenrechnung an diesem Beleg"
           for r in loose]
    for r in rows:
        got = Decimal(expenses.landed_of(db, r["nr"])["total"])
        if got != Decimal(r["want"]):
            out.append(f"Auftrag {r['nr']}: Σ Einstand {got} ≠ Σ Ware + Bezugskosten {r['want']}")
    return out + _across_orders(db)


def _across_orders(db: Session) -> list[str]:
    """Rechnungen über mehrere Aufträge: über alle beteiligten Aufträge zusammen steht jede Position genau einmal – auch Kosten."""
    from decimal import Decimal

    from app.domain import money
    from app.models import Order
    from app.services import expenses
    if not db.execute(text("SELECT 1 FROM voucher_lines WHERE order_id IS NOT NULL LIMIT 1")).first():
        return []
    want = db.execute(text("""
        SELECT coalesce(sum(round(round(ln.quantity * ln.price, 2) * coalesce(e.rate, 1), 2)), 0) FROM voucher_lines ln
          JOIN vouchers v ON v.id = ln.voucher_id AND v.direction = 'out' AND v.order_id IS NOT NULL
          JOIN money_events e ON e.id = ln.money_event_id""")).scalar()
    got = sum((chf for o in db.query(Order) for _, _, chf in expenses.order_lines(db, o, tuple(money.BILL_KINDS))), Decimal(0))
    stray = db.execute(text("""
        SELECT ln.id FROM voucher_lines ln JOIN vouchers v ON v.id = ln.voucher_id JOIN orders o ON o.id = ln.order_id
         WHERE v.direction <> 'out' OR v.order_id IS NULL OR o.company_object_id <> v.company_object_id""")).scalars().all()
    return ([] if got == want else [f"Über alle Aufträge {got} ≠ Σ der Positionen {want}"]) + [
        f"Position {i}: gehört zu einem Auftrag, zu dem sie nicht gehören kann" for i in stray]


@_check("I38", "Jede Zahlungsreferenz ist gültig, kompakt und nur an einer Lieferantenrechnung; eine Zahlung "
        "an eine Lieferantenrechnung zeigt auf eine ihres Belegs",
        "E6-3 L16 – ``money_events.pay_reference`` ist eine QR-Referenz bzw. Creditor Reference mit stimmender "
        "Prüfziffer (``domain/pay_reference``), kompakt gespeichert (sonst fände die Belastung sie nie), nur an "
        "``supplier_invoice``.")
def i38(db: Session) -> list[str]:
    from app.domain import pay_reference
    rows = db.execute(text("SELECT id, kind, pay_reference FROM money_events WHERE pay_reference IS NOT NULL "
                           "ORDER BY id")).mappings()
    out = []
    for r in rows:
        ref = r["pay_reference"]
        if r["kind"] != "supplier_invoice":
            out.append(f"Geldereignis {r['id']} ({r['kind']}): Zahlungsreferenz an keiner Lieferantenrechnung")
        elif pay_reference.problem(ref) or pay_reference.compact(ref) != ref:
            out.append(f"Geldereignis {r['id']}: Zahlungsreferenz «{ref}» ungültig oder nicht kompakt")
    # Befund der Prüfung: eine Zahlung, die eine bestimmte Lieferantenrechnung bezahlt, zeigt auf eine ihres Belegs.
    aimed = db.execute(text("SELECT p.id FROM money_events p LEFT JOIN money_events b ON b.id = p.pays_id "
                            "WHERE p.pays_id IS NOT NULL AND (coalesce(b.kind, '') NOT IN ('supplier_invoice', 'import') "
                            "OR b.voucher_id IS DISTINCT FROM p.voucher_id) ORDER BY p.id")).scalars()
    out += [f"Zahlung {i}: bezahlt keine Lieferantenrechnung ihres Belegs" for i in aimed]
    return out


@_check("I39", "Der Kontostand ist die Summe seiner Zeilen",
        "Buchhaltung 2a – je Bankkonto ohne Lücke: Anfangsstand des ersten Auszugs + jede Zeile = Schlussstand des letzten "
        "(``domain/bank.sum_problem``); jeder Rappen Unterschied hiesse, eine Zeile fehlt oder steht doppelt.")
def i39(db: Session) -> list[str]:
    from app.domain import bank as rules
    from app.models import BankAccount
    from app.services import bank
    out = []
    for a in db.query(BankAccount).order_by(BankAccount.id):
        chain = rules.chain([bank._extent(r) for r in bank._statements(db, a)], a.currency)
        why = rules.sum_problem(chain, bank._total(db, a), a.currency) if chain else None
        if why:
            out.append(f"Konto {a.id}: {why}")
    return out


@_check("I40", "Jede Bankzeile hat höchstens eine Erklärung, jede Zahlung höchstens eine Bankzeile",
        "sonst zählte dasselbe Geld zweimal – oder eine Auszahlung nähme eine Zahlung mit, die schon auf dem Konto steht")
def i40(db: Session) -> list[str]:
    from collections import Counter

    from app.models import BankAccount
    from app.services import bank_explain
    out = []
    for (company,) in db.query(BankAccount.company_object_id).distinct():
        rows = bank_explain.explanations(db, company)
        for word, ids in (("Bankzeile", [i for x in rows for i in x.line_ids]), ("Zahlung", [i for x in rows for i in x.event_ids])):
            out += [f"{word} {i} ist {n}-mal erklärt" for i, n in Counter(ids).items() if n > 1]
    return out


@_check("I41", "Soll gleich Haben, und die Konten stimmen mit dem, was daneben steht",
        "Buchhaltung 3a – jede Buchung geht auf; «Kunden schulden uns» und «Lieferanten» sind die Salden der Belege, die Bank der Auszug")
def i41(db: Session) -> list[str]:
    from app.domain import accounts as ac
    from app.domain import ledger as lg
    from app.services import ledger_close, ledger_view, sites
    from app.services.ledger import Book
    out = []
    for company in [c for c in sites.all_companies(db) if c.is_own]:
        book = Book(db, company)
        out += [f"{company.object_id}: Buchung {s} geht um {chf} nicht auf" for s, chf in lg.unbalanced(book.derived).items()]
        out += [f"{company.object_id}: {why}" for why in ledger_view._differences(db, book)
                if why != ledger_close.unopened(db, book.nr)]
        still = {v.id for v in book.vouchers.values()}
        for voucher, chf in _open_francs(book, (ac.CUSTOMERS, ac.SUPPLIERS)).items():
            if voucher in still and _closed(db, voucher) and abs(chf) > 0:
                out.append(f"{company.object_id}: Beleg {voucher} ist bezahlt, im Buch aber noch {chf} offen")
    return out


def _open_francs(book, accounts) -> dict[int, object]:
    from collections import defaultdict
    from decimal import Decimal
    out: dict[int, object] = defaultdict(Decimal)
    for p in book.derived:
        if p.account in accounts and p.source.startswith("e"):
            out[book.by_id[int(p.source[1:])].voucher_id] += p.chf
    return out


def _closed(db: Session, voucher: int) -> bool:
    from app.models import Voucher
    from app.services import payments
    return payments.balance_of(db, db.get(Voucher, voucher)).open == 0


@_check("I42", "Festgeschriebenes ist unverändert", "Buchhaltung 3b – die Kette der Prüfsummen stimmt, und jede Buchung rechnet heute gleich")
def i42(db: Session) -> list[str]:
    from app.services import ledger_close, sites
    from app.services.ledger import Book
    out = []
    for company in [c for c in sites.all_companies(db) if c.is_own]:
        book = Book(db, company)
        out += [f"{company.object_id}: {why}" for why in (ledger_close.broken(book), ledger_close.differs(book)) if why]
    return out


@_check("I43", "Der Jahresabschluss ist eine eigene Schicht", "Buchhaltung 4 – jede Zeile Soll = Haben, was zurückgeht, geht ganz zurück, "
        "und nichts davon steht in den festgeschriebenen Monaten")
def i43(db: Session) -> list[str]:
    from datetime import date

    from app.domain import ledger as lg
    from app.models import YearEntry
    from app.services import sites
    from app.services.ledger import Book
    out = []
    firms = {nr for (nr,) in db.query(YearEntry.company_object_id).distinct()}
    for company in [c for c in sites.all_companies(db) if c.object_id in firms]:
        book = Book(db, company)
        for year, rows in book.layers.items():
            out += [f"{company.object_id}: {year} {why}" for why in lg.unbalanced(rows)]
            by = {}
            for p in rows:
                if p.period not in (date(year, 12, 1), date(year + 1, 1, 1)):
                    out.append(f"{company.object_id}: {year} bucht im {p.period:%m.%Y}")
                by.setdefault(p.source, {})[p.account] = p.chf
            out += [f"{company.object_id}: {source} geht nicht ganz zurück" for source, moves in by.items()
                    if source.endswith(":b") and moves != {a: -chf for a, chf in by.get(source[:-2], {}).items()}]
        layered = {p.source for rows in book.layers.values() for p in rows}
        out += [f"{company.object_id}: {p.source} ist festgeschrieben" for p in book.written if p.source in layered]
    return out
