"""►►► **Die Datei für die ESTV** (Buchhaltung 1b, B-a) – gegen das amtliche Schema und nachgerechnet wie im Portal. ◄◄◄"""

import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP
from decimal import Decimal as D

import pytest

from app.domain import vat_file as vf
from app.domain import vat_return as vr
from app.domain.errors import Conflict
from tests.ech0217 import HERE, problems
from tests.test_mwst_abrechnung import firm

Q1 = date(2027, 1, 1)
NS = "{http://www.ech.ch/xmlns/eCH-0217/2}"
HEAD = vf.Head("CHE-123.456.788 MWST", "Muster & Söhne GmbH", Q1, False, "MWST-2027-Q1-100000123-1",
               datetime(2027, 4, 20, 10, 5, 7, tzinfo=timezone.utc))


def full() -> vr.Return:
    """Jede Ziffer einmal – mit Rappen, die je Satz nicht aufgehen."""
    def i(box, net="0", tax="0", rate="0"):
        return vr.Item(box, Q1, D(net), D(tax), D(rate))
    return vr.result([
        i("200", "53210.37"), i("220", "8000.00"), i("221", "1200.00"), i("235", "310.10"),
        i("303", "40000.17", "3240.01", "8.10"), i("313", "3700.10", "96.20", "2.60"),
        i("383", "2200.33", "178.23", "8.10"), i("400", tax="1310.45"), i("405", tax="378.20"), i("410", tax="81.00"),
        i("415", tax="12.30"), i("420", tax="4.05"), i("910", "250.00")])


def read(raw: bytes) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for el in ET.fromstring(raw).iter():
        if not len(el):
            out.setdefault(el.tag.split("}")[1], []).append(el.text)
    return out


def recomputed(raw: bytes) -> tuple[D, D, D]:
    """Was das Portal nachrechnet (Spezifikation Ziff. 6.2.3 · 6.3 · 6.4): Betrag, steuerbarer Umsatz, Summe je Satz."""
    root = ET.fromstring(raw)

    def val(name):
        el = root.find(f".//{NS}{name}")
        return D(el.text) if el is not None else D(0)

    def rows(name):
        return [(D(e.find(f"{NS}taxRate").text), D(e.find(f"{NS}turnover").text)) for e in root.iter(f"{NS}{name}")]
    owed = sum((r * t / 100 for r, t in rows("suppliesPerTaxRate") + rows("acquisitionTax")), D(0))
    pay = (owed - val("inputTaxMaterialAndServices") - val("inputTaxInvestments") - val("subsequentInputTaxDeduction")
           + val("inputTaxCorrections") + val("inputTaxReductions"))
    taxable = (val("totalConsideration") - val("suppliesToForeignCountries") - val("suppliesAbroad")
               - val("reductionOfConsideration"))
    return pay.quantize(D("0.01"), ROUND_HALF_UP), taxable, sum((t for _, t in rows("suppliesPerTaxRate")), D(0))


def test_the_official_example_passes_and_every_break_is_found():
    """Der Prüfer selbst: das Beispiel von eCH besteht, jede kaputte Form fällt auf."""
    good = (HERE / "beispiel_effektiv.xml").read_bytes()
    assert problems(good) == []
    for old, new in ((b"CHE123456789", b"CHE-123.456.789"), (b">1.12<", b">1.123<"), (b"2001-12-17T", b"17.12.2001T"),
                     (b"<eCH-0217:payableTax>1.12</eCH-0217:payableTax>", b""), (b"typeOfSubmission>1<", b"typeOfSubmission>4<"),
                     (b"eCH-0217:opted>", b"eCH-0217:optiert>")):
        assert old in good and problems(good.replace(old, new)), old


def test_the_file_with_every_box_passes_the_schema_and_adds_up():
    got = full()
    raw = vf.build(got, HEAD)
    assert problems(raw) == []
    pay, taxable, per_rate = recomputed(raw)
    assert (pay, taxable) == (got.payable, per_rate)
    el = read(raw)
    assert (el["uid"], el["organisationName"]) == (["CHE123456788"], ["Muster & Söhne GmbH"])
    assert (el["reportingPeriodFrom"], el["reportingPeriodTill"]) == (["2027-01-01"], ["2027-03-31"])
    assert (el["typeOfSubmission"], el["formOfReporting"], el["grossOrNet"]) == (["1"], ["1"], ["1"])
    assert (el["generationTime"], el["donations"]) == (["2027-04-20T10:05:07Z"], ["250.00"])
    assert not raw.startswith(b"\xef\xbb\xbf")


def test_ba_the_example_firm_as_in_the_soll():
    """Soll A (``docs/konzept/buchhaltung-start.md`` §5): dieselben Zahlen in der Datei."""
    raw = vf.build(firm(), HEAD)
    el = read(raw)
    assert problems(raw) == [] and recomputed(raw)[0] == D("252.92")
    assert {k: el[k] for k in ("totalConsideration", "suppliesToForeignCountries", "reductionOfConsideration",
                               "inputTaxMaterialAndServices", "inputTaxInvestments", "subsequentInputTaxDeduction",
                               "payableTax")} == {
        "totalConsideration": ["24962.53"], "suppliesToForeignCountries": ["5000.00"], "reductionOfConsideration": ["200.00"],
        "inputTaxMaterialAndServices": ["286.74"], "inputTaxInvestments": ["996.30"],
        "subsequentInputTaxDeduction": ["81.00"], "payableTax": ["252.92"]}


def test_an_empty_quarter_and_a_credit_pass_too():
    empty = vf.build(vr.result([]), HEAD)
    assert problems(empty) == [] and read(empty)["payableTax"] == ["0.00"] and "turnover" not in read(empty)
    back = vf.build(vr.result([vr.Item("400", Q1, tax=D("81.00"))]), HEAD)
    assert problems(back) == [] and read(back)["payableTax"] == ["-81.00"]


def test_a_correction_carries_everything_again():
    """Ziff. 3.1: sie ersetzt die Ersteinreichung – alle Zahlen, nie eine Differenz."""
    first = read(vf.build(full(), HEAD))
    again = read(vf.build(full(), vf.Head(HEAD.uid, HEAD.name, Q1, True, HEAD.reference, HEAD.created)))
    assert again.pop("typeOfSubmission") == ["2"] and first.pop("typeOfSubmission") == ["1"]
    assert again == first


@pytest.mark.parametrize("number, said", [(None, "fehlt"), ("DE123456789", "keine Schweizer"), ("CHE-123.456.789", "CHE-123.456.789")])
def test_a_wrong_number_never_reaches_the_file(number, said):
    with pytest.raises(Conflict, match=said):
        vf.build(full(), vf.Head(number or "", "Muster GmbH", Q1, False, "x", HEAD.created))


def test_a_box_without_a_place_halts():
    got = full()
    got.lines["280"] = vr.Line("280", D(1), D(0), D(0))
    with pytest.raises(Conflict, match="280"):
        vf.build(got, HEAD)
