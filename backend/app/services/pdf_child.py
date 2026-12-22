"""**Der kleine Prozess, in dem PDFium läuft** – gestartet nur von ``services/pdf``, nie importiert.

    python -I pdf_child.py pages | text <n> | image <n> <kante>      (das PDF kommt über stdin)

Er importiert nichts aus der App und endet nach EINER Antwort. Rückgabe 3 = diese Datei ist kein lesbares PDF;
jede andere als 0 (auch ein Signal) = es ging etwas schief, an der Datei muss es nicht liegen.
"""

import io
import resource
import sys

UNREADABLE = 3
#: So viel Speicher darf eine Datei kosten (eine A4-Seite zu 600 dpi braucht rund 100 MB) – darüber scheitert dieser Prozess, nicht der Dienst.
MEMORY = 400 * 1024 * 1024


def main(what: str, *args: str) -> int:
    resource.setrlimit(resource.RLIMIT_DATA, (MEMORY, MEMORY))
    raw = sys.stdin.buffer.read()
    import pypdfium2 as pdfium
    try:
        doc = pdfium.PdfDocument(raw)
    except pdfium.PdfiumError:
        return UNREADABLE
    if what == "pages":
        out = str(len(doc)).encode()
    elif what == "text":
        out = (doc[int(args[0]) - 1].get_textpage().get_text_bounded() or "").strip().encode("utf-8", "replace")
    else:
        page = doc[int(args[0]) - 1]
        buf = io.BytesIO()
        page.render(scale=int(args[1]) / max(page.get_width(), page.get_height(), 1)).to_pil().convert("RGB").save(
            buf, format="JPEG", quality=80)
        out = buf.getvalue()
    sys.stdout.buffer.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
