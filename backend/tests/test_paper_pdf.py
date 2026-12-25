"""►►► **Ein Papier als PDF vom Server** (``services/paper_pdf``, Inhaber 24.12.2026). ◄◄◄

Bug-Form: Safari auf dem iPhone druckte das A4-Blatt mit eigenen Rändern – zwei Seiten statt einer, der QR-Code
abgeschnitten. Geprüft wird darum das fertige PDF jeder Papierart: so viele A4-Seiten wie Blätter, der Zahlteil ganz."""

from __future__ import annotations

import os
import shutil
import threading
from datetime import timedelta
from urllib.parse import unquote

import pytest

from app.core import clock, report
from app.core.database import get_db
from app.domain.errors import Unavailable
from app.services import documents, legal, paper_pdf, pdf, replacing, signing, sites
from tests.factories import new_person
from tests.papers_every_kind import every_paper
from tests.test_geld_herein import db, staff  # noqa: F401

PAGE = '<!doctype html><html lang="de"><head><title>Rechnung 1</title><style>@page{size:A4;margin:0}</style></head><body>%s</body></html>'


@pytest.fixture(autouse=True)
def _browser(monkeypatch):
    """In der CI ist der Browser Pflicht wie die Datenbank – lokal ohne ihn übersprungen."""
    if not any(map(shutil.which, paper_pdf.BROWSERS)):
        assert not os.environ.get("INEXXIO_REQUIRE_DB"), "Kein Chromium – das PDF bliebe ungeprüft."
        pytest.skip("kein Chromium")
    monkeypatch.setattr(paper_pdf, "_KEPT", type(paper_pdf._KEPT)())


@pytest.fixture
def client(db):  # noqa: F811
    from fastapi.testclient import TestClient

    from app.main import app
    db.flush()
    # Die Route gibt die Verbindung vor dem Setzen zurück; hier ist es die Sitzung des Tests – ihre Papiere bleiben.
    db.rollback = lambda: None
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    del db.rollback
    app.dependency_overrides.pop(get_db, None)


def _name(answer) -> str:
    kind, _, name = answer.headers["content-disposition"].partition("; filename*=UTF-8''")
    assert kind == "attachment"
    return unquote(name)


def test_every_paper_is_whole(db, staff, monkeypatch):  # noqa: F811
    """►► Jede Art: so viele Seiten wie Blätter, und der Zahlteil steht ganz auf seinem Blatt (Titel, Betrag, Annahmestelle). ◄◄"""
    slips = 0
    for name, doc in every_paper(db, staff, monkeypatch, "de").items():
        html = paper_pdf.html_of(db, doc)
        raw = paper_pdf.render(html)
        sheets = html.count('<section class="sheet')
        assert pdf.pages(raw) == sheets > 0, name
        words = [pdf.text(raw, n) for n in range(1, sheets + 1)]
        assert f"{doc.object_id:09d}" in words[0].replace(" ", ""), name
        if 'class="slip"' in html and "display:none!important" not in html:
            slips += 1
            page = next(w for w in words if "Zahlteil" in w)
            assert "Annahmestelle" in page and "Empfangsschein" in page, name
    assert slips >= 5


def test_a_replaced_invoice_has_no_slip(db, staff, monkeypatch):  # noqa: F811
    order_papers = every_paper(db, staff, monkeypatch, "de")
    gone = [d for d in order_papers.values() if replacing.is_replaced(db, d)]
    assert gone
    for doc in gone:
        assert "Zahlteil" not in pdf.text(paper_pdf.render(paper_pdf.html_of(db, doc)), 1)
        assert "Zahlteil" in documents.raw_of(db, doc).decode()                   # Gegenprobe: der Beleg selbst trägt ihn


def test_the_link_gives_the_pdf_with_its_name(db, staff, monkeypatch, client):  # noqa: F811
    doc = every_paper(db, staff, monkeypatch, "fr")["quittung"]
    db.flush()
    seen = signing.view(db, doc, None)
    out = client.get(seen["pdf_url"])
    assert out.status_code == 200 and out.content.startswith(b"%PDF") and out.headers["content-type"] == "application/pdf"
    assert _name(out) == f"Quittance {doc.object_id:09d}.pdf"
    assert client.get(paper_pdf.link(documents.erp_url(db, doc), seen["html"])).status_code == 200
    inside = client.get(paper_pdf.link(documents.erp_url(db, doc), seen["html"]))
    assert _name(inside).startswith(f"{doc.object_id} Quittung") and _name(inside).endswith(".pdf")


def test_the_lock_holds_for_the_pdf_too(db, staff, monkeypatch, client):  # noqa: F811
    """Bug-Form: der Umweg über das PDF öffnete, was die Datei selbst nicht hergibt."""
    doc = every_paper(db, staff, monkeypatch, "de")["quittung"]
    open_url = signing.view(db, doc, None)["pdf_url"]
    doc.viewers = [staff.object_id]
    db.flush()
    assert client.get(open_url).status_code == 410
    sealed = client.get(signing.view(db, doc, None)["pdf_url"])
    assert sealed.status_code == 200 and "no-store" in sealed.headers["cache-control"]
    assert "Rossier" not in _name(sealed)


def test_what_is_no_paper_has_no_pdf(db, staff, client):  # noqa: F811
    doc, _ = documents.file(db, raw=b"nur Text", filename="a.txt", mime="text/plain", art="Notiz", name="Zettel",
                            source="scan", refs=[], actor=staff)
    db.flush()
    seen = signing.view(db, doc, None)
    assert seen["pdf_url"] is None and seen["url"]
    assert client.get(seen["url"] + ("&" if "?" in seen["url"] else "?") + "pdf=1").status_code == 404


@pytest.mark.parametrize("raw", [
    "<HTML><HEAD><title>Beleg</title></HEAD><body>Shop</body></HTML>",                         # ein Beleg aus einem Shop
    '<!doctype html><html lang="de"><head><meta http-equiv="refresh" content="0;url=file:///etc/passwd"></head></html>',
])
def test_a_foreign_html_file_is_no_paper(db, staff, client, raw):  # noqa: F811
    """Bug-Form (Prüfung 24.12.2026): der Knopf stand da, und der Klick endete mit 500."""
    doc, _ = documents.file(db, raw=raw.encode(), filename="a.html", mime="text/html", art="Beleg", name="Shop",
                            source="file", refs=[], actor=staff)
    db.flush()
    assert signing.view(db, doc, None)["pdf_url"] is None
    url = documents.file_url(db, doc)
    assert client.get(url + ("&" if "?" in url else "?") + "pdf=1").status_code == 404
    with pytest.raises(ValueError):
        paper_pdf.render(raw)


def test_no_content_gets_around_the_lock(tmp_path):
    """Bug-Form: stand die Sperre im ersten «<head>», genügte ein Kommentar davor – das PDF zeigte Dateien des Servers."""
    secret = tmp_path / "geheim.txt"
    secret.write_text("GEHEIM")
    tail = f"<iframe src='{secret.as_uri()}'></iframe><script>document.body.append('LIEF')</script></body></html>"
    for start in ('<html lang="de"><!--<head>--><body>da', '<html lang="de"><body>da<head></head>'):
        seen = pdf.text(paper_pdf.render("<!doctype html>" + start + tail), 1)
        assert "da" in seen and "GEHEIM" not in seen and "LIEF" not in seen


def test_the_legal_texts_as_pdf(client):
    said = client.get("/api/v1/public/legal/impressum?lang=fr").json()
    out = client.get(said["pdf_url"])
    assert out.status_code == 200 and pdf.pages(out.content) == said["html"].count('<section class="sheet')
    assert _name(out) == f"{said['title']}.pdf"


@pytest.mark.parametrize("kind, word", [("agb", "gültig ab "), ("datenschutz", "Stand ")])
def test_a_legal_text_in_a_mail_opens_as_paper_and_pdf(db, client, kind, word):  # noqa: F811
    """Bug-Form (Inhaber 25.12.2026): wer die AGB per Mail bekam, konnte nur «AGB.md» herunterladen."""
    house = sites.find_operator(db)
    doc = legal.from_template(db, house, kind, new_person(db, "admin"))
    db.flush()
    seen = signing.view(db, doc, None)
    assert seen["html"] and seen["url"] is None and "{{" not in seen["html"]
    assert seen["name"].startswith(word) and "Vorlage" not in seen["name"]
    out = client.get(seen["pdf_url"])
    assert out.status_code == 200 and pdf.pages(out.content) == seen["html"].count('<section class="sheet')
    assert _name(out).endswith(".pdf")


def test_no_script_and_no_net():
    """Ein Papier ist Text von uns und vom Kunden – selbst ein durchgerutschtes Skript läuft nicht."""
    paper = PAGE % "<p id=a>ruhig</p><script>document.getElementById('a').textContent='lief'</script>"
    raw = paper_pdf.render(paper)
    assert "ruhig" in pdf.text(raw, 1) and "lief" not in pdf.text(raw, 1)
    assert "lief" in pdf.text(paper_pdf._chromium(paper), 1)                      # Gegenprobe: ohne die Sperre liefe es


def test_the_same_paper_is_made_once(monkeypatch):
    made, real = [], paper_pdf._chromium
    monkeypatch.setattr(paper_pdf, "_chromium", lambda html: made.append(1) or real(html))
    got: list[bytes] = []
    many = [threading.Thread(target=lambda: got.append(paper_pdf.render(PAGE % "eins"))) for _ in range(4)]
    [t.start() for t in many]
    [t.join() for t in many]
    assert len(got) == 4 and len(set(got)) == 1 and len(made) == 1
    for n in range(paper_pdf._KEEP + 2):
        monkeypatch.setattr(paper_pdf, "_chromium", lambda html: b"x")
        paper_pdf.render(PAGE % n)
    assert len(paper_pdf._KEPT) == paper_pdf._KEEP


@pytest.mark.parametrize("script, why", [("exit 0", "Ende 0"), ("sleep 60 & sleep 60", "keine Antwort"),
                                         ("for a; do case $a in --print-to-pdf=*) echo %PDF-halb > ${a#*=};; esac; done", "Ende 0")])
def test_a_failure_is_said_and_never_a_half_file(tmp_path, monkeypatch, script, why):
    """Chromium endet auch ohne PDF mit 0; hängt es, endet die ganze Gruppe; danach geht das nächste wieder."""
    fake = tmp_path / "chromium"
    fake.write_text(f"#!/bin/sh\n{script}\n")
    fake.chmod(0o755)
    said: list[str] = []
    monkeypatch.setattr(report, "error", lambda m, **kw: said.append(m))
    monkeypatch.setattr(paper_pdf, "TIMEOUT", 1)
    with monkeypatch.context() as m:
        m.setattr(paper_pdf, "BROWSERS", (str(fake),))
        at = clock.utcnow()
        with pytest.raises(Unavailable):
            paper_pdf.render(PAGE % script)
        assert clock.utcnow() - at < timedelta(seconds=10)
        m.setattr(paper_pdf, "BROWSERS", ("gibt-es-nicht",))
        with pytest.raises(Unavailable):
            paper_pdf.render(PAGE % script)
    assert why in said[0] and "fehlt Chromium" in said[1] and not paper_pdf._KEPT
    assert not paper_pdf._ONE.locked()


def test_a_crowd_is_turned_away_at_once(monkeypatch):
    """Bug-Form: vierzig Wartende hielten vierzig Fäden – und das ERP stünde still."""
    go = threading.Event()
    monkeypatch.setattr(paper_pdf, "_chromium", lambda html: go.wait(20) and b"x")
    waiting = [threading.Thread(target=paper_pdf.render, args=(PAGE % n,)) for n in range(paper_pdf.QUEUE + 1)]
    [t.start() for t in waiting]
    while paper_pdf._ROOM._value:
        pass
    with pytest.raises(Unavailable, match="viele PDF"):
        paper_pdf.render(PAGE % "zu viel")
    go.set()
    [t.join() for t in waiting]
