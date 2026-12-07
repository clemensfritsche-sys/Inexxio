"""►►► **Jede Seite eines PDF lesen – die eine Stelle.** ◄◄◄

Das Lesen beim Entwurf (``reading.propose``) schlägt Art, Name und Angaben vor – ein Blick auf das
Ganze, kein Abschreiben: bei einem Scan von 15 Seiten blieb nur die erste (Befund 06.12.2026,
Dokument 100000147). **Den ganzen Text schreibt diese Stelle ab, Seite für Seite**:

- Trägt die Seite Text (ein PDF aus einem Programm), wird er gelesen – ohne KI, ohne Kosten.
- Ist sie ein Bild (Scan), liest das schnelle Modell genau diese Seite (``ai`` Aufgabe ``page``).

Der Text eines Dokuments trägt dann je Seite eine Marke ``[Seite n von m]`` – **sie ist der Stand**:
eine Seite, die noch fehlt, heisst ``[Seite n von m: noch nicht gelesen]``. Der Takt holt nach, was fehlt (``catch_up``, je
Lauf so viele Seiten, wie die Zeit reicht); die KI liest jede Seite jederzeit über die Route
``GET …/documents/{nr}/pages/{n}`` (``page_text``) – eine, die noch fehlt, wird dabei gelesen
und gespeichert (``read_now``).
"""

from __future__ import annotations

import io
import re
import time
from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import text as sql
from sqlalchemy.orm import Session

from ..core import outside
from ..domain.errors import Invalid
from ..models import Document
from . import ai, documents as docs

PDF = "application/pdf"
#: Weniger Zeichen als das auf einer Seite: sie ist ein Bild (Scan) – die KI liest sie.
TEXT_LAYER_MIN = 30
#: So lang wird die längere Kante des Seitenbilds für die KI (Pixel) – Schrift bleibt lesbar.
IMAGE_EDGE = 1600
MISSING = "noch nicht gelesen"

SYSTEM = ("Du schreibst eine Seite eines Dokuments ab – wörtlich, in der Reihenfolge, wie man sie "
          "liest, ohne Kommentar. Tabellen als Zeilen, Spalten mit « | » getrennt. Was nicht "
          "lesbar ist, lässt du weg; erfinde nichts. Ist die Seite leer, antworte mit nichts.")

_MARK = re.compile(r"^\[Seite (\d+) von (\d+)(?:: ([^\]]+))?\]$", re.M)


def marker(n: int, of: int, note: str = "") -> str:
    return f"[Seite {n} von {of}{': ' + note if note else ''}]"


def split(text: Optional[str]) -> Optional[dict[int, tuple[str, str]]]:
    """Der Text je Seite: ``{n: (vermerk, text)}`` – oder ``None``, wenn er (noch) nicht
    seitenweise ist (gelesen beim Entwurf, vor dem Abschreiben)."""
    if not text or not text.startswith("[Seite 1 von "):
        return None
    marks = list(_MARK.finditer(text))
    out: dict[int, tuple[str, str]] = {}
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out[int(m.group(1))] = (m.group(3) or "", text[m.end():end].strip())
    return out


def join(pages: dict[int, tuple[str, str]], of: int) -> str:
    return "\n\n".join(f"{marker(n, of, pages.get(n, (MISSING, ''))[0])}\n{pages.get(n, ('', ''))[1]}".rstrip()
                       for n in range(1, of + 1))


def complete(text: Optional[str], of: int) -> bool:
    """Ist jede Seite gelesen (oder als nicht lesbar vermerkt)?"""
    pages = split(text)
    return pages is not None and all(n in pages and pages[n][0] != MISSING for n in range(1, of + 1))


def _layer(raw: bytes, n: int) -> str:
    """Der Text, den die Seite selbst trägt – leer bei einem Scan."""
    import pypdfium2 as pdfium
    page = pdfium.PdfDocument(raw)[n - 1]
    return (page.get_textpage().get_text_bounded() or "").strip()


def _image(raw: bytes, n: int) -> bytes:
    import pypdfium2 as pdfium
    page = pdfium.PdfDocument(raw)[n - 1]
    scale = IMAGE_EDGE / max(page.get_width(), page.get_height(), 1)
    buf = io.BytesIO()
    page.render(scale=scale).to_pil().convert("RGB").save(buf, format="JPEG", quality=80)
    return buf.getvalue()


def read_page(db: Session, raw: bytes, n: int, of: int) -> tuple[str, str]:
    """►► **Eine Seite lesen** – ``(vermerk, text)``: zuerst der Text der Seite selbst, sonst
    liest die KI ihr Bild. Kommt nichts (Deckel, Netz, abgelehnt), ist der Vermerk «noch nicht
    gelesen» – es wird nachgeholt, nie still übergangen. ◄◄"""
    layer = _layer(raw, n)
    if len(layer) >= TEXT_LAYER_MIN:
        return "", layer
    image = ai.content_of(_image(raw, n), "image/jpeg")
    said = ai.converse(db, task="page", actor=None, system=SYSTEM, schema=None,
                       content=[image, {"type": "text", "text": f"Seite {n} von {of}."}])
    if said is None:
        return MISSING, ""
    return "", str(said).strip()


# ---------------------------------------------------------------------------
# Der Takt
# ---------------------------------------------------------------------------

#: Ein PDF, das schon gelesen ist (Text da), dessen Seiten aber noch nicht alle abgeschrieben
#: sind – die ältesten zuerst. ``[Seiten: …]`` = die Datei liess sich nicht öffnen; woran der Takt
#: ``tick.TRIES``-mal scheiterte (``tick.item_failed``), bleibt liegen.
_DUE = sql(f"""
SELECT d.id FROM documents d
 WHERE d.mime = '{PDF}' AND d.deleted_at IS NULL AND d.file_id IS NOT NULL AND d.text IS NOT NULL
   AND d.text NOT LIKE '[Seiten:%'
   AND (d.text NOT LIKE '[Seite 1 von %' OR d.text LIKE '%: {MISSING}]%')
   AND (SELECT count(*) FROM log f WHERE f.event = 'tick.item_failed'
          AND f.payload ->> 'item' = 'pages:' || d.id) < :tries
 ORDER BY d.id LIMIT :n""")


def catch_up(db: Session, deadline: float, limit: int = 5) -> int:
    """►► **Der Takt: was noch nicht Seite für Seite gelesen ist.** ◄◄ Je Dokument so viele
    Seiten, wie die Zeit reicht; geschrieben wird einmal je Dokument und Lauf (``tick.each`` –
    ein Dokument, das wirft, zählt und hält die übrigen nicht auf). Gibt die Zahl der gelesenen
    Seiten zurück."""
    from . import tick

    def step(db: Session, doc_id: int) -> object:
        if not ai.available(db):
            return tick.STOP
        return _catch_up_one(db, db.get(Document, doc_id), deadline)

    ids = [doc_id for (doc_id,) in db.execute(_DUE, {"n": limit, "tries": tick.TRIES})]
    return sum(tick.each(db, ids, step, deadline, what="pages",
                         failed=tick.item_failed("pages")).done)


def _catch_up_one(db: Session, doc: Document, deadline: float) -> int:
    raw = docs.raw_of(db, doc)
    of = docs.pdf_pages(raw) if raw else None
    if not of:
        doc.text = "[Seiten: Datei nicht lesbar]\n" + (doc.text or "")
        return 0
    pages = split(doc.text) or {}
    done = 0
    for n in range(1, of + 1):
        if n in pages and pages[n][0] != MISSING:
            continue
        if time.monotonic() >= deadline:
            break
        pages[n] = read_page(db, raw, n, of)
        if pages[n][0] == MISSING:
            break                            # Deckel oder Netz – im nächsten Lauf
        done += 1
    doc.text = join(pages, of)
    return done


def page_text(db: Session, doc: Document, n: int) -> tuple[int, str, str]:
    """►► **Eine Seite für die KI** – ``(seiten, vermerk, text)``: gelesen aus dem gespeicherten
    Text, sonst **jetzt** (``read_now``: gelesen und gleich gespeichert). Geht das nicht (Deckel,
    Netz), sagt der Vermerk warum und dass der Takt sie nachholt. ◄◄"""
    raw = docs.raw_of(db, doc)
    counted = docs.pdf_pages(raw) if raw and doc.mime == PDF else None
    of = counted or 1
    if not 1 <= n <= of:
        raise Invalid(f"Dokument {doc.object_id} hat {of} Seite{'n' if of != 1 else ''} – "
                      f"Seite {n} gibt es nicht.", field="page")
    if not counted:
        return 1, "", doc.text or ""
    have = (split(doc.text) or {}).get(n)
    if have is not None and have[0] != MISSING:
        return of, have[0], have[1]
    note, said = read_now(doc.id, raw, n, of)
    if note == MISSING:
        why = ai.problem() or "Die KI hat nicht geantwortet."
        note = f"{MISSING} – {why} Der Takt liest sie in den nächsten Minuten nach."
    return of, note, said


def read_now(doc_id: int, raw: bytes, n: int, of: int) -> tuple[str, str]:
    """**Eine fehlende Seite jetzt lesen und speichern** – in eigener Sitzung, auch wenn die
    Anfrage ein Probelauf ist (die KI liest über ``abrufen``): das Gelesene ist eine Ableitung der
    Datei, der Aufruf zählt unter dem Deckel. So wird jede Seite höchstens einmal bezahlt."""
    with outside.errand(), _own() as db:
        note, said = read_page(db, raw, n, of)
        if note != MISSING:
            doc = db.get(Document, doc_id, with_for_update=True)
            pages = split(doc.text) or {}
            pages[n] = (note, said)
            doc.text = join(pages, of)
        db.commit()                 # auch der Aufruf (``ai.call``) – der Deckel zählt ihn
        return note, said


@contextmanager
def _own() -> Iterator[Session]:
    """Die eigene Sitzung für ``read_now`` (das System, ``job``)."""
    from ..core.actor import system_session
    db = system_session("job")
    try:
        yield db
    finally:
        db.close()
