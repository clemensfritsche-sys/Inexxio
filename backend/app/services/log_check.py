"""►►► **Stimmt noch jedes Siegel des Logs?** – der monatliche Vergleich (GeBüV Art. 3, wie ``file_check``). ◄◄◄

Jeder abgeschlossene Tag des Logs trägt ein Siegel, verkettet mit dem des Vortags (``log.seal_due``). Der Takt (Aufgabe
«seals») rechnet jedes **einmal im Monat** nach: ``PER_RUN`` Tage je Lauf, der Reihe nach, bis alle vor diesem Monat
durch sind – so bleibt ein Lauf kurz, auch wenn das Log über Jahre wächst (gemessen: 500'000 Einträge in 3 s).

* **Ein Tag, der nicht mehr stimmt**, ist ein Befund: ``core/report`` ERROR (Google schickt dem Betreiber eine Mail).
  Eine Schwärzung erklärt sich selbst und ist keiner (``log.tampered``).
* **Wie weit er ist**, steht im Log: ``tick.seals`` mit ``through`` (der Tag als JJJJMMTT) – keine eigene Tabelle.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..core import clock, report
from . import file_check, log

#: So viele versiegelte Tage rechnet ein Lauf nach.
PER_RUN = 30
#: Das Ereignis, unter dem der Takt das Getane festhält (``tick._one``).
EVENT = "tick.seals"


def due(db: Session, limit: int) -> list[date]:
    """Die nächsten versiegelten Tage vor diesem Monat, die dieser Monat noch nicht nachgerechnet hat."""
    at = file_check.reached(db, EVENT)
    after = datetime.strptime(str(at), "%Y%m%d").date() if at else date.min
    return [d for (d,) in db.execute(
        text("SELECT day FROM log_seal WHERE day > :after AND day < :month ORDER BY day LIMIT :n"),
        {"after": after, "month": clock.month_of(clock.today()), "n": limit})]


def run(db: Session) -> dict[str, int]:
    """►► **Eine Portion nachrechnen** – was geschah, als Zahlen für das Log. ◄◄"""
    days = due(db, PER_RUN)
    if not days:
        return {}
    broken = log.tampered(db, days[0], days[-1])
    for d in broken:
        report.error(f"Log-Prüfung: das Siegel vom {clock.day(date.fromisoformat(d))} stimmt nicht mehr – an diesem Tag "
                     "wurde das Log verändert.")
    return {"checked": len(days), "broken": len(broken), "through": int(f"{days[-1]:%Y%m%d}")}
