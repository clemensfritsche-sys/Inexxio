"""►►► **Der Takt** – was nicht davon abhängen darf, dass irgendwo ein Browser offen ist. ◄◄◄

Cloud Scheduler ruft alle 5 Minuten, Tag und Nacht, ``POST /api/v1/internal/tick``
(``routers/internal``, Anmeldung ``core/oidc``; eingerichtet im Deploy, ``infra/README.md``).
Was er tut, steht **an dieser einen Stelle**: ``TASKS``, eine Liste von Aufgaben. Für jede gilt:

* **eigene Sitzung, eigene Transaktion** – das System handelt (``system_session("job")``);
* **wiederholbar** – ein zweiter Lauf direkt danach findet nichts mehr zu tun;
* **einzeln gesperrt** – ein Advisory-Lock je Aufgabe (``core/locks.hold``, auf einer
  eigenen Verbindung, über Commits hinweg): läuft sie gerade anderswo, wird sie
  **übersprungen**, nicht verdoppelt;
* **mit Zeitgrenze** – nach ``START_WITHIN`` Sekunden beginnt keine Aufgabe und kein Schritt
  mehr; ein angefangener Schritt ist durch die Zeitgrenzen seiner Abrufe (höchstens 30 s)
  begrenzt. So bleibt der Lauf unter der Anfrage-Grenze von Cloud Run (60 s);
* **ein Fehlschlag hält die übrigen nicht auf** – er wird gemeldet (Antwort und Cloud
  Logging), die nächste Aufgabe läuft;
* **ein kaputter Eintrag auch nicht** – jede Schleife über Einträge (Mails, Gespräche, Seiten,
  Bedeutungs-Zahlen) läuft durch ``each``: je Eintrag gespeichert,
  eine Ausnahme kostet nur diesen Eintrag und wird gezählt – nach ein paar Versuchen gibt er auf,
  statt jeden Lauf wieder vorne zu stehen.

**Was eine Aufgabe getan hat, steht im Log** (Ereignis ``tick.<name>`` mit den Zahlen) –
nichts, wenn nichts geschah: 288 Läufe am Tag füllen das Log nicht mit Leerlauf.
"""

import time
import traceback
import zlib
from dataclasses import dataclass, field
from typing import Any, Callable, Optional


from ..core import locks
from ..core.actor import system_session
from ..core import report

#: Danach beginnt der Takt nichts Neues mehr (Sekunden ab Beginn des Laufs).
START_WITHIN = 20.0
#: Bis dahin muss auch die KI fertig sein (Sekunden ab Beginn) – Cloud Scheduler wartet 60 s.
FINISH_WITHIN = 50.0



#: Ein Schritt von ``each`` sagt damit: für diesen Lauf ist Schluss (KI weg, Deckel) – das bisher
#: Getane bleibt, der Eintrag kommt im nächsten Lauf wieder.
STOP = object()
#: Ein Eintrag, an dem der Takt so oft scheiterte, gilt als aufgegeben (``tick.item_failed``).
TRIES = 3


@dataclass
class Ran:
    """Was ``each`` tat: die Ergebnisse der gelungenen Schritte und die Zahl der Fehlschläge."""
    done: list[Any] = field(default_factory=list)
    failed: int = 0
    #: Ein Schritt sagte ``STOP``.
    stopped: bool = False


def each(db, items, step: Callable[[Any, Any], Any], deadline: float, *, what: str,
         failed: Optional[Callable[[Any, Any, str], None]] = None) -> Ran:
    """►►► **Je Eintrag ein Schritt – die eine Schleife des Takts.** ◄◄◄

    Vor jedem Eintrag die Zeitgrenze; je Eintrag gespeichert (ein Sicherungspunkt, dann
    ``commit``). Gibt ``step`` ``STOP`` zurück, endet der Lauf hier. **Wirft ein Schritt, kostet
    das nur diesen Eintrag**: zurückgerollt, gemeldet (``core/report``), und ``failed(db, item,
    problem)`` hält den Fehlschlag fest (eigene Transaktion) – so zählt er, und der Eintrag gibt
    nach seinen Versuchen auf, statt jeden Lauf wieder vorne zu stehen."""
    ran = Ran()
    for item in items:
        if time.monotonic() >= deadline:
            break
        point = db.begin_nested()
        try:
            got = step(db, item)
        except Exception as exc:        # noqa: BLE001 – gemeldet und gezählt, der nächste läuft
            _undo(db, point)
            ran.failed += 1
            report.error(f"TICK {what} {_label(item)}: {exc!r}", trace=traceback.format_exc())
            _fail(db, failed, item, f"{type(exc).__name__}: {exc}"[:300], what)
            continue
        if point.is_active:
            point.commit()
        db.commit()
        if got is STOP:
            ran.stopped = True
            break
        ran.done.append(got)
    return ran


def _undo(db, point) -> None:
    """Den Schritt zurücknehmen – nur ihn, wenn sein Sicherungspunkt noch steht (hat er selbst
    gespeichert, ist der Rest schon fest), sonst die ganze offene Transaktion."""
    try:
        if point.is_active:
            point.rollback()
            return
    except Exception:               # noqa: BLE001 – dann eben alles Offene
        pass
    db.rollback()


def _fail(db, failed, item, problem: str, what: str) -> None:
    if failed is None:
        return
    try:
        failed(db, item, problem)
        db.commit()
    except Exception as exc:        # noqa: BLE001 – gemeldet, der Lauf geht weiter
        db.rollback()
        report.error(f"TICK {what} {_label(item)}: failure not recorded: {exc!r}")


def item_failed(what: str):
    """Der gewöhnliche Fehlschlag eines Eintrags: ``tick.item_failed`` mit ``what`` und dem
    Eintrag – gezählt mit ``gave_up``."""
    def note(db, item, problem: str) -> None:
        from . import log
        log.event(db, "tick.item_failed", None, {"what": what, "item": _key(what, item),
                                                  "problem": problem})
    return note


def _label(item: Any) -> Any:
    """Ein Eintrag in einer Meldung: seine Nummer (ein Auftrag), sonst er selbst (eine Id)."""
    return getattr(item, "object_id", item)


def _key(what: str, item: Any) -> str:
    return f"{what}:{_label(item)}"


def gave_up(db, what: str, item: Any) -> bool:
    """Ist dieser Eintrag ``TRIES``-mal gescheitert (``tick.item_failed``)?"""
    from . import log
    return log.tries(db, "tick.item_failed", "item", _key(what, item)) >= TRIES


@dataclass(frozen=True)
class Task:
    """Eine Aufgabe: ``run(db, deadline)`` gibt zurück, was sie getan hat (Zahlen für das
    Log) – oder nichts (leer / ``None``), wenn es nichts zu tun gab."""
    name: str
    run: Callable[[Any, float], Optional[dict[str, int]]]


@dataclass
class Outcome:
    name: str
    state: str                          # ok · skipped · failed
    detail: Optional[str] = None
    done: dict[str, int] = field(default_factory=dict)


def _seal(db, deadline: float) -> dict[str, int]:
    """Das Siegel des Logs: jeder abgeschlossene Tag, der noch keins hat."""
    from . import log
    return {"days": log.seal_due(db)}


def _leave(db, deadline: float) -> dict[str, int]:
    """**Wer ausgetreten ist, hat ab dem Folgetag keinen Zugang mehr zum ERP** (``leaving.end_access``)."""
    from . import leaving, pay_slips, people
    todo = [p for p in sorted(pay_slips.noticed(db)) if not gave_up(db, "leave", p)]
    ran = each(db, todo, lambda s, p: leaving.end_access(s, people.get(s, p)), deadline, what="leave",
               failed=item_failed("leave"))
    return {"ended": sum(ran.done), "failed": ran.failed}


def _loop(db, deadline: float) -> dict[str, int]:
    """Die Wiederholungen (E15): der nächste Auftrag, wenn sein Tag gekommen ist (``loops.run_due``)."""
    from . import loops
    return loops.run_due(db, deadline)


def _shop(db, deadline: float) -> dict[str, int]:
    """**Bezahlte Bestellungen der Website nachholen**, deren Meldung nie ankam (``web_orders.catch_up``)."""
    from . import web_orders
    todo = [n for n in web_orders.waiting(db) if not gave_up(db, "shop", n)]
    ran = each(db, todo, web_orders.catch_up, deadline, what="shop", failed=item_failed("shop"))
    return {"orders": sum(ran.done), "failed": ran.failed}


def _mail(db, deadline: float) -> dict[str, int]:
    """Die Postfächer abgleichen und Fälliges senden (``mailbox.sync_all``) – das Netz unter
    Gmails Meldungen (``mailbox.push``); ein Browser gleicht nichts ab."""
    from . import mailbox
    new, sent = mailbox.sync_all(db, deadline=deadline)
    return {"new": new, "sent": sent}


def _portrait(db, deadline: float) -> dict[str, int]:
    """Das Foto der Unterschrift bei Google nachlesen und holen, das von Ausgetretenen löschen (``portrait.refresh``)."""
    from . import portrait
    return portrait.refresh(db, deadline)


#: So viele Einträge ohne Bedeutungs-Zahlen holt ein Lauf nach.
MEMORY_PER_RUN = 20


def _ai(db, deadline: float) -> dict[str, int]:
    """**Die KI im Takt** (Phase 5): Gespräche nachholen, auf die sie nicht antwortete · die
    Seiten gescannter PDF abschreiben
    (``pages``) · was eine Mail über ihren Absender sagt, als Vorschlag (``sender_read``) · fehlende Bedeutungs-Zahlen (Notizen, Dokumente – «im Wissen
    suchen»; braucht nur Vertex). Jeder Schritt speichert für
    sich – ein Ausfall der KI nimmt das Getane nicht zurück."""
    import time as _t
    from . import ai
    with ai.until(deadline - _t.monotonic() + FINISH_WITHIN - START_WITHIN):
        return _ai_steps(db, deadline)


def _ai_steps(db, deadline: float) -> dict[str, int]:
    import time as _t
    from . import ai, memory, talk
    done: dict[str, int] = {}
    if ai.available(db) and _t.monotonic() < deadline:
        done["answered"] = talk.catch_up(db, deadline)
    if ai.available(db) and _t.monotonic() < deadline:
        from . import pages
        done["pages"] = pages.catch_up(db, deadline)
    if ai.available(db) and _t.monotonic() < deadline:
        from . import sender_read
        done["senders"] = sender_read.run(db, deadline)
    if _t.monotonic() < deadline:          # Bedeutungs-Zahlen brauchen nur Vertex
        done["remembered"] = memory.catch_up(db, deadline, MEMORY_PER_RUN)
    return {k: v for k, v in done.items() if v}


def _site(db, deadline: float) -> dict[str, int]:
    """**Website-Statistik aufräumen** (``site_stats.prune``): der Schlüssel vergangener Tage
    geht weg – damit lässt sich keine Kennung mehr einer Adresse zuordnen –, alte Aufrufe auch; dazu die
    Zähler der automatischen Mails (``auto_mail.prune``)."""
    from . import auto_mail, site_stats
    return {**site_stats.prune(db), "auto_mails": auto_mail.prune(db)}


def _seals(db, deadline: float) -> dict[str, int]:
    """**Stimmt noch jedes Siegel des Logs?** – einmal im Monat je versiegeltem Tag (``log_check``)."""
    from . import log_check
    return log_check.run(db)


def _files(db, deadline: float) -> dict[str, int]:
    """**Stimmt noch jede abgelegte Datei?** – einmal im Monat je Datei die Prüfsumme (``file_check``)."""
    from . import file_check
    return file_check.run(db, deadline)


#: ►► **Die Aufgaben des Takts, in dieser Reihenfolge.** Das Siegel zuerst: es dauert
#:    Millisekunden und darf nie hinter einem langsamen Postfach warten; ebenso das Aufräumen der
#:    Website-Statistik (``site``: der Schlüssel des Vortags muss weg) und der Zugang nach einem Austritt
#:    (``leave``). Dann die KI: sie braucht am
#:    längsten und wartet auf die Mails, die der Abgleich eben holte. Zuletzt der Vergleich der
#:    Siegel (``seals``) und der Prüfsummen (``files``): beide haben den ganzen Monat Zeit.
TASKS: tuple[Task, ...] = (
    Task("seal", _seal),
    Task("site", _site),
    Task("leave", _leave),
    Task("loop", _loop),
    Task("shop", _shop),
    Task("mail", _mail),
    Task("portrait", _portrait),
    Task("ai", _ai),
    Task("seals", _seals),
    Task("files", _files),
)


def lock_key(name: str) -> int:
    """Der Schlüssel der Sperre einer Aufgabe – aus ihrem Namen, also für immer derselbe."""
    return locks.key(zlib.crc32(f"tick:{name}".encode()))


def _acquire(name: str):
    """Die Sperre der Aufgabe – ``None``, wenn sie gerade jemand hält (``core/locks``)."""
    return locks.hold(locks.TICK, lock_key(name))


def _release(con, name: str) -> None:
    locks.let_go(con, locks.TICK, lock_key(name))


def _counts(done: Optional[dict[str, Any]]) -> dict[str, int]:
    """Nur, was geschah – Zahlen über null."""
    return {k: int(v) for k, v in (done or {}).items() if v}


def _one(task: Task, deadline: float) -> Outcome:
    """Eine Aufgabe: sperren, in eigener Sitzung laufen, Getanes ins Log, freigeben."""
    con = _acquire(task.name)
    if con is None:
        return Outcome(task.name, "skipped", "Läuft gerade anderswo.")
    db = system_session("job")
    try:
        done = _counts(task.run(db, deadline))
        if done:
            from . import log
            log.event(db, f"tick.{task.name}", None, done)
        db.commit()
        return Outcome(task.name, "ok", done=done)
    except Exception as exc:        # noqa: BLE001 – gemeldet, die nächste Aufgabe läuft
        db.rollback()
        report.error(f"TICK {task.name} failed: {exc!r}\n{traceback.format_exc()}")
        return Outcome(task.name, "failed", f"{type(exc).__name__}: {exc}"[:300])
    finally:
        db.close()
        _release(con, task.name)


def run(tasks: Optional[tuple[Task, ...]] = None,
        start_within: float = START_WITHIN) -> list[Outcome]:
    """**Ein Lauf des Takts** – jede Aufgabe einmal, keine hält die anderen auf."""
    tasks = TASKS if tasks is None else tasks
    deadline = time.monotonic() + start_within
    out: list[Outcome] = []
    for task in tasks:
        if time.monotonic() >= deadline:
            out.append(Outcome(task.name, "skipped", "Keine Zeit mehr in diesem Lauf."))
            continue
        try:
            out.append(_one(task, deadline))
        except Exception as exc:    # noqa: BLE001 – auch die Sperre selbst kann scheitern
            report.error(f"TICK {task.name} not started: {exc!r}")
            out.append(Outcome(task.name, "failed", f"{type(exc).__name__}: {exc}"[:300]))
    return out
