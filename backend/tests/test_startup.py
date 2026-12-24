"""►►► **Der Start baut kein Schema – er vernichtet nichts, und er ernennt niemanden**
(Cleanup Oktober 2026). ◄◄◄

Gefahren gegen echtes PostgreSQL. Jede Prüfung nennt die Regel und ist gegen ihre
Bug-Form gegengeprüft.
"""

import os
import random
import re
import subprocess
import sys
import threading
import time

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app import main
from app.core import auth, locks
from app.core.database import engine
from app.models import UserProfile
from tests.runner import BACKEND, session


def test_nobody_becomes_admin_by_being_first(monkeypatch):
    """Admin wird nur ``initial_admin_email`` – auch wenn es (noch) keinen Admin gibt.
    Vorher war auf einer leeren Datenbank Admin, wer sich als Erster anmeldete."""
    db = session()
    try:
        db.query(UserProfile).filter(UserProfile.role == "admin").update(
            {UserProfile.role: "employee"}, synchronize_session=False)
        db.flush()
        oid = random.randint(900_000_000, 999_999_999)
        monkeypatch.setattr(auth.settings, "initial_admin_email", f"boss{oid}@x.ch")
        u = auth._create_user(db, f"uid-{oid}", f"first{oid}@x.ch", {})
        assert u.role == "user"
        auth._sync_user_profile(db, u, u.email, {})
        assert u.role == "user"
        boss = auth._create_user(db, f"uid-b{oid}", f"BOSS{oid}@x.ch", {})
        assert boss.role == "admin"
    finally:
        db.rollback()
        db.close()


def _start_code() -> str:
    """Der **Code** von ``main.py`` – ohne Kommentare und Docstrings, die die entfernten
    Netze ja gerade beschreiben."""
    import ast
    import pathlib
    src = pathlib.Path(main.__file__).read_text()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Module)):
            doc = ast.get_docstring(node, clean=False)
            if doc:
                src = src.replace(doc, "")
    return "\n".join(line.split("#")[0] for line in src.splitlines())


def test_the_start_builds_no_schema():
    """**Das Schema baut allein die Migration** – der Start legt nichts an, ändert keine
    Spalte und löscht nichts (gedroppt wird in einer Migration, nicht beim Start).

    Bug-Formen: ein ``create_all``, ``ALTER TABLE``, ``ADD``/``DROP COLUMN`` oder
    ``DROP TABLE`` steht wieder im Start-Code; der Start schreibt eine Spalte, die kein
    Modell kennt (``articles.status``)."""
    code = _start_code()
    for word in ("create_all", "ALTER TABLE", "ADD COLUMN", "DROP COLUMN", "DROP TABLE",
                 "UPDATE articles SET status"):
        assert word not in code, f"Der Start baut wieder am Schema («{word}»)."


def test_the_start_runs_twice_without_harm():
    """Mehrere Worker und Instanzen starten gegen dieselbe Datenbank: der Start (Trigger,
    Betreiber, Rechtstexte) läuft beliebig oft und legt nichts doppelt an."""
    from fastapi.testclient import TestClient

    from app.models import CompanySettings
    from app.services import sites
    session()   # Schema herrichten
    seen = []
    for _ in range(2):
        with TestClient(main.app):
            pass
        db = session()
        try:
            seen.append((sites.find_operator(db).id, db.query(CompanySettings).count()))
        finally:
            db.close()
    assert seen[0] == seen[1], "der zweite Start hat eine Gesellschaft angelegt oder den Betreiber gewechselt"
    db = session()
    try:
        assert db.query(CompanySettings).filter(CompanySettings.is_operator).count() <= 1
        trigger = db.execute(text("SELECT count(*) FROM pg_trigger WHERE tgname = 'trg_log_row' "
                                  "AND tgrelid = 'messages'::regclass")).scalar()
        assert trigger == 1
    finally:
        db.close()


def test_the_start_runs_when_a_mapped_table_is_gone():
    """**Ein Drop zerstört den Rückfallweg nicht** (Befund 6, Bauplan E0): fehlt eine Tabelle,
    die der Code noch mappt (nach dem Drop zurück auf die Revision davor), schreibt der Start
    die Trigger trotzdem – nur an die Tabellen, die stehen.

    Gefahren in einer Transaktion, die zurückgerollt wird: eine gemappte Tabelle ist weg
    (``holidays`` trägt einen Zeilen-Trigger des Logs). Bug-Form (gegengeprüft): ohne
    ``to_regclass`` in ``log.triggers_sql`` → «relation … does not exist», der Start bricht ab."""
    db = session()
    try:
        db.execute(text("ALTER TABLE holidays RENAME TO holidays_weg"))
        main._sync_database_rules(db)
        rows = db.execute(text("SELECT count(*) FROM pg_trigger WHERE tgname = 'trg_log_row' "
                               "AND tgrelid = 'messages'::regclass")).scalar()
        assert rows == 1, "Die Tabellen, die stehen, tragen ihren Zeilen-Trigger weiter."
    finally:
        db.rollback()
        db.close()


def test_every_database_url_uses_the_installed_driver():
    """Ohne Treiber in der Adresse wählt SQLAlchemy ab 2.1 psycopg 3 – installiert ist
    psycopg2. Ein ``postgresql://`` aus einem Secret liesse den Dienst sonst beim Start
    abstürzen. Bug-Form (gegengeprüft): ohne den Validator bleibt die Adresse, wie sie ist."""
    from app.core.config import Settings
    for raw in ("postgresql://u:p@h/db", "postgres://u:p@h/db"):
        assert Settings(database_url=raw).database_url == "postgresql+psycopg2://u:p@h/db"
    keep = "postgresql+psycopg2://u:p@/db?host=/cloudsql/x"
    assert Settings(database_url=keep).database_url == keep


# ─── Der Start neben einem laufenden ERP ─────────────────────────────────────────────

def _triggers() -> dict[str, tuple]:
    """Jeder Trigger: welche Transaktion ihn zuletzt schrieb, was er tut, ob er an ist."""
    with engine.connect() as con:
        return {name: tuple(rest) for name, *rest in con.execute(text(
            "SELECT tgrelid::regclass || '.' || tgname, xmin::text, pg_get_triggerdef(oid), tgenabled::text "
            "FROM pg_trigger WHERE NOT tgisinternal"))}


#: Was jede Änderung an einer Tabelle hält, bis ihre Transaktion endet.
WRITES = "LOCK TABLE {} IN ROW EXCLUSIVE MODE"


def _run(sql: str) -> None:
    with engine.begin() as con:
        con.execute(text(sql))


def test_the_second_start_writes_no_trigger():
    """►► **Ein Trigger, der stimmt, wird nicht angefasst** ◄◄ – ihn neu zu schreiben sperrt seine Tabelle. Bug-Form
    (gegengeprüft): eine Angabe steht anders da, als PostgreSQL sie zeigt (``UPDATE OR DELETE``)."""
    session().close()
    main._write_rules()
    before = _triggers()
    assert len(before) > 100
    main._write_rules()
    assert _triggers() == before


OTHER = "CREATE TRIGGER trg_log_row AFTER {} ON orders FOR EACH ROW EXECUTE FUNCTION log_row('SELECT 1', '{{}}')"


@pytest.mark.parametrize("name, broken", [
    ("messages.trg_log_row", "ALTER TABLE messages DISABLE TRIGGER trg_log_row"),
    ("time_entries.trg_time_entries_append_only", "DROP TRIGGER trg_time_entries_append_only ON time_entries"),
    ("orders.trg_log_row", "DROP TRIGGER trg_log_row ON orders; " + OTHER.format("INSERT OR DELETE OR UPDATE")),
    ("orders.trg_log_row", "DROP TRIGGER trg_log_row ON orders; " + OTHER.format("INSERT")),
    ("log.trg_log_immutable", "ALTER TABLE log DISABLE TRIGGER ALL"),
], ids=["abgeschaltet", "gelöscht", "andere Angabe", "nur beim Anlegen", "Log offen"])
def test_the_start_heals_a_wrong_trigger(name, broken):
    """►► **Verglichen wird, was wirklich dasteht, nie ein Merker.** ◄◄ Fünf verfälschte Formen: der nächste Start stellt
    jede her. Bug-Form (gegengeprüft): er schreibt nur, was fehlt."""
    session().close()
    main._write_rules()
    want = {k: v[1:] for k, v in _triggers().items()}
    try:
        _run(broken)
        assert {k: v[1:] for k, v in _triggers().items()}.get(name) != want[name], "die Verfälschung greift nicht"
    finally:
        main._write_rules()
    assert {k: v[1:] for k, v in _triggers().items()} == want


def test_the_start_does_not_wait_for_an_open_request():
    """►► **Neben einer offenen Anfrage startet der Dienst sofort** ◄◄ (die KI antwortet bis vier Minuten in einer
    Transaktion, sie liest und schreibt). Bug-Form (gegengeprüft): jeder Start schreibt jeden Trigger – er wartet."""
    session().close()
    main._write_rules()
    with engine.connect() as talk:
        for table in ("user_profiles", "log", "time_entries"):
            talk.execute(text(f"SELECT count(*) FROM {table}"))
            talk.execute(text(WRITES.format(table)))
        main._write_rules()                                   # wartete er, gäbe er nach (``locks.BRIEF``) und scheiterte


@pytest.fixture
def wrong_trigger():
    """Ein Trigger an ``messages``, den der nächste Start wirklich schreiben muss."""
    session().close()
    main._write_rules()
    want = _triggers()["messages.trg_log_row"][1]
    _run("ALTER TABLE messages DISABLE TRIGGER trg_log_row")
    try:
        yield lambda: _triggers()["messages.trg_log_row"][1:] == (want, "O")
    finally:
        main._write_rules()


def test_a_waiting_start_never_stops_the_erp(monkeypatch, wrong_trigger):
    """►► **Ist wirklich etwas zu schreiben, gibt der Start nach und kommt wieder.** ◄◄ Solange jemand die Tabelle ändert,
    arbeitet jeder andere weiter; ist er fertig, steht der Trigger. Bug-Form (gegengeprüft): ohne ``locks.brief`` steht jeder
    hinter dem wartenden Start an."""
    monkeypatch.setattr(main, "RULES_PAUSE", 0.1)
    start = threading.Thread(target=main._rules)
    try:
        with engine.connect() as talk:
            talk.execute(text(WRITES.format("messages")))
            start.start()
            time.sleep(0.2)                                    # er wartet gerade auf die Tabelle
            with engine.connect() as other:
                other.execute(text("SET LOCAL lock_timeout = '3s'"))
                other.execute(text(WRITES.format("messages")))
            assert start.is_alive() and not wrong_trigger()
    finally:
        start.join(20)
    assert not start.is_alive() and wrong_trigger()


def test_a_start_that_never_gets_the_table_fails(monkeypatch, wrong_trigger):
    """Wird die Tabelle nicht frei, startet der Dienst nicht (die bisherige Revision läuft weiter) – nie ohne Trigger."""
    monkeypatch.setattr(main, "RULES_TRIES", 2)
    monkeypatch.setattr(main, "RULES_PAUSE", 0)
    with engine.connect() as talk:
        talk.execute(text(WRITES.format("messages")))
        with pytest.raises(OperationalError) as exc:
            main._rules()
    assert locks.gave_way(exc.value)


def test_a_migration_waits_only_briefly():
    """►► **Auch eine Migration steht nie vor allen anderen an** ◄◄ (``alembic/env.py``): sie gibt nach, und der Lauf sagt
    es so, dass ``start.sh`` ihn erkennt. Bug-Form (gegengeprüft): ohne ``lock_timeout`` wartet sie, bis der Test abbricht."""
    session().close()
    env = {**os.environ, "DATABASE_URL": engine.url.render_as_string(hide_password=False)}
    with engine.connect() as other:
        other.execute(text("LOCK TABLE alembic_version IN ACCESS EXCLUSIVE MODE"))
        run = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, env=env,
                             capture_output=True, text=True, timeout=30)
    assert run.returncode != 0 and "LockNotAvailable" in run.stderr


@pytest.mark.parametrize("fails, said, tries, runs", [
    (2, "psycopg2.errors.LockNotAvailable", 3, True), (99, "psycopg2.errors.LockNotAvailable", 10, False),
    (99, "psycopg2.errors.UndefinedColumn", 1, False), (99, "Can't locate revision identified by 'x'", 1, True)],
    ids=["gesperrt, dann frei", "bleibt gesperrt", "echter Fehler", "Datenbank neuer als der Code"])
def test_start_sh_tries_again_only_for_a_lock(tmp_path, fails, said, tries, runs):
    """``start.sh``: nach einer Sperre ein neuer Versuch, nach jedem anderen Fehler nicht – und ohne Migration kein Dienst."""
    (tmp_path / "alembic").write_text(
        f'#!/bin/bash\necho x >> "{tmp_path}/tries"\n[ "$(wc -l < "{tmp_path}/tries")" -gt {fails} ] && exit 0\n'
        f'echo "{said}" >&2\nexit 1\n')
    (tmp_path / "sleep").write_text("#!/bin/bash\n")
    (tmp_path / "uvicorn").write_text("#!/bin/bash\necho DIENST\n")
    for name in ("alembic", "sleep", "uvicorn"):
        (tmp_path / name).chmod(0o755)
    run = subprocess.run(["bash", str(BACKEND / "start.sh")], capture_output=True, text=True, timeout=30,
                         env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"})
    assert len((tmp_path / "tries").read_text().split()) == tries
    assert ("DIENST" in run.stdout, run.returncode == 0) == (runs, runs), run.stdout


def test_no_migration_commits_on_its_own():
    """Ein neuer Versuch ist nur sicher, wenn vom gescheiterten nichts bleibt: jede Migration läuft in der EINEN Transaktion
    des Laufs."""
    own = re.compile(r"autocommit|CONCURRENTLY|\bCOMMIT\s*;|\.commit\(", re.I)
    found = [p.name for p in (BACKEND / "alembic" / "versions").glob("*.py") if own.search(p.read_text())]
    assert not found, f"Speichert selbst: {found}"
    assert own.search("with op.get_context().autocommit_block():") and not own.search("ON COMMIT DROP AS")
