"""►►► **Verfassen, Senden, Unterschreiben** – gegen ihre Fehlerform geprüft. ◄◄◄"""

import base64
import io
import json
import random
from types import SimpleNamespace

import pytest
from app.domain.errors import Rejected

from app.domain import document_states as st
from app.models import Document, MailLink, Message
from app.services import ai, composing, documents, signing
from tests.runner import session
from tests.factories import house as _house, send as _send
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
    """Ein verfasstes Papier mit dem Block von ``signer`` – freigegeben, noch niemand gebeten."""
    html = composing.render(db, _paper(), [{"object_id": signer.object_id, "name": signer.display_name}])
    doc, _ = documents.file(db, raw=html.encode(), filename="v.html", mime="text/html", art="Vertrag",
                            name=f"Wartung {random.random()}", source="compose", refs=[], actor=staff)
    return doc


def _ask(db, doc, people, staff):
    """«Senden» an Personen mit einem Block auf dem Papier – sie werden gebeten; je Empfänger
    (Dokument, Person der Seite) – wer den Link seiner Mail öffnet."""
    return [_seat(db, m) for m in _send(db, doc, people, staff)]


def _seat(db, msg):
    """Wer auf der Seite einer Mail ist und welches Dokument sie zeigt (``mail_link``)."""
    from app.models import MailLink
    from app.services import mail_link
    link = db.query(MailLink).filter(MailLink.message_id == msg.id).one()
    (doc,) = mail_link.documents(db, link)
    return doc, mail_link.person(db, link)


def test_compose_goes_through_the_gate_and_sets_the_paper(db, monkeypatch):
    """Bug-Formen: (a) Verfassen ruft die KI am Tor vorbei; (b) das Papier steht nicht in der
    Vorlage; (c) wen die KI selbst nennt, bekommt einen Block (das Feld ist leer)."""
    staff = _person(db)
    calls = []

    class Fake:
        def __init__(self):
            self.messages = SimpleNamespace(parse=lambda **kw: calls.append(kw) or SimpleNamespace(
                parsed_output=_paper([{"object_id": 999_999_998, "function": "erfunden"}]), stop_reason="end_turn",
                usage=SimpleNamespace(input_tokens=1, output_tokens=1)))
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "spent_today", lambda db: 0.0)
    monkeypatch.setattr(ai, "_client", lambda *a: Fake())
    paper = composing.compose(db, actor=staff, turns=[composing.Turn(who="user", text="Vertrag")],
                              current=None, chosen=[])
    assert paper and calls and calls[0]["model"] == ai.TASKS["compose"].model, "(a)"
    html = composing.render(db, paper, [])
    assert "Wartungsvertrag" in html and 'class="sheet legal a4 paper"' in html, "(b)"
    assert composing.who_signs(paper, []) == [], "(c) die KI nimmt niemanden dazu"


def test_send_sign_and_the_signature_stands_on_the_paper(db):
    """Bug-Formen: (a) ohne Unterschrift gilt es schon; (b) die Unterschrift steht nicht auf
    dem Papier; (c) zweimal unterschreiben geht; (d) der Link läuft ab."""
    staff, signer = _person(db), _person(db, "user", "Hans")
    doc = _composed(db, staff, signer)
    (msg,) = _send(db, doc, [signer], staff)
    assert documents.status_of(doc, documents.signatures_of(db, [doc.id])[doc.id]) == st.UNTERSCHRIFT_ANGEFRAGT, "(a)"
    assert db.query(Message).filter(Message.id == msg.id).first() is not None
    link = _seat(db, msg)
    assert link == (doc, signer.object_id)
    assert signing.view(db, *link)["actions"] == ["sign", "decline"]
    signing.sign(db, *link, _png())
    view = signing.view(db, *link)
    assert view["status"] == st.FREIGEGEBEN and "data:image/png;base64" in view["html"], "(b)"
    # Inhaber 07.12.2026: online unterschrieben steht das Datum in EINER Zeile vor der Unterschrift.
    at = view["html"].index('alt="Unterschrift"')
    assert '<span style="white-space:nowrap">' in view["html"][at - 80:at], "(b) Datum in einer Zeile davor"
    with pytest.raises(Rejected) as e:
        signing.sign(db, *link, _png())
    assert e.value.status == 409, "(c)"
    assert not hasattr(MailLink, "expires_at"), "(d) ein Link hat kein Ablaufdatum"


def test_declined_is_the_end_and_deleted_is_a_note(db):
    """Bug-Formen: (a) nach einer Ablehnung unterschreibt noch jemand; (b) ein gelöschtes
    Dokument wirft einen Fehler statt eines Hinweises (410)."""
    staff, a, b = _person(db), _person(db, "user", "A"), _person(db, "user", "B")
    doc = _composed(db, staff, a)
    la, lb = _ask(db, doc, [a, b], staff)
    signing.decline(db, *la, "Preis stimmt nicht")
    assert documents.status_of(doc, documents.signatures_of(db, [doc.id])[doc.id]) == st.ABGELEHNT
    assert signing.view(db, *lb)["actions"] == [], "(a)"
    for r in documents.refs_of(db, [doc.id])[doc.id]:
        r.is_active = False
    db.flush()
    documents.delete(db, doc, "Entwurf verworfen", staff)
    with pytest.raises(Rejected) as e:
        signing.usable(db, [la[0]])
    assert e.value.status == 410, "(b)"


def test_a_signature_must_be_a_real_png(db):
    staff, signer = _person(db), _person(db, "user")
    doc = _composed(db, staff, signer)
    (link,) = _ask(db, doc, [signer], staff)
    for bad in ("", "data:image/png;base64,AAAA", "data:text/html;base64,PGI+"):
        with pytest.raises(Rejected):
            signing.sign(db, *link, bad)


def test_a_kept_signature_is_the_persons_own_and_the_paper_keeps_its_copy(db):
    """Die hinterlegte Unterschrift (Inhaber 07.12.2026). Bug-Formen: (a) kein echtes PNG wird
    hinterlegt; (b) ersetzen oder entfernen ändert ein unterschriebenes Papier; (c) die Seite weiss
    nicht, wem der Link gilt – sie böte die Unterschrift jedem Angemeldeten an; (d) eine andere
    Person als sie selbst kann sie ändern (die Route ist ihre eigene, kein Gegenstück im ERP)."""
    from app.domain import policy
    staff, signer = _person(db), _person(db, "user", "Hans")
    for bad in ("", "data:image/png;base64,AAAA"):
        with pytest.raises(Rejected):
            signing.keep(signer, bad)
    assert signer.signature is None, "(a)"
    signing.keep(signer, _png())
    db.flush()
    kept = signing.mine(signer)
    assert kept and kept.startswith("data:image/png;base64,")
    doc = _composed(db, staff, signer)
    (link,) = _ask(db, doc, [signer], staff)
    assert link[1] == signer.object_id, "(c)"
    signing.sign(db, *link, kept)
    before = signing.view(db, *link)["html"]
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (60, 20), (200, 20, 20)).save(buf, format="PNG")
    signing.keep(signer, "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode())
    assert signing.view(db, *link)["html"] == before, "(b) ersetzt"
    signing.keep(signer, None)
    db.flush()
    assert signing.mine(signer) is None and signing.view(db, *link)["html"] == before, "(b) entfernt"
    for m in ("GET", "PUT", "DELETE"):
        assert isinstance(policy.SELF_SERVICE[f"{m} /api/v1/auth/me/signature"], policy.SelfOnly), "(d)"


def test_a_written_paper_is_true_a4_with_its_head_on_every_page(db):
    """Befund 06.12.2026 (Arbeitsvertrag): Bug-Formen: (a) die Seiten heissen «Seite 1/2» statt
    «Seite 1 von 2»; (b) nur die erste Seite trägt Kopf, Nummer und Datum; (c) der Unterzeichner
    steht ohne Partei und Funktion da; (d) die Nummer fehlt auf dem freigegebenen Papier; (e) am
    Handy schrumpft das Blatt zu einem kurzen Streifen statt A4 zu bleiben."""
    from app.services import a4
    staff, signer = _person(db), _person(db, "user", "Thomas")
    long = [composing.Section(title=f"{i}. Abschnitt", paragraphs=["Satz. " * 120]) for i in range(1, 6)]
    paper = composing.Paper(art="Arbeitsvertrag", name="T", title="Arbeitsvertrag", sections=long,
                            signers=[{"object_id": signer.object_id, "party": "Arbeitnehmer",
                                      "function": "Servicemechaniker"}])
    html = composing.render(db, paper, composing.who_signs(paper, [signer]))
    n = html.count('class="sheet legal a4 paper"')
    assert n >= 2 and f"Seite 1 von {n}" in html and f"Seite {n} von {n}" in html, "(a)"
    assert html.count(a4.NR_MARK) == n and html.count('class="meta num"') == n, "(b)"
    assert "Arbeitnehmer" in html and "Servicemechaniker" in html and "Datum, Unterschrift" in html, "(c)"
    assert "Ort" not in html.split('class="sigs"')[-1], "(c) kein Ort am Block"
    doc, _ = documents.file(db, raw=html.encode(), filename="v.html", mime="text/html", art="Vertrag",
                            name=f"AV {random.random()}", source="compose", refs=[], actor=staff)
    (link,) = _ask(db, doc, [signer], staff)
    shown = signing.view(db, *link)["html"]
    assert f"Nr. {doc.object_id}{a4.SEP}" in shown and a4.NR_MARK not in shown, "(d)"
    assert ".sheet{zoom:" in html and "min-height:0" not in html, "(e)"


def test_the_field_unterschreiben_is_the_master_and_the_ai_knows_it(db, monkeypatch):
    """Befund 06.12.2026 (Störungsmeldung): zwei Personen im Feld «Unterschreiben», die KI fragte
    nach ihren Namen. Bug-Formen: (a) die KI erfährt nicht, wer im Feld steht; (b) eine Person im
    Feld bekommt keinen Block bzw. keine Funktion aus dem Papier; (c) wer im Feld entfernt wird,
    bleibt auf dem Papier; (d) wen die KI dazu nennt, steht auf dem Papier; (e) eine unbekannte
    Nummer im Feld fällt still weg."""
    staff, lea, hans = _person(db), _person(db, "user", "Leandra"), _person(db, "user", "Hansjakob")
    other = _person(db, "user", "Otto")
    seen = []
    monkeypatch.setattr(composing.ai, "ask", lambda db, **kw: seen.append(kw["content"]) or composing.Paper(
        art="Anleitung", name="x", title="x", signers=[{"object_id": lea.object_id, "function": "Leiterin"},
                                                       {"object_id": other.object_id}]))
    both = composing.chosen(db, [lea.object_id, hans.object_id], field="signers")
    paper = composing.compose(db, actor=staff, turns=[composing.Turn(who="user", text="zwei unterschreiben")],
                              current=None, chosen=both)
    assert any(hans.display_name in c["text"] for c in seen[0]), "(a)"
    out = composing.who_signs(paper, both)
    assert [x["object_id"] for x in out] == [lea.object_id, hans.object_id], "(b) (d)"
    assert out[0]["function"] == "Leiterin", "(b) Funktion aus dem Papier"
    again = composing.who_signs(paper, composing.chosen(db, [hans.object_id], field="signers"))
    assert [x["object_id"] for x in again] == [hans.object_id], "(c)"
    with pytest.raises(Rejected) as e:
        composing.chosen(db, [hans.object_id, 999_999_998], field="signers")
    assert e.value.status == 400 and e.value.field == "signers", "(e)"


@pytest.fixture
def client(db):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.core.auth import require_employee
    from app.core.database import get_db
    from app.routers import communication, documents as router
    db.commit = db.flush            # zurückrollbar bleiben
    staff = _person(db)
    app = FastAPI()
    from app.main import rejected_handler
    app.include_router(router.router)
    app.include_router(communication.router)
    app.add_exception_handler(Rejected, rejected_handler)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[require_employee] = lambda: staff
    return SimpleNamespace(http=TestClient(app), staff=staff)


def test_a_signature_is_asked_only_when_sent(db, client):
    """►►► **Um eine Unterschrift gebeten wird erst mit «Senden».** ◄◄◄ Befund 06.12.2026: wer
    bei der Freigabe ohne E-Mail «unterschreiben» sollte, stand für immer auf «Unterschrift
    angefragt»; die Blöcke auf dem Papier und die Liste der Unterzeichner waren zwei Listen.
    Bug-Formen: (a) die Freigabe legt noch eine Unterschrift an (Feld ``signers``); (b) «Senden»
    nennt nicht die Personen der Blöcke (``signers``); (c) wer keine E-Mail hat,
    wird trotzdem um die Unterschrift gebeten; (d) die Mail an eine Person mit Block legt keine an; (e) ein
    Vorschlag mit unbekannter Nummer in ``current.signers`` fällt still weg statt abgewiesen
    (Feld ``current``); (f) ein altes Papier im Browser (nur Namen) bricht das Verfassen."""
    hans, mute = _person(db, "user", "Hans"), _person(db, "user", "Stumm")
    mute.email = ""
    db.flush()
    paper = {"art": "Vertrag", "name": f"V {random.random()}", "title": "Vertrag mit Hans",
             "signers": [{"object_id": hans.object_id, "party": "Auftraggeber"},
                         {"object_id": mute.object_id}]}
    r = client.http.post("/api/v1/erp/documents/compose", json={"current": paper})
    assert r.status_code == 200, r.text
    assert [x["object_id"] for x in r.json()["signers"]] == [hans.object_id, mute.object_id]
    r = client.http.post("/api/v1/erp/documents", data={
        "art": "Vertrag", "name": paper["name"], "source": "compose", "refs": "[]",
        "signers": json.dumps([hans.object_id])},
        files=[("files", ("v.html", r.json()["html"].encode(), "text/html"))])
    assert r.status_code == 201, r.text
    d = r.json()["document"]
    assert {x["state"] for x in d["signers"]} == {"open"} and d["status"] == st.UNTERSCHRIFT_OFFEN, "(a)"
    assert [x["object_id"] for x in d["signers"]] == [hans.object_id, mute.object_id], "(b)"
    nr = d["object_id"]
    from app.domain import communication as dc
    from app.models import Mailbox
    from app.services import mailbox, sites
    channel = dc.company(sites.find_operator(db).object_id)
    if mailbox.usable(db, channel) is None:
        db.add(Mailbox(channel=channel, address=f"info+{channel}@example.ch",
                       owner_object_id=client.staff.object_id, token="x"))
        db.flush()

    def mail(to):
        return client.http.post("/api/v1/erp/messages", json={
            "channel": channel, "to": [to.object_id], "subject": "Vertrag", "body": "Gerne.",
            "documents": [nr]})
    mail(mute)
    doc = db.query(Document).filter(Document.object_id == nr).one()
    assert documents.signatures_of(db, [doc.id])[doc.id] == [], "(c)"
    r = mail(hans)
    assert r.status_code == 200, r.text
    r = client.http.get(f"/api/v1/erp/documents/{nr}")
    assert [x["object_id"] for x in r.json()["signers"] if x["state"] == "asked"] == [hans.object_id], "(d)"
    assert r.json()["status"] == st.UNTERSCHRIFT_ANGEFRAGT, "(d)"
    bad = {**paper, "signers": [{"object_id": 999_999_998}]}
    r = client.http.post("/api/v1/erp/documents/compose", json={"current": bad})
    assert r.status_code == 400 and r.json().get("field") == "current", "(e)"
    old = {**paper, "signers": ["Hans Muster", {"name": "Hans Muster"}]}
    r = client.http.post("/api/v1/erp/documents/compose", json={"current": old})
    assert r.status_code == 200 and r.json()["signers"] == [], "(f)"


def test_a_compose_proposal_carries_reference_and_lock_for_the_draft(db, client):
    """Befund 07.12.2026 (Arbeitsvertrag über Claude): Unterzeichner, Referenz und «vertraulich»
    liessen sich nicht mitgeben. Bug-Formen: (a) Verfassen nimmt ``refs``/``viewers`` nicht an;
    (b) eine unbekannte Referenz geht still durch statt abgewiesen (Feld ``refs``); (c) eine Nummer
    hinter dem Schloss, die keine Person ist, geht durch (Feld ``viewers``; Personen von aussen
    dürfen darin stehen, Senden U20); (d) Verfassen
    speichert dabei etwas."""
    hans = _person(db, "user", "Hans")
    paper = {"art": "Arbeitsvertrag", "name": f"AV {random.random()}", "title": "Arbeitsvertrag Hans"}
    before = db.query(Document).count()
    r = client.http.post("/api/v1/erp/documents/compose", json={
        "current": paper, "signers": [hans.object_id], "refs": [hans.object_id],
        "viewers": [client.staff.object_id]})
    assert r.status_code == 200, r.text
    assert [x["object_id"] for x in r.json()["signers"]] == [hans.object_id], "(a)"
    r = client.http.post("/api/v1/erp/documents/compose", json={"current": paper, "refs": [999_999_998]})
    assert r.status_code == 400 and r.json().get("field") == "refs", "(b)"
    r = client.http.post("/api/v1/erp/documents/compose", json={"current": paper, "viewers": [hans.object_id]})
    assert r.status_code == 200, "Hans von aussen darf hinter dem Schloss stehen."
    r = client.http.post("/api/v1/erp/documents/compose", json={"current": paper, "viewers": [999_999_998]})
    assert r.status_code == 400 and r.json().get("field") == "viewers", "(c)"
    assert db.query(Document).count() == before, "(d)"


def test_every_composed_paper_has_a_title_of_its_own(db, client, monkeypatch):
    """►►► **Jedes verfasste Papier hat einen Titel** (Inhaber 08.12.2026) – frei, aus dem Kontext,
    nie leer und nie nur die Art; er steht als Überschrift unter dem blassen Wort. ◄◄◄ Bug-Formen:
    (a) ein fertiges Papier ohne Titel geht durch; (b) der Titel «vertrag» bei der Art «Vertrag»
    geht durch (Gross/Klein, Leerzeichen); (c) die Abweisung nennt ihr Feld nicht; (d) in einer
    Runde mit der KI fehlt der Satz in der Antwort; (e) der Titel steht nicht als Überschrift auf
    dem Papier."""
    base = {"art": "Vertrag", "name": f"V {random.random()}"}
    for title, form in (("", "(a)"), ("  vertrag ", "(b)")):
        r = client.http.post("/api/v1/erp/documents/compose", json={"current": {**base, "title": title}})
        assert r.status_code in (400, 422), form
        assert r.json().get("field") == "current.title", "(c)"
    r = client.http.post("/api/v1/erp/documents/compose", json={"current": {**base, "title": "Vertrag mit Hans"}})
    assert r.status_code == 200, r.text
    assert r.json()["html"].count('<h2 class="ptitle">Vertrag mit Hans</h2>') == 1, "(e)"
    untitled = _paper().model_copy(update={"title": ""})
    monkeypatch.setattr(composing, "compose", lambda *a, **k: untitled)
    r = client.http.post("/api/v1/erp/documents/compose",
                         json={"turns": [{"who": "user", "text": "Vertrag"}]})
    assert r.status_code == 200 and "braucht einen Titel" in r.json()["reply"], "(d)"


def test_signature_lines_stand_level_and_text_is_justified(db):
    """Inhaber 08.12.2026: der Block wie bisher, in gewöhnlicher Schrift; die Zeile «Partei · Firma»
    steht in JEDEM Block, auch leer – so liegen alle Linien auf einer Höhe; der Text im Blocksatz.
    Bug-Formen: (a) ein Block ohne Partei lässt die Zeile weg; (b) die Zeile ist in Grossbuchstaben;
    (c) Absätze stehen linksbündig; (d) über den Blöcken steht eine Überschrift (Inhaber 09.12.2026: der
    Abstand trennt sie vom Text)."""
    a, b = _person(db, "user", "Anna"), _person(db, "user", "Beat")
    html = composing.render(db, _paper(),
                            [{"object_id": a.object_id, "name": a.display_name, "party": "Auftraggeber"},
                             {"object_id": b.object_id, "name": b.display_name}])
    assert html.count('<div class="who">') == 2 and '<div class="who"></div>' in html, "(a)"
    assert "<h3>Unterschriften</h3>" not in html and "<h3></h3>" not in html, "(d) keine Überschrift über den Blöcken"
    who = html.split(".sigs .who{", 1)[1].split("}", 1)[0]
    assert "uppercase" not in who and "letter-spacing" not in who, "(b)"
    legal = html.split(".legal p,.legal li{", 1)[1].split("}", 1)[0]
    assert "text-align:justify" in legal and "hyphens:auto" in legal, "(c)"


def test_pages_are_computed_like_the_browser_lays_them_out():
    """Befund 07.12.2026 (Arbeitsvertrag): die Unterschriften standen allein auf Seite 3, obwohl auf
    Seite 2 Platz war – geschätzt mit 96 Zeichen je Zeile, der Browser setzt ~105. Bug-Formen:
    (a) eine Zeile wird geschätzt statt mit den Breiten der Schrift gerechnet (im Browser gemessen:
    dieser Absatz braucht 10 Zeilen); (b) die Unterschriften sind kleiner gerechnet, als sie stehen
    (zwei Reihen ≈ 46 + 2 × 131 + 38 px, im Browser gemessen); (c) ein Zeichen ohne Breite zählt nichts."""
    from app.services import a4
    t = ("Der Arbeitnehmer führt seine Arbeit sorgfältig aus und hält die Sicherheitsvorschriften "
         "ein. Der Arbeitgeber stellt die nötige Schutzausrüstung zur Verfügung. Der Arbeitnehmer "
         "ist verpflichtet, sie zu tragen. ") * 5
    assert a4._lines(t, 12, 400, a4._TEXT_W) == 10, "(a)"
    assert a4._need([("sig", "0"), ("sig", "1"), ("sig", "2")]) >= 46 + 2 * 131 + 38, "(b)"
    assert a4._width("中", 12, 400) > a4._width("a", 12, 400), "(c)"


def _two(db, staff, other):
    """Ein Vertrag mit zwei Blöcken: ich und ``other`` – freigegeben, an ``other`` gehängt."""
    html = composing.render(db, _paper(), [{"object_id": staff.object_id, "name": staff.display_name},
                                           {"object_id": other.object_id, "name": other.display_name}])
    doc, _ = documents.file(db, raw=html.encode(), filename="v.html", mime="text/html", art="Vertrag",
                            name=f"Wartung {random.random()}", source="compose",
                            refs=[documents.RefIn(object_id=other.object_id)], actor=staff)
    return doc


def _row(db, doc, me, who):
    from app.routers.documents import detail
    return next(x for x in detail(db, doc, me).signers if x.object_id == who.object_id)


def test_one_list_of_signers_says_what_can_happen(db):
    """►► **Eine Liste der Unterzeichner** (Inhaber 13.12.2026): je Block Stand und Handlung, die
    Oberfläche rechnet nichts. Bug-Formen: (a) jemand anders, noch offen, hat kein «Anfragen»;
    (b) ich selbst bekomme «Anfragen» statt «Unterschreiben»; (c) wer schon angefragt ist, hat
    noch einen Knopf (Erinnern gibt es nicht); (d) wer keine E-Mail hat, bekommt «Anfragen»;
    (e) ich unterschreibe im ERP nicht – oder ein zweites Mal; (f) wer keinen Block hat,
    unterschreibt im ERP. ◄◄"""
    me, hans, mute = _person(db), _person(db, "user", "Hans"), _person(db, "user", "Stumm")
    mute.email = ""
    db.flush()
    doc = _two(db, me, hans)
    assert _row(db, doc, me, hans).actions == ["ask"], "(a)"
    assert _row(db, doc, me, me).actions == ["sign"], "(b)"
    _ask(db, doc, [hans], me)
    row = _row(db, doc, me, hans)
    assert row.state == "asked" and row.actions == [], "(c)"
    lonely = _composed(db, me, mute)
    assert _row(db, lonely, me, mute).actions == [], "(d)"
    signing.sign_here(db, doc, me, _png())
    mine = _row(db, doc, me, me)
    assert mine.state == "signed" and mine.actions == [], "(e)"
    with pytest.raises(Rejected):
        signing.sign_here(db, doc, me, _png())
    with pytest.raises(Rejected):
        signing.sign_here(db, lonely, me, _png())                  # (f) kein Block von mir
    assert documents.status_of(doc, documents.signatures_of(db, [doc.id])[doc.id]) \
        == st.UNTERSCHRIFT_ANGEFRAGT


def test_a_scan_signed_by_hand_replaces_the_original_with_references_only(db):
    """►►► **Von Hand fertig unterschrieben** (Inhaber 13.12.2026): der Scan löst das Original
    ab – nur Referenzen, in einer Anfrage. ◄◄◄ Bug-Formen: (a) der Scan übernimmt die Referenzen
    nicht – oder das Original hängt noch an der Person (zwei Verträge); (b) das Original hängt
    nicht am Scan; (c) das Schloss geht verloren; (d) das Original wartet weiter auf
    Unterschriften (Zustand, Knöpfe) – oder ein alter Link lässt noch unterschreiben; (e) ein
    Pflichtfeld zieht um; (f) die Referenz am Original entfernt macht es nicht rückgängig;
    (g) ein zweites Ablösen desselben Originals geht durch."""
    from app.models import DocumentRef
    me, hans = _person(db), _person(db, "user", "Hans")
    doc = _two(db, me, hans)
    doc.viewers = [me.object_id, hans.object_id]
    db.add(DocumentRef(document_id=doc.id, object_id=me.object_id, field="time.proof", part="time:1"))
    db.flush()
    seat = _ask(db, doc, [hans], me)[0]
    scan, _ = documents.file(db, raw=b"%PDF-1.4 scan " + str(random.random()).encode(),
                             filename="s.pdf", mime="application/pdf", art="Vertrag",
                             name="Wartung (unterschrieben)", source="scan", refs=[], actor=me)
    documents.replace(db, scan, doc.object_id, me)
    new = {r.object_id for r in documents.refs_of(db, [scan.id])[scan.id]}
    old = documents.refs_of(db, [doc.id])[doc.id]
    assert hans.object_id in new and hans.object_id not in {r.object_id for r in old}, "(a)"
    assert scan.object_id in {r.object_id for r in old}, "(b)"
    assert scan.viewers == [me.object_id, hans.object_id], "(c)"
    at = documents.hanging_at(db, [doc.id])[doc.id]
    assert at == scan.object_id
    assert documents.status_of(doc, documents.signatures_of(db, [doc.id])[doc.id], at) == st.FREIGEGEBEN, "(d)"
    assert all(x.actions == [] for x in (_row(db, doc, me, me), _row(db, doc, me, hans))), "(d)"
    assert signing.view(db, *seat)["actions"] == [] and signing.view(db, *seat)["hangs_at"] == at, "(d)"
    with pytest.raises(Rejected):
        signing.sign(db, seat[0], seat[1], _png())
    assert any(r.field == "time.proof" for r in old), "(e)"
    with pytest.raises(Rejected):
        documents.replace(db, scan, doc.object_id, me)                # (g)
    back = next(r for r in old if r.object_id == scan.object_id)
    documents.detach(db, doc, back.id)
    assert _row(db, doc, me, me).actions == ["sign"], "(f)"


def test_a_signature_by_the_link_is_confirmed_by_mail(db):
    """Auf der Seite unterschrieben: eine Mail an die hinterlegte Adresse, vom selben Postfach, mit dem Schloss des Dokuments –
    im ERP unterschrieben keine (dort ist die Person angemeldet)."""
    from app.routers import public_documents
    from app.schemas.documents import SignIn
    staff, signer = _person(db), _person(db, "user", "Hans")
    signer.language = "en"
    doc = _composed(db, staff, signer)
    (msg,) = _send(db, doc, [signer], staff)
    link = db.query(MailLink).filter(MailLink.message_id == msg.id).one()
    last = db.query(Message.id).order_by(Message.id.desc()).first()[0]
    public_documents.sign(link.token, doc.object_id, SignIn(image=_png()), db=db, login=None)
    [mail] = db.query(Message).filter(Message.id > last).all()
    assert mail.outgoing and mail.channel == msg.channel and mail.viewers is None
    assert str(doc.object_id) in mail.subject and "was signed on" in mail.body and signer.display_name in mail.body
    with pytest.raises(Rejected):
        signing.sign_by_link(db, link, doc, signer.object_id, _png())
    assert db.query(Message).filter(Message.id > mail.id).count() == 0
    signer.last_name = "Verschlossen"                          # anderer Block, sonst wäre es dasselbe Papier
    db.flush()
    locked = _composed(db, staff, signer)
    locked.viewers = [staff.object_id, signer.object_id]
    db.flush()
    (ask,) = _send(db, locked, [signer], staff)
    link = db.query(MailLink).filter(MailLink.message_id == ask.id).one()
    signing.sign_by_link(db, link, locked, signer.object_id, _png())
    [mail] = db.query(Message).filter(Message.id > ask.id).all()
    assert mail.viewers == locked.viewers
    here = _composed(db, staff, staff)
    signing.sign_here(db, here, staff, _png())
    assert db.query(Message).filter(Message.id > mail.id).count() == 0
