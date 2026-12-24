"""►►► **Der monatliche Vergleich der Prüfsummen** (``services/file_check``, Takt «files»; GeBüV Art. 3, 10). ◄◄◄

Jede abgelegte Datei wird einmal im Monat gelesen und mit ihrer Prüfsumme verglichen – in kleinen Portionen, über
Läufe hinweg. Eine veränderte oder fehlende Datei meldet sich als ERROR (Mail an den Betreiber) und am Dokument;
ein Speicher, der gerade nicht antwortet, ist kein Befund. Je Regel die Gegenprobe."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import pytest

from app.core import clock, report
from app.core.actor import act
from app.domain.errors import Unavailable
from app.models import Attachment, Document, Log
from app.services import attachments, documents, file_check, tick
from tests.factories import new_person
from tests.runner import session
from tests.test_datei_ablage import _Bucket

NOW = datetime.now(timezone.utc)


@pytest.fixture
def db():
    s = session()
    who = new_person(s, "admin")
    act(s, "person", who.object_id, "test")
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture
def errors(monkeypatch):
    seen: list[str] = []
    monkeypatch.setattr(report, "error", lambda message, **facts: seen.append(message))
    return seen


@pytest.fixture(autouse=True)
def _quiet(monkeypatch, db):
    """Nur die eigenen Dokumente, und nichts wird festgeschrieben (``each`` speichert je Eintrag)."""
    monkeypatch.setattr(db, "commit", db.flush)
    first = db.query(Document.id).order_by(Document.id.desc()).limit(1).scalar() or 0
    real = file_check.due
    monkeypatch.setattr(file_check, "due", lambda db_, after, limit: real(db_, max(after, first), limit))


@pytest.fixture
def bucket(monkeypatch):
    class NotFound(Exception):
        """Wie Cloud Storage sich meldet, wenn ein Objekt fehlt."""

    class Bucket(_Bucket):
        def blob(self, name):
            blob = super().blob(name)
            if name not in self.store:
                def gone(**_):
                    raise NotFound(name)
                blob.download_as_bytes = gone
            return blob
    b = Bucket()
    monkeypatch.setattr(attachments, "bucket", lambda: b)
    return b


def _file(db, n: int, *, at: datetime = NOW - timedelta(days=40)) -> Document:
    doc, _ = documents.file(db, raw=f"%PDF-1.4 Beleg {n} {time.time_ns()}".encode(), filename=f"{n}.pdf",
                            mime="application/pdf", art="Vertrag", name=f"Beleg {n}", source="file", refs=[], actor=None)
    doc.created_at = at
    db.flush()
    return doc


def _blob(db, doc: Document) -> str:
    return db.get(Attachment, doc.file_id).token


def _run(db) -> dict[str, int]:
    """Ein Lauf wie im Takt: das Getane steht danach als ``tick.files`` im Log."""
    from app.services import log
    done = tick._counts(file_check.run(db, time.monotonic() + 30))
    if done:
        log.event(db, file_check.EVENT, None, done)
    return done


def test_every_file_is_compared_once_a_month_in_portions(db, bucket, errors, monkeypatch):
    """Fünf Dateien, zwei je Lauf: 2 · 2 · 1 · nichts mehr. Eine Datei aus diesem Monat kommt im nächsten dran; im
    nächsten Monat beginnt es von vorn."""
    docs = [_file(db, i) for i in range(5)]
    _file(db, 9, at=NOW)
    monkeypatch.setattr(file_check, "PER_RUN", 2)
    assert [_run(db).get("checked", 0) for _ in range(4)] == [2, 2, 1, 0]
    assert file_check.reached(db) == docs[-1].id
    assert errors == []
    later = clock.today() + timedelta(days=32)
    monkeypatch.setattr(clock, "today", lambda: later)
    assert file_check.reached(db) == 0 and _run(db)["checked"] == 2


def test_a_changed_or_missing_file_is_reported(db, bucket, errors):
    """Ein Byte anders, eine Datei weg: beide melden sich mit der Nummer, das Ereignis steht am Dokument, die übrigen
    laufen weiter. Gegenprobe: unverändert meldet nichts."""
    good, changed, gone, last = (_file(db, i) for i in range(4))
    bucket.store[_blob(db, changed)] += b"x"
    del bucket.store[_blob(db, gone)]
    done = _run(db)
    assert done == {"checked": 4, "broken": 2, "through": last.id}
    assert len(errors) == 2
    assert str(changed.object_id) in errors[0] and "Prüfsumme" in errors[0]
    assert str(gone.object_id) in errors[1] and "fehlt" in errors[1]
    marks = {e.object_id: e.payload["why"] for e in db.query(Log).filter(Log.event == file_check.BROKEN)
             if e.object_id in {d.object_id for d in (good, changed, gone, last)}}
    assert set(marks) == {changed.object_id, gone.object_id}


def test_a_storage_out_of_reach_is_no_finding(db, bucket, errors, monkeypatch):
    """Antwortet der Speicher nicht, endet der Lauf ohne Befund und macht beim nächsten Mal an derselben Stelle
    weiter – sonst käme bei jeder Störung eine falsche Meldung."""
    first, second = _file(db, 1), _file(db, 2)
    real = attachments.bytes_of

    def shaky(att):
        if att.id == second.file_id:
            raise Unavailable("gerade nicht")
        return real(att)
    monkeypatch.setattr(attachments, "bytes_of", shaky)
    assert _run(db) == {"checked": 1, "through": first.id}
    monkeypatch.setattr(attachments, "bytes_of", real)
    assert _run(db) == {"checked": 1, "through": second.id} and errors == []


def test_the_comparison_runs_in_the_tick():
    """Eine Aufgabe des Takts – die letzte: sie darf warten, die anderen nicht."""
    assert tick.TASKS[-1].name == "files" and file_check.EVENT == "tick.files"
