"""►►► **Die Sprache eines Dokuments, seine Übersetzung und die Übersetzung der Rechtstexte.** ◄◄◄

Ein Papier hat genau eine Sprache, fest ab Freigabe. Eine Übersetzung ist ein eigenes Dokument und nennt ihr Original. Die KI ist hier
immer nachgebaut."""

import random
import re
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.domain import tongue
from app.domain.errors import Rejected
from app.models import Document
from app.services import ai, composing, documents, legal, objects, translating
from tests.factories import house as _house, new_person
from tests.runner import session

DOCS = "/api/v1/erp/documents"
OTHERS = [x for x in tongue.LANGUAGES if x != tongue.SOURCE]


@pytest.fixture
def db():
    s = session()
    _house(s)
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture
def client(db):
    from app.core.auth import require_employee
    from app.core.database import get_db
    from app.main import rejected_handler
    from app.routers import documents as erp, legal as public
    db.commit = db.flush            # zurückrollbar bleiben
    staff = new_person(db, "employee", first_name="Lea")
    app = FastAPI()
    app.include_router(erp.router)
    app.include_router(public.router)
    app.add_exception_handler(Rejected, rejected_handler)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[require_employee] = lambda: staff
    return SimpleNamespace(http=TestClient(app), staff=staff)


PAPER = {"art": "Vertrag", "name": "Wartung 2027", "title": "Wartung der Krananlage", "intro": ["Preis CHF 1'200 ab 01.03.2027."],
         "sections": [{"title": "1. Gegenstand", "paragraphs": ["Prüfung nach EN 13157."], "bullets": ["Kran Nr. 100000149"]}]}


def _file(client, html, **more):
    r = client.http.post(DOCS, data={"art": "Vertrag", "name": f"W {random.random()}", "source": "compose", "refs": "[]", **more},
                         files=[("files", ("v.html", html.encode(), "text/html"))])
    assert r.status_code == 201, r.text
    return r.json()["document"]


def _original(client, **more):
    html = client.http.post(f"{DOCS}/compose", json={"current": PAPER}).json()["html"]
    return _file(client, html, **more)


def _french(**change):
    return composing.Paper(**{**PAPER, "art": "Contrat", "word": "Contrat", "title": "Entretien de l’installation de grue",
                              "intro": ["Prix CHF 1'200 dès le 01.03.2027."], "sections": [composing.Section(
                                  title="1. Objet", paragraphs=["Contrôle selon EN 13157."], bullets=["Grue n° 100000149"])], **change})


def test_the_paper_has_the_language_it_is_written_in(db, client, monkeypatch):
    """Bug-Formen: (a) die KI schreibt trotz «fr» deutsch; (b) Kopf und Silbentrennung bleiben deutsch; (c) das freigegebene Dokument
    kennt seine Sprache nicht; (d) ohne Wahl zählt die Sprache einer Mitarbeiterin statt der des Kunden; (e) das Arbeitszeugnis entsteht
    französisch; (f) ein hochgeladenes HTML gilt als Papier in einer Sprache."""
    seen = []
    monkeypatch.setattr(ai, "ask", lambda _db, **kw: seen.append(kw["system"]) or _french(art="Vertrag"))
    guest, own = new_person(db, "user", first_name="Luc"), new_person(db, "employee", first_name="Ida")
    guest.language, own.language = "fr", "it"
    db.flush()
    talk = {"turns": [{"who": "user", "text": "Ein Vertrag."}]}
    out = client.http.post(f"{DOCS}/compose", json={**talk, "refs": [own.object_id, guest.object_id]}).json()
    assert out["language"] == "fr", "(d)"
    assert "Französisch" in seen[0] and "auf Deutsch (Schweiz" not in seen[0], "(a)"
    assert '<html lang="fr"' in out["html"] and "Contrat" in out["html"] and "Seite 1" not in out["html"], "(b)"
    assert out["art"] == "Vertrag", "Im ERP bleibt die Art deutsch."
    doc = _file(client, out["html"])
    assert doc["language"] == "fr", "(c)"
    r = client.http.post(f"{DOCS}/compose", json={**talk, "language": "fr", "reference": {"person": own.object_id}})
    assert r.status_code == 400 and r.json()["field"] == "language", "(e)"
    plain, _ = documents.file(db, raw=f'<html lang="fr"><p>{random.random()}</p></html>'.encode(), filename="x.html", mime="text/html",
                              art="Notiz", name="N", source="file", refs=[], actor=client.staff)
    assert plain.language is None, "(f)"


def test_a_translation_is_a_document_of_its_own(db, client, monkeypatch):
    """Bug-Formen: (a) die Übersetzung nennt ihr Original nicht; (b) sie hängt nicht an ihm; (c) jemand soll sie unterschreiben; (d) eine
    geänderte Zahl fällt niemandem auf; (e) eine Übersetzung einer Übersetzung; (f) sie ist offener als ihr Original; (g) die KI bekommt
    einen anderen Text als den des Papiers."""
    seen, answer = [], [_french()]
    monkeypatch.setattr(ai, "ask", lambda _db, **kw: seen.append(kw["content"][0]["text"]) or answer[0])
    doc = _original(client, viewers=f"[{client.staff.object_id}]")
    assert doc["may_translate"] and doc["language"] == "de"
    ask = {"translate": doc["object_id"], "language": "fr"}
    out = client.http.post(f"{DOCS}/compose", json=ask).json()
    assert all(x in seen[0] for x in ("EN 13157", "1'200", "Kran Nr. 100000149", "1. Gegenstand")), "(g)"
    nr = objects.obj_nr(doc["object_id"])
    assert f"Traduction. Le document n° {nr} fait foi." in out["html"], "(a)"
    assert out["signers"] == [] and 'class="sigs"' not in out["html"] and out["differences"] == [], "(c)"
    new = _file(client, out["html"], translates=str(doc["object_id"]), name=out["name"])
    assert doc["object_id"] in [r["object_id"] for r in new["refs"]] and new["language"] == "fr", "(b)"
    assert new["locked"] and not new["may_translate"], "(f)"
    wider = client.http.post(DOCS, files=[("files", ("v.html", out["html"].encode(), "text/html"))], data={
        "art": "Vertrag", "name": "Weiter", "source": "compose", "refs": "[]", "translates": str(doc["object_id"]), "viewers": f"[{client.staff.object_id}, 999999999]"})
    assert wider.status_code == 400 and wider.json()["field"] == "viewers", "(f): ein weiteres Schloss als das Original"
    r = client.http.post(f"{DOCS}/compose", json={"translate": new["object_id"], "language": "en"})
    assert r.status_code == 400 and r.json()["field"] == "translate" and nr in r.json()["detail"], "(e)"
    answer[0] = _french(intro=["Prix CHF 1'300 dès le 01.03.2027."])
    said = client.http.post(f"{DOCS}/compose", json=ask).json()["differences"]
    assert len(said) == 2 and "«200»" in said[0] and "«300»" in said[1], "(d)"


def test_only_a_composed_paper_is_translated(db, client):
    """Bug-Formen: (a) ein Scan, (b) ein Papier des ERP (Rechnung, Lieferschein), (c) in dieselbe Sprache, (d) ohne Sprache; (e) beim
    Freigeben hängt sich etwas an einen Scan als «Übersetzung»."""
    def made(source, mime="text/html", raw=b"<html></html>"):
        doc, _ = documents.file(db, raw=raw + str(random.random()).encode(), filename="x", mime=mime, art="X", name="X", source=source,
                                refs=[], actor=client.staff)
        return doc.object_id
    scan = made("scan", "application/pdf", b"%PDF-1.4\n")
    for nr in (scan, made("order")):
        r = client.http.post(f"{DOCS}/compose", json={"translate": nr, "language": "fr"})
        assert r.status_code == 400 and r.json()["field"] == "translate", "(a) (b)"
    doc = _original(client)
    for more in ({"language": "de"}, {}):
        r = client.http.post(f"{DOCS}/compose", json={"translate": doc["object_id"], **more})
        assert r.status_code == 400 and r.json()["field"] == "language", "(c) (d)"
    r = client.http.post(DOCS, data={"art": "V", "name": "V", "source": "compose", "refs": "[]", "translates": str(scan)},
                         files=[("files", ("v.html", f"<p>{random.random()}</p>".encode(), "text/html"))])
    assert r.status_code == 400 and r.json()["field"] == "translates", "(e)"


def test_the_text_comes_back_from_the_frozen_paper(db):
    """Was gesetzt wurde, liest ``read_back`` wieder – auch über mehrere Seiten; Kopf, Fuss und Unterschriften gehören nicht dazu."""
    paper = composing.Paper(art="Vertrag", name="N", title="Titel & mehr", intro=["Eins.", "Zwei <3>."], sections=[
        composing.Section(title=f"{i}. Teil", paragraphs=["Satz. " * 100], bullets=["Punkt A", "Punkt B"]) for i in range(1, 8)])
    signer = new_person(db, "user", first_name="Hans")
    html = composing.render(db, paper, [{"object_id": signer.object_id, "name": signer.display_name}])
    back = translating.read_back(Document(art="Vertrag", name="N"), html)
    tidy = [composing.Section(title=s.title, paragraphs=[p.strip() for p in s.paragraphs], bullets=s.bullets) for s in paper.sections]
    assert (back.title, back.intro, back.sections) == (paper.title, paper.intro, tidy)


# ── Rechtstexte ────────────────────────────────────────────────────────────────────────────────────


def _translated():
    return [(kind, lang, file) for kind in legal.KINDS for lang in OTHERS for file in sorted((legal.DIR / kind / lang).glob("*.md"))]


def _lines(text):
    """Je Zeile ihre Art (leer, Titel, Abschnitt, Punkt, Text) und was sich nie ändert: Zahlen und Platzhalter."""
    return [(re.match(r"(#+ |- |)", line).group(1) if line else None, sorted(re.findall(r"\d+(?:[.,]\d+)?|\{\{\w+\}\}", line)))
            for line in text.rstrip("\n").split("\n")]


def test_every_translation_has_the_shape_and_the_numbers_of_the_german_text():
    """Zeile für Zeile: gleiche Gliederung, gleiche Zahlen, gleiche Platzhalter. Bug-Form: ein vergessener Absatz, eine Frist von 14 statt
    30 Tagen."""
    found = _translated()
    assert {(k, lang) for k, lang, _f in found} == {(k, lang) for k in legal.KINDS for lang in OTHERS}
    for kind, _lang, file in found:
        german = (legal.DIR / kind / file.name).read_text(encoding="utf-8")
        assert _lines(file.read_text(encoding="utf-8")) == _lines(german), file


def test_a_translation_stands_only_beside_its_own_german_text(db, client):
    """►► Die Seite zeigt nie die Übersetzung eines anderen Texts. ◄◄ Bug-Formen: (a) die geltenden AGB sind im ERP geändert, die Seite
    zeigt trotzdem die Übersetzung der Vorlage; (b) der Kopfsatz fehlt; (c) Deutsch verändert sich; (d) eine Fassung ohne Übersetzung
    bricht; (e) das Impressum bleibt deutsch."""
    house, german = _house(db), (legal.DIR / "agb" / "2027-01-01.md").read_text(encoding="utf-8")

    def publish(raw):
        doc, _ = documents.file(db, raw=raw.encode(), filename="agb.md", mime="text/markdown", art="AGB", name="AGB", source="compose",
                                refs=[], actor=client.staff, facts={"valid_from": "2027-01-01"})
        documents.set_field(db, document_object_id=doc.object_id, object_id=house.object_id, part=None, field="company.agb")

    def page(kind, lang):
        r = client.http.get(f"/api/v1/public/legal/{kind}", params={"lang": lang})
        assert r.status_code == 200, r.text
        return r.json()

    head = "Traduction à titre d’information. Seule la version allemande fait foi."
    publish(german)
    fr, de = page("agb", "fr"), page("agb", "de")
    assert fr["language"] == "fr" and '<html lang="fr"' in fr["html"] and fr["title"] == "Conditions générales"
    assert head in fr["html"] and "{{" not in fr["html"], "(b)"
    assert de["language"] == "de" and "Traduction" not in de["html"] and "1. Geltung" in de["html"], "(c)"
    publish(german.replace("30 Tage", "20 Tage", 1))
    changed = page("agb", "fr")
    assert changed["language"] == "de" and "1. Geltung" in changed["html"] and head not in changed["html"], "(a)"
    publish((legal.DIR / "agb" / "2026-11-28.md").read_text(encoding="utf-8"))
    assert page("agb", "it")["language"] == "de", "(d)"
    assert page("impressum", "en")["title"] == "Legal notice", "(e)"


def test_the_offer_names_the_page_in_its_language():
    with tongue.speaking("it"):
        assert legal.page_url(legal.AGB).endswith("/agb?lang=it")
    assert legal.page_url(legal.AGB).endswith("/agb")
