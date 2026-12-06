"""►►► **Verfassen, Senden, Unterschreiben** – gegen ihre Fehlerform geprüft. ◄◄◄"""

import base64
import io
import random
from types import SimpleNamespace

import pytest
from app.domain.errors import Rejected

from app.domain import statuses as st
from app.models import DocumentLink, Message
from app.services import ai, composing, documents, signing
from tests.runner import session
from tests.test_zahlung_ablauf import _house
from tests.factories import new_person


@pytest.fixture
def db():
    """Eine Sitzung mit dem Betreiber – über sein Postfach geht die Mail zum Link."""
    s = session()
    _house(s)
    try:
        yield s
    finally:
        s.rollback()
        s.close()


def _person(db, role="employee", name="Lea"):
    return new_person(db, role, first_name=name)


def _png() -> str:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (60, 20), (20, 20, 20)).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _paper(signers=()):
    return composing.Paper(reply="Hier ist der Vertrag.", art="Vertrag", name="Wartung 2027",
                           title="Wartungsvertrag", intro=["Zwischen den Parteien …"],
                           sections=[composing.Section(title="1. Gegenstand", paragraphs=["Wartung."])],
                           signers=list(signers))


def _composed(db, staff, signer):
    html = composing.render(db, _paper(), [{"object_id": signer.object_id, "name": signer.display_name}])
    doc, _ = documents.file(db, raw=html.encode(), filename="v.html", mime="text/html", art="Vertrag",
                            name=f"Wartung {random.random()}", source="compose", refs=[], actor=staff)
    signing.request(db, doc, [signer.object_id], staff)
    return doc


def test_compose_goes_through_the_gate_and_sets_the_paper(db, monkeypatch):
    """Bug-Formen: (a) Verfassen ruft die KI am Tor vorbei; (b) das Papier steht nicht in der
    Vorlage; (c) ein Name wird zur falschen Person."""
    staff = _person(db)
    calls = []

    class Fake:
        def __init__(self):
            self.messages = SimpleNamespace(parse=lambda **kw: calls.append(kw) or SimpleNamespace(
                parsed_output=_paper(["Niemand Unbekannt"]), stop_reason="end_turn",
                usage=SimpleNamespace(input_tokens=1, output_tokens=1)))
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "spent_today", lambda db: 0.0)
    monkeypatch.setattr(ai, "_client", lambda *a: Fake())
    paper = composing.compose(db, actor=staff, turns=[composing.Turn(who="user", text="Vertrag")],
                              current=None)
    assert paper and calls and calls[0]["model"] == ai.TASKS["compose"].model, "(a)"
    html = composing.render(db, paper, [])
    assert "Wartungsvertrag" in html and 'class="sheet legal a4 paper"' in html, "(b)"
    assert composing.signers_of(db, paper.signers) == [], "(c) kein Treffer ist keine Person"


def test_send_sign_and_the_signature_stands_on_the_paper(db):
    """Bug-Formen: (a) ohne Unterschrift gilt es schon; (b) die Unterschrift steht nicht auf
    dem Papier; (c) zweimal unterschreiben geht; (d) der Link läuft ab."""
    staff, signer = _person(db), _person(db, "user", "Hans")
    doc = _composed(db, staff, signer)
    assert documents.status_of(doc, documents.signatures_of(db, [doc.id])[doc.id]) == st.UNTERSCHRIFT_ANGEFRAGT, "(a)"
    (link,) = signing.send(db, doc, [signer.object_id], "Bitte bis Freitag.", staff)
    assert db.query(Message).filter(Message.id == link.message_id).first() is not None
    assert signing.view(db, link)["actions"] == ["sign", "decline"]
    signing.sign(db, link, _png())
    view = signing.view(db, link)
    assert view["status"] == st.FREIGEGEBEN and "data:image/png;base64" in view["html"], "(b)"
    with pytest.raises(Rejected) as e:
        signing.sign(db, link, _png())
    assert e.value.status == 409, "(c)"
    assert not hasattr(DocumentLink, "expires_at"), "(d) ein Link hat kein Ablaufdatum"


def test_declined_is_the_end_and_deleted_is_a_note(db):
    """Bug-Formen: (a) nach einer Ablehnung unterschreibt noch jemand; (b) ein gelöschtes
    Dokument wirft einen Fehler statt eines Hinweises (410)."""
    staff, a, b = _person(db), _person(db, "user", "A"), _person(db, "user", "B")
    doc = _composed(db, staff, a)
    signing.request(db, doc, [b.object_id], staff)
    la, lb = signing.send(db, doc, [a.object_id, b.object_id], "", staff)
    signing.decline(db, la, "Preis stimmt nicht")
    assert documents.status_of(doc, documents.signatures_of(db, [doc.id])[doc.id]) == st.ABGELEHNT
    assert signing.view(db, lb)["actions"] == [], "(a)"
    for r in documents.refs_of(db, [doc.id])[doc.id]:
        r.is_active = False
    db.flush()
    documents.delete(db, doc, "Entwurf verworfen", staff)
    with pytest.raises(Rejected) as e:
        signing.view(db, la)
    assert e.value.status == 410, "(b)"


def test_a_signature_must_be_a_real_png(db):
    staff, signer = _person(db), _person(db, "user")
    doc = _composed(db, staff, signer)
    (link,) = signing.send(db, doc, [signer.object_id], "", staff)
    for bad in ("", "data:image/png;base64,AAAA", "data:text/html;base64,PGI+"):
        with pytest.raises(Rejected):
            signing.sign(db, link, bad)


def test_a_full_name_becomes_exactly_one_person(db):
    """Bug-Formen: (a) ein ganzer Name findet niemanden; (b) ein Nachname trifft jeden mit ihm."""
    hans = _person(db, "user", "Hansjakob")
    _person(db, "user", "Hansjakob")          # gleicher Vorname, anderer Nachname
    paper = composing.Paper(art="Vertrag", name="x", title="x", signers=[hans.display_name, hans.last_name])
    assert composing.signers_of(db, paper.signers) == [
        {"object_id": hans.object_id, "name": hans.display_name, "party": "", "firm": "",
         "function": ""}], "(a) ganzer Name; (b) ein Nachname trifft niemanden"


def test_a_written_paper_is_true_a4_with_its_head_on_every_page(db):
    """Befund 06.12.2026 (Arbeitsvertrag): Bug-Formen: (a) die Seiten heissen «Seite 1/2» statt
    «Seite 1 von 2»; (b) nur die erste Seite trägt Kopf, Nummer und Datum; (c) der Unterzeichner
    steht ohne Partei und Funktion da; (d) die Nummer fehlt auf dem freigegebenen Papier; (e) am
    Handy schrumpft das Blatt zu einem kurzen Streifen statt A4 zu bleiben."""
    from app.services import a4
    staff, signer = _person(db), _person(db, "user", "Thomas")
    long = [composing.Section(title=f"{i}. Abschnitt", paragraphs=["Satz. " * 120]) for i in range(1, 6)]
    paper = composing.Paper(art="Arbeitsvertrag", name="T", title="Arbeitsvertrag", sections=long,
                            signers=[{"name": signer.display_name, "party": "Arbeitnehmer",
                                      "function": "Servicemechaniker"}])
    html = composing.render(db, paper, composing.signers_of(db, paper.signers))
    n = html.count('class="sheet legal a4 paper"')
    assert n >= 2 and f"Seite 1 von {n}" in html and f"Seite {n} von {n}" in html, "(a)"
    assert html.count(a4.NR_MARK) == n and html.count('class="meta num"') == n, "(b)"
    assert "Arbeitnehmer" in html and "Servicemechaniker" in html and "Ort, Datum" in html, "(c)"
    doc, _ = documents.file(db, raw=html.encode(), filename="v.html", mime="text/html", art="Vertrag",
                            name=f"AV {random.random()}", source="compose", refs=[], actor=staff)
    signing.request(db, doc, [signer.object_id], staff)
    (link,) = signing.send(db, doc, [signer.object_id], "", staff)
    shown = signing.view(db, link)["html"]
    assert f"Nr. {doc.object_id} · " in shown and a4.NR_MARK not in shown, "(d)"
    assert ".paper{zoom:" in html and ".sheet:not(.paper){min-height:0" in html, "(e)"


def test_the_field_unterschreiben_is_the_master_and_the_ai_knows_it(db, monkeypatch):
    """Befund 06.12.2026 (Störungsmeldung): zwei Personen im Feld «Unterschreiben», die KI fragte
    nach ihren Namen. Bug-Formen: (a) die KI erfährt nicht, wer im Feld steht; (b) eine Person im
    Feld bekommt keinen Block bzw. keine Funktion aus dem Papier; (c) wer im Feld entfernt wird,
    bleibt auf dem Papier; (d) ohne Feld (Vorschlag aus Claude) gelten die Namen im Papier nicht."""
    staff, lea, hans = _person(db), _person(db, "user", "Leandra"), _person(db, "user", "Hansjakob")
    seen = []
    monkeypatch.setattr(composing.ai, "ask", lambda db, **kw: seen.append(kw["content"]) or composing.Paper(
        art="Anleitung", name="x", title="x", signers=[{"name": lea.display_name, "function": "Leiterin"}]))
    paper = composing.compose(db, actor=staff, turns=[composing.Turn(who="user", text="zwei unterschreiben")],
                              current=None, chosen=composing.chosen(db, [lea.object_id, hans.object_id]))
    assert any(hans.display_name in c["text"] for c in seen[0]), "(a)"
    out = composing.who_signs(db, paper, [lea.object_id, hans.object_id], asked=True)
    assert [x["object_id"] for x in out] == [lea.object_id, hans.object_id], "(b)"
    assert out[0]["function"] == "Leiterin", "(b) Funktion aus dem Papier"
    again = composing.who_signs(db, paper, [hans.object_id], asked=False)
    assert [x["object_id"] for x in again] == [hans.object_id], "(c)"
    assert [x["object_id"] for x in composing.who_signs(db, paper, None, asked=False)] == [lea.object_id], "(d)"
