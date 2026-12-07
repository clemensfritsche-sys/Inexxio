"""**Der Lebenszyklus eines Artikels** — ausser Betrieb nehmen, ersetzen, und was das
für die Stücklisten ringsum bedeutet.

Der Knopf «Deaktivieren / ersetzen» war eine **Attrappe**: er rief einen Dialog, den es
seit dem Basis-Neuaufbau nicht mehr gibt, und tat darum nichts. «Ersetzen» war überhaupt
nie gebaut. Was hier geprüft wird, sind die Sätze, aus denen der Ersatz besteht — jeder
gegen seine **Bug-Form**:

1. **Ausser Betrieb ist ein Zustand, kein Ende** – der Weg zurück ist derselbe Knopf.
2. **Es wird gemeldet, nicht erzwungen** – wer einen ausser Betrieb genommenen Artikel
   verbaut, bleibt erzeugbar und **sagt es selbst**.
3. **Transitiv** – eine Lücke drei Stufen tiefer ist meine Auskunft, mit dem Weg dorthin.
4. **Die Lösung steht beim Problem** – gibt es einen Nachfolger, wird er genannt.
5. **Gefiltert wird in der Datenbank**, nicht im Python – sonst lädt jede Artikel-Anzeige
   sämtliche Vorlagen des Hauses.
6. **Ersetzen ist eine Angabe an der Anlage des Nachfolgers**, kein zweiter Aufruf – und
   es nimmt den Vorgänger im selben Zug ausser Betrieb.
7. **Ein Vorgänger hat genau einen Nachfolger** – und er lässt sich als Ersatzteil
   wieder aktiv setzen, ohne dass die Reihe zerfällt.
8. **Zyklensicher** in beide Richtungen (Stückliste und Ersetzungskette).
9. **Die Stückliste steht nur am Detail** – ``None`` heisst «nicht geladen».

Gefahren wird über die **echten** Dienstpfade gegen echtes PostgreSQL: die JSONB-Frage
«nennt diese Vorlage Artikel X?» gibt es in SQLite gar nicht, und eine nachgestellte
Antwort wäre keine.
"""

import pathlib

import pytest

from tests.runner import session

BACKEND = pathlib.Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# Bedienung – keine Regel wird hier nachgebaut
# ---------------------------------------------------------------------------

def _article(db, name: str, *, consumes: list[tuple[int, int]] | None = None):
    """Ein freigegebener Artikel; ``consumes`` gibt ihm ein Verbrauchsmodul.

    Über den **echten** Anlagepfad (``services/articles.create_article``) – damit prüft
    der Test die Regel und nicht eine handgestellte Zeile.
    """
    from app.services import articles as svc

    steps = [{"module_type": "datenerfassung",
              "config": {"points": [{"label": "OK", "type": "bool"}]}}]
    if consumes:
        steps.append({
            "module_type": "verbrauch",
            "config": {"lines": [{"article": a, "quantity": q} for a, q in consumes]},
        })
    art = svc.create_article(
        db, {"name": name, "unit": "Stk", "serialization": "unit",
             "size": "10x20", "weight_kg": 1, "hs_code": "8431.10", "origin_country": "CH", "steps": steps},
        actor_id=None)
    db.flush()
    return art


def _retire(db, article):
    """Ausser Betrieb nehmen — **das ist Ersetzen** (Testnotiz #773).

    Einen Schalter dafür gibt es nicht mehr: ausser Betrieb geht ein Artikel dadurch, dass
    ein Nachfolger ihn ablöst, und der Zustand ist die Projektion davon. Wer ihn hier von
    Hand setzte, prüfte eine Angabe, die es im Betrieb gar nicht gibt.
    """
    from app.services import articles as svc

    successor = _article(db, "Nachfolger")
    svc.apply_replacement(db, predecessor=article, successor=successor)
    db.flush()
    return successor


def _detail(db, article):
    """Die Detail-Antwort, so wie sie die Oberfläche bekommt."""
    from app.routers.articles import _detail as build
    return build(db, article)


def _source(name: str) -> str:
    return (BACKEND / "app" / "services" / name).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 1 · Ausser Betrieb ist die FOLGE des Ersetzens – keine eigene Angabe
# ---------------------------------------------------------------------------

def test_out_of_service_is_the_consequence_of_being_replaced():
    """►►► **Es gibt genau EINE Angabe, und der Zustand fällt aus ihr heraus.** ◄◄◄

    «soll man das inaktiv setzen gänzlich eleminieren und die inaktivität indirekt über
    den ersetzungsartikel steuern?» (Testnotiz #773) – ja, und zwar so: ein Artikel geht
    dadurch ausser Betrieb, dass ein **Nachfolger** ihn ablöst. Der Zustand ist die
    Projektion von ``replaced_by_id``; einen Schalter gibt es nicht mehr.

    **Bug-Form, gegen die das steht:** die Spalte ``status`` daneben. Sie wurde von zwei
    Stellen gesetzt (dem Ersetzen und einem Knopf) und von ``may_create`` gelesen – ein
    von Hand stillgelegter Artikel **ohne** Nachfolger hing damit an genau dem Knopf, der
    ihn stillgelegt hatte, und wer ihn nicht fand, hatte den Artikel verloren.

    **Der eine Preis, ausdrücklich abgenommen:** ein abgelöster Artikel erzeugt nichts
    Neues mehr – auch nicht als Ersatzteil. Das war unter dem Zwei-Achsen-Modell möglich
    (#766) und ist es nicht mehr; wer den Vorgänger weiterbauen will, ersetzt ihn nicht.
    Bestehende Stücke bleiben unberührt: «ab Lager» ist weiterhin erlaubt (S98b).
    """
    from app.services import articles as svc

    db = session()
    try:
        art = _article(db, "Rückweg")
        assert svc.may_create(art) is None, "Wer nicht abgelöst ist, erzeugt."

        successor = _retire(db, art)
        assert art.replaced_by_id == successor.object_id
        problem = svc.may_create(art)
        assert problem and str(successor.object_id) in problem, (
            "Der Grund muss den **Nachfolger** nennen – dort entsteht das Neue; ein "
            f"blosses «ist inaktiv» liesse den Menschen suchen. Gefunden: {problem!r}"
        )
        assert svc.may_create(successor) is None, "Der Nachfolger erzeugt weiterhin."
    finally:
        db.rollback()
        db.close()


def test_the_state_follows_the_link_and_nothing_else():
    """**Die Projektion ist die einzige Verbindung** – und sie ist keine Kopie.

    Bug-Form: eine zweite Angabe, die dasselbe behauptet. Sie liefe auseinander, sobald
    jemand nur eine der beiden schreibt – genau das war der Fall.
    """
    from app.domain import statuses as st

    db = session()
    try:
        art = _article(db, "Projektion")
        assert art.status == st.FREIGEGEBEN
        successor = _retire(db, art)
        assert art.status == st.INAKTIV
        assert successor.status == st.FREIGEGEBEN
        # Und der Zustand ist **nirgends gespeichert**: er kann nicht abweichen.
        from app.models import Article
        assert "status" not in Article.__table__.c
    finally:
        db.rollback()
        db.close()


# ---------------------------------------------------------------------------
# 2 · Wer mich verbaut, steht an mir – gefiltert in der Datenbank
# ---------------------------------------------------------------------------

def test_used_in_names_who_builds_me():
    """**«Was mache ich kaputt?» steht am Datensatz, nicht in einem Dialog.**

    Bug-Form: die Frage wurde gar nicht gestellt – der Knopf nahm einen Artikel ausser
    Betrieb (bzw. hätte es getan), ohne dass irgendwo stand, wer ihn braucht.
    """
    from app.services import bom

    db = session()
    try:
        screw = _article(db, "Schraube M6")
        other = _article(db, "Nichts damit")
        gear = _article(db, "Getriebe", consumes=[(screw.object_id, 4)])

        names = [r.object_id for r in bom.used_in(db, screw)]
        assert names == [gear.object_id], (
            f"Genau das Getriebe nennt die Schraube – gefunden {names}."
        )
        assert bom.used_in(db, other) == [], "Wer niemanden nennt, wird nirgends genannt."
        # Der Verwender trägt seinen Zustand mit: «(ausser Betrieb)» ist eine Warnung,
        # ohne den Zustand wäre es eine blosse Aufzählung.
        assert bom.used_in(db, screw)[0].status == gear.status
    finally:
        db.rollback()
        db.close()


def test_used_in_is_filtered_in_the_database():
    """**Die Frage gehört in die Abfrage.**

    Bug-Form (erste Fassung dieser Datei): alle ``(Article, ArticleProcessStep)`` laden und
    im Python filtern. Das ist bei drei Artikeln unauffällig und bei tausend die Sekunde,
    die jede Artikel-Anzeige kostet – für eine Frage, die PostgreSQL mit ``@>`` beantwortet.
    """
    src = _source("bom.py")
    assert ".contains(" in src and "JSONB" in src, (
        "``used_in`` muss über JSONB-Containment filtern (``@>``), nicht im Python."
    )
    body = src[src.index("def used_in("):src.index("def _walk_down(")]
    assert "for owner, step in" not in body, (
        "Kein Nachfiltern im Python – wer hier eine Schleife über alle Vorlagen sieht, "
        "hat die Bug-Form zurück."
    )


# ---------------------------------------------------------------------------
# 3+4 · Ausser Betrieb genommene Zutaten – transitiv, mit Weg und Nachfolger
# ---------------------------------------------------------------------------

def test_a_retired_input_is_reported_with_its_path():
    """**Transitiv, und der Weg dorthin steht dabei.**

    Maschine → Getriebe → Schraube. Wird die Schraube ausser Betrieb genommen, ist das
    eine Auskunft der **Maschine** – sonst müsste jemand die Stückliste von Hand
    absteigen, um zu verstehen, warum seine Maschine nicht mehr baubar ist.

    Bug-Form: nur die direkte Stückliste lesen – dann meldet die Maschine nichts, obwohl
    ihr ein Teil fehlt.
    """
    from app.services import bom

    db = session()
    try:
        screw = _article(db, "Schraube M6")
        gear = _article(db, "Getriebe", consumes=[(screw.object_id, 4)])
        machine = _article(db, "Maschine", consumes=[(gear.object_id, 1)])
        _retire(db, screw)

        rows = bom.retired_inputs(db, machine)
        assert [r.article.object_id for r in rows] == [screw.object_id]
        assert [v.object_id for v in rows[0].via] == [gear.object_id], (
            "Der Weg nennt die Stufe dazwischen – ohne ihn wüsste niemand, WO das Problem sitzt."
        )
        # Direkt darüber ist der Weg leer: die Schraube steht dort in der eigenen Stückliste.
        assert bom.retired_inputs(db, gear)[0].via == ()
        # Und wer nichts davon verbaut, meldet nichts.
        assert bom.retired_inputs(db, screw) == []
    finally:
        db.rollback()
        db.close()


def test_a_retired_input_names_its_successor():
    """**Die Lösung steht dort, wo das Problem gemeldet wird.**

    Bug-Form: nur «Schraube M6 ist ausser Betrieb» melden. Dann sucht der Mensch den
    Nachfolger von Hand – obwohl das System ihn kennt.
    """
    from app.services import articles as svc, bom

    db = session()
    try:
        old = _article(db, "Schraube alt")
        gear = _article(db, "Getriebe", consumes=[(old.object_id, 4)])
        new = _article(db, "Schraube neu")
        svc.apply_replacement(db, predecessor=old, successor=new)
        db.flush()

        row = bom.retired_inputs(db, gear)[0]
        assert row.article.object_id == old.object_id
        assert row.replaced_by is not None and row.replaced_by.object_id == new.object_id
        assert row.replaced_by.name == "Schraube neu"
    finally:
        db.rollback()
        db.close()


def test_a_retired_input_is_reported_not_forbidden():
    """**Melden, nicht erzwingen.**

    Der Verwender bleibt **erzeugbar**, solange Restbestand da ist – das ist die
    Wirklichkeit, und sie zu verbieten wäre eine Regel gegen den Betrieb. Verboten ist
    nur, was der ausser Betrieb genommene Artikel selbst tut: **Neues** erzeugen.

    Bug-Form: die Kaskade erzwingen – dann reisst ein einzelnes ausgelaufenes Teil einen
    ganzen Baum von Artikeln mit, und niemand kann die Restbestände noch aufbrauchen.
    """
    from app.services import articles as svc, bom

    db = session()
    try:
        screw = _article(db, "Schraube M6")
        gear = _article(db, "Getriebe", consumes=[(screw.object_id, 4)])
        _retire(db, screw)

        assert svc.may_create(screw) is not None, "Der ausser Betrieb genommene erzeugt nichts."
        assert svc.may_create(gear) is None, (
            "Der Verwender bleibt erzeugbar – die Lücke ist eine Auskunft, keine Sperre."
        )
        assert gear.status != screw.status, "Und er wird auch nicht mitgezogen."
        assert bom.retired_inputs(db, gear), "Gemeldet wird sie trotzdem."
    finally:
        db.rollback()
        db.close()


def test_the_bom_graph_survives_a_cycle():
    """**Zyklensicher.**

    Der Stücklisten-Graph ist nirgends gegen Kreise geschützt (die einzige Prüfung gilt je
    Auftrag, nicht über Artikel hinweg). Bug-Form: ohne ``seen`` läuft die Ansicht endlos –
    und zwar nicht beim Anlegen, sondern beim Öffnen eines Artikels.
    """
    from app.models import ArticleProcessStep
    from app.services import bom

    db = session()
    try:
        a = _article(db, "Kreis A")
        b = _article(db, "Kreis B", consumes=[(a.object_id, 1)])
        # A verbraucht B – der Kreis entsteht von Hand, weil kein Dienstpfad ihn zulässt.
        db.add(ArticleProcessStep(
            article_id=a.id, position=9, module_type="verbrauch",
            config={"lines": [{"article": b.object_id, "quantity": 1}]}))
        _retire(db, b)
        db.flush()

        rows = bom.retired_inputs(db, a)      # muss enden, nicht hängen
        assert [r.article.object_id for r in rows] == [b.object_id]
    finally:
        db.rollback()
        db.close()


# ---------------------------------------------------------------------------
# 5 · Ersetzen – eine Angabe an der Anlage des Nachfolgers
# ---------------------------------------------------------------------------

def test_the_successor_takes_the_predecessor_out_of_service():
    """**Ein Vorgang, ein Aufruf.**

    Bug-Form: zwei Klicks – erst den Nachfolger anlegen, dann den Vorgänger ausser
    Betrieb nehmen. Das ist eine Gelegenheit, den zweiten zu vergessen, und dann laufen
    zwei «gültige» Fassungen nebeneinander.
    """
    from app.domain import statuses as st
    from app.services import articles as svc

    db = session()
    try:
        old = _article(db, "Fassung 1")
        new = svc.create_article(
            db, {"name": "Fassung 2", "unit": "Stk", "serialization": "unit",
                 "size": "10x20", "weight_kg": 1, "hs_code": "8431.10", "origin_country": "CH",
                 "steps": [{"module_type": "datenerfassung",
                            "config": {"points": [{"label": "OK", "type": "bool"}]}}],
                 "replaces_object_id": old.object_id},
            actor_id=None)
        db.flush()

        assert old.replaced_by_id == new.object_id, "Die Kante zeigt alt → neu."
        assert old.status == st.INAKTIV, (
            "Ersetzen NIMMT ausser Betrieb – das ist keine zusätzliche Wirkung, sondern "
            "die Bedeutung: wer abgelöst ist, erzeugt nichts Neues mehr."
        )
        assert new.status == st.FREIGEGEBEN
        # Und beide Richtungen der Kette stehen an der Antwort.
        assert _detail(db, old).replaced_by.object_id == new.object_id
        assert _detail(db, new).replaces.object_id == old.object_id
    finally:
        db.rollback()
        db.close()


def test_a_replaced_predecessor_stays_in_the_chain_and_produces_nothing():
    """**Abgelöst heisst abgelöst** – die Reihe bleibt lesbar, die Erzeugung nicht.

    Testnotiz #766 fragte, ob ein ersetzter Artikel als **Ersatzteil** wieder aktiv werden
    dürfe. Unter dem Zwei-Achsen-Modell ging das (Status und Reihe wussten nichts
    voneinander); mit #773 ist der Zustand die **Projektion** der Reihe, und damit ist der
    Weg fort – **ausdrücklich abgenommen** («soll man das inaktiv setzen gänzlich
    eleminieren und die inaktivität indirekt über den ersetzungsartikel steuern?»). Wer
    den Vorgänger weiterbauen will, ersetzt ihn nicht.

    Was **bleibt**, hält dieser Wächter fest, denn es ist die Hälfte, die immer noch
    zählt: die Reihe ist in beide Richtungen lesbar, ein zweiter Nachfolger bleibt
    verboten, und die **bestehenden Stücke** sind unberührt – «ab Lager» ist weiterhin
    erlaubt (S98b). Bug-Form wäre, aus «erzeugt nichts» ein «gibt es nicht» zu machen.
    """
    from app.domain import statuses as st
    from app.services import articles as svc

    db = session()
    try:
        old = _article(db, "Fassung 1")
        new_art = svc.create_article(
            db, {"name": "Fassung 2", "unit": "Stk", "serialization": "unit",
                 "size": "10x20", "weight_kg": 1, "hs_code": "8431.10", "origin_country": "CH",
                 "steps": [{"module_type": "datenerfassung",
                            "config": {"points": [{"label": "OK", "type": "bool"}]}}],
                 "replaces_object_id": old.object_id},
            actor_id=None)
        db.flush()
        assert old.replaced_by_id == new_art.object_id
        assert old.status == st.INAKTIV, "Der Zustand folgt der Reihe – ohne zweite Angabe."

        problem = svc.may_create(old)
        assert problem and str(new_art.object_id) in problem, (
            "Der Grund nennt den Nachfolger: dort entsteht das Neue."
        )
        detail = _detail(db, old)
        assert detail.replaced_by is not None and detail.replaced_by.object_id == new_art.object_id, (
            "Und die Antwort sagt weiterhin, wer ihn abgelöst hat – abgelöst ist nicht "
            "gelöscht."
        )
        assert svc.replaceable_problem(old) is not None, (
            "Ein zweiter Nachfolger bleibt verboten – sonst gäbe es zwei «neueste "
            "Fassungen», und keine Auflösung könnte sagen, welche gilt."
        )
    finally:
        db.rollback()
        db.close()


def test_an_article_is_replaced_at_most_once():
    """**Ein Vorgänger hat genau einen Nachfolger** – und die Ablehnung nennt ihn.

    Bug-Form: zwei Nachfolger zulassen. Dann gibt es zwei «neueste Fassungen», und keine
    Auflösung kann sagen, welche gilt.
    """
    from app.domain.errors import Rejected
    from app.services import articles as svc

    db = session()
    try:
        old = _article(db, "Fassung 1")
        new = _article(db, "Fassung 2")
        svc.apply_replacement(db, predecessor=old, successor=new)
        db.flush()

        # Die Regel gibt es genau EINMAL: bei der Anlage, am gesperrten Vorgänger.
        with pytest.raises(Rejected) as e:
            svc.create_article(
                db, {"name": "Fassung 3", "unit": "Stk", "serialization": "unit",
                     "size": "10x20", "weight_kg": 1, "hs_code": "8431.10", "origin_country": "CH",
                     "steps": [{"module_type": "datenerfassung",
                                "config": {"points": [{"label": "OK", "type": "bool"}]}}],
                     "replaces_object_id": old.object_id},
                actor_id=None)
        assert str(new.object_id) in str(e.value.detail), (
            "Die Ablehnung nennt den bestehenden Nachfolger – sonst sucht ihn der Mensch."
        )
    finally:
        db.rollback()
        db.close()


def test_two_replacements_at_the_same_moment_give_exactly_one_successor():
    """**Zwei ersetzen zugleich** (zwei Sitzungen): die erste hat den Vorgänger ersetzt, aber
    noch nicht gespeichert, da ersetzt die zweite. Die zweite wartet an der Sperre und wird
    dann abgewiesen. Bug-Form: beide bestehen, die zweite überschreibt ``replaced_by_id``
    still – und der Nachfolger der ersten hängt an nichts mehr."""
    import threading
    import time

    from app.domain.errors import Rejected
    from app.models import Article
    from app.services import articles as svc

    def draft(name: str, replaces: int) -> dict:
        return {"name": name, "unit": "Stk", "serialization": "unit", "size": "10x20",
                "weight_kg": 1, "hs_code": "8431.10", "origin_country": "CH",
                "steps": [{"module_type": "datenerfassung",
                           "config": {"points": [{"label": "OK", "type": "bool"}]}}],
                "replaces_object_id": replaces}

    setup = session()
    try:
        old_id = _article(setup, "Gleichzeitig alt").object_id
        setup.commit()
    finally:
        setup.close()
    outcome: list[str] = []

    def late() -> None:
        s = session()
        try:
            svc.create_article(s, draft("Gleichzeitig B", old_id), actor_id=None)
            s.commit()
            outcome.append("ok")
        except Rejected:
            outcome.append("rejected")
        except Exception as exc:                               # noqa: BLE001
            outcome.append(type(exc).__name__)
        finally:
            s.rollback()
            s.close()

    early = session()
    try:
        first = svc.create_article(early, draft("Gleichzeitig A", old_id), actor_id=None)
        first_id = first.object_id
        other = threading.Thread(target=late)
        other.start()
        time.sleep(1.0)                 # die zweite steht jetzt an der Sperre
        early.commit()
        other.join(timeout=60)
        assert outcome == ["rejected"], outcome
        check = session()
        try:
            old = check.query(Article).filter(Article.object_id == old_id).one()
            assert old.replaced_by_id == first_id
        finally:
            check.close()
    finally:
        early.close()


def test_the_replacement_chain_survives_a_cycle():
    """**Auch die Ersetzungskette wird gekappt gelesen.**

    Bug-Form: ohne ``seen`` liesse ein Kreis in ``replaced_by_id`` jede Auflösung «wer ist
    die neueste Fassung?» endlos laufen – und die läuft bei **jedem** Öffnen eines Artikels.
    """
    from app.services import articles as svc

    db = session()
    try:
        a = _article(db, "Kette A")
        b = _article(db, "Kette B")
        svc.apply_replacement(db, predecessor=a, successor=b)
        b.replaced_by_id = a.object_id      # der Kreis, von Hand
        db.flush()

        chain = svc.chain_of(db, a)         # muss enden, nicht hängen
        assert [c.object_id for c in chain] == [b.object_id], (
            "Die Kette wird **vor** dem zweiten Besuch gekappt – ein Artikel steht in "
            "seiner eigenen Kette genau einmal, nämlich am Anfang."
        )
    finally:
        db.rollback()
        db.close()


# ---------------------------------------------------------------------------
# 6 · Die Stückliste steht nur am Detail
# ---------------------------------------------------------------------------

def test_the_bom_is_loaded_at_the_detail_only():
    """``None`` heisst «nicht geladen», nicht «nichts gefunden».

    Bug-Form: die Stückliste im Feed mitliefern. Zwei Abfragen je Artikel × zweihundert
    Artikel je Feed-Aufruf – und der Feed braucht sie nicht, er zeigt eine Liste.
    Umgekehrt wäre eine **leere** Stückliste im Feed eine Falschaussage: sie sähe aus wie
    «dieser Artikel wird nirgends verbaut».

    **Auch die Schreibpfade antworten ohne sie.** Das Umfeld ist eine eigene Frage; sie
    dort mitzurechnen hiesse, sie zweimal zu stellen und trotzdem nur dort zu haben, wo
    zufällig gerade geschrieben wurde.
    """
    from app.routers.articles import _out

    db = session()
    try:
        screw = _article(db, "Schraube M6")
        _article(db, "Getriebe", consumes=[(screw.object_id, 4)])

        assert _out(screw).bom is None, "Im Feed bleibt sie ungeladen."
        detail = _detail(db, screw)
        assert detail.bom is not None and len(detail.bom.used_in) == 1

        src = (BACKEND / "app" / "routers" / "articles.py").read_text(encoding="utf-8")
        assert src.count("return _detail(") == 1, (
            "Genau EIN Pfad liefert das Umfeld: das ``GET``-Detail."
        )
    finally:
        db.rollback()
        db.close()



def test_the_origin_country_has_one_spelling():
    """**Zolltarifnummer und Ursprungsland gehören der Sache** (§3.1) – gepflegt am Artikel,
    vom Beleg nur vorbelegt. Das Land kommt in einer Schreibweise an, gleich was getippt wurde:
    «ch» und «CH» wären auf dem Beleg zwei Länder. Früher stellte das nur die Oberfläche sicher
    (``toUpperCase()`` im Artikel-Editor) – ein anderer Weg zur Route (ein Handgriff der KI)
    hätte es umgangen. Bug-Form: das Land reist ungenormt in die Datenbank."""
    from app.schemas.article import ArticleCreate
    assert ArticleCreate(name="Welle", origin_country=" ch ").origin_country == "CH"
    assert ArticleCreate(name="Welle", origin_country="").origin_country is None
    assert ArticleCreate(name="Welle", hs_code=" 8431.10 ").hs_code == "8431.10"
