# ruff: noqa: F811 – die Fixtures kommen aus den Tests der Etappe E11
"""►►► **Ein Auftrag kommt immer ans Ende** (Runde «Claude for Chrome», Dezember 2026) – der ganze Weg über die
Routen, mit Nacharbeit und mit gesperrten Stücken; dazu, was an den Schritten, am Material, am Nachweis und auf den
Papieren falsch dastand. ◄◄◄ Jeder Test nennt die Form des Fehlers, gegen die er geprüft ist."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest

from app.core.actor import act
from app.domain import article as art
from app.domain import document_states as st
from app.domain import finish as dfin
from app.domain import steps as ds
from app.domain import template as tpl
from app.routers.documents import detail, summaries
from app.services import (articles, checking, finish, finish_papers, pieces, planning, proofs, signing, steps, supply)
from tests.factories import party
from tests.test_e11_pruefen import MEASURE, PART, YES, _order, _state, flow, ok
from tests.test_e11_pruefen import _today, db, painter, staff, welder  # noqa: F401 – Fixtures
from tests.test_e13_schluss import PNG
from tests.test_geld import make_order


@pytest.fixture
def web(db, staff, monkeypatch):
    """Die Routen mit derselben Sitzung – ``web.who`` ist, wer gerade angemeldet ist."""
    from fastapi.testclient import TestClient
    from app.core.auth import get_current_user
    from app.core.database import get_db
    from app.main import app
    monkeypatch.setattr(db, "commit", db.flush)

    class Web:
        who = staff
        http = TestClient(app)

        def post(self, path, **body):
            act(db, "person", self.who.object_id, "test")
            r = self.http.post(f"/api/v1/erp/{path}", json=body)
            assert r.status_code < 300, r.text
            return r.json()

        def get(self, path):
            r = self.http.get(f"/api/v1/erp/{path}")
            assert r.status_code == 200, r.text
            return r.json()
    w = Web()
    app.dependency_overrides[get_current_user] = lambda: w.who
    app.dependency_overrides[get_db] = lambda: db
    try:
        yield w
    finally:
        app.dependency_overrides.clear()


def _unit(view, n, piece):
    return next(u for u in view["steps"][n - 1]["units"] if u["piece"] == piece.object_id)


def _keys(db, order):
    """Die Aufgaben dieses Auftrags."""
    rows = steps._tasks(db, []) + finish._tasks(db, [])
    return {t.key for t in rows if t.object_id == order.object_id}


def _yes(value):
    return [{"point": 0, "values": [value]}]


# ── Der ganze Weg ───────────────────────────────────────────────────────────────────────────────────

def test_no_then_rework_then_yes_then_check_then_finish(db, staff, welder, web):
    """Bug-Formen: (a) an «Nacharbeit» lässt sich nichts erledigen (``may_do`` nur an «dran»); (b) nach dem Schluss
    ist der Auftrag nicht fertig; (c) eine Aufgabe bleibt."""
    order, (a,) = _order(db, staff, flow(second_checks=({**MEASURE},)))
    at = f"orders/{order.object_id}"
    web.who = welder
    view = web.post(f"{at}/steps/1/done", piece=a.object_id, scanned=True, answers=_yes(False))
    assert (_unit(view, 1, a)["state"], _unit(view, 1, a)["may_do"]) == ("rework", True), "(a)"
    assert _keys(db, order) == {f"step:{order.object_id}:1"}
    view = web.post(f"{at}/steps/1/done", piece=a.object_id, scanned=True, answers=_yes(True))
    assert (_unit(view, 1, a)["may_do"], _unit(view, 2, a)["may_do"]) == (False, True)
    view = web.post(f"{at}/steps/2/done", piece=a.object_id, scanned=True)
    assert _unit(view, 2, a)["state"] == "check" and _keys(db, order) == {f"check:{order.object_id}:2"}
    web.who = staff
    view = web.post(f"{at}/steps/2/check", piece=a.object_id, answers=[{"point": 0, "values": ["2.1"]}])
    assert view["finished"] and _keys(db, order) == {f"finish:{order.object_id}"}
    web.post(f"{at}/finish", piece=a.object_id, target="stock", scanned=True)
    view = web.get(f"{at}/steps")
    assert view["finished"] and view["blocked"] == 0, "(b)"
    assert _keys(db, order) == set(), "(c)"


def test_no_no_blocked_finished_and_the_order_is_done(db, staff, welder, web):
    """Bug-Formen: (a) der Knopf steht am gesperrten Stück; (b) der Auftrag wird nie fertig, seine Aufgaben bleiben;
    (c) «jeder Schritt ist erledigt», obwohl eines gesperrt ist (``blocked``)."""
    order, (a, b) = _order(db, staff, flow(), count=2)
    at = f"orders/{order.object_id}"
    web.who = welder
    for value in (False, False):
        view = web.post(f"{at}/steps/1/done", piece=a.object_id, scanned=True, answers=_yes(value))
    assert (_unit(view, 1, a)["state"], _unit(view, 1, a)["may_do"]) == ("blocked", False), "(a)"
    web.post(f"{at}/steps/1/done", piece=b.object_id, scanned=True, answers=_yes(True))
    web.post(f"{at}/steps/2/done", piece=b.object_id, scanned=True)
    web.who = staff
    assert _keys(db, order) == {f"finish:{order.object_id}"}
    web.post(f"{at}/finish", piece=a.object_id, target="stay", scanned=True)
    web.post(f"{at}/finish", piece=b.object_id, target="stock", scanned=True)
    view = web.get(f"{at}/steps")
    assert view["finished"] and planning.closed(db, order) and _keys(db, order) == set(), "(b)"
    assert view["blocked"] == 1, "(c)"


def test_a_piece_blocked_by_hand_does_not_hold_the_order(db, staff):
    """Bug-Formen: (a) der Ablauf kennt die Sperre von Hand nicht – die Schritte warten weiter; (b) «Abschliessen»
    wird nicht angeboten; (c) nach dem Schluss ist der Auftrag nie fertig; (d) die Sperre von Hand lässt sich
    umgehen, indem man den Schritt erledigt."""
    order, (a, b) = _order(db, staff, flow(), count=2)
    pieces.block(db, staff, a, "Riss")
    assert (_state(db, order, a, 1), _state(db, order, a, 2), _state(db, order, b, 1)) == ("blocked", "later", "next"), "(a)"
    with pytest.raises(Exception) as e:
        steps.done(db, staff, order, 1, a.object_id, scanned=True, answers=[ok(0, True)])
    assert "gesperrt" in e.value.detail, "(d)"
    assert f"finish:{order.object_id}" in _keys(db, order), "(b)"
    finish.finish(db, staff, order, a.object_id, "stay", scanned=True)
    steps.done(db, staff, order, 1, b.object_id, scanned=True, answers=[ok(0, True)])
    steps.done(db, staff, order, 2, b.object_id, scanned=True)
    assert steps.load(db, order).prog.finished, "(c)"


def test_blocked_later_elsewhere_the_finished_order_stays_as_it_was(db, staff):
    """Bug-Form: die Marke eines gut abgeschlossenen Stücks zählt im alten Auftrag weiter – er zeigt es gesperrt."""
    order, (a,) = _order(db, staff, flow())
    steps.done(db, staff, order, 1, a.object_id, scanned=True, answers=[ok(0, True)])
    steps.done(db, staff, order, 2, a.object_id, scanned=True)
    finish.finish(db, staff, order, a.object_id, "stock", scanned=True)
    pieces.block(db, staff, a, "Später im Lager gerissen")
    view = steps.view(db, staff, order)
    assert view.finished and view.blocked == 0 and _state(db, order, a, 1) == "done"


def test_a_corrected_answer_lifts_the_block_of_the_check_never_one_by_hand(db, staff):
    """Bug-Formen: (a) nach «Nein» → «Ja» bleibt die Marke des Tors T4 – das Stück steckt fest; (b) die Berichtigung
    hebt auch eine Sperre von Hand auf."""
    block = flow(first_checks=({**YES, "if_bad": "block", "rework_max": None},))
    order, (a, b) = _order(db, staff, block, count=2)
    steps.done(db, staff, order, 1, a.object_id, scanned=True, answers=[ok(0, False)])
    assert pieces.mark_reason(db, a) and _state(db, order, a, 1) == "blocked"
    checking.correct(db, staff, order, max(x.id for x in steps.load(db, order).answers), ok(0, True), "Falsch getippt")
    assert pieces.mark_reason(db, a) is None and _state(db, order, a, 2) == "next", "(a)"
    steps.done(db, staff, order, 1, b.object_id, scanned=True, answers=[ok(0, False)])
    pieces.unblock(db, staff, b, "Nur zum Umlagern")
    pieces.block(db, staff, b, "Transportschaden")
    last = max((x for x in steps.load(db, order).answers), key=lambda x: x.id)
    checking.correct(db, staff, order, last.id, ok(0, True), "Falsch getippt")
    assert pieces.mark_reason(db, b) == "Transportschaden", "(b)"


def test_before_the_check_it_can_be_done_and_the_sentence_says_what_follows(db, staff, welder, painter):
    """R34. Bug-Formen: (a) an «wartet» fehlt der Weg, obwohl der Server ihn nimmt; (b) niemand sagt, dass es eine
    Abweichung wird; (c) «wartet» wird als Aufgabe angeboten (R33)."""
    order, (a,) = _order(db, staff, flow(first_checks=(MEASURE,)))
    steps.done(db, welder, order, 1, a.object_id, scanned=True)
    unit = steps.view(db, painter, order).steps[1].units[0]
    assert unit.state == "wait" and unit.may_do, "(a)"
    assert "Die Prüfung von «Schweissen» fehlt noch" in unit.early and "Abweichung" in unit.early, "(b)"
    assert _keys(db, order) == {f"check:{order.object_id}:1"}, "(c)"
    checking.second(db, staff, order, 1, a.object_id, [ok(0, "2")])
    assert steps.view(db, painter, order).steps[1].units[0].early is None


def test_who_checks_is_named_with_the_skill(db, staff, welder):
    order, (a,) = _order(db, staff, flow(first_checks=(MEASURE,)))
    steps.done(db, welder, order, 1, a.object_id, scanned=True)
    unit = steps.view(db, welder, order).steps[0].units[0]
    assert unit.check_problem == "Das prüft jemand anderes mit «Schweissen» – nie, wer es gemacht oder mitgemacht hat."


# ── Material (R39, R40, T10) ────────────────────────────────────────────────────────────────────────

BAR = {**PART, "unit": "m", "spec": ["Flachstahl"]}


def _stock(db, staff, name, content, *amounts):
    found = articles.create(db, staff, name)
    articles.release(db, staff, found, content, "Erste Fassung", None, art.Change())
    made = [pieces.receive(db, staff, found, pieces.Incoming(origin="found", content=x, reason="Bestand"))[0]
            for x in amounts]
    return found, made


def _cut(article, quantity):
    return tpl.clean({"billing": "none", "start": {"pieces": "existing"}, "finish": {"good": "stock"}, "steps": [
        {"what": "Zuschneiden", "who": ["Bauen"], "where": "here", "sometimes": False,
         "uses": [{"article": article.object_id, "quantity": quantity}]}]})


def test_needed_counts_every_open_piece_and_nothing_when_all_is_done(db, staff):
    """Bug-Formen: (a) «gebraucht» nennt die Menge für ein Stück, obwohl drei offen sind – das Fehlende zeigt sich
    erst beim dritten; (b) ist alles gemacht, steht «frei 0 | fehlt» rot da."""
    from app.schemas.step import UseIn
    bar, (rod,) = _stock(db, staff, "Flachstahl", BAR, "1.5")
    order, made = _order(db, staff, _cut(bar, "0.6"), count=3)
    plan = steps.view(db, staff, order).steps[0].uses[0]
    assert plan.quantity == Decimal("0.6") and plan.missing
    assert plan.line == "gebraucht 1.8 m | frei 1.5 m | fehlt 0.3 m", "(a)"
    pieces.receive(db, staff, bar, pieces.Incoming(origin="found", content="0.3", reason="Rest gefunden"))
    more = pieces.receive(db, staff, bar, pieces.Incoming(origin="found", content="0.6", reason="Rest gefunden"))[0]
    for p, source in zip(made, (rod, rod, more)):
        steps.done(db, staff, order, 1, p.object_id, scanned=True,
                   used=[UseIn(use=0, pieces=[source.object_id], scanned=True)])
    plan = steps.view(db, staff, order).steps[0].uses[0]
    assert plan.line == "" and not plan.missing, "(b)"


def test_a_blocked_version_is_no_stock_and_no_suggestion(db, staff):
    """Bug-Formen: (a) die Stücke einer gesperrten Fassung zählen als Bestand – «Nachbestellen» kommt nie; (b) sie
    werden als Material vorgeschlagen, und T10 weist sie dann ab; (c) am Stück steht nur «frei bei uns»."""
    from app.routers.pieces import rows_of
    bar, (old,) = _stock(db, staff, "Flachstahl", BAR, "6")
    assert pieces.stock(db, [bar.object_id]) == {bar.object_id: Decimal(6)}
    articles.release(db, staff, bar, {**BAR, "spec": ["Flachstahl S355"]}, "Güte", None, art.Change("yes", "blocked"))
    new = pieces.receive(db, staff, bar, pieces.Incoming(origin="found", content="2", reason="Bestand"))[0]
    assert pieces.stock(db, [bar.object_id]) == {bar.object_id: Decimal(2)}, "(a)"
    order, _ = _order(db, staff, _cut(bar, "4"))
    plan = steps.view(db, staff, order).steps[0].uses[0]
    assert [s.object_id for s in plan.suggest] == [new.object_id] and plan.free == 2, "(b)"
    assert {r.object_id: r.version_locked for r in rows_of(db, [old, new])} == {
        old.object_id: True, new.object_id: False}, "(c)"


def test_a_blocked_piece_needs_no_more_material(db, staff):
    """Bug-Form: der Vorrat rechnet für ein gesperrtes Stück weiter Material ein («bestellen» ohne Bedarf)."""
    bar, _ = _stock(db, staff, "Flachstahl", BAR, "6")
    order, (a, _b) = _order(db, staff, _cut(bar, "0.6"), count=2)
    assert supply._open(steps.load(db, order)) == {bar.object_id: Decimal("1.2")}
    pieces.block(db, staff, a, "Riss")
    assert supply._open(steps.load(db, order)) == {bar.object_id: Decimal("0.6")}


# ── Der Nachweis gilt ab seiner Einführung (R47) ────────────────────────────────────────────────────

def test_a_new_proof_rule_never_judges_what_was_done_before(db, staff, welder):
    """Bug-Formen: (a) eine neue Regel macht aus allem Früheren einen Befund; (b) wer die Liste speichert, ohne sie
    zu ändern, setzt den Beginn neu – ein echter Befund verschwindet."""
    order, (a, b) = _order(db, staff, flow(), count=2)
    firm = order.company_object_id
    steps.done(db, welder, order, 1, a.object_id, scanned=True, answers=[ok(0, True)])
    fact = steps.load(db, order).facts[-1]
    rule = [{"skill": "Schweissen", "art": "Schweisszeugnis"}]
    company = proofs.set_rules(db, staff, firm, rule)
    since = company.proof_skills[0]["since"]
    before, after = fact.created_at - timedelta(hours=1), fact.created_at + timedelta(hours=1)
    company.proof_skills = [{**rule[0], "since": after.isoformat()}]
    assert proofs.findings(db, order, steps.load(db, order)) == [], "(a)"
    company.proof_skills = [{**rule[0], "since": before.isoformat()}]
    assert len(proofs.findings(db, order, steps.load(db, order))) == 1
    proofs.set_rules(db, staff, firm, rule + [{"skill": "Bauen", "art": "Kurs"}])
    kept = {r["skill"]: r["since"] for r in company.proof_skills}
    assert kept["Schweissen"] == before.isoformat() and kept["Bauen"] >= since, "(b)"
    proofs.set_rules(db, staff, firm, [{"skill": "Schweissen", "art": "Prüfbescheinigung"}])
    assert company.proof_skills[0]["since"] >= since


# ── Papiere ─────────────────────────────────────────────────────────────────────────────────────────

def test_the_protocol_names_unit_soll_tool_and_the_kind_of_deviation(db, staff, welder, painter):
    """Bug-Formen: (a) «Spaltmass: 2.1» ohne Einheit und Soll; (b) womit gemessen wurde, fehlt; (c) die Abweichung
    nennt nur ihren Grund (oder das Wort des Codes), nicht was sie ist."""
    order, (a,) = _order(db, staff, flow(first_checks=(MEASURE,)))
    _, (gauge,) = _stock(db, staff, "Fühlerlehre", {**PART, "asset": True}, "1")
    steps.done(db, welder, order, 1, a.object_id, scanned=True)
    steps.done(db, painter, order, 2, a.object_id, scanned=True)
    checking.second(db, staff, order, 1, a.object_id, [ok(0, "2.1", tool=gauge.object_id)])
    text = "\n".join(t for _, t in finish_papers._protocol_blocks(db, steps.load(db, order), a))
    assert "Spaltmass: 2.1 mm | Soll 2 mm −0.5 +0.5 | gut" in text, "(a)"
    assert f"gemessen mit {gauge.object_id}" in text, "(b)"
    assert f"Abweichung: {ds.DEVIATIONS['early']} | Schritt 2" in text, "(c)"


@pytest.fixture(autouse=True)
def conformity_open(monkeypatch):
    """Die Konformitätserklärung ist gesperrt (``tpl.CONFORMITY_OFF``) – hier geprüft, wie sie offen arbeitet."""
    monkeypatch.setattr(tpl, "CONFORMITY_OFF", None)


def _papers(db, staff):
    console = articles.create(db, staff, "Konsole")
    articles.release(db, staff, console, {**PART, "conformity": ["EN 1090-2"]}, "Erste", None, art.Change())
    (p,) = pieces.receive(db, staff, console, pieces.Incoming(origin="found", count=1, reason="Bestand"))
    order = make_order(db, staff, customer=party(db, "Kunde"), content=tpl.clean({
        "billing": "none", "start": {"pieces": "existing"},
        "finish": {"good": "customer", "papers": ["protocol", "conformity"]},
        "steps": [{"what": "Montieren", "who": ["Bauen"], "where": "here", "sometimes": False}]}))
    finish_papers.set_signer(db, staff, order.company_object_id, staff.object_id)
    pieces.grip(db, staff, order, p)
    steps.done(db, staff, order, 1, p.object_id, scanned=True)
    return order, p


def test_the_declaration_follows_the_protocol(db, staff):
    """Bug-Form: die Konformitätserklärung lässt sich vor dem Protokoll erstellen, auf dem sie beruht."""
    order, p = _papers(db, staff)
    assert "Zuerst das Prüfprotokoll" in finish_papers.conformity_problem(db, order, steps.load(db, order), p)
    finish_papers.make_protocol(db, staff, order)
    assert finish_papers.conformity_problem(db, order, steps.load(db, order), p) is None


def test_a_paper_with_an_open_block_is_not_released(db, staff):
    """Bug-Formen: (a) die Erklärung heisst «Freigegeben», obwohl niemand unterschrieben hat; (b) die Liste und die
    Seite sagen Verschiedenes; (c) unterschrieben bleibt sie offen."""
    order, p = _papers(db, staff)
    finish_papers.make_protocol(db, staff, order)
    doc = finish_papers.make_conformity(db, staff, order, p.object_id)
    seen = {detail(db, doc, staff).status, summaries(db, [doc])[0].status}
    assert seen == {st.UNTERSCHRIFT_OFFEN}, "(a, b)"
    signing.sign_here(db, doc, staff, PNG)
    assert {detail(db, doc, staff).status, summaries(db, [doc])[0].status} == {st.FREIGEGEBEN}, "(c)"


# ── Die Vorlage nennt zuerst, was zuoberst fehlt (T1) ───────────────────────────────────────────────

def test_gaps_come_in_the_order_of_the_page():
    """Bug-Form: es fehlt an einem Schritt und am Schluss – genannt wird nur der Schluss."""
    content = tpl.clean({"billing": "none", "start": {"pieces": "existing"}, "steps": [{"what": "A"}]})
    fields = [f for f, _ in tpl.gap_fields(content)]
    assert fields[0].startswith("content.steps.0.") and fields[-1] == "content.finish.good"


def test_an_ended_piece_is_never_to_do_whatever_its_steps_say():
    """Rein: ``ended`` schliesst eine Einheit ab, ``barred`` hält sie am ersten offenen Schritt."""
    rows = [{"what": "A", "who": ["Bauen"]}, {"what": "B", "who": ["Bauen"]}]
    prog = ds.progress(rows, [1, 2, 3], [], ended=[1], barred=[2])
    assert (prog.at(1), prog.todo(1), prog.finished) == ([3], [3], False)
    assert dfin.open_step(rows, prog, 2) is not None and prog.blocked(2)
    assert "abgeschlossen" in ds.done_problem(rows, prog, 1, 1, "100000001")[1]
    assert ds.progress(rows, [1, 2], [], ended=[1], barred=[2]).finished
