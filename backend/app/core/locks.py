"""►►► **Jede Sperre – EINE Stelle** (Advisory-Locks: die Räume, die Schlüssel, zwei Arten). ◄◄◄

* **bis zum Ende der Transaktion** (``xact``): Start, ein Handgriff, ein Gespräch.
* **über Commits hinweg** (``hold`` · ``let_go``): eine Aufgabe des Takts –
  siehe unten.
* **kurz** (``brief``): was am Schema schreibt (Start, Migration), wartet auf eine Tabelle nur einen Augenblick.
* **eine Zeile** (``person``): eine Person zur Zeit – Zeiterfassung, Verträge, Personalangaben und
  Zeilen von Hand derselben Person laufen nacheinander, nie gegeneinander.

Die Zahlen der Räume bleiben, wie sie sind: während eines Deploys laufen alte und neue Fassung
nebeneinander, eine neue Zahl hiesse zwei Sperren für dieselbe Sache.


Eine Sitzung gibt ihre Verbindung beim Commit an den Pool zurück; eine Sitzungs-Sperre bliebe
dann an einer fremden Verbindung hängen. Darum hält ``hold`` die Sperre auf einer **eigenen**
Verbindung, bis ``let_go`` sie freigibt – und gibt eine Verbindung nie mit halber Sperre in den
Pool zurück (dann wird sie verworfen). Leser: der Takt (``services/tick``, je Aufgabe).
"""

from typing import Any, Optional

from sqlalchemy import text

# ─── Die Räume (zwei Schlüssel: Raum, Nummer) ────────────────────────────────────────────
TICK = 778_899          # eine Aufgabe des Takts (``services/tick``)
HANDGRIFF = 5051        # «dieser Handgriff läuft gerade» (``services/handgriff``)
TALK = 5052             # «die KI antwortet in diesem Gespräch» – Stream und Takt nie beide
SPAM = 5053             # «über diese aussortierte Anfrage wird entschieden» (``services/spam``)
PAYROLL = 5054          # Lohnlauf einer Gesellschaft: Freigabe und Zahlungsdatei (``services/payroll``)
JOURNAL = 5055          # Journal einer Gesellschaft: die nächste Journalnummer, lückenlos (``services/journal``)
VERSION = 5056          # eine Sache bekommt ihre nächste Fassung (``services/versions``)
PIECE = 5057            # die Stücke eines Artikels: Eingang gegen die Belegzeile, Ort ohne Zyklus (``services/pieces``)
STEP = 5058             # die Schritte eines Auftrags: erledigen, «nicht nötig», zurücknehmen der Reihe nach (``services/steps``)
REMOVAL = 5059          # der Ausbau aus einem Gerät: was noch darin steckt (``services/removals``)
BELONGS = 5060          # «gehört zu» zwischen Aufträgen, ohne Kreis (``services/orders``)
LOOP = 5061             # eine Wiederholung: je Kette ein Schreiber (``services/loops``)
PROPOSE = 5062          # ein Vorschlag entsteht: derselbe zweimal zugleich ist einer (``services/handgriff``)
INQUIRY = 5063          # aus einer Anfrage der Website wird ein Auftrag, genau einer (``services/wishes``)
ORDER = 5065            # ein Auftrag entsteht von Hand: je Person einer nach dem anderen (``services/orders``)
LOGINS = 5064           # die Konten bei einem Anbieter: jede E-Mail einmal (``services/logins``)
AUTO_MAIL = 5069        # automatische Mails an eine Adresse: zählen, dann senden (``services/auto_mail``)
# ─── Einzelne Schlüssel (ein Schlüssel; überschneiden sich nie mit den Räumen) ─────────
RECALL = 778_899_005    # «Informiert» am Rückruf: zwei zugleich sind einer (``services/recall``)
STARTUP = 778_899_001   # der Start (``main``): Trigger einer nach dem anderen
SEAL = 778_899_003      # das Siegel des Logs (im SQL von ``domain/log``)
TASKS = 778_899_004     # wer woran ist (``services/tasks.take`` · ``view``) – eine zur Zeit


def key(number: int) -> int:
    """Eine Nummer (Objekt, Zeile) als Schlüssel – passt in die 31 Bit eines Raums."""
    return number & 0x7FFF_FFFF


def xact(db: Any, space: int, number: Optional[int] = None, wait: bool = True) -> bool:
    """►► Die Sperre bis zum Ende der Transaktion. ``wait=False``: ``False``, wenn sie jemand
    hält. Ohne ``number`` ist ``space`` ein einzelner Schlüssel (``STARTUP``). ◄◄"""
    fn = "pg_advisory_xact_lock" if wait else "pg_try_advisory_xact_lock"
    if number is None:
        got = db.execute(text(f"SELECT {fn}(:s)"), {"s": space}).scalar()
    else:
        got = db.execute(text(f"SELECT {fn}(:s, :k)"), {"s": space, "k": key(number)}).scalar()
    return True if wait else bool(got)


#: ►► **So lange wartet, wer am Schema schreibt, auf eine Tabelle** ◄◄ (Start · Migration, ``alembic/env.py``). Kurz, weil
#: sich hinter ihm jeder anstellt, der die Tabelle nur lesen will – und kürzer als die Suche der Datenbank nach einem
#: Deadlock (1 s), damit er nachgibt und nie eine laufende Anfrage abbricht. Danach: alles zurück, später noch einmal.
BRIEF = "500ms"


def brief(db: Any) -> None:
    """Ab hier wartet diese Transaktion auf jede Sperre höchstens ``BRIEF``."""
    db.execute(text(f"SET LOCAL lock_timeout = '{BRIEF}'"))


def gave_way(exc: Exception) -> bool:
    """Scheiterte es nur an einer Sperre (Wartegrenze oder Deadlock)? – dann lohnt sich ein neuer Versuch."""
    return getattr(getattr(exc, "orig", None), "pgcode", None) in ("55P03", "40P01")


def person(db: Any, person_id: int) -> None:
    """►► **Eine Person zur Zeit** – ihre Zeile in ``user_profiles`` (``FOR UPDATE``) bis zum Ende der
    Transaktion. EINE Sperre für Zeiterfassung (``time_entries.record`` · ``swipe``), Verträge
    (``employment.add_contract``), Personalangaben (``staff_facts.write``) und Zeilen von Hand
    (``pay_slips.lock_lines``). ◄◄"""
    db.execute(text("SELECT id FROM user_profiles WHERE id = :i FOR UPDATE"),
               {"i": person_id}).scalar_one()


def hold(space: int, key: int) -> Optional[Any]:
    """Die Sperre ``(space, key)`` – ihre Verbindung, oder ``None``, wenn sie gerade jemand hält."""
    from .database import engine
    con = engine.connect()
    try:
        got = con.execute(text("SELECT pg_try_advisory_lock(:s, :k)"),
                          {"s": space, "k": key}).scalar()
        con.commit()
    except BaseException:
        con.invalidate()
        con.close()
        raise
    if got:
        return con
    con.close()
    return None


def let_go(con: Any, space: int, key: int) -> None:
    """Die Sperre freigeben und die Verbindung zurückgeben – scheitert das, wird sie verworfen."""
    try:
        con.execute(text("SELECT pg_advisory_unlock(:s, :k)"), {"s": space, "k": key})
        con.commit()
    except Exception:       # noqa: BLE001 – die Verbindung nie mit der Sperre zurückgeben
        con.invalidate()
    finally:
        con.close()
