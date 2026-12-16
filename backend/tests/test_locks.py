"""Jede Sperre an EINER Stelle (``core/locks``): die Räume, die Schlüssel, zwei Arten."""

import pathlib
import re

from app.core import locks

APP = pathlib.Path(__file__).resolve().parents[1] / "app"
_SQL = re.compile(r"pg_(?:try_)?advisory")
#: Wo das SQL selbst stehen darf: die Sperren und der Trigger des Siegels (läuft in PostgreSQL).
_HOME = {"core/locks.py", "domain/log.py"}


def _hits(text: str) -> list[int]:
    return [n for n, line in enumerate(text.splitlines(), 1) if _SQL.search(line)]


def test_no_lock_outside_the_one_place():
    found = [f"{p.relative_to(APP)}:{n}" for p in APP.rglob("*.py")
             if p.relative_to(APP).as_posix() not in _HOME for n in _hits(p.read_text())]
    assert not found, f"Advisory-Lock ausserhalb von core/locks: {found}"


def test_the_guard_sees_the_bug_form():
    assert _hits('db.execute(text("SELECT pg_advisory_xact_lock(:s, :k)"))') == [1]


def test_every_space_is_its_own():
    spaces = [locks.TICK, locks.RECORDING, locks.HANDGRIFF, locks.TALK]
    singles = [locks.STARTUP, locks.SEAL, locks.TASKS]
    assert len(set(spaces)) == len(spaces) and len(set(singles)) == len(singles)
    assert all(0 < s < 2**31 for s in spaces) and locks.key(2**40 + 7) == 7


#: Die Sperre einer Person (``locks.person``) – eine Zeile in ``user_profiles`` FOR UPDATE.
_PERSON = re.compile(r"query\(UserProfile[^)]*\).*with_for_update|user_profiles\b.*FOR UPDATE")


def _person_hits(text: str) -> list[int]:
    return [n for n, line in enumerate(text.splitlines(), 1) if _PERSON.search(line)]


def test_a_person_is_locked_in_one_place():
    """Zeiterfassung, Personalangaben und Lohn sperren eine Person über ``locks.person`` – nie
    eine eigene Sperre daneben (sonst warten zwei Wege nicht aufeinander)."""
    found = [f"{p.relative_to(APP)}:{n}" for p in APP.rglob("*.py")
             if p.relative_to(APP).as_posix() != "core/locks.py" for n in _person_hits(p.read_text())]
    assert not found, f"Sperre einer Person ausserhalb von core/locks: {found}"


def test_the_person_guard_sees_the_bug_form():
    assert _person_hits("db.query(UserProfile.id).filter(UserProfile.id == p.id).with_for_update().one()") == [1]
    assert _person_hits('text("SELECT id FROM user_profiles WHERE id = :i FOR UPDATE")') == [1]
    assert _person_hits("db.query(Voucher).filter(Voucher.id == v).with_for_update().one()") == []
