"""►►► **Der Zahlteil sieht aus wie überall in der Schweiz** – die Gestaltung der Implementation
Guidelines QR-Rechnung (SIX, Kapitel «Gestaltung») und des Style Guide. ◄◄◄

Geprüft wird das Papier, wie es gerendert wird: die Wörter des Standards, die Masse und Schriften
(210 × 105 mm, 62 mm Empfangsschein, Code 46 mm, Titel 11 pt, Überschriften 8 · 6 pt, Werte
10 · 8 pt, nur Arial/Helvetica/Liberation Sans), Betrag «1 234.50», gruppierte IBAN und Referenz,
das leere Feld ohne Zahlenden, und dass der Zahlteil nie geteilt wird.

Bug-Formen: eine eigene Überschrift («Konto», «Zahler»), die Schrift des Hauses im Zahlteil, die
Ruhezone im Code (er wird kleiner als 46 mm), ein Zahlteil, der bei einer langen Rechnung über
den Seitenrand läuft."""
import re
from decimal import Decimal

import segno

from app.schemas.money import ServiceIn
from app.services import a4, documents, invoices, qrbill
from app.services import money as beleg
from tests.test_geld import db, line, make_order, staff  # noqa: F401 – Fixtures

PAY = "100000886"
IBAN = "CH9300762011623852957"
CRED = {"name": "INEXXIO GmbH", "street": "Waldweg", "street_nr": "1", "zip": "9546",
        "city": "Wängi", "country": "CH"}


def _slip(debtor: list[str]) -> a4.Payslip:
    ref = qrbill.reference(PAY)
    code = qrbill.svg(qrbill.payload(iban=IBAN, creditor=CRED, amount=Decimal("1234.5"),
                                     currency="CHF", debtor=None, number=PAY))
    return a4.Payslip(iban="CH93 0076 2011 6238 5295 7", creditor=["INEXXIO GmbH", "Waldweg 1",
                      "9546 Wängi"], debtor=debtor, reference=ref, currency="CHF",
                      amount="1 234.50", info=f"Rechnung {PAY}", qr_svg=code)


def _doc(n: int, debtor: list[str]) -> str:
    lines = [a4.Line(qty="1", name=f"Position {i}", price="1.00", amount="1.00") for i in range(n)]
    return a4.render(a4.Doc(word="Rechnung", number=PAY, day="19.12.2026", to=["Muster AG"],
                            facts=[("Auftrag", "100000880")], lines=lines, sums=[("Netto", "1.00")],
                            total="1 234.50", payslip=_slip(debtor), sender="INEXXIO GmbH"))


def _rule(html: str, selector: str) -> str:
    style = "".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S))
    return re.search(r"(?:^|[}\n])" + re.escape(selector) + r"([^}]*)\}", style).group(1)


def test_the_slip_speaks_the_words_of_the_standard():
    html = _doc(2, ["Max Muster", "Bahnhofstrasse 5", "8001 Zürich"])
    slip = html.split('<div class="slip">', 1)[1]
    for word in ("Empfangsschein", "Zahlteil", "Konto / Zahlbar an", "Referenz",
                 "Zusätzliche Informationen", "Währung", "Betrag", "Annahmestelle",
                 "Vor der Einzahlung abzutrennen"):
        assert f">{word}<" in slip, word
    assert slip.count(">Zahlbar durch<") == 2 and "(Name/Adresse)" not in slip
    # Der Empfangsschein trägt keine zusätzlichen Informationen.
    receipt = slip.split('<div class="rc">', 1)[1].split('<div class="pp">', 1)[0]
    assert "Zusätzliche Informationen" not in receipt and ">1 234.50<" in receipt


def test_without_payer_the_slip_leaves_the_field_with_corner_marks():
    slip = _doc(2, []).split('<div class="slip">', 1)[1]
    assert slip.count(">Zahlbar durch (Name/Adresse)<") == 2
    assert "width:52mm;height:20mm" in slip and "width:65mm;height:25mm" in slip


def test_the_slip_has_the_measures_and_fonts_of_the_standard():
    html = _doc(2, [])
    assert "height:105mm" in _rule(html, ".slip{")
    assert "left:62mm" in _rule(html, ".slip .vl{")
    assert "width:46mm;height:46mm" in _rule(html, ".slip .qr svg{")
    assert "font-size:11pt;font-weight:700" in _rule(html, ".slip .t{")
    assert "font-size:6pt;font-weight:700" in _rule(html, ".slip .rc .k{")
    assert "font-size:8pt" in _rule(html, ".slip .rc .v{")
    assert "font-size:8pt;font-weight:700" in _rule(html, ".slip .pp .k,.slip .pi .k{")
    assert "font-size:10pt" in _rule(html, ".slip .pp .v,.slip .pi .v{")
    fonts = re.search(r"font-family:([^;]*)", _rule(html, ".slip{")).group(1)
    assert [f.strip(" '") for f in fonts.split(",")] == ["Arial", "Helvetica", "Liberation Sans",
                                                          "sans-serif"]
    assert "italic" not in _rule(html, ".slip{")


def test_the_code_fills_46_mm_and_carries_the_cross_of_7_mm():
    text = qrbill.payload(iban=IBAN, creditor=CRED, amount=Decimal("10"), currency="CHF",
                          debtor=None, number=PAY)
    n = segno.make(text, error="m", boost_error=False).symbol_size(border=0)[0]
    svg = qrbill.svg(text)
    assert f'viewBox="0 0 {n} {n}"' in svg            # keine Ruhezone im Code: der Rand ist sie
    white = re.findall(r'<rect x="[\d.]+" y="[\d.]+" width="([\d.]+)"', svg)[0]
    assert abs(float(white) - n * 7 / 46) < 0.01


def test_a_long_invoice_puts_the_whole_slip_on_its_own_page():
    short, long = _doc(2, []), _doc(14, [])
    assert len(re.findall(r'<section class="sheet', short)) == 1
    sheets = re.findall(r'<section class="sheet[^"]*">(.*?)</section>', long, re.S)
    assert len(sheets) == 2 and 'class="slip"' not in sheets[0]
    assert sheets[1].count('class="slip"') == 1 and "Seite 2 von 2" in sheets[1]


def test_an_invoice_shows_amount_iban_and_reference_grouped(db, staff):  # noqa: F811
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line(quantity="1", price="1234.50"))
    _, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    html = documents.raw_of(db, doc).decode()
    slip = html.split('<div class="slip">', 1)[1]
    amount = re.search(r'>Betrag</div><div class="v">([^<]*)<', slip).group(1)
    assert re.fullmatch(r"\d{1,3}( \d{3})*\.\d{2}", amount), amount
    ref = re.search(r'>Referenz</div><div class="v">([^<]*)<', slip).group(1)
    assert ref.startswith("RF") and all(len(g) == 4 for g in ref.split()[:-1]), ref
    iban = re.search(r'>Konto / Zahlbar an</div><div class="v">([^<]*)<', slip).group(1)
    assert all(len(g) == 4 for g in iban.split()[:-1]), iban


def test_a_qr_iban_gets_no_slip_because_the_code_carries_a_creditor_reference():
    """Prüfung E5b-1: die Nutzlast trägt immer ``SCOR`` (RF…); eine QR-IBAN (IID 30000–31999) verlangt nach SIX die
    QR-Referenz – der Code wäre ungültig (und aus dem Ausland, SEPA in EUR, nähme sie nichts an). Darum kein
    Zahlteil, mit Satz; die gewöhnliche IBAN geht in CHF und EUR."""
    plain = dict(iban="CH9300762011623852957", amount=Decimal("10"), creditor=CRED)
    assert qrbill.problem(currency="CHF", **plain) is None
    assert qrbill.problem(currency="EUR", **plain) is None
    why = qrbill.problem(currency="EUR", **{**plain, "iban": "CH44 3199 9123 0008 8901 2"})
    assert why and "QR-IBAN" in why


# ─── Zeichen und Längen im Code (SIX IG QR-Rechnung 2.4, Kapitel 4.1.1) ─────────────────────────────

def _payload(debtor=None, **creditor):
    return qrbill.payload(iban=IBAN, creditor=CRED | creditor, amount=Decimal("10"), currency="CHF", debtor=debtor,
                          number=PAY, message="Rechnung – «A»").split("\n")


def test_typed_marks_become_those_of_the_keyboard():
    """Word und Handy setzen ’ und – von selbst: in dieser Form lehnt die Bank den ganzen Code ab."""
    who = {"name": "Müller’s „Hof“ – Süd", "street": "Rue de l’Étang", "street_nr": "1", "zip": "1000", "city": "Lausanne", "country": "CH"}
    lines = _payload(who)
    assert lines[21:23] == ["Müller's \"Hof\" - Süd", "Rue de l'Étang"] and "Rechnung - «A»" in lines
    assert all(0x20 <= ord(c) <= 0x17F and not 0x7F <= ord(c) <= 0x9F for ln in lines for c in ln)
    assert qrbill.payer(who)


def test_a_payer_that_does_not_fit_stays_empty_a_payee_is_named():
    base = {"name": "Muster", "street": "Weg", "street_nr": "1", "zip": "1000", "city": "Lausanne", "country": "CH"}
    for bad in ({"name": "Иван"}, {"name": "x" * 71}, {"city": "y" * 36}):
        assert not qrbill.payer(base | bad)
        assert _payload(base | bad)[20:27] == [""] * 7 and len(_payload(base | bad)) == len(_payload(base))
    ask = dict(iban=IBAN, currency="CHF", amount=Decimal("10"))
    assert qrbill.problem(creditor=CRED, **ask) is None
    assert "Иван" in qrbill.problem(creditor=CRED | {"name": "Иван"}, **ask)
    assert "höchstens 70" in qrbill.problem(creditor=CRED | {"name": "x" * 71}, **ask)
