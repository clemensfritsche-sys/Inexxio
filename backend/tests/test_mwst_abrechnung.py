"""►►► Die MWST-Abrechnung (Buchhaltung 1a) – Soll A und A1–A7 aus ``docs/konzept/buchhaltung-start.md`` §5. ◄◄◄

Die Zahlen standen vor dem Code fest (dort gerechnet). Rein, ohne Datenbank; den Weg über das ERP prüft
``test_mwst_ansicht``."""

from datetime import date
from decimal import Decimal as D

import pytest

from app.domain import cost_kinds, money as m
from app.domain import vat_return as v
from app.domain.errors import Conflict

MAR, APR = date(2027, 3, 1), date(2027, 4, 1)


def ev(n, kind, *rows, period=MAR, prepaid=False):
    return v.Event(n, kind, period, tuple(v.Row(c, D(r), D(net), D(tax)) for c, r, net, tax in rows), prepaid)


def n81(net, tax):
    return ("normal", "8.10", net, tax)


def firm():
    """Die Beispielfirma: das erste Quartal 2027."""
    items = [
        *v.sale([ev(4, "invoice", n81("10000", "810")), ev(40, "payment", n81("10000", "810"))]),
        *v.sale([ev(5, "deposit", n81("3000", "243")), ev(50, "payment", n81("3000", "243")),
                 ev(51, "invoice", n81("6000", "486")), ev(6, "credit", n81("200", "16.20"))]),
        *v.sale([ev(7, "invoice", ("export", "0.00", "5000", "0"))]),
        *v.sale([ev(8, "payment", n81("462.53", "37.47"), prepaid=True)]),
        *v.sale([ev(9, "invoice", n81("500", "40.50"))]),
        *v.purchase([ev(10, "supplier_invoice", n81("3000", "243")), ev(100, "payment", n81("2940", "238.14")),
                     ev(101, "writeoff", n81("60", "4.86"))], None),
        *v.purchase([ev(11, "supplier_invoice", n81("100", "8.10"))], "office"),
        *v.purchase([ev(12, "supplier_invoice", n81("12000", "972"))], "asset"),
        *v.purchase([ev(13, "supplier_invoice", ("acquisition", "8.10", "200", "0"))], "it"),
        *v.purchase([ev(14, "import", ("import", "8.10", "0", "48.60"))], None),
        v.Item("410", MAR, tax=D("81.00")),
    ]
    return v.result(items)


def test_soll_a_the_example_firm_to_the_cent():
    r = firm()
    assert (r.net("200"), r.net("220"), r.net("235"), r.net("299")) == (
        D("24962.53"), D("5000"), D("200"), D("19762.53"))
    assert (r.tax("303"), r.tax("383")) == (D("1600.76"), D("16.20"))
    assert (r.tax("400"), r.tax("405"), r.tax("410"), r.tax("479")) == (
        D("286.74"), D("996.30"), D("81.00"), D("1364.04"))
    assert r.payable == r.tax("500") == D("252.92")
    assert (r.booked, r.difference) == (D("252.93"), D("0.01")), "die Papiere runden je Rechnung"


def quarters(items):
    return (v.result(i for i in items if i.period < APR), v.result(i for i in items if i.period >= APR))


def test_a2_a_prepayment_counts_once():
    q1, q2 = quarters(v.sale([ev(1, "payment", n81("462.53", "37.47"), prepaid=True),
                              ev(2, "invoice", n81("1000", "81"), period=APR)]))
    assert (q1.net("200"), q2.net("200")) == (D("462.53"), D("537.47"))
    assert q1.booked + q2.booked == D("81")


def test_a_prepayment_larger_than_the_first_invoice_stays_counted():
    q1, q2 = quarters(v.sale([ev(1, "payment", n81("1000", "81"), prepaid=True),
                              ev(2, "partial", n81("300", "24.30"), period=APR)]))
    assert (q1.net("200"), q2.net("200")) == (D("1000"), D("0"))


def test_a_prepayment_for_export_under_an_invoice_with_tax():
    """Die Positionen änderten sich zwischen Quittung und Rechnung: das Ausfuhr-Geld fällt weg, die Rechnung zählt ganz."""
    r = v.result(v.sale([ev(1, "payment", ("export", "0.00", "500", "0"), prepaid=True),
                         ev(2, "invoice", n81("1000", "81"))]))
    assert (r.net("200"), r.net("220"), r.net("299")) == (D("1000"), D("0"), D("1000"))


def test_a_refunded_prepayment_is_a_reduction():
    q1, q2 = quarters(v.sale([ev(1, "payment", n81("1000", "81"), prepaid=True),
                              ev(2, "refund", n81("1000", "81"), period=APR, prepaid=True)]))
    assert q1.net("299") == D("1000")
    assert (q2.net("200"), q2.net("235"), q2.net("299")) == (D("0"), D("1000"), D("-1000"))


def test_what_is_left_of_a_prepayment_after_the_invoice_counts_once():
    """Mehr vorausbezahlt als verrechnet: zurückbezahlt mindert es, behalten ersetzt es – nie beides."""
    start = [ev(1, "payment", n81("1000", "81"), prepaid=True), ev(2, "invoice", n81("600", "48.60"))]
    back = v.result(v.sale([*start, ev(3, "refund", n81("400", "32.40"))]))
    assert (back.net("299"), back.payable) == (D("600"), D("48.60"))
    kept = v.result(v.sale([*start, ev(3, "overpayment", n81("400", "32.40"))]))
    assert (kept.net("299"), kept.payable) == (D("1000"), D("81"))
    undone = v.result(v.sale([*start, ev(3, "overpayment", n81("400", "32.40")),
                              ev(4, "overpayment", n81("-400", "-32.40"))]))
    assert undone.payable == D("81")


def test_a_prepayment_in_euro_is_covered_in_euro():
    """Quittung zu 0.95, Rechnung zu 0.93 – gleich viele Euro: es bleibt der Umsatz der Rechnung, kein Rest vom Kurs."""
    r = v.result(v.sale([v.Event(1, "payment", MAR, (v.Row("normal", D("8.10"), D("950"), D("76.95")),), True, D("1081")),
                         v.Event(2, "invoice", MAR, (v.Row("normal", D("8.10"), D("930"), D("75.33")),), False, D("1081"))]))
    assert (r.net("299"), r.payable) == (D("930"), D("75.33"))


def test_a3_damages_are_no_consideration():
    r = v.result(v.sale([ev(1, "fee", ("damages", "0.00", "300", "0"))]))
    assert (r.net("910"), r.net("200"), r.payable) == (D("300"), D("0"), D("0"))


def test_a4_a_reversed_payment_leaves_the_old_quarter_alone():
    paid = [ev(1, "invoice", n81("1000", "81")), ev(2, "payment", n81("1000", "81"))]
    before = quarters(v.sale(paid))
    after = quarters(v.sale([*paid, ev(3, "payment", n81("-1000", "-81"), period=APR)]))
    assert before[0].payable == after[0].payable == D("81")
    assert after[1].payable == 0, "eine Zahlung nach der Rechnung bewegt keine Steuer"
    q1, q2 = quarters(v.sale([ev(1, "payment", n81("1000", "81"), prepaid=True),
                              ev(2, "payment", n81("-1000", "-81"), period=APR, prepaid=True)]))
    assert (q1.payable, q2.payable) == (D("81"), D("-81")), "eine Vorauszahlung schon"


def test_a_prepayment_reversed_after_its_invoice_changes_nothing():
    r = v.result(v.sale([ev(1, "payment", n81("1000", "81"), prepaid=True), ev(2, "invoice", n81("1000", "81")),
                         ev(3, "payment", n81("-1000", "-81"), prepaid=True)]))
    assert (r.net("200"), r.payable) == (D("1000"), D("81"))


def test_a_credit_on_an_export_is_not_deducted_twice():
    r = v.result(v.sale([ev(1, "invoice", ("export", "0.00", "5000", "0")),
                         ev(2, "credit", ("export", "0.00", "1000", "0"))]))
    assert (r.net("200"), r.net("220"), r.net("235"), r.net("299")) == (D("5000"), D("4000"), D("1000"), D("0"))


def test_a7_private_use_of_the_company_car():
    """ESTV, MWST-Info 08 Ziff. 1.5.2: Kaufpreis 43'000 → 387.00 im Monat inkl. Steuer, im Jahr 4'644 und 348."""
    year = [i for n in range(1, 13) for i in v.benefit(D("387.00"), date(2027, n, 1), "x")]
    month = v.result(i for i in year if i.period.month == 1)
    assert (month.net("200"), month.booked) == (D("358.00"), D("29.00"))
    assert v.result(year).booked == D("348.00")
    assert v.result([*v.benefit(D("387"), MAR, 1), *v.benefit(D("-387"), MAR, 1)]).payable == 0


def test_a_credit_balance_is_510():
    r = v.result(v.purchase([ev(1, "supplier_invoice", n81("1000", "81"))], "asset"))
    assert (r.payable, r.tax("510"), "500" in r.lines) == (D("-81"), D("81"), False)


def test_by_hand_adds_or_takes_away():
    r = v.result([v.Item("405", MAR, tax=D("100")), v.Item("410", MAR, tax=D("10")), v.Item("415", MAR, tax=D("3")),
                  v.Item("420", MAR, tax=D("2"))])
    assert r.tax("479") == D("105")


def test_every_code_and_kind_has_its_box():
    """Ein neuer Code, Satz oder eine neue Ereignisart ohne Ziffer macht das hier rot – nie still «Übriges»."""
    for code in m.CODES:
        rate = m.rate_of(code, MAR)
        v.result(v.sale([ev(1, "invoice", (code, rate, "100", m.tax_on(D(100), rate, "CHF")))]))
    for code in m.PURCHASE_CODES:
        v.result(v.purchase([ev(1, "supplier_invoice", (code, m.purchase_rate(code, MAR), "100", "0"))], None))
    for kind in m.SIGN:
        side = v.purchase if kind in (m.SUPPLIER_INVOICE, m.IMPORT) else lambda e, _: v.sale(e)
        side([ev(1, kind, n81("1", "0.08"))], None)
    assert {v.input_box(k) for k in cost_kinds.KINDS} == {"400", "405"}
    for bad in (("neu", "8.10", "1", "0"), ("normal", "8.50", "1", "0")):
        with pytest.raises(Conflict, match="keine Ziffer"):
            v.sale([ev(1, "invoice", bad)])


@pytest.mark.parametrize("text,first,after", [("2027-Q1", date(2027, 1, 1), date(2027, 4, 1)),
                                              ("2027-Q4", date(2027, 10, 1), date(2028, 1, 1))])
def test_quarters(text, first, after):
    assert v.quarter_start(text) == first and v.next_start(first) == after and v.quarter_of(first) == text
    assert v.due_day(date(2027, 1, 1)) == date(2027, 5, 31) and v.due_day(date(2027, 10, 1)) == date(2028, 2, 29)
    assert v.quarter_problem("2027-5") and v.quarter_problem("")
