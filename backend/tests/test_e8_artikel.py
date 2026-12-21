"""E8 «Artikel mit Fassung» – R3, R9, R19, R20, R21 (T1), R22 (T9), R23, Etikett, Onshape.

Je Regel ein gezielter Test, je Tor eine Gegenprobe (Tor aus → das Falsche ginge durch)."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core import clock
from app.domain import article as art
from app.domain import competences, gates
from app.domain.errors import Conflict, Forbidden, Invalid
from app.models import DocumentRef
from app.services import articles, documents, objects, onshape, pieces, record_labels
from tests.support import after_save

FULL = {"unit": "Stk", "trace": "single", "safety": False, "asset": False, "maturity": "series",
        "spec": ["S355", "5 mm"]}
SAFE = {**FULL, "safety": True}
YES = art.Change("yes", "use_up", None)


@pytest.fixture
def builder(make_person):
    return make_person("employee", competences=[competences.RELEASE])


@pytest.fixture
def second(make_person):
    return make_person("employee", competences=[competences.RELEASE])


@pytest.fixture
def konsole(db, builder, own_company):
    return articles.create(db, builder, "Konsole Heckkran")


def _in_stock(db, who, found):
    """Ein Stück der gültigen Fassung frei bei uns – sonst wäre eine Vorfassung «aufbrauchen» sofort aufgebraucht (E9)."""
    return pieces.receive(db, who, found, pieces.Incoming(origin="found", count=1, reason="Anfangsbestand"))[0]


def _yes(days: int = 30) -> art.Change:
    return art.Change("yes", "use_up", clock.today() + timedelta(days=days))


def test_versions_count_from_one_and_read_as_nr_dash_n(db, builder, konsole):
    """R3: «-1», dann «-2» – lückenlos je Artikel, unter derselben Sperre wie die Vorlage."""
    _, one = articles.release(db, builder, konsole, FULL, "Erste Fassung", None, art.Change())
    _, two = articles.release(db, builder, konsole, {**FULL, "spec": ["S355", "6 mm"]}, "Blech 6 mm", None, _yes())
    assert (one.n, two.n) == (1, 2)
    assert objects.version_nr(konsole.object_id, two.n) == f"{konsole.object_id:09d}-2"


@pytest.mark.parametrize("missing,field", [("trace", "content.trace"), ("safety", "content.safety"),
                                           ("maturity", "content.maturity")])
def test_r9_trace_safety_maturity_are_required_without_default(db, builder, konsole, missing, field, monkeypatch):
    """R9 · T1: Rückverfolgung, sicherheitsrelevant und Reifegrad haben keine Vorbelegung – ohne sie keine Freigabe.
    Gegenprobe: Tor aus → die Fassung mit Lücke ginge durch."""
    assert art.empty()[missing] is None
    content = {**FULL, missing: None}
    with pytest.raises(Invalid) as exc:
        articles.release(db, builder, konsole, content, "Erste", None, art.Change())
    assert exc.value.code == "gate_T1" and exc.value.field == field
    monkeypatch.setattr(gates, "OFF", {"T1"})
    assert articles.release(db, builder, konsole, content, "Erste", None, art.Change())[1].n == 1


def test_t1_without_reason(db, builder, konsole):
    """R21: ohne Grund → der Satz am Feld ``reason``."""
    with pytest.raises(Invalid) as exc:
        articles.release(db, builder, konsole, FULL, " ", None, art.Change())
    assert exc.value.detail == art.NO_REASON and exc.value.field == "reason"


def test_r20_the_second_version_asks_interchangeable_without_default(db, builder, konsole):
    """R20: ab der zweiten Fassung ist «austauschbar?» Pflicht – ohne Antwort keine Freigabe; «Ja» verlangt, was
    mit der Vorfassung geschieht; «aufbrauchen» geht ohne Tag, ein Tag in der Vergangenheit nicht."""
    articles.release(db, builder, konsole, FULL, "Erste", None, art.Change())
    new = {**FULL, "spec": ["anders"]}
    past = clock.today() - timedelta(days=1)
    for change, field in ((art.Change(), "interchangeable"), (art.Change("yes"), "previous"),
                          (art.Change("yes", "use_up", past), "use_up_until")):
        with pytest.raises(Invalid) as exc:
            articles.release(db, builder, konsole, new, "Zweite", None, change)
        assert exc.value.field == field
    assert articles.release(db, builder, konsole, new, "Zweite", None, _yes())[1].n == 2


def test_r20_no_gives_a_new_number_and_the_old_shows_replaced_by(db, builder, konsole):
    """R20: «Nein» (im Zweifel Nein – «Unsicher» gibt es seit 21.12.2026 nicht mehr) → ein neuer Artikel mit Fassung -1; der alte zeigt «ersetzt durch» und ändert sich nicht
    mehr."""
    articles.release(db, builder, konsole, FULL, "Erste", None, art.Change())
    new, version = articles.release(db, builder, konsole, {**FULL, "spec": ["anders gebohrt"]}, "Bohrbild neu",
                                    "Konsole Heckkran B", art.Change("no"))
    assert new.object_id != konsole.object_id and version.n == 1
    assert new.replaces_object_id == konsole.object_id
    assert articles.successor(db, konsole).object_id == new.object_id
    with pytest.raises(Conflict) as exc:
        articles.release(db, builder, konsole, {**FULL, "spec": ["noch anders"]}, "Dritte", None, _yes())
    assert exc.value.code == "replaced" and objects.obj_nr(new.object_id) in exc.value.detail


def test_use_up_until_then_blocked(db, builder, konsole, monkeypatch):
    """§5.5: die Vorfassung «aufbrauchen bis …», danach gesperrt; «Gesperrt» sofort."""
    articles.release(db, builder, konsole, FULL, "Erste", None, art.Change())
    _in_stock(db, builder, konsole)
    articles.release(db, builder, konsole, {**FULL, "spec": ["B"]}, "Zweite", None, _yes(10))
    st = articles.states(db, konsole)
    assert st[2].state == "valid" and st[1].state == "use_up"
    monkeypatch.setattr(clock, "today", lambda: st[1].until + timedelta(days=1))
    assert articles.states(db, konsole)[1].state == "blocked"
    articles.release(db, builder, konsole, {**FULL, "spec": ["C"]}, "Dritte", None, art.Change("yes", "blocked"))
    assert articles.states(db, konsole)[2].state == "blocked"


def test_t9_safety_and_interchangeable_waits_for_a_second_person(db, builder, second, konsole):
    """R22 · T9: sicherheitsrelevant + «austauschbar: Ja» → die neue Fassung wartet, bis eine andere Person bestätigt;
    bis dahin gilt die alte. Wer freigab, kann nicht bestätigen."""
    articles.release(db, builder, konsole, SAFE, "Erste", None, art.Change())
    _in_stock(db, builder, konsole)
    articles.release(db, builder, konsole, {**SAFE, "spec": ["6 mm"]}, "Blech 6 mm", None, _yes())
    st = articles.states(db, konsole)
    assert st[2].state == "waiting" and st[1].state == "valid"
    assert articles.valid(db, konsole).n == 1
    with pytest.raises(Conflict) as exc:
        articles.confirm(db, builder, konsole, 2)
    assert exc.value.code == "gate_T9"
    articles.confirm(db, second, konsole, 2)
    assert articles.valid(db, konsole).n == 2 and articles.states(db, konsole)[1].state == "use_up"
    with pytest.raises(Conflict):                       # genau einmal
        articles.confirm(db, second, konsole, 2)


def test_t9_counterproof_without_the_gate_the_new_version_would_count(db, builder, konsole):
    """Gegenprobe T9: Tor aus → die unbestätigte Fassung gälte sofort."""
    articles.release(db, builder, konsole, SAFE, "Erste", None, art.Change())
    _in_stock(db, builder, konsole)
    articles.release(db, builder, konsole, {**SAFE, "spec": ["6 mm"]}, "Blech 6 mm", None, _yes())
    with gates.off("T9"):
        assert articles.valid(db, konsole).n == 2
    assert articles.valid(db, konsole).n == 1


def test_t9_unticking_safety_does_not_dodge_the_second_person(db, builder, konsole):
    """R22: wer «sicherheitsrelevant» mit der Änderung abwählt, braucht trotzdem die zweite Person."""
    articles.release(db, builder, konsole, SAFE, "Erste", None, art.Change())
    articles.release(db, builder, konsole, {**FULL, "spec": ["6 mm"]}, "Nicht mehr sicherheitsrelevant", None, _yes())
    assert articles.states(db, konsole)[2].state == "waiting"


def test_t9_not_needed_for_a_plain_article(db, builder, konsole):
    articles.release(db, builder, konsole, FULL, "Erste", None, art.Change())
    articles.release(db, builder, konsole, {**FULL, "spec": ["6 mm"]}, "Blech", None, _yes())
    assert articles.valid(db, konsole).n == 2


def test_only_who_can_construct_releases_and_confirms(db, make_person, builder, konsole):
    """R23: ohne «Konstruieren» → Forbidden – beim Freigeben und beim Bestätigen."""
    plain = make_person("employee")
    with pytest.raises(Forbidden):
        articles.release(db, plain, konsole, FULL, "Erste", None, art.Change())
    articles.release(db, builder, konsole, SAFE, "Erste", None, art.Change())
    articles.release(db, builder, konsole, {**SAFE, "spec": ["x"]}, "Zweite", None, _yes())
    with pytest.raises(Forbidden):
        articles.confirm(db, plain, konsole, 2)


def test_nothing_changed_is_no_version(db, builder, konsole):
    articles.release(db, builder, konsole, FULL, "Erste", None, art.Change())
    with pytest.raises(Invalid, match="Nichts geändert"):
        articles.release(db, builder, konsole, FULL, "Nochmals", None, _yes())


def test_a_released_version_and_its_confirmation_never_change(db, builder, second, konsole):
    """R19: Fassung und Bestätigung sind append-only – die Datenbank weist eine Änderung ab. Gegenprobe: ohne
    Trigger ginge sie durch."""
    articles.release(db, builder, konsole, SAFE, "Erste", None, art.Change())
    _, v = articles.release(db, builder, konsole, {**SAFE, "spec": ["x"]}, "Zweite", None, _yes())
    articles.confirm(db, second, konsole, 2)
    for sql in ("UPDATE versions SET content = '{}'::jsonb WHERE id = :i",
                "UPDATE version_confirmations SET confirmed_by = 0 WHERE version_id = :i"):
        with pytest.raises(DBAPIError):
            with db.begin_nested():
                db.execute(text(sql), {"i": v.id})
    with db.begin_nested() as sp:
        db.execute(text("ALTER TABLE versions DISABLE TRIGGER trg_versions_append_only"))
        db.execute(text("UPDATE versions SET reason = 'anders' WHERE id = :i"), {"i": v.id})
        sp.rollback()


def test_diff_names_new_gone_changed():
    """§5.5: der Vergleich zur Vorfassung – neu, weg, geändert."""
    out = {d["field"]: d["kind"] for d in art.diff({**FULL, "hs_code": "8431.49"}, {**FULL, "spec": ["6 mm"],
                                                                                     "origin": "CH"})}
    assert out == {"spec": "changed", "hs_code": "gone", "origin": "new"}


def test_check_says_what_release_would_do(db, builder, konsole):
    """«Prüfen» rechnet dasselbe wie das Freigeben – ohne zu speichern."""
    articles.release(db, builder, konsole, SAFE, "Erste", None, art.Change())
    c = articles.check(db, builder, konsole, {**SAFE, "spec": ["6 mm"]}, "", art.Change("yes", "blocked"))
    assert c.asks_change and c.needs_second and not c.new_number and c.problem == art.NO_REASON
    c = articles.check(db, builder, konsole, {**SAFE, "spec": ["6 mm"]}, "x", art.Change("no"))
    assert c.new_number and not c.needs_second and c.problem is None


def test_step_from_onshape_is_frozen_with_the_release(db, builder, konsole, monkeypatch):
    """§5.5: der STEP-Abzug wird ein Dokument am Artikel; mit der Freigabe steht er im Feld der Fassung und lässt sich
    nicht mehr löschen. Onshape ohne STEP ist eine Lücke."""
    monkeypatch.setattr(onshape, "step", lambda url, version, part: b"ISO-10303-21;\nKONSOLE\nEND-ISO-10303-21;")
    link = {"url": "https://cad.onshape.com/documents/" + "a" * 24 + "/w/" + "b" * 24 + "/e/" + "c" * 24,
            "version": "d" * 24, "part": "JHD"}
    with pytest.raises(Invalid) as exc:
        articles.release(db, builder, konsole, {**FULL, "onshape": link}, "Erste", None, art.Change())
    assert exc.value.field == "content.step"
    doc = articles.fetch_step(db, builder, konsole, link["url"], link["version"], link["part"], "Konsole")
    articles.release(db, builder, konsole, {**FULL, "onshape": link, "step": doc.object_id}, "Erste", None,
                     art.Change())
    ref = db.query(DocumentRef).filter(DocumentRef.document_id == doc.id, DocumentRef.field == "article.step").one()
    assert ref.part == "article:1" and ref.object_id == konsole.object_id
    assert articles.frozen(db, doc) is not None
    with pytest.raises(Conflict):
        documents.delete(db, doc, "weg damit", builder)


def test_the_number_goes_to_onshape_after_saving(db, builder, konsole, monkeypatch):
    """Inhaber 21.12.2026: nach dem Speichern schreibt das ERP die Artikelnummer ans Teil – nie davor."""
    monkeypatch.setattr(onshape, "configured", lambda: True)
    monkeypatch.setattr(onshape, "step", lambda *a: b"ISO-10303-21;\nX2\nEND-ISO-10303-21;")
    written, noted = [], []
    monkeypatch.setattr(onshape, "write_number", lambda url, part, nr: written.append((part, nr)))
    monkeypatch.setattr(articles, "_note", lambda oid, what, payload: noted.append(what))
    link = {"url": "u", "version": "v", "part": "JHD"}
    doc = articles.fetch_step(db, builder, konsole, "u", "v", "JHD", "Konsole")
    articles.release(db, builder, konsole, {**FULL, "onshape": link, "step": doc.object_id}, "Erste", None,
                     art.Change())
    assert written == []
    after_save(db)
    assert written == [("JHD", objects.obj_nr(konsole.object_id))] and noted == ["article.onshape"]


def test_a_failing_onshape_is_noted_and_the_release_stands(db, builder, konsole, monkeypatch):
    """Nichts scheitert still: kann Onshape nicht schreiben, steht es im Verlauf; die Fassung gilt."""
    monkeypatch.setattr(onshape, "configured", lambda: True)
    monkeypatch.setattr(onshape, "step", lambda *a: b"ISO-10303-21;\nX3\nEND-ISO-10303-21;")

    def refuse(*a):
        raise RuntimeError("kein Schreibrecht")
    monkeypatch.setattr(onshape, "write_number", refuse)
    noted = []
    monkeypatch.setattr(articles, "_note", lambda oid, what, payload: noted.append((what, payload["reason"])))
    doc = articles.fetch_step(db, builder, konsole, "u", "v", "JHD", "Konsole")
    articles.release(db, builder, konsole, {**FULL, "onshape": {"url": "u", "version": "v", "part": "JHD"},
                                            "step": doc.object_id}, "Erste", None, art.Change())
    after_save(db)
    assert noted == [("article.onshape_failed", "kein Schreibrecht")] and articles.valid(db, konsole).n == 1


def test_label_shows_nr_dash_n_and_name(db, builder, konsole):
    """Etikett: QR, gross «Nr-n» und der Name, 62 × 29 mm."""
    articles.release(db, builder, konsole, FULL, "Erste", None, art.Change())
    page = articles.label_html(db, konsole, None)
    assert f"{konsole.object_id:09d}-1" in page and "Konsole Heckkran" in page and "62mm 29mm" in page
    assert "<svg" in page


def test_activated_only_for_an_asset(db, builder, konsole):
    """Glossar 26: «aktiviert» der Buchhaltung nur an einem Betriebsmittel."""
    articles.release(db, builder, konsole, FULL, "Erste", None, art.Change())
    with pytest.raises(Invalid) as exc:
        articles.update(db, konsole, {"activated": True})
    assert exc.value.field == "activated"
    articles.release(db, builder, konsole, {**FULL, "asset": True}, "Wird Betriebsmittel", None, _yes())
    assert articles.update(db, konsole, {"activated": True, "acquisition_value": "12'500.00"}).activated


def test_an_overlong_onshape_value_is_refused_never_cut(db, builder, konsole):
    """Leitbild «nie still kürzen»: ein Teil von Onshape über 500 Zeichen wird abgewiesen, am Feld."""
    link = {"url": "https://cad.onshape.com/" + "x" * 600, "version": "v", "part": "p"}
    with pytest.raises(Invalid) as exc:
        art.clean({**FULL, "onshape": link})
    assert exc.value.field == "content.onshape.url"


def test_the_purchase_document_shows_at_the_article(db, builder, konsole):
    """Der Beleg der Anschaffung (Pflichtfeld ``article.purchase``) steht an der Antwort – nur am aktivierten."""
    from app.routers.articles import view
    articles.release(db, builder, konsole, {**FULL, "asset": True}, "Erste", None, art.Change())
    articles.update(db, konsole, {"activated": True})
    doc, _ = documents.file(db, raw=b"%PDF-1.4 Beleg", filename="beleg.pdf", mime="application/pdf", art="Rechnung",
                            name="Beleg", source="file", refs=[], actor=builder)
    documents.set_field(db, document_object_id=doc.object_id, object_id=konsole.object_id, part=None,
                        field=articles.PURCHASE_FIELD)
    assert view(db, konsole, builder).purchase.object_id == doc.object_id


def test_the_article_is_a_record_with_a_number(db, builder, konsole):
    """Die Registry kennt den Artikel: Nummer, Name, Suche – auch «Nr-n»."""
    articles.release(db, builder, konsole, FULL, "Erste", "Konsole HK", art.Change())
    assert record_labels.labels(db, [konsole.object_id])[konsole.object_id].name == "Konsole HK"
    assert konsole.object_id in record_labels.numbers(db, "Konsole HK")
    assert [a.object_id for a in articles.listing(db, f"{konsole.object_id}-1")] == [konsole.object_id]


def test_routes_release_check_confirm_label(db, builder, second, monkeypatch):
    """Die Routen: anlegen, prüfen, freigeben, bestätigen, Etikett."""
    from app.core.auth import get_current_user
    from app.core.database import get_db
    from app.main import app

    who = {"me": builder}
    monkeypatch.setattr(db, "commit", db.flush)
    app.dependency_overrides[get_current_user] = lambda: who["me"]
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        nr = client.post("/api/v1/erp/articles", json={"name": "Konsole"}).json()["object_id"]
        c = client.post(f"/api/v1/erp/articles/{nr}/check", json={"content": art.empty(), "reason": ""}).json()
        assert {g["field"] for g in c["gaps"]} == {"content.trace", "content.safety", "content.maturity"}
        r = client.post(f"/api/v1/erp/articles/{nr}/versions", json={"content": SAFE, "reason": "Erste"})
        assert r.status_code == 201 and r.json()["version_nr"].endswith("-1")
        r = client.post(f"/api/v1/erp/articles/{nr}/versions", json={
            "content": {**SAFE, "spec": ["6"]}, "reason": "Zweite", "interchangeable": "yes", "previous": "blocked"})
        out = r.json()
        assert out["versions"][1]["state"] == "waiting" and not out["versions"][1]["may_confirm"]
        who["me"] = second
        assert client.get(f"/api/v1/erp/articles/{nr}").json()["versions"][1]["may_confirm"]
        out = client.post(f"/api/v1/erp/articles/{nr}/versions/2/confirm").json()
        assert out["version_nr"].endswith("-2") and out["versions"][0]["state"] == "blocked"
        assert "62mm" in client.get(f"/api/v1/erp/articles/{nr}/label").text
        assert client.get(f"/api/v1/erp/objects/{nr}").json()["object_type"] == "article"
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_db, None)


def test_use_up_without_a_day_lasts_until_the_stock_is_gone(db, builder, konsole, monkeypatch):
    """Inhaber 21.12.2026: «aufbrauchen» ohne Tag gilt, bis kein Stück der alten Fassung mehr da ist (ab E9) – bis
    dahin ohne Ende; der Tag ist freiwillig «spätestens bis»."""
    articles.release(db, builder, konsole, FULL, "Erste", None, art.Change())
    old = _in_stock(db, builder, konsole)
    articles.release(db, builder, konsole, {**FULL, "spec": ["B"]}, "Zweite", None, YES)
    monkeypatch.setattr(clock, "today", lambda: clock.utcnow().date() + timedelta(days=4000))
    st = articles.states(db, konsole)[1]
    assert st.state == "use_up" and st.until is None
    pieces.scrap(db, builder, old, "Rost")                     # das letzte Stück der alten Fassung ist weg
    assert articles.states(db, konsole)[1].state == "used_up"


def test_unsure_is_no_answer_any_more(db, builder, konsole):
    """«Unsicher» ist in «Nein» aufgegangen – als Eingabe weist es der Dienst ab, mit den möglichen Antworten."""
    articles.release(db, builder, konsole, FULL, "Erste", None, art.Change())
    with pytest.raises(Invalid) as exc:
        articles.release(db, builder, konsole, {**FULL, "spec": ["B"]}, "Zweite", None, art.Change("unsure"))
    assert exc.value.field == "interchangeable"


@pytest.mark.parametrize("spec,field", [("S355, verzinkt", "content.spec"), (["S355", "s355"], "content.spec.1"),
                                        (["S355", " "], "content.spec.1"), (["x" * 121], "content.spec.0"),
                                        ([str(i) for i in range(41)], "content.spec")])
def test_tags_are_a_list_refused_never_fixed(spec, field):
    """Die Spezifikation sind Merkmale: eine Liste; ein Text mit Kommas, ein doppeltes, leeres oder zu langes Merkmal
    und zu viele werden am Feld abgewiesen – nie still getrennt, gekürzt oder entfernt."""
    with pytest.raises(Invalid) as exc:
        art.clean({**FULL, "spec": spec})
    assert exc.value.field == field


def test_an_old_text_spec_reads_as_tags_and_tags_in_use_suggests(db, builder, konsole, make_person):
    """Eine alte Fassung mit Text liest sich als Merkmale (Vergleich ohne falsche Änderung); vorgeschlagen wird, was
    Artikel schon tragen – die häufigsten zuerst."""
    assert art.tags("S355, verzinkt ,") == ["S355", "verzinkt"]
    assert art.spec_of({**FULL, "spec": "S355, 5 mm"}) == art.spec_of(art.clean(FULL))
    articles.release(db, builder, konsole, FULL, "Erste", None, art.Change())
    other = articles.create(db, builder, "Lasche")
    articles.release(db, builder, other, {**FULL, "spec": ["S355", "verzinkt"]}, "Erste", None, art.Change())
    assert articles.tags_in_use(db, "")[:1] == ["S355"]
    assert articles.tags_in_use(db, "zink") == ["verzinkt"]


def test_onshape_not_configured_is_said_and_rewrite_writes_later(db, builder, konsole, monkeypatch):
    """Nie still: ist Onshape nicht eingerichtet, steht das an der Fassung; «Noch einmal» schreibt die Nummer der
    gültigen Fassung, danach nicht mehr."""
    monkeypatch.setattr(onshape, "configured", lambda: False)
    monkeypatch.setattr(onshape, "step", lambda *a: b"ISO-10303-21;\nX4\nEND-ISO-10303-21;")
    link = {"url": "u", "version": "v", "part": "JHD"}
    doc = articles.fetch_step(db, builder, konsole, "u", "v", "JHD", "Konsole")
    articles.release(db, builder, konsole, {**FULL, "onshape": link, "step": doc.object_id}, "Erste", None,
                     art.Change())
    assert articles.onshape_states(db, konsole)[1] == ("failed", "Nummer nicht in Onshape geschrieben: "
                                                       + articles.NOT_CONFIGURED)
    assert articles.rewrite_problem(db, konsole, 1) == articles.NOT_CONFIGURED
    monkeypatch.setattr(onshape, "configured", lambda: True)
    written = []
    monkeypatch.setattr(onshape, "write_number", lambda url, part, nr: written.append(nr))
    articles.rewrite(db, builder, konsole, 1)
    assert written == [objects.obj_nr(konsole.object_id)]
    assert articles.onshape_states(db, konsole)[1][0] == "written"
    with pytest.raises(Conflict):
        articles.rewrite(db, builder, konsole, 1)
