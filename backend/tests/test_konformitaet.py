# ruff: noqa: F811 – die Fixtures kommen aus den Tests der Etappe E13
"""►►► **Konformität: die Mappe und die Erklärung** (``domain/conformity`` · ``services/conformity``; Vorschlag
``docs/konzept/konformitaet.md``, Variante B). ◄◄◄ Jeder Test nennt die Form des Fehlers, gegen die er geprüft ist."""

from __future__ import annotations

from datetime import date

import pytest

from app.core import clock
from app.domain import conformity as dk
from app.domain.errors import Conflict, Invalid
from app.services import ai, composing, conformity, documents, finish, finish_papers, handgriff, pieces, signing, steps
from tests.factories import document, fill_conformity, party
from tests.test_e13_schluss import DAY, PART, PNG, _article, _flow, _today, db, staff  # noqa: F401 – Fixtures
from tests.test_geld import make_order

OWN = {"kind": "built", "excluded": False, "reason": ""}
CRANE = {"product": "Säulenschwenkkran", "description": "Hebt Lasten bis zur Tragfähigkeit im Schwenkbereich.", "year": 2027,
         "lifts": True, "capacity_kg": "500", "moment_nm": "19620", "norms": ["EN 16851:2017+A1:2020", "EN ISO 12100:2010"]}


def _piece(db, staff, **more):
    (p,) = pieces.receive(db, staff, _article(db, staff, {**PART, **more}),
                          pieces.Incoming(origin="found", count=1, reason="Bestand"))
    return p


def _ready(db, staff, papers=(), **data):
    """Ein Stück im Auftrag, durch jeden Schritt – die Mappe füllt der Test."""
    p = _piece(db, staff)
    order = make_order(db, staff, content=_flow(papers=papers), customer=party(db, "Kunde"))
    finish_papers.set_signer(db, staff, order.company_object_id, staff.object_id, "Geschäftsführung")
    pieces.grip(db, staff, order, p)
    steps.done(db, staff, order, 1, p.object_id, scanned=True)
    return order, p


def _why(db, order, p):
    return finish_papers.papers_problem(db, order, steps.load(db, order), p)


# ── Einordnen ───────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("case, kind", [
    (None, "open"), ({"kind": "service"}, "none"), ({"kind": "partly"}, "outside"), ({"kind": "foreign"}, "maker"),
    ({"kind": "built"}, "open"), ({"kind": "built", "excluded": True}, "outside"), ({"kind": "built", "excluded": False}, "own"),
    ({"kind": "change", "unforeseen": True, "risk": True, "measure": False}, "none"),
    ({"kind": "change", "unforeseen": True, "risk": None, "measure": True, "excluded": False}, "open"),
    ({"kind": "change", "unforeseen": True, "risk": True, "measure": True}, "open"),
    ({"kind": "change", "unforeseen": True, "risk": True, "measure": True, "excluded": False}, "own")])
def test_the_case_decides_which_paper(case, kind):
    """Bug-Formen: «weiss nicht» gilt als Nein · ein Umbau ist schon mit einem Ja wesentlich (Art. 3 Nr. 16 verlangt alle drei)."""
    assert dk.paper_for(case, DAY).kind == kind


def test_before_the_new_law_the_declaration_comes_from_outside():
    """Bug-Form: vor dem 20.1.2027 entsteht eine Erklärung nach Recht, das noch nicht gilt."""
    assert dk.paper_for(OWN, date(2027, 1, 19)).kind == "outside" and dk.paper_for(OWN, date(2027, 1, 20)).kind == "own"


def test_everything_but_a_built_machine_needs_a_reason():
    with pytest.raises(Invalid) as e:
        dk.clean_case({"kind": "service"})
    assert e.value.field == "reason"


# ── Angaben und Punkte ──────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("change, field", [
    ({"product": " "}, "product"), ({"lifts": None}, "lifts"), ({"capacity_kg": None}, "capacity_kg"),
    ({"moment_nm": None}, "moment_nm"), ({"norms": ["EN 16851"]}, "norms.0"), ({"norms": ["gut gebaut"]}, "norms.0"),
    ({"more_acts": ["Maschinenrichtlinie 2006/42/EG"]}, "more_acts.0"), ({"capacity_kg": "-5"}, "capacity_kg")])
def test_the_data_say_what_is_missing_at_its_field(change, field):
    with pytest.raises(Invalid) as e:
        dk.clean_data({**CRANE, **change})
    assert e.value.field == field


def _keys(**change):
    return {p.key for p in dk.points_for(dk.paper_for(OWN, DAY), dk.clean_data({**CRANE, **change}))}


def test_the_points_follow_the_machine():
    """Bug-Formen: Überlastsicherung und Kranbuch nur nach dem Gewicht (das Moment zählt auch) · die Lastprobe ohne Last."""
    assert "load" in _keys() and not {"overload", "book", "site"} & _keys()
    assert {"overload", "book"} <= _keys(moment_nm="40000") and {"overload", "book"} <= _keys(capacity_kg="1000")
    assert not {"overload", "book"} & _keys(capacity_kg="2000", hand=True)
    assert "site" in _keys(site="Halle 3, 9545 Wängi")
    assert "load" not in _keys(lifts=False)


def test_the_loads_and_the_plate_are_compared():
    """Bug-Formen: 500 kg geprüft mit 500 kg gilt · von Hand mit 1.25 · das Schild sagt 1000 kg · EU ohne CE."""
    data = dk.clean_data(CRANE)
    load, plate = dk.ALL["load"], dk.ALL["plate"]
    said = lambda **v: dk.point_problem(load, {"note": "", "dynamic_kg": "550", **v}, data)  # noqa: E731
    assert "625" in said(static_kg="500") and said(static_kg="625") is None
    assert "550" in said(static_kg="625", dynamic_kg=None) and said(static_kg="500", note="EN 16851 verlangt weniger") is None
    assert "750" in dk.point_problem(load, {"static_kg": "625", "note": ""}, dk.clean_data({**CRANE, "hand": True}))
    assert "1'000" in dk.point_problem(plate, {"capacity_kg": "1000"}, data)
    assert dk.point_problem(plate, {"capacity_kg": "500"}, data) is None
    assert "CE" in dk.point_problem(plate, {"capacity_kg": "500"}, dk.clean_data({**CRANE, "eu": True}))


def test_a_must_point_is_never_talked_away():
    """Bug-Form: die Risikobeurteilung ist mit einem Satz erledigt."""
    with pytest.raises(Invalid) as e:
        dk.clean_point("risk", {"note": "nicht nötig"})
    assert e.value.field == "documents"
    assert dk.clean_point("weld", {"note": "Nichts geschweisst."})["note"]


# ── Die Mappe am Stück ──────────────────────────────────────────────────────────────────────────────

def test_the_whole_way_to_the_declaration(db, staff):
    """Bug-Formen: das Stück geht ohne Erklärung hinaus, obwohl es als Maschine eingeordnet ist · die Erklärung entsteht mit
    Lücken · nach einer Änderung gilt die alte Unterschrift weiter."""
    order, p = _ready(db, staff)
    assert _why(db, order, p) is None                                   # nichts verlangt, nichts eingeordnet
    conformity.set_case(db, staff, p, OWN)
    assert "Angaben der Maschine fehlen" in _why(db, order, p)
    fill_conformity(db, staff, p, **CRANE)
    doc = finish_papers.make_conformity(db, staff, order, p.object_id)
    signing.sign_here(db, doc, staff, PNG)
    assert _why(db, order, p) is None and finish_papers.conformity_of(db, p).state == "signed"
    conformity.set_data(db, staff, p, {**CRANE, "capacity_kg": "400"})
    assert finish_papers.conformity_of(db, p).state == "outdated" and "Typenschild" in _why(db, order, p)
    fill_conformity(db, staff, p, **CRANE)
    assert finish_papers.conformity_of(db, p).state == "outdated", "neue Dokumente, neue Erklärung"
    doc = finish_papers.make_conformity(db, staff, order, p.object_id)
    signing.sign_here(db, doc, staff, PNG)
    assert finish.finish(db, staff, order, p.object_id, "customer", scanned=True).outcome == "good"
    with pytest.raises(Conflict) as e:
        conformity.set_data(db, staff, p, CRANE)
    assert "geliefert" in e.value.detail
    assert "zehn Jahre" in documents.frozen_problem(db, doc)


def test_the_text_of_the_declaration(db, staff):
    """Das Soll ist Anhang V Teil A der Verordnung (EU) 2023/1230: zehn Nummern, die Pflichtsätze, nie altes Recht."""
    order, p = _ready(db, staff)
    fill_conformity(db, staff, p, **CRANE, eu=True, acts=["emc"], site="Halle 3, 9545 Wängi")
    text = conformity.text_of(db, finish_papers.make_conformity(db, staff, order, p.object_id))
    text = " ".join(text.split())
    for must in ("EU-Konformitätserklärung", *(f"{i}. " for i in range(1, 11)), "Säulenschwenkkran", str(p.object_id), "Baujahr: 2027",
                 "Tragfähigkeit: 500 kg", "Halle 3, 9545 Wängi",
                 "Die alleinige Verantwortung für die Ausstellung dieser Konformitätserklärung trägt der Hersteller.",
                 "Der unter Nummer 5 genannte Gegenstand der Erklärung erfüllt die folgenden Harmonisierungsrechtsvorschriften der Union",
                 "2023/1230", "SR 819.14", "2014/30/EU", "SR 734.5", "EN 16851:2017+A1:2020", "internen Fertigungskontrolle (Modul A)",
                 "Unterzeichnet für und im Namen von", "10.03.2027", "Geschäftsführung", "Clemens Fritsche"):
        assert must in text, must
    assert "2006/42" not in text


def test_without_the_function_there_is_no_declaration(db, staff):
    """Bug-Form: die Pflichtangabe «Funktion» fehlt auf dem Papier, niemand merkt es."""
    order, p = _ready(db, staff)
    finish_papers.set_signer(db, staff, order.company_object_id, staff.object_id)
    fill_conformity(db, staff, p, **CRANE)
    with pytest.raises(Invalid) as e:
        finish_papers.make_conformity(db, staff, order, p.object_id)
    assert "Funktion" in e.value.detail


def test_the_papers_of_others_and_no_paper(db, staff):
    """Bug-Formen: die Vorlage verlangt die Erklärung, der Service hängt für immer · die fertige Maschine geht ohne die
    Erklärung des Herstellers hinaus."""
    order, p = _ready(db, staff, papers=("conformity",))
    assert "Zuerst einordnen" in _why(db, order, p)
    conformity.set_case(db, staff, p, {"kind": "service", "reason": "Lager getauscht, gleiches Teil."})
    assert _why(db, order, p) is None
    conformity.set_case(db, staff, p, {"kind": "foreign", "reason": "Ladekran, einbaufertig."})
    assert "Herstellers" in _why(db, order, p)
    for key in ("maker", "mounting"):
        conformity.set_point(db, staff, p, key, {"documents": [document(db, mime="application/pdf").object_id]})
    assert _why(db, order, p) is None


def test_taken_over_counts_only_once_confirmed(db, staff):
    """Bug-Formen: die Risikobeurteilung des letzten Krans gilt ungelesen für diesen · die Lastprobe wird mitkopiert."""
    first, second = _piece(db, staff), _piece(db, staff)
    fill_conformity(db, staff, first, **CRANE)
    conformity.take_over(db, staff, second, first)
    got = conformity.folder(db, second)
    assert "load" not in got.entries and "plate" not in got.entries
    assert any("noch bestätigen" in m for m in got.missing) and got.rows[2].problem.endswith("noch bestätigen")
    for key in list(got.entries):
        conformity.confirm(db, staff, second, key)
    assert not any("bestätigen" in m for m in conformity.folder(db, second).missing)
    with pytest.raises(Invalid):
        conformity.take_over(db, staff, second, first)


def test_a_document_of_the_folder_stays(db, staff):
    """Bug-Formen: ein Dokument der Mappe lässt sich löschen · ein ersetztes bleibt für immer gesperrt · ein vertrauliches in
    der Mappe, das niemand lesen kann."""
    p = _piece(db, staff)
    fill_conformity(db, staff, p, **CRANE)
    old = conformity.entries_of(db, p)["risk"].value["documents"][0]
    doc = documents.by_object_id(db, old)
    assert "Risikobeurteilung" in documents.frozen_problem(db, doc)
    conformity.set_point(db, staff, p, "risk", {"documents": [document(db, mime="application/pdf").object_id]})
    assert documents.frozen_problem(db, doc) is None
    doc.viewers = [staff.object_id]
    with pytest.raises(Invalid) as e:
        conformity.set_point(db, staff, p, "risk", {"documents": [old]})
    assert "vertraulich" in e.value.detail


# ── Die KI ──────────────────────────────────────────────────────────────────────────────────────────

def test_an_invented_norm_and_a_number_without_source_are_marked():
    """Bug-Formen: «EN 13155:2020» aus dem Gedächtnis · die alte Ausgabe einer Norm · «230 V», das niemand sagte · 0.5 t gilt
    nicht als 500 kg · eine alte Marke bleibt, obwohl der Mensch den Wert nannte."""
    said = "Tragfähigkeit: 500 kg, Höhe 4 m, alle 12 Monate"
    look = lambda text: dk.review(text, CRANE["norms"], said)  # noqa: E731
    assert look("Nach EN 16851 und EN 16851:2017+A1:2020: 0.5 t, 4000 mm, 12 Monate.") == \
        "Nach EN 16851 und EN 16851:2017+A1:2020: 0.5 t, 4000 mm, 12 Monate."
    assert look("Nach EN 13155:2020") == "Nach [prüfen: EN 13155:2020]"
    assert "[prüfen: EN 16851:2010]" in look("EN 16851:2010")
    assert look("mit 230 V") == "mit [prüfen: 230 V]" and look("[prüfen: 500 kg]") == "500 kg"
    assert look("1.3.2 Bruch beim Betrieb") == "1.3.2 Bruch beim Betrieb"


def _paper(rows, title="Risikobeurteilung Kran"):
    return composing.Paper(art="Risikobeurteilung", name="Kran", title=title,
                           sections=[composing.Section(title="Gefahren", bullets=rows)])


def test_the_code_checks_what_the_ai_wrote(db, staff, monkeypatch):
    """Bug-Formen: (a) die KI lässt eine Gefahr aus, niemand merkt es; (b) ihr eigener Wert vom letzten Mal zählt als Quelle;
    (c) das Papier mit offenen Stellen kommt trotzdem in die Mappe; (d) ein vollständiges kommt nicht hinein."""
    p = _piece(db, staff)
    conformity.set_case(db, staff, p, OWN)
    conformity.set_data(db, staff, p, CRANE)
    data = dk.clean_data(CRANE)
    every = [f"{nr} {t}: trifft nicht zu." for _, rows in dk.groups_for(data) for nr, t in rows]
    seen = []

    def fake(db, *, task, content, system, **kw):
        seen.append((task, system, content[0]["text"]))
        return _paper([*every[1:], "Windlast 700 kg"])
    monkeypatch.setattr(ai, "ask", fake)
    turns = [composing.Turn(who="ai", text="Ich nehme 700 kg an."), composing.Turn(who="user", text="Bitte schreiben.")]
    mappe = conformity.draft(db, staff, p, "risk")
    got = composing.compose(db, actor=staff, turns=turns, current=None, chosen=[], machine=mappe)
    assert seen[0][0] == "draft" and "Anhang III" in seen[0][1] and "Tragfähigkeit: 500 kg" in seen[0][2]
    assert got.sections[-1].bullets == ["[fehlt: 1.1.2 Grundsätze für die Integration der Sicherheit]"], "(a)"
    assert "[prüfen: 700 kg]" in got.sections[0].bullets[-1], "(b)"

    def file(paper, name):
        return documents.file(db, raw=composing.render(db, paper, []).encode(), filename="r.html", mime="text/html",
                              art="Risikobeurteilung", name=name, source="compose", refs=[], actor=staff)[0].object_id
    with pytest.raises(Invalid) as e:
        conformity.set_point(db, staff, p, "risk", {"documents": [file(got, "offen")]})
    assert "offene Stellen" in e.value.detail, "(c)"
    with pytest.raises(Invalid) as e:
        conformity.set_point(db, staff, p, "risk", {"documents": [file(_paper(every[1:]), "Lücke")]})
    assert "Im Papier fehlt: 1.1.2" in e.value.detail, "(c)"
    with pytest.raises(Invalid) as e:
        conformity.set_point(db, staff, p, "risk", {"documents": [file(_paper([*every, "Nach EN 13155:2020."]), "Norm")]})
    assert "EN 13155:2020" in e.value.detail, "(c)"
    conformity.set_point(db, staff, p, "risk", {"documents": [file(_paper(every), "ganz")]})
    assert conformity.folder(db, p).rows[2].problem is None, "(d)"


def test_the_ai_never_decides_what_a_machine_is():
    """Bug-Form: «einordnen», «beantworten» oder die Erklärung selbst als Vorschlag der KI."""
    assert not [o.key for o in handgriff.operations() if "conformity" in o.key]
    assert [o.key for o in handgriff.reads() if "conformity" in o.key]


def test_the_routes_show_the_folder(db, staff, monkeypatch):
    from fastapi.testclient import TestClient
    from app.core.auth import get_current_user
    from app.core.database import get_db
    from app.main import app
    monkeypatch.setattr(clock, "today", lambda: DAY)
    p = _piece(db, staff, conformity=["EN ISO 12100:2010", "Maschinenrichtlinie"])
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: staff
    try:
        http, at = TestClient(app), f"/api/v1/erp/pieces/{p.object_id}/conformity"
        seen = http.get(at).json()
        assert seen["paper"] == "open" and seen["norms"] == ["EN ISO 12100:2010"] and seen["points"] == []
        assert http.put(f"{at}/case", json={"kind": "built", "excluded": False}).json()["missing"] == 1
        bad = http.put(f"{at}/data", json={**CRANE, "norms": ["EN 16851"]})
        assert bad.status_code == 400 and bad.json()["field"] == "norms.0"
        seen = http.put(f"{at}/data", json=CRANE).json()
        assert seen["data"]["capacity_kg"] == "500" and {x["key"] for x in seen["points"]} >= {"risk", "load"}
        doc = document(db, mime="application/pdf")
        seen = http.put(f"{at}/points/plate", json={"documents": [doc.object_id], "capacity_kg": "400"}).json()
        plate = next(x for x in seen["points"] if x["key"] == "plate")
        assert "400" in plate["problem"] and plate["documents"][0]["object_id"] == doc.object_id
    finally:
        app.dependency_overrides.clear()
