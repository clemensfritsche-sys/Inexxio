"""►►► **PDFium läuft nie im Dienst und nie zweimal zugleich** (Abstürze «Uncaught signal 11», Dezember 2026). ◄◄◄

Bug-Form: zwölf Vorschauen zugleich im selben Prozess – der Speicher war zerstört, der Server fiel aus, oder das
Ergebnis war still falsch (57 von 240 gelungen)."""

import io
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from app.domain.errors import Unavailable
from app.services import pages, pdf


def _pdf(n: int) -> bytes:
    """Ein PDF mit ``n`` Seiten – jede trägt ihren Text."""
    objs = ["<< /Type /Catalog /Pages 2 0 R >>",
            f"<< /Type /Pages /Count {n} /Kids [{' '.join(f'{4 + 2 * i} 0 R' for i in range(n))}] >>",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for i in range(n):
        said = f"BT /F1 20 Tf 50 700 Td (Blatt {i + 1} von {n}) Tj ET"
        objs += [f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {5 + 2 * i} 0 R "
                 "/Resources << /Font << /F1 3 0 R >> >> >>", f"<< /Length {len(said)} >>\nstream\n{said}\nendstream"]
    body = "%PDF-1.4\n" + "".join(f"{i + 1} 0 obj\n{o}\nendobj\n" for i, o in enumerate(objs))
    return (body + f"trailer << /Root 1 0 R /Size {len(objs) + 1} >>\n%%EOF").encode()


def test_many_at_once_give_the_right_answer_each():
    asked = [(1 + i % 5, 1 + i % (1 + i % 5)) for i in range(24)]
    with ThreadPoolExecutor(12) as pool:
        got = list(pool.map(lambda a: (pdf.pages(_pdf(a[0])), pdf.text(_pdf(a[0]), a[1])), asked))
    assert got == [(n, f"Blatt {k} von {n}") for n, k in asked]


def test_a_page_as_an_image():
    from PIL import Image
    img = Image.open(io.BytesIO(pdf.image(_pdf(2), 2, 800)))
    assert img.format == "JPEG" and max(img.size) in (800, 801)


def test_not_a_pdf_is_none_but_a_crash_is_an_error(monkeypatch, tmp_path):
    """Bug-Form: aus jeder Störung wurde «Datei nicht lesbar» – und das blieb für immer am Dokument stehen."""
    assert pdf.pages(b"kein PDF") is None
    dies = tmp_path / "dies.py"
    dies.write_text("import os, signal\nos.kill(os.getpid(), signal.SIGSEGV)\n")
    monkeypatch.setattr(pdf, "_CHILD", str(dies))
    with pytest.raises(Unavailable):
        pdf.pages(_pdf(1))
    slow = tmp_path / "slow.py"
    slow.write_text("import time\ntime.sleep(30)\n")
    monkeypatch.setattr(pdf, "_CHILD", str(slow))
    monkeypatch.setattr(pdf, "TIMEOUT", 0.3)
    with pytest.raises(Unavailable):
        pdf.pages(_pdf(1))
    monkeypatch.undo()
    assert pdf.pages(_pdf(3)) == 3                       # der Dienst lebt, die Sperre ist frei


def test_a_huge_page_costs_the_child_not_the_service():
    with pytest.raises(Unavailable, match="MemoryError"):
        pdf.image(_pdf(1), 1, 14000)                     # rund 550 MB als Bild
    assert pdf.pages(_pdf(1)) == 1


def test_only_the_child_knows_pdfium():
    app = Path(pdf.__file__).parents[1]
    knows = {p.name for p in app.rglob("*.py") if re.search(r"^\s*(import|from) pypdfium2", p.read_text(), re.M)}
    assert knows == {"pdf_child.py"} and "pypdfium2" not in sys.modules


def test_the_number_of_pages_comes_from_what_was_read():
    assert pages.count(None) is None and pages.count("Rechnung") is None
    assert pages.count(pages.join({1: ("", "a")}, 7)) == 7


def test_what_was_wrongly_called_unreadable_is_read_again():
    """Migration 259, gegen ihre eigenen Sätze: der Vermerk fällt weg, eine leere Seite steht wieder an, Gelesenes bleibt."""
    import importlib.util
    from sqlalchemy import text
    from app.core.actor import system_session
    path = Path(pdf.__file__).parents[2] / "alembic/versions/259_seiten_neu_lesen.py"
    spec = importlib.util.spec_from_file_location("m259", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    good = pages.join({1: ("", "Kranbuch"), 2: ("", "Seite zwei")}, 2)
    rows = {"[Seiten: Datei nicht lesbar]\nRechnung 7": "Rechnung 7", good: good,
            pages.join({1: ("", "Kranbuch"), 2: ("", ""), 3: ("", "")}, 3): pages.join({1: ("", "Kranbuch")}, 3)}
    db = system_session("job")
    try:
        db.execute(text("CREATE TEMP TABLE documents (object_id bigint, mime text, deleted_at timestamptz, text text) ON COMMIT DROP"))
        for i, t in enumerate(rows):
            db.execute(text("INSERT INTO documents VALUES (:i, 'application/pdf', NULL, :t)"), {"i": i, "t": t})
        m.run(db.connection())
        assert [t for (t,) in db.execute(text("SELECT text FROM documents ORDER BY object_id"))] == list(rows.values())
    finally:
        db.rollback()
        db.close()


def test_the_child_sees_nothing_of_the_service(monkeypatch, tmp_path):
    """Der Prozess, der ein fremdes PDF öffnet, bekommt keine Umgebung – und liest es trotzdem."""
    monkeypatch.setenv("STRIPE_SECRET_KEY", "geheim")
    assert pdf.text(_pdf(1), 1) == "Blatt 1 von 1"
    says = tmp_path / "says.py"
    says.write_text("import os, sys\nsys.stdout.write(' '.join(os.environ))\n")
    monkeypatch.setattr(pdf, "_CHILD", str(says))
    seen = pdf._ask(b"").decode().split()
    assert "STRIPE_SECRET_KEY" not in seen and "DATABASE_URL" not in seen
