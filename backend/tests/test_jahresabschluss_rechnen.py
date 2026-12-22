"""►►► **Das Zahlenbeispiel 2027 der Treuhänderin** – rein, Rappen für Rappen (Soll ``docs/history/2026-12-22-buchhaltung-4.md``). ◄◄◄"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.domain import accounts as ac
from app.domain import ledger as lg
from app.domain import year as dy

D = Decimal
DEBIT = {101: "27104", 102: "4650", 103: "200", 111: "21915", 131: "15000", 161: "52000", 171: "8000", 227: "1000", 408: "60",
         501: "48000", 502: "9000", 601: "72000", 602: "10800", 603: "1200", 701: "9600", 703: "4000", 704: "2400", 705: "1800",
         706: "2000", 707: "500", 801: "8000", 821: "400"}
CREDIT = {201: "8648", 202: "14000", 222: "3200", 223: "2400", 226: "1081", 242: "60000", 243: "10000", 301: "20000", 401: "180000",
          403: "300"}
SALDO = {**{a: D(v) for a, v in DEBIT.items()}, **{a: -D(v) for a, v in CREDIT.items()}}
FOREIGN = {ac.BANK_EUR: (D(5000), D(4650)), ac.CUSTOMERS: (D(6000), D(5700)), ac.SUPPLIERS: (D(-2300), D(-2162))}

ENTRIES = [
    dy.Entry(1, dy.STOCK, D(17250)), dy.Entry(2, dy.WIP, D(8700)),
    dy.Entry(3, dy.UNBILLED, D(9000), extra=D(6000)), dy.Entry(4, dy.AHEAD, D(400)),
    dy.Entry(5, dy.LATE, D(150), debit=701), dy.Entry(6, dy.LATE, D(1000), debit=501), dy.Entry(7, dy.LATE, D(2500), debit=706),
    dy.Entry(8, dy.LATE, D(100), debit=821), dy.Entry(9, dy.PREPAID, D(600), credit=704),
    dy.Entry(10, dy.HOLIDAY, D("1637.06")), dy.Entry(11, dy.SOCIAL, D(2650)), dy.Entry(12, dy.WARRANTY, D(1800)),
    dy.Entry(13, dy.RATE, D(0), extra=D("0.92")), dy.Entry(14, dy.DOUBTFUL, D(3000)), dy.Entry(15, dy.TAX, D("2868.37"))]


def booked(entries=ENTRIES, before=None):
    rows = dy.layer(2027, entries, before or dy.Before(SALDO, foreign=FOREIGN))
    saldo = dict(SALDO)
    for p in rows:
        if p.period.year == 2027:
            saldo[p.account] = saldo.get(p.account, D(0)) + p.chf
    return rows, saldo


def profit(saldo):
    return -sum(chf for a, chf in saldo.items() if ac.side_of(a) == ac.PROFIT)


def test_the_example_balances_before():
    assert sum(SALDO.values()) == 0 and profit(SALDO) == D("10540.00")


def test_every_entry_balances_and_the_income_statement_is_the_one_of_the_law():
    rows, saldo = booked()
    assert lg.unbalanced(rows) == {}
    assert dy.income_statement(saldo) == {
        "Nettoerlöse aus Lieferungen und Leistungen": D("185840"), "Bestandesänderungen angefangene Arbeiten": D("8700"),
        "Materialaufwand": D("-55750"), "Personalaufwand": D("-85887.06"), "Übriger betrieblicher Aufwand": D("-24150"),
        "Abschreibungen": D("-8000"), "Finanzaufwand": D("-684"), "Finanzertrag": D(0), "Betriebsfremder Aufwand und Ertrag": D(0),
        "Einmaliger und periodenfremder Aufwand und Ertrag": D(0), "Direkte Steuern": D("-2868.37")}
    assert profit(saldo) == D("17200.57")


def test_the_holidays_cost_wages_and_contributions():
    rows, _ = booked([dy.Entry(1, dy.HOLIDAY, D("1637.06"))])
    assert {p.account: p.chf for p in rows} == {231: D("-1637.06"), 601: D("1423.53"), 602: D("213.53")}


def test_the_balance_sheet():
    _, saldo = booked()
    b = dy.balance_sheet(saldo, profit(saldo), {242: D(12000)})
    assert b[dy.CURRENT]["Flüssige Mittel"] == 31904 and b[dy.CURRENT]["Forderungen aus Lieferungen und Leistungen"] == 18735
    assert b[dy.CURRENT]["Vorräte und angefangene Arbeiten"] == 25950 and b[dy.CURRENT]["Aktive Rechnungsabgrenzung"] == 3600
    assert sum(b[dy.CURRENT].values()) == 80189 and sum(b[dy.FIXED].values()) == 60000
    assert b[dy.SHORT]["Verbindlichkeiten aus Lieferungen und Leistungen"] == 16602
    assert b[dy.SHORT]["Übrige kurzfristige Verbindlichkeiten"] == D("20799.37")
    assert b[dy.SHORT]["Passive Rechnungsabgrenzung"] == D("5787.06") and sum(b[dy.SHORT].values()) == D("43188.43")
    assert sum(b[dy.LONG].values()) == 59800 and sum(b[dy.OWN].values()) == D("37200.57")
    assert sum(sum(b[p].values()) for p in (dy.CURRENT, dy.FIXED)) == sum(
        sum(b[p].values()) for p in (dy.SHORT, dy.LONG, dy.OWN)) == D("140189.00")


def test_what_goes_back_on_the_first_of_january():
    rows, saldo = booked()
    back = [p for p in rows if p.period == date(2028, 1, 1)]
    assert sum(p.chf for p in back if p.chf > 0) == D("13980.00")      # 14'026 ohne die 46, die sich auf 822 aufheben
    assert sum(p.chf for p in back if ac.side_of(p.account) == ac.PROFIT) == D("5266.00")
    after = saldo[231] + sum(p.chf for p in back if p.account == 231)
    assert after == D("-1637.06")
    assert saldo[141] + sum(p.chf for p in back if p.account == 141) == 0


def test_the_tax_is_a_share_of_the_profit_after_tax():
    assert dy.tax_of(D("20068.94"), D(0), "SG") == D("2868.37")
    assert dy.tax_of(D("20068.94"), D("20068.94"), "SG") == 0 and dy.tax_of(D(-5), D(0), "SG") == 0
    assert dy.tax_of(D(100), D(0), "ZH") is None


def test_the_reserve_and_the_loss_of_capital():
    _, saldo = booked()
    assert dy.reserve_of(D("17200.57"), saldo) == D("860.03")
    assert dy.reserve_of(D("17200.57"), {**saldo, 305: D(17000)}) == D("10.03")
    assert dy.reserve_of(D("17200.57"), {**saldo, 303: D("-9990")}) == D("10.00")
    assert dy.reserve_of(D(-1), saldo) == 0
    limit = dy.capital_limit({301: D(-20000)})
    assert D(20000) - D("10000.00") >= limit > D(20000) - D("10000.01")
    assert dy.capital_limit({301: D(-20000), 302: D(-50000), 303: D(-2000)}) == D(16000)


@pytest.mark.parametrize("account,chf,where", [
    (223, "500", (dy.CURRENT, "Übrige kurzfristige Forderungen")), (102, "-40", (dy.SHORT, "Kurzfristige verzinsliche Verbindlichkeiten")),
    (111, "-70", (dy.SHORT, "Übrige kurzfristige Verbindlichkeiten"))])
def test_an_account_on_the_wrong_side_moves_to_the_other(account, chf, where):
    b = dy.balance_sheet({account: D(chf)}, D(0), {})
    assert b[where[0]][where[1]] == abs(D(chf))


def test_the_second_year_books_only_the_difference():
    """Bug-Form: das Lager jedes Jahr ganz statt nur der Unterschied zum Vorjahr."""
    rows = dy.layer(2028, [dy.Entry(1, dy.STOCK, D(16000)), dy.Entry(2, dy.HOLIDAY, D(1000))],
                    dy.Before({131: D(17250), 601: D(100), 602: D(0)}, holiday=D("1637.06")))
    assert {(p.source, p.account): p.chf for p in rows} == {("y1", 131): D(-1250), ("y1", 501): D(1250), ("y2", 231): D("637.06"),
                                                            ("y2", 601): D("-637.06")}


def test_a_gain_on_the_rate_is_income():
    got = dy.income_statement({821: D(10), ac.RATES: D(-30)})
    assert (got["Finanzaufwand"], got["Finanzertrag"]) == (D(-10), D(30))
    got = dy.income_statement({821: D(10), ac.RATES: D(30)})
    assert (got["Finanzaufwand"], got["Finanzertrag"]) == (D(-40), D(0))
