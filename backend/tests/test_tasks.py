"""►►► **Aufgaben – wer macht was** (Projektakte `docs/konzept/aufgaben.md`). ◄◄◄

Gefahren über den echten Dienst (``services/tasks``) gegen echtes PostgreSQL. Jeder Wächter
nennt seine Bug-Form:

- eine Aufgabe bei zwei Personen · eine Person mit zwei Aufgaben (unmöglich, nicht verboten)
- angeboten ohne Kompetenz · eine Kompetenz ohne Person
- nicht das früheste Datum zuerst (Arztpraxis-Modell)
- die Kompetenz folgt nicht dem Ort
- Nehmen: eine genommene Aufgabe wird anderen weiter angeboten · zwei nehmen zugleich
- eine erledigte Aufgabe hält ihren Platz
- Sichtbarkeit: verwaiste ohne «!»
"""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app.domain import competences as comp
from app.domain import modules
from app.domain.errors import Conflict, Forbidden, Invalid, NotFound
from app.models import TaskFocus, UserProfile
from app.schemas.communication import MessageIn
from app.services import communication, people, tasks
from tests.factories import new_person, post_office

TALK = comp.KOMMUNIZIEREN


def _staff(db, *competences: str, role: str = "employee") -> UserProfile:
    return new_person(db, role, competences=list(competences))


def _mail(db, actor: UserProfile, *, minutes_ago: int, subject: str):
    """Eine Mail eines Kunden an uns – offen, bis wir antworten."""
    customer = new_person(db, "user")
    sender = db.query(UserProfile).filter(UserProfile.object_id == customer.object_id).one()
    at = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    communication.create(db, MessageIn(channel="c999999990", subject=subject, body="?", at=at),
                         sender)
    return customer


def _focus(db) -> dict[int, str]:
    return {r.person_object_id: r.task_key
            for r in db.query(TaskFocus).filter(TaskFocus.task_key.isnot(None)).all()}


def _only(db, *people: UserProfile) -> None:
    """Nur diese Personen sind Personal – was die Datenbank sonst noch kennt, stört nicht."""
    keep = [p.id for p in people]
    db.execute(text("UPDATE user_profiles SET role = 'user' WHERE role IN ('admin', 'employee') "
                    "AND NOT (id = ANY(:keep))"), {"keep": keep})
    db.flush()


@pytest.fixture()
def office(db, monkeypatch):
    post_office(db, monkeypatch)
    # Die Stammdaten der Testpersonen sind unvollständig – das wären eigene Aufgaben, die hier
    # nur stören (geprüft wird anderswo, dass sie entstehen).
    monkeypatch.setattr(people, "missing_fields", lambda u: [])
    return db


# ─── Kompetenzen ───────────────────────────────────────────────────────────────────────

def test_every_module_names_its_competence_and_a_step_may_choose_another():
    """Bug-Formen: ein Modul ohne Vorgabe (dessen Schritte bekäme jeder); die Wahl am Schritt
    wird nicht gespeichert oder speichert die Vorgabe doppelt; ein unbekanntes Wort geht durch."""
    for m in modules.MODULES.values():
        assert m.competence in comp.COMPETENCES, m.key
    check = modules.get("datenerfassung")
    point = {"points": [{"label": "Sichtprüfung", "type": "bool"}]}
    assert check.competence_of(check.clean_step(point)) == comp.PRUEFEN
    chosen = check.clean_step({**point, "competence": "Kranprüfung"})
    assert (chosen or {}).get("competence") == "Kranprüfung"
    assert check.competence_of(chosen) == "Kranprüfung"
    assert "competence" not in (check.clean_step({**point, "competence": comp.PRUEFEN}) or {})
    with pytest.raises(Invalid):
        check.clean_step({**point, "competence": "Zaubern"})


def test_where_the_module_is_the_work_its_competence_is_fixed():
    """**Wählbar nur, wo der Inhalt sagt, wer es kann** (Datenerfassung, Verbrauch); bei Zahlung,
    Bewegen und Aussondern steht sie fest (Testlauf 29.11.2026, B18). Bug-Formen: eine andere
    Kompetenz an «Bewegen» geht durch oder wird still verworfen; ein alter Schritt mit einer
    gewählten Kompetenz an einem festen Modul bekommt sie weiterhin."""
    assert {k for k, m in modules.MODULES.items() if m.choosable} == {"datenerfassung", "verbrauch"}
    for key in ("bewegen", "beleg", "aussondern"):
        m = modules.get(key)
        with pytest.raises(Invalid):
            m.clean_step({"competence": "Elektrik"})
        assert m.competence_of({"competence": "Elektrik"}) == m.competence
    move = modules.get("bewegen")
    assert "competence" not in (move.clean_step({"competence": comp.BEWEGEN}) or {})


def test_the_last_person_cannot_lose_a_competence(db):
    """Bug-Formen: eine Kompetenz ohne Person; ein Kunde bekommt Kompetenzen."""
    lea = _staff(db, "Kranprüfung")
    with pytest.raises(Invalid):
        tasks.set_competences(db, lea, [])
    nico = _staff(db)
    tasks.set_competences(db, nico, ["Kranprüfung"])
    tasks.set_competences(db, lea, [])
    assert lea.competences == [] and nico.competences == ["Kranprüfung"]
    with pytest.raises(Invalid):
        tasks.set_competences(db, new_person(db, "user"), [TALK])


# ─── Die Kompetenz folgt dem Ort ───────────────────────────────────────────────────────

def test_a_mail_from_outside_is_a_task_at_the_customer_for_whoever_can_communicate(office):
    db = office
    lea = _staff(db, TALK)
    customer = _mail(db, lea, minutes_ago=5, subject="Prüftermin")
    found = [t for t in tasks.collect(db) if t.object_id == customer.object_id]
    assert len(found) == 1
    task = found[0]
    assert task.part == "kommunikation" and task.competence == TALK and task.only is None


# ─── Die Liste: jede sieht, was sie kann – wer nimmt, hat ──────────────────────────────

def _keys(view, flag: str) -> list[str]:
    return [m.key for m in view.visible if getattr(m, flag)]


def test_everyone_sees_what_they_can_do_earliest_first(office):
    """Bug-Formen: eine Mitarbeiterin ohne die Kompetenz bekommt sie angeboten; jemand mit der
    Kompetenz sieht sie nicht; die jüngere steht zuerst; ohne Nehmen hat sie schon jemand."""
    db = office
    lea, marco, nico = _staff(db, TALK), _staff(db, TALK), _staff(db, "Kranprüfung")
    _only(db, lea, marco, nico)
    old = _mail(db, lea, minutes_ago=90, subject="Alt")
    new = _mail(db, lea, minutes_ago=10, subject="Neu")
    for person in (lea, marco):
        view = tasks.view(db, person)
        offered = [m.object_id for m in view.visible if m.offered]
        assert offered == [old.object_id, new.object_id], "Das früheste Datum zuerst."
        assert view.mine is None, "Niemand hat etwas, bevor er nimmt."
        first = next(m for m in view.visible if m.object_id == old.object_id)
        assert first.type == "user" and first.name and first.since
    assert not [m for m in tasks.view(db, nico).visible
                if m.object_id in (old.object_id, new.object_id)]
    assert _focus(db) == {}


def test_whoever_takes_it_has_it_and_others_no_longer_see_it(office):
    """Bug-Formen: eine genommene Aufgabe wird anderen weiter angeboten; zwei Personen an einer;
    eine Person mit zweien (die neue ersetzt die alte nicht); der Admin sieht nicht, wer sie hat;
    ohne Kompetenz lässt sie sich nehmen."""
    db = office
    lea, marco, nico = _staff(db, TALK), _staff(db, TALK), _staff(db)
    admin = _staff(db, TALK, role="admin")
    _only(db, lea, marco, nico, admin)
    a = _mail(db, lea, minutes_ago=60, subject="Eins")
    b = _mail(db, lea, minutes_ago=30, subject="Zwei")
    key_a = next(m.key for m in tasks.view(db, lea).visible if m.object_id == a.object_id)
    key_b = next(m.key for m in tasks.view(db, lea).visible if m.object_id == b.object_id)
    tasks.take(db, lea, key_a)
    mine = tasks.view(db, lea)
    assert mine.mine is not None and mine.mine.key == key_a and not mine.mine.offered
    assert key_a not in [m.key for m in tasks.view(db, marco).visible], "Lea hat sie."
    seen = next(m for m in tasks.view(db, admin).visible if m.key == key_a)
    assert seen.holder == lea.object_id and seen.holder_name and not seen.offered
    with pytest.raises(Conflict):
        tasks.take(db, marco, key_a)
    with pytest.raises(Forbidden):
        tasks.take(db, nico, key_b)
    tasks.take(db, lea, key_b)
    assert _focus(db) == {lea.object_id: key_b}, "Eine Person, eine Aufgabe – die neue ersetzt."
    assert key_a in _keys(tasks.view(db, marco), "offered"), "Die alte ist wieder frei."
    with pytest.raises(Exception):
        db.add(TaskFocus(person_object_id=marco.object_id, task_key=key_b,
                         since=datetime.now(timezone.utc)))
        db.flush()


def test_a_done_task_frees_itself(office):
    """Eine erledigte Aufgabe zählt nicht mehr – das Lesen blendet sie nur aus (schreibt nichts),
    das nächste Nehmen gibt sie frei. Bug-Form: eine erledigte Aufgabe hält ihren Platz (der
    Schlüssel bliebe vergeben) – oder das Lesen schreibt."""
    db = office
    lea = _staff(db, TALK)
    _only(db, lea)
    customer = _mail(db, lea, minutes_ago=20, subject="Frage")
    key = next(m.key for m in tasks.view(db, lea).visible if m.object_id == customer.object_id)
    tasks.take(db, lea, key)
    sender = db.query(UserProfile).filter(UserProfile.object_id == lea.object_id).one()
    communication.create(db, MessageIn(channel="c999999990", subject="Frage", body="Antwort",
                                       to=[customer.object_id]), sender)
    view = tasks.view(db, lea)
    assert view.mine is None, "eine erledigte Aufgabe hat niemand mehr"
    assert _focus(db) == {lea.object_id: key}, "das Lesen schreibt nichts"
    with pytest.raises(NotFound):
        tasks.take(db, lea, key)
    other = _mail(db, lea, minutes_ago=5, subject="Neu")
    new_key = next(m.key for m in tasks.view(db, lea).visible if m.object_id == other.object_id)
    tasks.take(db, lea, new_key)
    assert _focus(db) == {lea.object_id: new_key}, "das Nehmen gibt die erledigte frei"


def test_reading_the_tasks_takes_no_lock(office, monkeypatch):
    """``GET /erp/tasks`` liest nur – keine Sperre, die Nehmende und Lesende aufeinander warten
    liesse. Bug-Form: ``view`` nimmt ``locks.TASKS``."""
    from app.core import locks
    db = office
    lea = _staff(db, TALK)
    _only(db, lea)
    taken: list = []
    monkeypatch.setattr(locks, "xact", lambda *a, **kw: taken.append(a) or True)
    tasks.view(db, lea)
    assert taken == []


def test_a_task_that_nobody_can_do_shows_to_everyone(office):
    """«!» heisst: niemand im Personal hat die Kompetenz (Anwesenheit zählt nicht mehr).
    Bug-Formen: eine verwaiste Aufgabe ist unsichtbar; eine, die jemand kann, trägt «!»."""
    db = office
    lea = _staff(db, TALK)
    nico = _staff(db, "Kranprüfung")
    _only(db, lea, nico)
    customer = _mail(db, lea, minutes_ago=5, subject="Frage")
    assert not [m for m in tasks.view(db, nico).visible if m.object_id == customer.object_id]
    tasks.set_competences(db, nico, ["Kranprüfung", TALK])
    tasks.set_competences(db, lea, [])
    nico.competences = ["Kranprüfung"]          # am Wächter vorbei: niemand kann es mehr
    db.flush()
    orphan = [m for m in tasks.view(db, nico).visible if m.object_id == customer.object_id]
    assert orphan and orphan[0].orphan and not orphan[0].offered


def test_taking_at_the_same_moment_gives_it_to_exactly_one(db, monkeypatch):
    """**Zwei nehmen zugleich** (zwei Sitzungen): die erste hat genommen, aber noch nicht
    gespeichert, da nimmt die zweite. Genau eine hat sie, die andere bekommt 409. Bug-Formen: beide
    «haben» sie, oder der eindeutige Schlüssel scheitert als 500 (``IntegrityError``)."""
    import threading
    import time
    from types import SimpleNamespace

    from app.services import ai, sites
    from tests.runner import session

    # Der Betreiber nur als Nummer – gespeichert wird hier nichts als die zwei Personen.
    operator = SimpleNamespace(object_id=999_999_901)
    monkeypatch.setattr(sites, "find_operator", lambda _db: operator)
    monkeypatch.setattr(ai, "near_cap", lambda _db: True)
    first, second = _staff(db, role="admin"), _staff(db, role="admin")
    ids = [first.id, second.id]
    db.commit()
    key = f"ai-cap:{operator.object_id}"
    outcome: list[str] = []

    def late() -> None:
        s = session()
        try:
            tasks.take(s, s.get(UserProfile, ids[1]), key)
            s.commit()
            outcome.append("ok")
        except Conflict:
            outcome.append("conflict")
        except Exception as exc:                               # noqa: BLE001
            outcome.append(type(exc).__name__)
        finally:
            s.rollback()
            s.close()

    early = session()
    try:
        tasks.take(early, early.get(UserProfile, ids[0]), key)
        other = threading.Thread(target=late)
        other.start()
        time.sleep(1.0)                 # die zweite steht jetzt an der Sperre bzw. am Schlüssel
        early.commit()
        other.join(timeout=60)
        assert outcome == ["conflict"], outcome
        holders = db.execute(text("SELECT person_object_id FROM task_focus WHERE task_key = :k"),
                             {"k": key}).scalars().all()
        assert holders == [first.object_id]
    finally:
        early.close()
        db.rollback()
        db.execute(text("UPDATE task_focus SET task_key = NULL WHERE task_key = :k"), {"k": key})
        db.execute(text("UPDATE user_profiles SET role = 'user' WHERE id = ANY(:ids)"), {"ids": ids})
        db.commit()


def test_a_document_without_reference_is_a_task_for_whoever_released_it(db):
    """Freigeben ohne Referenz geht, verloren geht nichts: bis es irgendwo hängt, ist es eine
    Aufgabe nur für die Person, die es freigab (Fehlerform: nie eine Aufgabe → das Dokument
    liegt still herum)."""
    from app.services import documents as docs
    staff, other = _staff(db), _staff(db)
    doc, _ = docs.file(db, raw=b"%PDF-1.4 lose", filename="a.pdf", mime="application/pdf",
                       art="Zeichnung", name="Lose", source="file", refs=[], actor=staff)
    found = [t for t in tasks.collect(db) if t.key == f"unfiled:{doc.object_id}"]
    assert len(found) == 1 and found[0].part == "referenz"
    assert tasks.may(staff, found[0]) and not tasks.may(other, found[0])
    ref = docs.attach(db, doc, other.object_id, staff)
    assert not [t for t in tasks.collect(db) if t.key.startswith("unfiled:")]
    docs.detach(db, doc, ref.id, staff)
    assert [t for t in tasks.collect(db) if t.key == f"unfiled:{doc.object_id}"]
    docs.delete(db, doc, "falsch", staff)
    assert not [t for t in tasks.collect(db) if t.key == f"unfiled:{doc.object_id}"]


def test_the_ai_cap_is_an_ordinary_task_for_the_admin(db, own_company, monkeypatch):
    """Ab 80 % des Deckels ist es eine Aufgabe am Betreiber mit dem Recht «admin» – wie Feiertage
    und Rechtstexte: angeboten wie jede, nie Mitarbeitenden. Bug-Form: ein «Hinweis», den nie
    jemand bekam und der in der Liste eigene Ausnahmen brauchte."""
    from app.services import ai, sites
    monkeypatch.setattr(sites, "find_operator", lambda _db: own_company)
    monkeypatch.setattr(ai, "near_cap", lambda _db: False)
    assert not [t for t in tasks.collect(db) if t.key.startswith("ai-cap:")]
    monkeypatch.setattr(ai, "near_cap", lambda _db: True)
    (task,) = [t for t in tasks.collect(db) if t.key.startswith("ai-cap:")]
    assert task.object_id == own_company.object_id and task.rule == "admin"
    admin, employee = _staff(db, role="admin"), _staff(db)
    assert tasks.may(admin, task) and not tasks.may(employee, task)


def test_an_old_version_hangs_on_the_new_document(db, own_company):
    """T3 Nr. 37: wird die AGB im Feld umgestellt, hängt die alte nirgends – eine Aufgabe; hängt
    sie am neuen Dokument (Dokument → Dokument), ist sie abgelegt. Auf sich selbst zeigt keins.
    (Fehlerformen: das umgestellte Feld versteckt das alte · ein Dokument als Referenz zählt nicht.)"""
    import pytest
    from app.domain.errors import Invalid
    from app.services import documents as docs
    staff = _staff(db)
    old, _ = docs.file(db, raw=b"%PDF-1.4 alt", filename="a.pdf", mime="application/pdf",
                       art="AGB", name="Alt", source="file", refs=[], actor=staff)
    new, _ = docs.file(db, raw=b"%PDF-1.4 neu", filename="n.pdf", mime="application/pdf",
                       art="AGB", name="Neu", source="file", refs=[], actor=staff)
    for doc in (old, new):
        docs.set_field(db, document_object_id=doc.object_id, object_id=own_company.object_id,
                       part=None, field="company.agb", actor=staff)
    assert f"unfiled:{old.object_id}" in {t.key for t in tasks.collect(db)}
    docs.attach(db, old, new.object_id, staff)
    keys = {t.key for t in tasks.collect(db)}
    assert f"unfiled:{old.object_id}" not in keys and f"unfiled:{new.object_id}" not in keys
    assert [d.object_id for d in docs.shown_on(db, new.object_id, staff)] == [old.object_id]
    with pytest.raises(Invalid):
        docs.attach(db, new, new.object_id, staff)
