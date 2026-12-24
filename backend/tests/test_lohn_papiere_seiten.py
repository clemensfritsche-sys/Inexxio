"""►►► **Die Papiere des Lohns auf A4** (Lohn, Befunde D1 und D2). ◄◄◄

Bug-Formen: (D1) die Abrechnung der Quellensteuer zeigte am Rand abgeschnittene Spalten; (D2) eine zweite, leere Seite, darauf nur
der Fuss, «Seite 1 von 1» auf zwei Seiten, Feld F des Lohnausweises abgeschnitten. Gerechnet wird mit den Breiten der Schrift
(``a4_flow``); im Browser gemessen am 24.12.2026 (jedes Blatt genau 297 mm).
"""

import re
from datetime import date
from decimal import Decimal as D
from html import unescape

import pytest

from app.services import a4, a4_flow, payroll_docs as docs

SENDER = "Muster Fahrzeugbau GmbH, Werkstrasse 12, 9000 St. Gallen"
LONG = "Müller-Hohenstein, Maximilian Alexander"


def slip(more=0, lines=3):
    ded = [{"kind": k, "word": w, "note": "", "base": "13095.60", "rate": r, "amount": "694.05"}
           for k, w, r in (("ded_ahv", "AHV/IV/EO", "5.30"), ("ded_alv", "ALV", "1.10"), ("ded_nbu", "NBU", "1.25"),
                           ("ded_bvg", "Pensionskasse", ""), ("ded_qst", "Quellensteuer", "8.55"))]
    earn = [{"word": w, "note": n, "amount": "6700.00"} for w, n in (
        ("Monatslohn", ""), ("Kinderzulage", "Lea"), ("Ausbildungszulage", "Max"), ("13. Monatslohn", ""),
        ("Privatanteil Geschäftsfahrzeug", "0.9 % von 45'000.00"))] + [{"word": f"Bonus {i}", "note": "", "amount": "1.00"} for i in range(more)]
    return {"earnings": earn, "gross": "13310.60", "deductions": ded, "total_deductions": "1314.20", "net": "11996.40",
            "after_net": [{"word": "Spesen", "note": "Quittung 12.12.", "amount": "108.10"}], "payout": "11996.40",
            "cum": {"ahv": "83143.00", "alv": "83143.00", "alv_ceiling": "148200.00", "uvg": "83143.00", "allowance": "0"}, "qst": {
                "canton": "SG", "code": "B2Y", "rate": "8.55", "income": "13310.60"}}


HEAD = docs.Head(person=["Maximilian Müller", "Bahnhofstrasse 5", "9000 St. Gallen"], employer="Muster Fahrzeugbau GmbH", sender=SENDER,
                 ahv_nr="756.9217.0769.85", function="Fahrzeugschlosser und Schweisser", pensum="100 %, 42.5 h", since="01.01.2027",
                 iban="CH9300762011623852957")


def slip_paper(more=0):
    return docs.slip_html(slip(more), HEAD, month=date(2027, 12, 1), pay=date(2027, 12, 24))


def certificate(remarks=("In Ziffer 1 enthaltene Familienzulagen: CHF 2'580.",)):
    cert = {"year": 2027, "from": "2027-01-01", "to": "2027-12-31", "f": True, "remarks": list(remarks), "arts": {"7": "Unfalltaggeld UVG"},
            "shown": {"1": 85723, "7": 2948, "8": 88671, "9": 6360, "10.1": 3749, "11": 78562, "13.1.1": 108}}
    return docs.certificate_html(cert, docs.CertificateHead(
        person=HEAD.person, ahv_nr=HEAD.ahv_nr, born=date(1990, 6, 11), employer=["Muster Fahrzeugbau GmbH", "Werkstrasse 12", "9000 St. Gallen"],
        place="St. Gallen", day=date(2028, 1, 8), contact="Lea Muster", phone="+41 71 000 00 00", sender=SENDER))


def qst(people=1):
    rows = [docs.QstRow(100000195 + p, date(1992, 2, 28), LONG if p % 2 else "Meier, Lea", "100.0 / 100.0", "St. Gallen", "E 01.01.2027",
                        date(2027, m, 1), date(2027, m, 28), D("12050.00"), D("1250.00"), D("13300.00"), "B2Y", 2, "11.23", D("1493.60"))
            for p in range(people) for m in (1, 2, 3)]
    return docs.qst_html(canton="SG", label="2027-Q1", start=date(2027, 1, 1), end=date(2027, 3, 31), employer="Muster Fahrzeugbau GmbH",
                         sender=SENDER, debtor="CHE123456789", rows=rows, commission_pct=D(1))


def year_list(kind, people=1):
    span = {"from": "2027-01-01", "to": "2027-12-31", "ahv_nr": HEAD.ahv_nr, "born": "1990-06-11", "canton": "SG"}
    who = [{**span, "name": LONG if p % 2 else "Meier, Lea", **{k: "174793.00" for k in (
        "ahv_due", "allowance", "ahv_base", "alv_base", "fak_base", "uvg_due", "over", "bu", "nbu", "yearly", "employee", "employer")},
        "pensum": "100.0", "left_on": "2027-12-31"} for p in range(people)]
    control = [{"word": w, "amount": "18528.00", "kasse": "18528.05", "difference": "0.05"} for w in ("AHV/IV/EO", "Verwaltungskosten", "ALV", "FAK")]
    data = {"rows": who, "totals": {k: "1747930.00" for k in ("ahv_due", "allowance", "ahv_base", "alv_base", "fak_base")}, "year": 2028,
            "contributions": control, "control": control, "total": "25503.75", "kasse": "25503.70", "rounding": "Rundung. " * 30,
            "allowances": [{"name": LONG, "child": "Lea", "word": "Kinderzulage", "months": 12, "amount": "2580.00"}] * people,
            "akonto": [{"period": f"2027-{m:02}", "amount": "2000.00"} for m in range(1, 13)], "akonto_total": "24000.00", "balance": "1503.75",
            "uvg_due": "1747930.00", "over": "0.00", "bu": "1747930.00", "nbu": "1747930.00", "employee": "37488.00", "employer": "44178.00",
            "groups": {"female": {"uvg_due": "1.00", "bu": "1.00", "nbu": "1.00"}, "male": {"uvg_due": "1.00", "bu": "1.00", "nbu": "1.00"}},
            "expected": {"changed": True, "value": "850000.00"}}
    return docs.list_html(kind, data, year=2027, employer="Muster Fahrzeugbau GmbH", numbers=[("Abrechnungsnummer", "100.123")],
                          day=date(2028, 1, 8), sender=SENDER)


PAPERS = {"slip": slip_paper, "slip_long": lambda: slip_paper(18), "cert": certificate, "cert_long": lambda: certificate(["Lange Bemerkung. " * 12] * 5),
          "qst1": qst, "qst3": lambda: qst(3), "qst12": lambda: qst(12),
          **{f"{k}{n}": (lambda k=k, n=n: year_list(k, n)) for k in ("ahv", "suva", "pk") for n in (1, 10, 25)}}


def pages(html):
    return html.count('<section class="sheet')


def plain(html):
    return unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<style>.*?</style>", "", html, flags=re.S)))


@pytest.mark.parametrize("name", PAPERS)
def test_the_page_count_is_the_number_of_sheets(name):
    html = PAPERS[name]()
    n = pages(html)
    assert re.findall(r"Seite (\d+) von (\d+)", html) == [(str(i), str(n)) for i in range(1, n + 1)]
    for sheet in html.split('<section class="sheet')[1:]:
        assert "<tr" in sheet or "Auskunft" in sheet or "Zahlbar" in sheet or "Ablieferung" in sheet or "Rundung" in sheet, "leere Seite"
        assert not re.search(r"<tbody>\s*</tbody>", sheet), "Tabellenkopf ohne Zeile"


def test_everyday_papers_are_one_page():
    assert [pages(PAPERS[k]()) for k in ("slip", "cert", "qst1", "qst3", "suva1", "pk1", "pk10")] == [1] * 7
    assert pages(PAPERS["qst12"]()) > 1 and pages(PAPERS["ahv25"]()) > 1


def _tables(monkeypatch, name):
    seen = []
    real = a4_flow._table_parts
    monkeypatch.setattr(a4_flow, "_table_parts", lambda t, size, pad: seen.append((t, a4_flow._size(t, size))) or real(t, size, pad))
    PAPERS[name]()
    return seen


@pytest.mark.parametrize("name", PAPERS)
def test_no_column_is_cut_off(monkeypatch, name):
    """Jede Tabelle passt auf die Breite des Texts, in lesbarer Schrift, und jeder Betrag in seine Spalte. Gegenprobe unten."""
    for t, size in _tables(monkeypatch, name):
        room = a4_flow.widths(t, size)
        assert sum(room) + t.gap * (len(room) - 1) <= a4._TEXT_W + .1 and size >= 9, (name, size)
        for i, c in enumerate(t.cols):
            assert room[i] >= (6 * size if c.wrap else 0)


def test_a_table_too_wide_gets_a_smaller_type_never_a_cut():
    wide = a4_flow.Table([a4_flow.Col(f"Spalte {i}", True) for i in range(9)] + [a4_flow.Col("Name", wrap=True)],
                         [a4_flow.Row(["1'234'567.00"] * 9 + ["Meier"])])
    assert sum(a4_flow.widths(wide, 13)) > a4._TEXT_W or a4_flow.widths(wide, 13)[-1] < 13 * 7.5     # zu breit in 13 px
    size = a4_flow._size(wide, 13)
    assert size < 13 and a4_flow.widths(wide, size)[-1] >= 7.5 * size


def test_the_withholding_report_shows_every_column():
    text = plain(qst())
    for want in ("Pers.-Nr.", "geboren", "Name, Vorname", "BG %", "GBG %", "Gemeinde", "Mutation", "Zahltags-", "Brutto-", "Zulagen,", "Satz-",
                 "Tarif", "Kinder", "Satz %", "Quellen-", "100000195", "28.02.1992", "E 01.01.2027", "B2Y", "11.23", "1'493.60"):
        assert want in text, want


def test_field_f_is_never_cut():
    """Bug-Form: «☐ Unentgeltliche Beförderung zwischen Woh…» – die Fakten stehen in einer Zeile und das Blatt schneidet ab."""
    assert "F ☒ Unentgeltliche Beförderung zwischen Wohn- und Arbeitsort" in plain(certificate())
    room = a4._fact_room(a4.Doc(word="", number="", to=[], facts=[("Funktion", "")]))
    for text in ("Unentgeltliche Beförderung zwischen Wohn- und Arbeitsort", "01.01.2027 – 31.12.2027"):
        fits = a4._width(text, 12.5, 400) <= room
        assert ('class="fact num"' in a4._fact("F", text, room)) is fits
    assert not fits or a4._width("Unentgeltliche Beförderung zwischen Wohn- und Arbeitsort", 12.5, 400) > room


def test_a_heading_never_stands_alone_at_the_bottom():
    """Bug-Form: «Abgleich mit dem Akonto» unten auf Seite 1, die Tabelle auf Seite 2."""
    for name in PAPERS:
        for sheet in PAPERS[name]().split('<section class="sheet')[1:]:
            body = sheet[:sheet.index('<div class="foot">')]
            tail = re.findall(r"font-weight:(\d+);color:var\([-\w]+\)\">[^<]*</div>(</div>)?$", body)
            assert not tail or tail[-1][0] != "600", (name, body[-120:])


def test_the_long_word_leaves_room_for_the_logo():
    """«AHV-Lohnbescheinigung» schob das Logo über den Rand; «Auftragsbestätigung» bleibt gross."""
    size = int(re.search(r"--size:(\d+)px", a4._head("AHV-Lohnbescheinigung", "")).group(1))
    assert size <= 45 and f"--size:{a4.WORD_PX}px" in a4._head("Auftragsbestätigung", "")


def test_a_hyphen_is_a_break_in_a_narrow_column():
    """Bug-Form: der Browser bricht «Müller-|Hohenstein,» nach dem Bindestrich, gerechnet war eine Zeile weniger – das Blatt wuchs über A4."""
    name = "Anna Müller-Hohenstein"
    room = a4._width("Anna Müller-", 10, 400) + 1
    assert a4_flow._rows(name, 10, 400, room) == 2 and a4_flow._rows("Hohenstein-Meier-Wetter", 10, 400, room) >= 2


def test_a_deduction_that_comes_back_has_no_double_minus():
    """Der Nachlauf gibt Abzüge zurück (Betrag unter 0). Bug-Form: «−−172.15»."""
    assert docs.deducted("172.15") == "−172.15"
    assert docs.deducted("-172.15") == "172.15"
    assert docs.deducted("0.00") == "0.00"
