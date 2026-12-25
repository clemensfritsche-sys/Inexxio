"""►►► **Fotografierte Seiten werden EIN PDF – Seite für Seite geschrieben.** ◄◄◄

- **Das Bild bleibt, wie es kam**: ein gewöhnliches JPEG liegt Byte für Byte im PDF, nichts wird ein zweites Mal
  verkleinert. Nur was ein PDF so nicht zeigen kann (PNG, gedreht laut EXIF, CMYK), wird einmal umgeschrieben.
- **Jede Seite passt auf A4** (hoch oder quer), das Bild füllt sie so weit, wie sein Seitenverhältnis es erlaubt.
- **Dieselben Seiten geben dieselben Bytes** – kein Datum, keine Kennung: so erkennt die Ablage dasselbe Dokument.
- Entpackt liegt immer nur **eine** Seite im Speicher.
"""

from __future__ import annotations

import io

from ..domain.errors import Invalid, Rejected
from . import attachments

#: A4 in Punkten (kurze, lange Kante) und wie nah ein Bild daran sein muss, um das Blatt ganz zu füllen.
A4 = (595.28, 841.89)
_NEAR = 0.02
#: EXIF «Ausrichtung».
_TURN = 0x0112


def _page(raw: bytes) -> tuple[bytes, int, int, str]:
    """Ein Bild als JPEG für das PDF: ``(Bytes, Breite, Höhe, Farbraum)`` – ganz gelesen, damit ein kaputtes hier auffällt."""
    from PIL import ImageOps
    try:
        img = attachments.open_picture(raw)
        img.load()
        if img.format != "JPEG" or img.mode not in ("RGB", "L") or img.getexif().get(_TURN, 1) != 1:
            img = attachments.flat(ImageOps.exif_transpose(img))
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=92)
            raw = buf.getvalue()
        return raw, img.width, img.height, "DeviceGray" if img.mode == "L" else "DeviceRGB"
    except Rejected:
        raise
    except Exception:
        raise Invalid("Eine Seite ist kein lesbares Bild.")


def _sheet(width: int, height: int) -> tuple[float, float]:
    """Die Grösse der Seite in Punkten: so gross wie möglich auf A4; ein Bild fast im Verhältnis A4 ist genau A4."""
    short, long = A4
    box = (short, long) if height >= width else (long, short)
    if abs((width / height) / (box[0] / box[1]) - 1) <= _NEAR:
        return box
    k = min(box[0] / width, box[1] / height)
    return width * k, height * k


def build(pages: list[bytes]) -> bytes:
    if not pages:
        raise Invalid("Keine Seite.")
    out = io.BytesIO()
    at: list[int] = []

    def put(body: bytes, stream: bytes | None = None) -> None:
        at.append(out.tell())
        out.write(b"%d 0 obj\n<<%s>>" % (len(at), body))
        if stream is not None:
            out.write(b"\nstream\n")
            out.write(stream)
            out.write(b"\nendstream")
        out.write(b"\nendobj\n")

    out.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    kids = b" ".join(b"%d 0 R" % (3 + 3 * i) for i in range(len(pages)))
    put(b"/Type/Catalog/Pages 2 0 R")
    put(b"/Type/Pages/Count %d/Kids[%s]" % (len(pages), kids))
    with attachments.one_picture():
        for i, raw in enumerate(pages):
            n = 3 + 3 * i
            data, width, height, color = _page(raw)
            w, h = _sheet(width, height)
            put(b"/Type/Page/Parent 2 0 R/MediaBox[0 0 %.2f %.2f]/Resources<</XObject<</I %d 0 R>>>>/Contents %d 0 R"
                % (w, h, n + 2, n + 1))
            show = b"q %.2f 0 0 %.2f 0 0 cm /I Do Q" % (w, h)
            put(b"/Length %d" % len(show), show)
            put(b"/Type/XObject/Subtype/Image/Width %d/Height %d/ColorSpace/%s/BitsPerComponent 8/Filter/DCTDecode/Length %d"
                % (width, height, color.encode(), len(data)), data)
    start = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(at) + 1))
    out.write(b"".join(b"%010d 00000 n \n" % a for a in at))
    out.write(b"trailer\n<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (len(at) + 1, start))
    return out.getvalue()
