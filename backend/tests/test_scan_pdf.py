"""►►► **Fotografierte Seiten als EIN PDF** (``services/scan_pdf``): das Bild bleibt, die Seite ist A4, dieselben
Seiten sind dieselbe Datei. ◄◄◄"""

import io

import pytest
from PIL import Image
from pypdf import PdfReader

from app.domain.errors import Invalid
from app.services import attachments, documents, pdf, scan_pdf


def _jpeg(size=(1240, 1754), color=(200, 40, 40), mode="RGB", **kw) -> bytes:
    buf = io.BytesIO()
    Image.new(mode, size, color).save(buf, "JPEG", **kw)
    return buf.getvalue()


def _box(raw: bytes, n: int = 0) -> tuple[int, int]:
    box = PdfReader(io.BytesIO(raw)).pages[n].mediabox
    return round(box.width), round(box.height)


def test_a_photo_stays_byte_for_byte_and_the_same_pages_are_the_same_file():
    """Bug-Form: jedes Bild wurde ein zweites Mal komprimiert, und das Datum im PDF machte aus demselben Scan ein
    anderes Dokument."""
    a, b = _jpeg(), _jpeg(color=(10, 90, 10))
    made = scan_pdf.build([a, b])
    assert a in made and b in made
    assert made == scan_pdf.build([a, b]) != scan_pdf.build([b, a])
    assert pdf.pages(made) == 2


def test_the_page_is_a4_and_a_receipt_keeps_its_shape():
    made = scan_pdf.build([_jpeg(), _jpeg((1754, 1240)), _jpeg((1900, 2650)), _jpeg((600, 1800)), _jpeg((1000, 1000))])
    assert [_box(made, n) for n in range(3)] == [(595, 842), (842, 595), (595, 842)]
    assert _box(made, 3) == (281, 842) and _box(made, 4) == (595, 595)


@pytest.mark.parametrize("raw", [
    _jpeg(mode="CMYK", color=(0, 200, 200, 20)), _jpeg(mode="L", color=90), _jpeg(progressive=True)])
def test_every_kind_of_jpeg_opens_and_shows_its_colour(raw):
    want = Image.open(io.BytesIO(raw)).convert("RGB").getpixel((5, 5))
    seen = Image.open(io.BytesIO(pdf.image(scan_pdf.build([raw, raw]), 2, 400))).getpixel((100, 100))
    assert all(abs(x - y) < 12 for x, y in zip(want, seen)), (want, seen)


def test_sixteen_bit_grey_is_not_a_white_page():
    buf = io.BytesIO()
    Image.new("I;16", (300, 400), 30000).save(buf, "PNG")
    seen = Image.open(io.BytesIO(pdf.image(scan_pdf.build([buf.getvalue()]), 1, 400))).getpixel((100, 100))
    assert all(abs(x - 117) < 5 for x in seen), seen


def test_a_turned_photo_is_turned():
    exif = Image.Exif()
    exif[0x0112] = 6
    made = scan_pdf.build([_jpeg((1754, 1240), exif=exif)])
    assert _box(made) == (595, 842)


def test_only_pictures_become_one_file():
    img = (_jpeg(), "image/jpeg", "1.jpg")
    assert documents.one_file([img]) == img
    assert documents.one_file([img, img])[1:] == ("application/pdf", "scan.pdf")
    with pytest.raises(Invalid) as no:
        documents.one_file([img, (b"%PDF-1.4", "application/pdf", "a.pdf")])
    assert no.value.field == "files"


def test_one_page_at_a_time_lies_open(monkeypatch):
    """Bug-Form: alle Seiten entpackt nebeneinander – zwanzig brauchten 500 MB."""
    alive, most, real = [], [], attachments.open_picture

    class Watched:
        def __init__(self, img):
            self.img = img
            alive.append(1)
            most.append(len(alive))

        def __getattr__(self, name):
            return getattr(self.img, name)

        def __del__(self):
            alive.pop()
    monkeypatch.setattr(attachments, "open_picture", lambda raw: Watched(real(raw)))
    scan_pdf.build([_jpeg((300, 400))] * 6)
    assert max(most) == 1
