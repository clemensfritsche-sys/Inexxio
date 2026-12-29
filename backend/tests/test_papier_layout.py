"""**Ein Layout für jedes Papier** (Inhaber 07.12.2026): Beleg, Rechtstext und verfasstes Papier
kommen aus derselben Vorlage (``services/a4``) – jede Seite trägt denselben Kopf (Wort, Logo,
«Nr. | Datum» bzw. «Gültig ab …») und dieselbe Fusszeile mit «Seite x von n».

Bug-Form: eine Papierart baut ihren Kopf selbst oder lässt ihn auf Folgeseiten weg – dann sieht
ein Papier anders aus als die übrigen."""
import re

from app.services import a4, legal

SENDER = ["INEXXIO GmbH", "Waldweg 1", "9546 Wängi", "CHE-123.456.788 MWST"]


def _agb():
    day, raw = legal.template(legal.AGB)
    return legal.parse(legal.AGB, day, legal.fill(raw, {
        "firma": "INEXXIO GmbH", "strasse": "Waldweg 1", "ort": "9546 Wängi",
        "uid": "CHE-123.456.788"}))


def _papers() -> dict[str, str]:
    agb = _agb()
    line = a4.Line(qty="1", name="Heukran", sub="Art. 100000159", price="10.00", amount="10.00")
    bill = a4.render(a4.Doc(word="Auftragsbestätigung", day="07.12.2026", number="100000167-1",
                            to=["Muster AG"], facts=[("Bestellt", "07.12.2026")], lines=[line],
                            sums=[("Netto", "10.00")], total="10.00", terms=[],
                            sender=SENDER, agb=a4.Agb(day="01.01.2026", url="https://x.test/agb")))
    rules = a4.standalone(agb, sender=SENDER)
    paper = a4.written(a4.Writing(word="Vertrag", title="Arbeitsvertrag", day="07.12.2026",
                                  intro=["Zwischen A und B."], sections=[]),
                       sender=SENDER, signers=[])
    return {"Beleg": bill, "Rechtstext": rules, "verfasstes Papier": paper}


def test_every_page_of_every_paper_wears_the_same_head_and_foot():
    for name, html in _papers().items():
        sheets = re.findall(r'<section class="sheet[^"]*">(.*?)</section>', html, re.S)
        assert sheets, name
        for i, sheet in enumerate(sheets, 1):
            assert sheet.count('class="top"') == 1 and 'class="logo"' in sheet, (name, i)
            assert sheet.count('class="meta num"') == 1, (name, i)
            assert f"Seite {i} von {len(sheets)}" in sheet, (name, i)


def test_the_word_has_one_size_for_every_voucher_paper():
    for word in ("Offerte", "Auftragsbestätigung", "Zahlungserinnerung", "Proforma-Rechnung"):
        assert f"--size:{a4.WORD_PX}px" in a4._head(word, ""), word
    assert f"--size:{a4.WORD_PX}px" not in a4._head("Geheimhaltungsvereinbarung", "")


def test_no_paper_writes_in_capitals():
    """Inhaber 14.12.2026: die Etiketten («Monat», «AHV-Nr.», «Bestellt» …) stehen wie der
    Unterschriftsblock in gewöhnlicher Schrift – klein und grau, nie in Grossbuchstaben.
    Bug-Form: eine Regel der Vorlage setzt ``text-transform:uppercase`` oder Sperrung."""
    for name, html in _papers().items():
        style = "".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S))
        assert "uppercase" not in style, name
        lbl = style.split(".lbl{", 1)[1].split("}", 1)[0]
        assert "letter-spacing" not in lbl, name


def test_the_price_columns_say_what_they_mean():
    """Inhaber 29.12.2026: «Preis EUR» und «Betrag EUR» verstand niemand – die Köpfe heissen «Einzelpreis» und «Gesamtpreis»,
    die Währung steht beim Total. Eigene Köpfe (Proforma) tragen die Währung weiter."""
    def heads(**kw):
        html = a4.render(a4.Doc(word="Offerte", number="1", to=["Muster AG"], facts=[], currency="EUR", total="4'625.00",
                                lines=[a4.Line(qty="25 m", name="Laufschiene", price="185.00", amount="4'625.00")], **kw))
        return re.findall(r'<th class="lbl r">([^<]*)</th>', html), html
    own, html = heads()
    assert own == ["Einzelpreis", "Gesamtpreis"] and "Total EUR" in html
    assert heads(columns=("Wert je Einheit", "Wert"))[0] == ["Wert je Einheit EUR", "Wert EUR"]
