"""►►► **Jede Seite eines PDF lesen – die eine Stelle.** ◄◄◄

Das Lesen beim Entwurf (``reading.propose``) schlägt Art, Name und Angaben vor – ein Blick auf das
Ganze, kein Abschreiben: bei einem Scan von 15 Seiten blieb nur die erste (Befund 06.12.2026,
Dokument 100000147). **Den ganzen Text schreibt diese Stelle ab, Seite für Seite**:

- Trägt die Seite Text (ein PDF aus einem Programm), wird er gelesen – ohne KI, ohne Kosten.
- Ist sie ein Bild (Scan), liest das schnelle Modell genau diese Seite (``ai`` Aufgabe ``page``).

Der Text eines Dokuments trägt dann je Seite eine Marke ``[Seite n von m]`` – **sie ist der Stand**:
eine Seite, die noch fehlt, heisst ``[Seite n von m: noch nicht gelesen]``, eine leere ``[…: leer]``, eine, an der die
KI dreimal scheiterte, ``[…: nicht lesbar]`` – **keine hält die folgenden auf**. Der Takt holt nach, was fehlt (``catch_up``, je
Lauf so viele Seiten, wie die Zeit reicht); die KI liest jede Seite jederzeit über die Route
``GET …/documents/{nr}/pages/{n}`` (``page_text``) – eine, die noch fehlt, wird dabei gelesen
und gespeichert (``read_now``).
"""

from __future__ import annotations

import re
import time
from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import text as sql
from sqlalchemy.orm import Session

from ..core import outside, report
from ..domain.errors import Invalid, Unavailable
from ..models import Document
from . import ai, documents as docs, pdf

PDF = "application/pdf"
#: Weniger Zeichen als das auf einer Seite: sie ist ein Bild (Scan) – die KI liest sie.
TEXT_LAYER_MIN = 30
#: So lang wird die längere Kante des Seitenbilds für die KI (Pixel) – Schrift bleibt lesbar.
IMAGE_EDGE = 1600
MISSING = "noch nicht gelesen"
#: Eine Seite, auf der nichts steht (die Rückseite eines Scans) – gelesen, kommt nicht wieder dran.
EMPTY = "leer"
#: Woran die KI ``tick.TRIES``-mal scheiterte: der Takt lässt sie, gelesen wird sie nur noch, wenn jemand sie öffnet.
UNREADABLE = "nicht lesbar"
#: Was am Ende einer Seite steht, die zu dicht für eine Antwort ist.
REST = "[Der Rest dieser Seite ist nicht gelesen, sie ist zu dicht.]"
#: Hat die KI so lange (Sekunden) an einer Seite gearbeitet und kam nicht durch, liegt es an der Seite.
SLOW = 20.0

SYSTEM = ("Du schreibst eine Seite eines Dokuments ab – wörtlich, in der Reihenfolge, wie man sie "
          "liest, ohne Kommentar. Tabellen als Zeilen, Spalten mit « | » getrennt. Was nicht "
          "lesbar ist, lässt du weg; erfinde nichts. Steht auf der Seite gar nichts, antworte genau mit [leer].")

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


def count(text: Optional[str]) -> Optional[int]:
    """Wie viele Seiten das Dokument hat – aus der ersten Marke; ``None``, solange der Takt es nicht las."""
    m = _MARK.match(text or "")
    return int(m.group(2)) if m else None


def complete(text: Optional[str], of: int) -> bool:
    """Ist jede Seite gelesen (oder als nicht lesbar vermerkt)?"""
    pages = split(text)
    return pages is not None and all(n in pages and pages[n][0] != MISSING for n in range(1, of + 1))


def read_page(db: Session, raw: bytes, n: int, of: int) -> tuple[str, str]:
    """►► **Eine Seite lesen** – ``(vermerk, text)``: zuerst der Text der Seite selbst, sonst
    liest die KI ihr Bild. Kommt nichts (Deckel, Netz, abgelehnt), ist der Vermerk «noch nicht
    gelesen» – es wird nachgeholt, nie still übergangen. ◄◄"""
    layer = pdf.text(raw, n)
    if len(layer) >= TEXT_LAYER_MIN:
        return "", layer
    image = ai.content_of(pdf.image(raw, n, IMAGE_EDGE), "image/jpeg")
    said = ai.converse(db, task="page", actor=None, system=SYSTEM, schema=None,
                       content=[image, {"type": "text", "text": f"Seite {n} von {of}."}])
    if said is None:
        return MISSING, ""
    text = str(said).strip().replace(ai.CUT_OFF, REST)
    return (EMPTY, "") if text.strip("[]. ").casefold() == EMPTY else ("", text)


def _page_fault(seconds: float) -> bool:
    """►► **Liegt es an der Seite?** – die KI gab nichts zurück, lehnte ab, wies die Anfrage ab oder brauchte zu
    lange. Ein Ausfall (Deckel, Netz, Guthaben, ausgelastet) zählt nicht: er träfe jede Seite. ◄◄"""
    why = ai.problem()
    return not why or why.startswith("Die KI hat abgelehnt") or (
        # Abgewiesen wird auch ein falscher Schlüssel, ein Deckel beim Anbieter: nur das Bild ist die Seite.
        why.startswith("Die KI weist die Anfrage ab") and "image" in why.lower()) or (
        why.startswith("Die KI hat zu lange gebraucht") and seconds >= SLOW)


def _attempt(db: Session, doc_id: int, raw: bytes, n: int, of: int) -> tuple[str, str, bool]:
    """►►► **Eine Seite lesen, mit Zähler** – ``(vermerk, text, weiter)``. Scheitert sie an sich selbst, zählt das
    (``tick.item_failed``, ``page:<Dokument>:<Seite>``), nach ``tick.TRIES`` Versuchen heisst sie «nicht lesbar»; die
    nächste Seite ist so oder so dran. ``weiter`` ist nur bei einem Ausfall der KI falsch. ◄◄◄"""
    from . import tick
    began, item = time.monotonic(), f"{doc_id}:{n}"
    try:
        note, said = read_page(db, raw, n, of)
        if note != MISSING:
            return note, said, True
        if not _page_fault(time.monotonic() - began):
            return MISSING, "", False
        why = ai.problem() or "Die KI gab nichts zurück."
    except Unavailable as exc:                     # das PDF selbst, nur an dieser Seite
        why = exc.detail
        report.error(f"PAGE {item}: {why}")
    tick.item_failed("page")(db, item, why)
    return (UNREADABLE if tick.gave_up(db, "page", item) else MISSING), "", True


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
    of = pdf.pages(raw) if raw else None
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
        note, said, on = _attempt(db, doc.id, raw, n, of)
        pages[n] = (note, said)
        done += note != MISSING
        if not on:
            break                            # Deckel oder Netz – im nächsten Lauf
    doc.text = join(pages, of)
    return done


def page_text(db: Session, doc: Document, n: int) -> tuple[int, str, str]:
    """►► **Eine Seite für die KI** – ``(seiten, vermerk, text)``: gelesen aus dem gespeicherten
    Text, sonst **jetzt** (``read_now``: gelesen und gleich gespeichert). Geht das nicht (Deckel,
    Netz), sagt der Vermerk warum und dass der Takt sie nachholt. ◄◄"""
    raw = docs.raw_of(db, doc)
    counted = pdf.pages(raw) if raw and doc.mime == PDF else None
    of = counted or 1
    if not 1 <= n <= of:
        raise Invalid(f"Dokument {doc.object_id} hat {of} Seite{'n' if of != 1 else ''} – "
                      f"Seite {n} gibt es nicht.", field="page")
    if not counted:
        return 1, "", doc.text or ""
    have = (split(doc.text) or {}).get(n)
    if have is not None and have[0] not in (MISSING, UNREADABLE):
        return of, have[0], have[1]
    note, said = read_now(doc.id, raw, n, of)
    if note == MISSING:
        why = ai.problem() or "Die KI hat nicht geantwortet."
        note = f"{MISSING} – {why} Der Takt liest sie in den nächsten Minuten nach."
    return of, note, said


def read_now(doc_id: int, raw: bytes, n: int, of: int) -> tuple[str, str]:
    """**Eine fehlende Seite jetzt lesen und speichern** – in eigener Sitzung, auch wenn die
    Anfrage ein Probelauf ist (die KI liest über ``abrufen``): das Gelesene ist eine Ableitung der
    Datei, der Aufruf zählt unter dem Deckel. Gelesen wird jede Seite so nur einmal; eine «nicht lesbare» versucht es
    hier noch einmal."""
    with outside.errand(), _own() as db:
        note, said, _ = _attempt(db, doc_id, raw, n, of)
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
