# ruff: noqa: F811 – die Fixtures kommen aus den Tests der Etappe E13
"""►►► **Konformität: die Mappe und die Erklärung** (``domain/conformity`` · ``services/conformity``; Vorschlag
``docs/konzept/konformitaet.md``, Variante B). ◄◄◄ Jeder Test nennt die Form des Fehlers, gegen die er geprüft ist."""

from __future__ import annotations

from datetime import date

import pytest

from app.core import clock
from app.domain import conformity as dk
from app.domain import tongue
from app.domain.errors import Conflict, Invalid
from app.services import ai, composing, conformity, documents, finish, finish_papers, handgriff, pieces, signing, steps
from tests.factories import document, fill_conformity, party
from tests.test_e13_schluss import DAY, PART, PNG, _article, _flow, _today, db, staff  # noqa: F401 – Fixtures
from tests.test_geld import make_order

OWN = {"kind": "built", "excluded": False, "reason": ""}
CRANE = {"product": "Säulenschwenkkran", "description": "Hebt Lasten bis zur Tragfähigkeit im Schwenkbereich.", "year": 2027,
         "lifts": True, "fixed": False, "capacity_kg": "500", "moment_nm": "19620", "norms": ["EN 16851:2017+A1:2020", "EN ISO 12100:2010"]}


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
    (None, "open"), ({"kind": "service"}, "none"), ({"kind": "partly"}, "outside"), ({"kind": "foreign"}, "maker"), ({"kind": "no"}, "none"),
    ({"kind": "built"}, "open"), ({"kind": "built", "excluded": True}, "outside"), ({"kind": "built", "excluded": False}, "own"),
    ({"kind": "change", "unforeseen": True, "risk": True, "measure": False}, "none"),
    ({"kind": "change", "unforeseen": True, "risk": None, "measure": True, "excluded": False}, "open"),
    ({"kind": "change", "unforeseen": True, "risk": True, "measure": True}, "open"),
    ({"kind": "change", "unforeseen": True, "risk": True, "measure": True, "excluded": False}, "own")])
def test_the_case_decides_which_paper(case, kind):
    """Bug-Formen: «weiss nicht» gilt als Nein · ein Umbau ist schon mit einem Ja wesentlich (Art. 3 Nr. 16 verlangt alle drei)."""
    assert dk.paper_for(case, DAY).kind == kind


def test_the_day_of_delivery_decides_which_law():
    """Bug-Formen: der Tag des Papiers entscheidet statt der Lieferung (Art. 52) · niemand wird gefragt · ein vorher geliefertes
    Stück gilt später als eines nach neuem Recht · «vorher geliefert» gilt weiter, obwohl es noch dasteht."""
    old, new, says = date(2027, 1, 19), dk.LAW_FROM, lambda x: {**OWN, "before": x}
    assert dk.paper_for(OWN, old).kind == "open" and "vor dem 20.1.2027" in dk.paper_for(OWN, old).sentence
    assert dk.paper_for(says(True), old).kind == "outside" and dk.paper_for(says(False), old).kind == "own"
    assert dk.paper_for(says(True), new).kind == "own" and dk.paper_for(OWN, new).kind == "own"
    assert dk.paper_for(says(False), old, delivered=True).kind == "outside"


def test_a_piece_delivered_under_the_old_law_stays_there(db, staff, monkeypatch):
    """Bug-Form: am 19. Januar geliefert, und im März zeigt die Mappe das neue Recht."""
    p = _piece(db, staff)
    conformity.set_case(db, staff, p, {**OWN, "before": True})
    assert conformity.folder(db, p).paper.kind == "own"
    monkeypatch.setattr(finish, "delivered", lambda db, ids: {p.id: date(2027, 1, 19)})
    assert conformity.folder(db, p).paper.kind == "outside"


def test_the_folder_can_be_prepared_but_the_paper_waits_for_the_law(db, staff, monkeypatch):
    """Bug-Form: am 10. Januar entsteht eine Erklärung nach Recht, das erst am 20. gilt."""
    order, p = _ready(db, staff)
    monkeypatch.setattr(clock, "today", lambda: date(2027, 1, 10))
    fill_conformity(db, staff, p, **CRANE)
    conformity.set_case(db, staff, p, {**OWN, "before": False})
    assert "ab dem 20.01.2027" in finish_papers.conformity_problem(db, order, steps.load(db, order), p)
    monkeypatch.setattr(clock, "today", lambda: dk.LAW_FROM)
    assert "neue Recht" not in (finish_papers.conformity_problem(db, order, steps.load(db, order), p) or "")


def test_everything_but_a_built_machine_needs_a_reason():
    with pytest.raises(Invalid) as e:
        dk.clean_case({"kind": "service"})
    assert e.value.field == "reason"


# ── Angaben und Punkte ──────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("change, field", [
    ({"product": " "}, "product"), ({"lifts": None}, "lifts"), ({"capacity_kg": None}, "capacity_kg"),
    ({"moment_nm": None}, "moment_nm"), ({"norms": ["EN 16851"]}, "norms.0"), ({"norms": ["gut gebaut"]}, "norms.0"),
    ({"more_acts": ["Maschinenrichtlinie 2006/42/EG"]}, "more_acts.0"), ({"capacity_kg": "-5"}, "capacity_kg"), ({"fixed": None}, "fixed"),
    ({"fixed": True}, "site"), ({"more_acts": ["Richtlinie 2014/35/EU"]}, "more_acts.0")])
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
    assert "norms" not in _keys() and "norms" in _keys(norms=[])
    assert "site" in _keys(fixed=True, site="Halle 3, 9545 Wängi")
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
    assert finish_papers.conformity_of(db, p).state == "outdated" and "Zeichnungen" in _why(db, order, p)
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
    fill_conformity(db, staff, p, **{**CRANE, "eu": True, "acts": ["emc"], "fixed": True, "site": "Halle 3, 9545 Wängi"})
    text = conformity.text_of(db, finish_papers.make_conformity(db, staff, order, p.object_id))
    text = " ".join(text.split())
    for must in ("EU-Konformitätserklärung", *(f"{i}. " for i in range(1, 11)), "Säulenschwenkkran", str(p.object_id), "Baujahr: 2027",
                 "Tragfähigkeit: 500 kg", "Halle 3, 9545 Wängi",
                 "Die alleinige Verantwortung für die Ausstellung dieser Konformitätserklärung trägt der Hersteller.",
                 "Der unter Nummer 5 genannte Gegenstand der Erklärung erfüllt die folgenden Harmonisierungsrechtsvorschriften der Union",
                 "2023/1230", "SR 819.14", "2014/30/EU", "SR 734.5", "EN 16851:2017+A1:2020", "internen Fertigungskontrolle (Modul A)",
                 "Unterzeichnet für und im Namen von", "10.03.2027", "Geschäftsführung", "Rita Beispiel"):
        assert must in text, must
    assert "2006/42" not in text and "Anhang III der Verordnung (EU) 2023/1230 wurde nachgewiesen" in text
    union, swiss = text.split("Ebenso erfüllt er die folgenden Vorschriften der Schweiz:")
    assert "2014/30/EU" in union and "SR 734.5" not in union and "SR 819.14" in swiss and "2014/30/EU" not in swiss
    assert dk.acts_of(dk.clean_data(CRANE))[0] == [], "ohne EU nennt die Erklärung kein Recht der Union als erfüllt"


@pytest.mark.parametrize("lang, must", [
    ("fr", ("Déclaration UE de conformité", "établie sous la seule responsabilité du fabricant", "module A", "Règlement (UE) 2023/1230")),
    ("en", ("EU declaration of conformity", "issued under the sole responsibility of the manufacturer", "Module A",
            "Regulation (EU) 2023/1230")),
    ("it", ("Dichiarazione di conformità UE", "rilasciata sotto l’esclusiva responsabilità del fabbricante", "modulo A",
            "Regolamento (UE) 2023/1230"))])
def test_the_declaration_in_another_language(db, staff, lang, must):
    """Feste Sätze nach dem amtlichen Wortlaut; die Werte der Mappe bleiben, wie sie sind. Bug-Formen: (a) ein Satz bleibt deutsch;
    (b) die Art des Dokuments wechselt mit der Sprache, und das ERP findet die Erklärung nicht mehr; (c) das Dokument kennt seine
    Sprache nicht."""
    order, p = _ready(db, staff)
    fill_conformity(db, staff, p, **{**CRANE, "eu": True, "acts": ["emc"], "fixed": True, "site": "Halle 3, 9545 Wängi"})
    doc = finish_papers.make_conformity(db, staff, order, p.object_id, lang)
    text = " ".join(conformity.text_of(db, doc).split())
    for x in (*must, *(f"{i}. " for i in range(1, 11)), "Halle 3, 9545 Wängi", "EN 16851:2017+A1:2020", "819.14", "2014/30/", "10.03.2027",
              "Rita Beispiel"):
        assert x in text, x
    assert [k for k, v in tongue.book(lang).items() if len(k) > 12 and k != v and "{" not in k and k in text] == [], "(a)"
    assert doc.art == "Konformitätserklärung" and finish_papers.conformity_of(db, p).state != "none", "(b)"
    assert doc.language == lang, "(c)"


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
    assert any("noch bestätigen" in m for m in got.missing) and got.rows[2].problem.endswith("noch bestätigen.")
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
    now = documents.by_object_id(db, conformity.entries_of(db, p)["risk"].value["documents"][0])
    assert "jedes Personal" in conformity.lock_problem(db, now) and conformity.lock_problem(db, doc) is None


# ── Die KI ──────────────────────────────────────────────────────────────────────────────────────────

def test_what_no_source_says_is_marked():
    """Bug-Formen: «EN 13155:2020» aus dem Gedächtnis, auch ohne Abstand · die alte Ausgabe · eine erfundene Änderung · «230 V», «M12»,
    «-35 °C», «alle 6 mois», das niemand sagte · 0.5 t gilt nicht als 500 kg · eine alte Marke bleibt, obwohl der Mensch den Wert nannte."""
    said = dk.known(CRANE["norms"], "Tragfähigkeit: 500 kg, Höhe 4 m, alle 12 Monate, Stahl S355, geprüft nach EN 60204-1:2018")
    look = lambda text: dk.review(text, said)  # noqa: E731
    for fine in ("Nach EN 16851 und EN 16851:2017+A1:2020: 0.5 t, 4000 mm, 12 Monate.", "1.3.2 Bruch beim Betrieb", "3. Bedienung",
                 "Siehe Schritt 4.", "Stahl S355", "Verordnung (EU) 2023/1230", "Nach EN 60204-1:2018", "alle 12 mois"):
        assert look(fine) == fine
    for bad in ("EN 13155:2020", "EN13155", "EN 16851:2010", "EN 16851:2017+A2:2021", "prEN 81-20", "230 V", "230VAC", "M12", "S235",
                "35 °C", "6 mois", "1 500 kg", "3 mm²", "IP54", "3 Personen", "Faktor 1.5"):
        assert "[prüfen: " in look(f"mit {bad} gebaut"), bad
    assert look("[prüfen: 500 kg]") == "500 kg"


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
    conformity.set_point(db, staff, p, "risk", {"documents": [file(_paper(every), "ganz")]})
    assert conformity.folder(db, p).rows[2].problem is None, "(d)"


def test_changed_data_ask_for_the_old_papers_again(db, staff):
    """Bug-Formen: die Risikobeurteilung für 400 kg gilt nach dem Ändern auf 500 kg weiter · auch eine neue Bezeichnung entwertet sie ·
    bestätigen geht nicht, weil es kein übernommener Punkt ist."""
    p = _piece(db, staff)
    fill_conformity(db, staff, p, **CRANE)
    again = lambda: {r.point.key for r in conformity.folder(db, p).rows if r.again}  # noqa: E731
    conformity.set_data(db, staff, p, {**CRANE, "product": "Schwenkkran"})
    assert again() == set()
    conformity.set_data(db, staff, p, {**CRANE, "moment_nm": "25000"})
    assert again() == set(dk.DEPENDS) and any("seither geändert" in m for m in conformity.folder(db, p).missing)
    for key in dk.DEPENDS:
        conformity.confirm(db, staff, p, key)
    assert again() == set() and not conformity.folder(db, p).missing


def test_an_outdated_declaration_is_never_signed(db, staff):
    """Bug-Formen: die alte Erklärung lässt sich nach einer Änderung noch unterschreiben · ein Scan löst die wartende ab, und das ERP
    kennt ihre Unterschrift nie."""
    order, p = _ready(db, staff)
    fill_conformity(db, staff, p, **CRANE)
    doc = finish_papers.make_conformity(db, staff, order, p.object_id)
    assert "im ERP unterschrieben" in documents.frozen_problem(db, doc) and documents.stamp_of(db, doc) is None
    conformity.set_data(db, staff, p, {**CRANE, "product": "Schwenkkran"})
    with pytest.raises(Conflict):
        signing.sign_here(db, doc, staff, PNG)
    assert "Gilt nicht mehr" in documents.stamp_of(db, doc) and documents.frozen_problem(db, doc) is None


def test_the_draft_gets_the_whole_risk_assessment_and_never_quotes_itself(db, staff, monkeypatch):
    """Bug-Formen: die Restrisiken nach Seite drei fehlen der Anleitung · ein gekürztes Dokument sieht ganz aus · die Zahlen der
    bisherigen Fassung belegen sich selbst."""
    p = _piece(db, staff)
    fill_conformity(db, staff, p, **CRANE)
    texts = {row.point.key: row.entry.value["documents"][0] for row in conformity.folder(db, p).rows}
    long = {texts["risk"]: "R" * 9000 + "ENDE", texts["load"]: "L" * 9000, texts["manual"]: "Bisher 777 kg"}
    monkeypatch.setattr(conformity, "text_of", lambda db, doc: long.get(doc.object_id, "x"))
    got = conformity.draft(db, staff, p, "manual")
    assert "RENDE" in got.facts and "gekürzt, 3000 Zeichen fehlen" in got.facts
    assert "777" in got.facts and "777" not in got.sources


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
