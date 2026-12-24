"""►►► **Ein Bild braucht wenig Speicher und sieht aus wie vorher** (``services/attachments``). ◄◄◄"""

import io
import threading
import time

import pytest
from PIL import Image, ImageChops, ImageDraw

from app.domain.errors import Invalid, TooLarge, Unavailable
from app.services import attachments, documents


def _raw(img, form="PNG", **kw) -> bytes:
    buf = io.BytesIO()
    img.save(buf, form, **kw)
    return buf.getvalue()


def _stored(db, raw: bytes) -> Image.Image:
    return Image.open(io.BytesIO(attachments.bytes_of(attachments.store_image(db, raw, "x"))))


def _signature(mode: str = "RGBA") -> Image.Image:
    """Ein schwarzer Zug auf durchsichtigem Grund, dessen Farbe darunter Schwarz ist."""
    img = Image.new("RGBA", (4000, 1200), (0, 0, 0, 0))
    ImageDraw.Draw(img).line([(200, 1000), (1500, 200), (2600, 900), (3800, 300)], fill=(0, 0, 0, 255), width=24)
    return img if mode == "RGBA" else img.convert(mode)


@pytest.mark.parametrize("mode", ["RGBA", "LA", "P"])
def test_a_signature_keeps_clean_edges_on_white(db, mode):
    """Zuerst verkleinert, dann auf Weiss gelegt – das Ergebnis ist dasselbe wie umgekehrt: kein dunkler Rand."""
    img = _signature(mode)
    out = _stored(db, _raw(img))
    white = Image.new("RGBA", img.size, "white")
    white.alpha_composite(img.convert("RGBA"))
    want = white.convert("RGB")
    want.thumbnail((1600, 1600))
    assert out.size == want.size == (1600, 480) and out.getpixel((5, 5)) == (255, 255, 255)
    diff = ImageChops.difference(out.convert("L"), want.convert("L"))
    assert sum(i * n for i, n in enumerate(diff.histogram())) / (1600 * 480) < 1


def test_a_picture_is_shrunk_before_anything_else(db, monkeypatch):
    seen = []
    real = attachments._flatten_to_rgb
    monkeypatch.setattr(attachments, "_flatten_to_rgb", lambda img: seen.append(max(img.size)) or real(img))
    _stored(db, _raw(Image.new("RGBA", (3000, 2000))))
    assert seen == [1600]


@pytest.mark.parametrize("form", ["JPEG", "PNG"])
def test_a_phone_picture_stands_upright(db, form):
    img = Image.new("RGB", (3000, 2000), "white")
    img.paste("red", (0, 0, 3000, 400))
    exif = Image.Exif()
    exif[0x0112] = 6                  # im Uhrzeigersinn gedreht aufgenommen
    out = _stored(db, _raw(img, form, exif=exif))
    assert out.size == (1067, 1600)
    r, g, _b = out.getpixel((1060, 800))
    assert r > 200 and g < 60, "der rote Rand steht rechts"


def test_only_one_picture_at_a_time(db, monkeypatch):
    now, most, real = [0], [0], attachments._shrink

    def slow(img):
        now[0] += 1
        most[0] = max(most[0], now[0])
        time.sleep(0.05)
        now[0] -= 1
        return real(img)
    monkeypatch.setattr(attachments, "_shrink", slow)
    monkeypatch.setattr(attachments, "keep", lambda *_: None)

    class Rows:
        add = flush = lambda *_: None
    raw = _raw(Image.new("RGB", (8, 8)))
    threads = [threading.Thread(target=attachments.store_image, args=(Rows(), raw, "x")) for _ in range(5)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert most == [1]
    monkeypatch.setattr(attachments, "_WAIT", 0.01)
    with attachments.one_picture(), pytest.raises(Unavailable):
        documents.pages_to_pdf([raw])


def test_scanned_pages_have_the_same_limit(monkeypatch):
    monkeypatch.setattr(attachments, "_MAX_PIXELS", 100)
    small, large = _raw(Image.new("RGB", (10, 10))), _raw(Image.new("RGB", (11, 10)))
    assert documents.pages_to_pdf([small, small]).startswith(b"%PDF")
    with pytest.raises(TooLarge):
        documents.pages_to_pdf([small, large])
    with pytest.raises(Invalid):
        documents.pages_to_pdf([b"kein Bild"])
    with pytest.raises(Invalid):
        documents.pages_to_pdf([])
