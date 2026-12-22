"""Buchhaltung 3a – vom Geldereignis zur Buchung, rein (``domain/ledger`` · ``accounts``).

Soll: ``docs/konzept/buchhaltung-start.md`` Etappe 3a (Beispielfirma, D1, D4, D5) und die Fälle der Expertenrunde vom 22.12.2026.
"""

import random
from datetime import date
from decimal import Decimal as D

import pytest

from app.domain import accounts as ac
from app.domain import bank_words as bw
from app.domain import cost_kinds, ledger as lg, money as m, payroll
from app.domain import ledger_plan as plan
from app.domain import vat_return as vr
from app.domain.errors import Conflict

JAN, FEB, MAR = date(2027, 1, 1), date(2027, 2, 1), date(2027, 3, 1)
_ids = iter(range(1, 10_000))


def rows(*found):
    return tuple(vr.Row(code, D(rate), D(net), D(tax)) for code, rate, net, tax in found)


def fact(kind, *found, period=JAN, prepaid=False, gross=None, **more):
    return lg.Fact(vr.Event(next(_ids), kind, period, rows(*found), prepaid, None if gross is None else D(gross)), **more)


def normal(net, tax):
    return ("normal", "8.10", net, tax)


def book(voucher, *facts):
    out = [p for f in facts for p in voucher.post(f)]
    assert lg.unbalanced(out) == {}
    return out


def saldo(postings, until=date(2027, 12, 1)):
    return lg.balances(postings, until)


def single(moves, period=MAR, source="x"):
    out = lg.merged(f"{source}{next(_ids)}", period, moves)
    assert lg.unbalanced(out) == {}
    return out


def paid(amount, **more):
    return fact(m.PAYMENT, ("none", "0", amount, "0"), method="bank", **more)


# ─── Die Beispielfirma ──────────────────────────────────────────────────────────────────────────────

SLIP = plan.SLIP


def beispielfirma():
    """Die siebzehn Vorgänge des ersten Quartals – dieselben, die auf dem Papier zum Gegenlesen stehen."""
    return [p for text, moves in plan.example() if not text.startswith("Jahresabschluss") for p in single(moves)]


SOLL = {101: "22127.69", 111: "6269.80", 121: "286.74", 122: "1077.30", 131: "15000", 161: "74100", 171: "9500",
        201: "-12972", 202: "-462.53", 221: "-1616.97", 223: "-1250", 226: "-1081", 242: "-80000", 301: "-20000",
        401: "-24300", 501: "2940", 601: "5000", 602: "650", 705: "300", 706: "1000", 801: "3400", 821: "30.97"}


def test_d_the_example_company_to_the_rappen():
    """Soll D: jeder Saldo, nichts auf der Brücke, Aktiven = Passiven + Ergebnis."""
    got = saldo(beispielfirma())
    assert got == {a: D(v) for a, v in SOLL.items()}
    assert sum(v for a, v in got.items() if ac.side_of(a) == ac.ASSETS) == D("128361.53")
    assert -sum(v for a, v in got.items() if ac.side_of(a) == ac.PROFIT) == D("10979.03")


def test_e2_the_vat_release_empties_the_quarter():
    """E2: 221, 121 und 122 = 0, geschuldet 252.92, der Rappen auf 408; eine Korrektur bucht nur den Unterschied."""
    sums = lg.VatSums(D("1616.97"), D("286.74"), D("1077.30"), D("252.92"))
    got = saldo([*beispielfirma(), *single(lg.vat_release(sums, lg.VatSums()))])
    assert not {ac.VAT_OUT, ac.VAT_ORDERS, ac.VAT_FIRM} & set(got)
    assert (got[ac.VAT], got[ac.DISCOUNT]) == (D("-252.92"), D("-0.01"))
    more = lg.VatSums(sums.output, sums.orders, sums.firm - 40, sums.payable + 40)
    assert saldo(single(lg.vat_release(more, sums))) == {ac.VAT_FIRM: D(40), ac.VAT: D(-40)}


# ─── Der Beleg ──────────────────────────────────────────────────────────────────────────────────────

def test_a_credited_deposit_never_becomes_revenue():
    """Anzahlung 1'000 ganz gutgeschrieben, Schlussrechnung 2'000: Ertrag 2'000, Anzahlungen 0."""
    v, first = lg.Voucher(True), fact(m.DEPOSIT, normal("1000", "81"))
    out = book(v, first, fact(m.CREDIT, normal("1000", "81"), credits=first.event.id), fact(m.INVOICE, normal("2000", "162")))
    assert saldo(out) == {111: D(2162), 221: D(-162), 401: D(-2000)}


def test_a_deposit_credited_after_the_final_invoice_reduces_revenue():
    v, first = lg.Voucher(True), fact(m.DEPOSIT, normal("1000", "81"))
    out = book(v, first, fact(m.INVOICE, normal("2000", "162")), fact(m.CREDIT, normal("400", "32.40"), credits=first.event.id))
    assert saldo(out) == {111: D("2810.60"), 221: D("-210.60"), 401: D(-2600)}


@pytest.mark.parametrize("after,want", [
    ([], {190: "500", 202: "-462.53", 221: "-37.47"}),
    ([("invoice", "1000", "81")], {111: "581", 190: "500", 221: "-81", 401: "-1000"}),
    ([("invoice", "400", "32.40")], {190: "500", 202: "-62.53", 221: "-37.47", 401: "-400"}),
    ([("invoice", "400", "32.40"), ("refund", "62.53", "5.07")], {190: "432.40", 221: "-32.40", 401: "-400"}),
    ([("invoice", "400", "32.40"), ("overpayment", "62.53", "5.07")], {190: "500", 221: "-37.47", 401: "-400", 403: "-62.53"}),
])
def test_a_prepayment_is_a_deposit_until_an_invoice_covers_it(after, want):
    """Vorauszahlung 500 – dann Rechnung, Rückzahlung oder behalten; Steuer nie doppelt."""
    facts = [fact(m.PAYMENT, normal("462.53", "37.47"), prepaid=True, method="bank")]
    facts += [fact(kind, normal(net, tax), method="bank" if kind == "refund" else None) for kind, net, tax in after]
    assert saldo(book(lg.Voucher(True), *facts)) == {a: D(v) for a, v in want.items()}


def test_d5_the_exchange_difference():
    """D5: Rechnung EUR 1'000 zu 0.93, bezahlt mit CHF 925 → 822: 5.00."""
    out = book(lg.Voucher(True, foreign=True), fact(m.INVOICE, ("export", "0", "930", "0"), gross="1000"),
               fact(m.PAYMENT, ("export", "0", "925", "0"), gross="1000", method="bank"))
    assert saldo(out) == {190: D(925), 401: D(-930), 822: D(5)}


def test_a_few_rappen_left_are_settled_and_come_back_with_the_next_event():
    v = lg.Voucher(True)
    out = book(v, fact(m.INVOICE, normal("100", "8.10")), paid("108.05"))
    assert saldo(out) == {190: D("108.05"), 221: D("-8.10"), 401: D(-100), 408: D("0.05")}
    out += book(v, paid("0.05"))
    assert saldo(out) == {190: D("108.10"), 221: D("-8.10"), 401: D(-100)}


@pytest.mark.parametrize("reason,account", [("Skonto", 408), ("Uneinbringlich, Konkurs", 409), ("uneinbringlich", 409)])
def test_a_writeoff_is_a_discount_or_a_loss(reason, account):
    out = book(lg.Voucher(True), fact(m.INVOICE, normal("100", "8.10")), fact(m.WRITEOFF, normal("100", "8.10"), reason=reason))
    assert saldo(out) == {401: D(-100), account: D(100)}


def test_the_rest_of_a_foreign_bill_is_the_rate_not_a_discount():
    """EUR 1'000 zu 0.95, bezahlt 999.97 zu 0.92: 30.03 sind Kurs. Der Rappen, der später kommt, nimmt es am selben Konto zurück."""
    v = lg.Voucher(True, foreign=True)
    out = book(v, fact(m.INVOICE, ("export", "0", "950", "0"), gross="1000"),
               fact(m.PAYMENT, ("export", "0", "919.97", "0"), gross="999.97", method="bank"))
    assert saldo(out) == {190: D("919.97"), 401: D(-950), 822: D("30.03")}
    out += book(v, fact(m.PAYMENT, ("export", "0", "0.03", "0"), gross="0.03", method="bank"))
    assert saldo(out) == {190: D(920), 401: D(-950), 822: D(30)}


def test_the_plan_changes_only_on_purpose():
    """►► **Schlägt dieser Test an, bucht der Code anders als bisher.** ◄◄ Gewollt? Dann hier die neue Prüfsumme eintragen (und
    ``ledger_plan.RULES`` hochzählen, wenn nur eine Regel in ``domain/ledger`` geändert ist): Festgeschriebenes wird im nächsten
    Monat berichtigt. Nicht gewollt? Dann ist es ein Fehler."""
    assert plan.checksum() == "2168443330d0727bdc1088e2022e16c139bd2ae25888f92222762fcfc6eef384"


def test_an_insurance_payout_is_income_with_a_reason():
    assert bw.word_problem("income", D(500), None)[0] == "note" and bw.word_problem("income", D(-500), "x")[0] == "word"
    assert saldo([lg.Posting("e1", MAR, a, c) for a, c in lg.bank_word("income", D(500))]) == {190: D(500), 403: D(-500)}


def test_an_offset_is_the_original_with_the_other_sign():
    """Eine zurückgenommene Kartenzahlung verlässt genau, wo sie war – im Monat der Rücknahme."""
    v, pay = lg.Voucher(True), fact(m.PAYMENT, normal("100", "8.10"), method=m.ONLINE)
    back = fact(m.PAYMENT, normal("-100", "-8.10"), period=FEB, reverses=pay.event.id)
    out = book(v, fact(m.INVOICE, normal("100", "8.10")), pay, back)
    assert saldo(out, JAN) == {105: D("108.10"), 221: D("-8.10"), 401: D(-100)}
    assert saldo(out) == {111: D("108.10"), 221: D("-8.10"), 401: D(-100)}


def test_an_order_bill_splits_goods_freight_and_work():
    split = (("normal", m.GOODS, D("33.33")), ("normal", m.LANDED, D("33.33")), ("normal", m.COST, D("33.34")))
    out = book(lg.Voucher(False), fact(m.SUPPLIER_INVOICE, normal("100", "8.10"), split=split))
    assert saldo(out) == {121: D("8.10"), 201: D("-108.10"), 501: D("66.66"), 502: D("33.34")}


def test_acquisition_tax_is_owed_and_claimed_and_shrinks_with_the_discount():
    out = book(lg.Voucher(False, "it"), fact(m.SUPPLIER_INVOICE, (m.ACQUISITION, "8.10", "200", "0")),
               fact(m.WRITEOFF, (m.ACQUISITION, "8.10", "100", "0"), reason="Rabatt"))
    assert saldo(out) == {122: D("8.10"), 201: D(-100), 221: D("-8.10"), 705: D(100)}


# ─── Lohn ───────────────────────────────────────────────────────────────────────────────────────────

def test_receipted_expenses_cost_once():
    """Quittung 108.10 (Steuer 8.10): der Aufwand steht bei der Bestätigung, im Lohn wird sie nur ausbezahlt."""
    slip = {**SLIP, "after_net": [{"kind": "expenses", "amount": "108.10"}], "payout": "4508.10"}
    got = saldo([*single(lg.expense(D("108.10"), D("8.10"))), *single(lg.wages(slip, MAR)), *single(lg.wage_file(D("4508.10")))])
    assert got == {122: D("8.10"), 190: D("-4508.10"), 223: D(-1250), 601: D(5000), 602: D(650), 603: D(100)}


def test_the_company_car_leaves_only_its_tax():
    slip = {**SLIP, "earnings": [*SLIP["earnings"], {"kind": "benefit_car", "amount": "387.00"}],
            "after_net": [{"kind": "benefit_back", "amount": "-387.00"}]}
    got = saldo(single(lg.wages(slip, MAR)))
    assert (got[601], got[603], got[221], got[225]) == (D(5000), D(29), D(-29), D(-4400))


# ─── Nichts bleibt unübersetzt (D4) ─────────────────────────────────────────────────────────────────

def test_d4_every_key_has_an_account():
    assert set(ac.COSTS) == set(cost_kinds.KINDS)
    assert set(ac.WAGES) == set(payroll.WAGE_KINDS)
    assert set(ac.INCOME) == set(m.CODES)
    assert set(ac.PAID_IN) | set(ac.PAID_OUT) == set(m.METHODS)
    used = [*ac.COSTS.values(), *(a for a in ac.WAGES.values() if a), *ac.INCOME.values(), *ac.PAID_IN.values(),
            *ac.PAID_OUT.values(), *ac.WORDS.values(), *ac.TAKEOVER.values(), *ac.BILL_LINES.values()]
    assert set(used) <= set(ac.ACCOUNTS)
    assert {a.group for a in ac.ACCOUNTS.values()} == set(ac.GROUPS)


@pytest.mark.parametrize("run", [
    lambda: lg.wages({**SLIP, "earnings": [{"kind": "neu", "amount": "1"}]}, MAR),
    lambda: lg.bank_word("neu", D(1)),
    lambda: lg.Voucher(True).post(fact(m.INVOICE, ("neu", "0", "1", "0"))),
    lambda: lg.Voucher(True).post(fact("neu", normal("1", "0"))),
    lambda: lg.Voucher(True).post(fact(m.PAYMENT, normal("1", "0"), method="neu")),
    lambda: lg.Voucher(False, "neu").post(fact(m.SUPPLIER_INVOICE, normal("1", "0"))),
    lambda: lg.Voucher(False).post(fact(m.SUPPLIER_INVOICE, normal("1", "0")))])
def test_d4_an_unknown_key_stops(run):
    with pytest.raises(Conflict):
        run()


def test_goodwill_loses_exactly_its_value():
    assert sum(lg.goodwill(D("10000.01"), n) for n in range(-1, 70)) == D("10000.01")


# ─── Was später kommt, ändert nichts Früheres ───────────────────────────────────────────────────────

def _story(rng):
    """Eine zufällige Geschichte eines Belegs in EUR oder CHF."""
    out, claims, pays = [], [], []
    for _ in range(rng.randint(2, 12)):
        net = D(rng.randint(1, 90000)) / 100
        line = normal(net, (net * D("0.081")).quantize(D("0.01")))
        gross = (net * D("1.081") / D("0.93")).quantize(D("0.01"))
        kind = rng.choice([m.DEPOSIT, m.INVOICE, m.PAYMENT, "pre", m.CREDIT, m.WRITEOFF, m.REFUND, m.OVERPAYMENT, "undo"])
        if kind == "undo" and pays:
            old = pays.pop()
            e = old.event
            back = tuple(vr.Row(r.code, r.rate, -r.net, -r.tax) for r in e.rows)
            out.append(lg.Fact(vr.Event(next(_ids), e.kind, JAN, back, e.prepaid, -e.amount), reverses=e.id))
        elif kind == m.CREDIT and claims:
            out.append(fact(m.CREDIT, line, gross=gross, credits=rng.choice(claims).event.id))
        elif kind not in ("undo", m.CREDIT):
            f = fact(m.PAYMENT if kind == "pre" else kind, line, gross=gross, prepaid=kind == "pre", reason="Kulanz",
                     method=rng.choice(["bank", "cash", m.ONLINE]))
            out.append(f)
            (claims if kind in m.INVOICE_KINDS else pays if kind in (m.PAYMENT, "pre") else []).append(f)
    return out


def test_later_events_never_change_earlier_postings():
    """200 zufällige Geschichten: Soll = Haben an jedem Ereignis, und die ersten n buchen gleich, was immer danach kommt."""
    rng = random.Random(3)
    for _ in range(200):
        story, foreign = _story(rng), rng.random() < 0.5
        whole = [lg.Voucher(True, foreign=foreign)]
        full = [whole[0].post(f) for f in story]
        assert lg.unbalanced(p for ps in full for p in ps) == {}
        cut = rng.randint(0, len(story))
        part = lg.Voucher(True, foreign=foreign)
        assert [part.post(f) for f in story[:cut]] == full[:cut]


def test_the_voucher_account_is_its_balance():
    """Kontrolle: in Franken ist «Kunden» je Beleg genau, was offen ist – ein Rest bis 5 Rappen gilt als erledigt."""
    rng = random.Random(7)
    for _ in range(200):
        v, out = lg.Voucher(True), []
        for f in _story(rng):
            f = lg.Fact(vr.Event(f.event.id, f.event.kind, JAN, f.event.rows, f.event.prepaid), f.method, f.credits,
                        f.reverses, f.reason)
            out += v.post(f)
            left = v.open + max(D(0), v.prepaid.paid - v.prepaid.claimed)
            assert saldo(out).get(ac.CUSTOMERS, D(0)) == (D(0) if abs(left) <= m.TOLERANCE else left)
