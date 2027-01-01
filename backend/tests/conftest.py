"""Gemeinsame Test-Infrastruktur – die EINE Datenbank-Fixture.

Eine Sitzung holt jeder Test über ``tests.runner.session()`` (direkt) oder über die
Fixture ``db`` (sie rollt danach zurück und schliesst). Eigene ``_db()``-Kopien je Datei
gibt es nicht mehr: zwölf Kopien verhielten sich ohne PostgreSQL verschieden – 208 Tests
übersprangen sich, 80 wurden rot.

**In der CI ist die Datenbank Pflicht** (``INEXXIO_REQUIRE_DB=1``): ist sie nicht
erreichbar, bricht der Lauf sofort mit einem Satz ab, statt still ~300 Prüfungen zu
überspringen. Lokal ohne PostgreSQL überspringen sie sich mit Grund (``pytest -rs``
zeigt jeden).
"""

import os

# Der Schlüssel signierter Links – vor dem ersten Lesen der Einstellungen (``core/config``).
os.environ.setdefault("LINK_SECRET", "test-schluessel")

import pytest  # noqa: E402

from tests import factories, parts, runner  # noqa: E402

#: Die Dateien der **anderen** Teile (``tests/parts``); leer, wenn alles läuft.
ELSEWHERE = set(parts.all_files()) - parts.files_of(parts.PART) if parts.PART else set()


def pytest_ignore_collect(collection_path):
    return True if collection_path in ELSEWHERE else None


def pytest_report_header():
    return f"Teil {parts.PART}: ohne {len(ELSEWHERE)} Dateien der anderen Teile" if parts.PART else None


def pytest_sessionstart(session):
    """Pflicht-Datenbank: einmal am Anfang prüfen, nicht 300-mal einzeln scheitern."""
    if not runner.REQUIRE_DB:
        return
    from sqlalchemy import text

    os.environ.setdefault("FIREBASE_PROJECT_ID", "test")

    from app.core.database import engine
    try:
        with engine.connect() as con:
            con.execute(text("SELECT 1"))
    except Exception as exc:                                   # noqa: BLE001
        pytest.exit(f"INEXXIO_REQUIRE_DB=1, aber kein PostgreSQL erreichbar "
                    f"({type(exc).__name__}: {str(exc).splitlines()[0]}).", returncode=1)


@pytest.fixture(autouse=True)
def _without_model(request):
    """Ein Artikel in Stück braucht ein 3D-Modell (``art.BODY_UNITS``). Die meisten Fälle handeln von etwas anderem und legen
    ihre Artikel ohne an; wer die Pflicht selbst prüft, trägt ``@pytest.mark.model_required``."""
    if request.node.get_closest_marker("model_required"):
        yield
        return
    from app.domain import article
    with pytest.MonkeyPatch.context() as m:
        m.setattr(article, "BODY_UNITS", frozenset())
        yield


@pytest.fixture(autouse=True)
def _liable(request):
    """Die meisten Fälle spielen vor dem 1.1.2027 (der wirkliche Tag, feste Daten im November 2026) und tragen MWST: für sie
    beginnt die MWST-Pflicht früher. Wer den Beginn selbst prüft, trägt ``@pytest.mark.real_vat_start``.
    Ein eigener ``MonkeyPatch``: ``monkeypatch.undo()`` in einem Test nimmt ihn nicht mit weg."""
    if request.node.get_closest_marker("real_vat_start"):
        yield
        return
    from datetime import date

    from app.domain import vat_return
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(vat_return, "LIABLE_FROM", date(2020, 1, 1))
        yield


@pytest.fixture(autouse=True)
def _ai_calls_in_the_test_session(_without_model, _liable, monkeypatch):
    """Ein ``ai.call`` speichert im Betrieb sofort in eigener Sitzung (``ai.AT_ONCE``). Im Test steht er in der Sitzung
    des Tests und geht mit ihr weg – sonst füllte jeder Lauf den Tagesdeckel der Test-Datenbank.
    Die beiden Vorgaben oben stehen vor ``monkeypatch``, damit sie als Letzte zurückgehen: sonst stellte ein Test, der dieselbe Regel
    selbst verschiebt, danach die Vorgabe statt des wirklichen Werts wieder her, und spätere Tests rechneten falsch."""
    from contextlib import nullcontext

    from app.services import ai
    monkeypatch.setattr(ai, "AT_ONCE", nullcontext)


def pytest_configure(config):
    config.addinivalue_line("markers", "model_required: ein Artikel in Stück braucht ein 3D-Modell")
    config.addinivalue_line("markers", "real_vat_start: der wirkliche Beginn der MWST-Pflicht, 1.1.2027")


@pytest.fixture
def db():
    """Eine Sitzung gegen echtes PostgreSQL, danach zurückgerollt und geschlossen."""
    s = runner.session()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture
def make_person(db):
    """``make_person(role="user", company=…, …)`` – eine Person in der Sitzung ``db``."""
    return lambda role="user", **kw: factories.new_person(db, role, **kw)


@pytest.fixture
def make_firm(db):
    """``make_firm(name=None, form="AG", own=False, uid=None, …)`` – eine Firma in ``db``."""
    return lambda *a, **kw: factories.new_firm(db, *a, **kw)


@pytest.fixture
def own_company(db):
    """Eine eigene Gesellschaft in ``db``."""
    return factories.new_firm(db, own=True)


@pytest.fixture
def end_of_2026(monkeypatch):
    """Die Uhr steht am 30.12.2026 – für Dateien, deren Fälle im November und Dezember 2026 spielen (``pytestmark``). Ohne sie
    wurden sie am 1.1.2027 rot: Kurs des laufenden Monats, «Umgebucht» im laufenden Jahr.

    Gesetzt wird über ``monkeypatch`` selbst, nie über einen eigenen: stellt ein Test die Uhr nochmals, räumte ``monkeypatch`` nach
    dem eigenen auf und liess dessen Uhr in allen folgenden Tests stehen."""
    from datetime import date

    from app.core import clock
    monkeypatch.setattr(clock, "today", lambda: date(2026, 12, 30))
