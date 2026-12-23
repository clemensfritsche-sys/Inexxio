"""►►► **Jede Datei, aus der sich Text holen lässt, wird gelesen – und keine legt den Dienst lahm.** ◄◄◄

Auslöser (23.12.2026): eine Excel-Datei blieb als Vorschlag hängen, weil die KI sie nicht lesen konnte."""

import io
import zipfile

import pytest

from app.domain import file_text as ft
from app.services import ai, documents
from tests.test_pdf import _pdf

X = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
R = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'


def _zip(**parts) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in parts.items():
            z.writestr(name, body)
    return buf.getvalue()


def _xlsx(sheet: str, **more) -> bytes:
    return _zip(**{
        "xl/workbook.xml": f'<workbook {X} {R}><sheets><sheet name="Löhne" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<Relationships><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/sharedStrings.xml": f"<sst {X}><si><t>Eintritt</t></si><si><r><t>Kran</t></r><r><t>haken</t></r></si></sst>",
        "xl/styles.xml": f'<styleSheet {X}><numFmts><numFmt numFmtId="170" formatCode="[$-807]dd/mm/yyyy"/>'
                         '<numFmt numFmtId="171" formatCode="0.00 &quot;Tage&quot;"/></numFmts><cellXfs><xf numFmtId="0"/>'
                         '<xf numFmtId="170"/><xf numFmtId="171"/></cellXfs></styleSheet>',
        "xl/worksheets/sheet1.xml": f"<worksheet {X}><sheetData>{sheet}</sheetData></worksheet>", **more})


SHEET = ('<row><c t="s"><v>0</v></c><c s="1"><v>46388</v></c><c s="2"><v>3</v></c></row>'
         '<row><c t="s"><v>1</v></c><c><v>0.30000000000000004</v></c><c t="b"><v>1</v></c>'
         '<c t="inlineStr"><is><t>direkt</t></is></c></row>')


def test_excel_says_words_numbers_and_real_dates():
    """Bug-Form: ein Datum stand als «46388» da, «3 Tage» als 3. Januar 1900."""
    raw = _xlsx(SHEET)
    assert ft.kind(raw) == ft.XLSX
    assert ft.read(raw, ft.XLSX) == "[Blatt «Löhne»]\nEintritt | 01.01.2027 | 3\nKranhaken | 0.3 | Ja | direkt"


def test_word_keeps_letterhead_and_table_apart():
    """Bug-Form: der Text vor einer Tabelle rutschte in ihre erste Zelle; der Briefkopf mit dem Absender fehlte."""
    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    p = "<w:p><w:r><w:t>{}</w:t></w:r></w:p>".format
    cell = lambda t: f"<w:tc>{p(t)}</w:tc>"  # noqa: E731
    raw = _zip(**{"word/header1.xml": f"<w:hdr {w}>{p('Muster AG')}</w:hdr>", "word/document.xml":
               f"<w:document {w}><w:body>{p('Offerte')}<w:tbl><w:tr>{cell('Kran')}{cell('140.00')}</w:tr></w:tbl>"
               f"{p('Danke')}</w:body></w:document>"})
    assert ft.kind(raw) == ft.DOCX
    assert ft.read(raw, ft.DOCX).split("\n") == ["Muster AG", "", "Offerte", "Kran | 140.00", "Danke"]


def test_slides_and_libreoffice():
    a = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
    slide = lambda t: f"<s {a}><a:p><a:r><a:t>{t}</a:t></a:r></a:p></s>"  # noqa: E731
    raw = _zip(**{"ppt/presentation.xml": "<p/>", "ppt/slides/slide10.xml": slide("Zehn"), "ppt/slides/slide2.xml": slide("Zwei")})
    said = ft.read(raw, ft.kind(raw))
    assert said.index("Zwei") < said.index("Zehn")
    o = ('xmlns:t="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
         'xmlns:b="urn:oasis:names:tc:opendocument:xmlns:table:1.0"')
    odt = _zip(mimetype=ft.ODF + "text", **{"content.xml":
               f"<d {o}><t:p>Guten <t:span>Tag</t:span></t:p><b:table><b:table-row><b:table-cell><t:p>1</t:p></b:table-cell>"
               "<b:table-cell><t:p>2</t:p></b:table-cell></b:table-row></b:table></d>"})
    assert ft.read(odt, ft.kind(odt)) == "Guten Tag\n1 | 2"


def test_mail_drawing_zip_and_windows_text():
    mail = (b"From: a@example.test\r\nSubject: =?utf-8?q?Kr=C3=A4ne?=\r\nMIME-Version: 1.0\r\n"
            b"Content-Type: text/html; charset=utf-8\r\n\r\n<style>x</style><p>Hallo</p>")
    said = ft.read(mail, ft.EML)
    assert "Betreff: Kräne" in said and said.endswith("Hallo") and "style" not in said
    dxf = b"0\r\nSECTION\r\n2\r\nENTITIES\r\n0\r\nMTEXT\r\n1\r\nS355\\PBlech 8\r\n0\r\nDIMENSION\r\n1\r\n\r\n42\r\n120.0\r\n0\r\nENDSEC\r\n0\r\nEOF\r\n"
    assert ft.kind(dxf) == ft.DXF
    assert ft.read(dxf, ft.DXF).split("\n") == ["Zeichnung (DXF).", "S355", "Blech 8", "Mass: 120"]
    assert ft.read(_zip(**{"plan.pdf": "x"}), ft.ZIP) == "ZIP mit 1 Dateien:\nplan.pdf"
    assert ft.read("Bügel;12\nHaken;3".encode("cp1252"), "text/csv") == "Bügel;12\nHaken;3"


def test_a_step_assembly_brings_its_parts_list():
    step = ("ISO-10303-21;\nDATA;\n" + "".join(
        f"#{n}=PRODUCT('{name}','{name}','',(#9));\n#{n + 1}=PRODUCT_DEFINITION_FORMATION('','',#{n});\n"
        f"#{n + 2}=PRODUCT_DEFINITION('design','',#{n + 1},#9);\n" for n, name in ((10, "Gestell"), (20, "Rohr")))
        + "".join(f"#{n}=NEXT_ASSEMBLY_USAGE_OCCURRENCE('{n}','','',#12,#22,$);\n" for n in (30, 31, 32, 33))
        + "ENDSEC;\nEND-ISO-10303-21;").encode()
    assert "Stückliste: 4 × Rohr in Gestell" in ft.read(step, ft.kind(step))


@pytest.mark.parametrize("raw,mime", [
    (b"PK\x03\x04kaputt", ft.XLSX), (_zip(**{"xl/workbook.xml": "<a"}), ft.XLSX), (b"", ft.DOCX),
    (_zip(**{"word/document.xml": '<!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>'}), ft.DOCX),
    (b"\xd0\xcf\x11\xe0alt", "application/msword"), (b"\x00\x01", "video/mp4"), (b"ftyp", ft.HEIC)])
def test_what_cannot_be_read_is_none_never_an_error(raw, mime):
    assert ft.read(raw, mime) is None


def test_a_bomb_stops_early():
    """Bug-Form: ein kleines ZIP packt sich zu Gigabytes aus."""
    row = '<row><c t="inlineStr"><is><t>' + "x" * 1000 + "</t></is></c></row>"
    said = ft.read(_xlsx(row * 30_000), ft.XLSX)
    assert len(said) == ft.MAX_CHARS + len(ft.CUT) and said.endswith(ft.CUT)


def test_the_kind_comes_from_the_content_not_from_the_sender():
    """Bug-Form: über MCP kam Excel als «unbekannt» an und blieb es."""
    assert documents.sniff(_xlsx(SHEET), "application/octet-stream") == ft.XLSX
    assert documents.sniff(_zip(a="x"), "model/3mf") == "model/3mf"
    assert documents.sniff(b"\x00\x00\x00\x18ftypheic", "application/octet-stream") == ft.HEIC


def test_the_ai_gets_what_it_can_read_and_a_reason_for_the_rest():
    """Bug-Form: ein PDF mit Passwort oder ein HEIC ging roh an den Anbieter – er wies ab, und mit ihm jede weitere
    Antwort im Gespräch."""
    assert ai.unreadable(_pdf(1), "application/pdf") == ""
    assert "Passwort" in ai.unreadable(b"%PDF-1.4 kaputt", "application/pdf")
    assert "HEIC" in ai.unreadable(b"x", ft.HEIC) and ai.content_of(b"x", ft.HEIC) is None
    assert ai.unreadable(b"\x00", "video/mp4") and not ai.unreadable(_xlsx(SHEET), ft.XLSX)
    assert "Kranhaken" in ai.content_of(_xlsx(SHEET), ft.XLSX)["text"]
