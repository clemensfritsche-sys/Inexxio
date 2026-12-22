"""**Die Zustände eines Dokuments – ein eigener Katalog** (Befund 8, Bauplan E0).

Bis Dezember 2026 standen sie im Status-Katalog des Kerns (``domain/statuses``) neben Stück,
Auftrag und Artikel. Dokumente bleiben, der Kern wird neu gebaut: wer den Stück-Katalog
neu schreibt, darf die Dokumente nicht mitreissen. Darum steht ihre Achse hier, ohne Import
aus dem Kern.

Der Zustand ist **abgeleitet, nie gespeichert** (``domain/documents.status``); hier steht nur,
welche es gibt, wie sie heissen und welchen Ampelton sie tragen. Generiert nach
``frontend/src/lib/status-catalog.ts`` (``scripts/dump_statuses``).
"""

from dataclasses import dataclass

#: Freigegeben – alle verlangten Unterschriften sind da (oder keine verlangt).
FREIGEGEBEN = "freigegeben"

#: Freigegeben, aber es fehlt noch mindestens eine verlangte Unterschrift.
UNTERSCHRIFT_ANGEFRAGT = "unterschrift_angefragt"

#: Auf dem Papier steht ein Unterschriftsblock, den noch niemand unterschrieben hat und um den niemand gebeten ist.
UNTERSCHRIFT_OFFEN = "unterschrift_offen"

#: Eine verlangte Unterschrift wurde abgelehnt – endgültig.
ABGELEHNT = "abgelehnt"

#: Gelöscht. Der Datensatz bleibt (Art, Name, wer, wann, Grund), die Datei ist weg.
GELOESCHT = "geloescht"


@dataclass(frozen=True)
class State:
    """Ein Zustand eines Dokuments: Wert, Wort, Ampelton (die des Design-Systems, ``closed`` = grau)."""

    value: str
    label: str
    tone: str


#: **Die eine Liste.** Reihenfolge = Anzeige-Reihenfolge.
CATALOG: tuple[State, ...] = (
    State(FREIGEGEBEN, "Freigegeben", "done"),
    State(UNTERSCHRIFT_OFFEN, "Unterschrift offen", "pending"),
    State(UNTERSCHRIFT_ANGEFRAGT, "Unterschrift angefragt", "pending"),
    State(ABGELEHNT, "Abgelehnt", "danger"),
    State(GELOESCHT, "Gelöscht", "danger"),
)

_TONES = ("done", "pending", "danger", "closed")


def _check(catalog: tuple[State, ...] = CATALOG) -> None:
    """Wächter beim Start: kein Wert zweimal, kein unbekannter Ton."""
    seen: set[str] = set()
    for s in catalog:
        if s.value in seen:
            raise ValueError(f"Dokument-Zustand «{s.value}» steht zweimal im Katalog.")
        seen.add(s.value)
        if s.tone not in _TONES:
            raise ValueError(f"Dokument-Zustand «{s.value}» hat den Ton «{s.tone}» – "
                             f"erlaubt: {', '.join(_TONES)}.")


_check()

#: Wert → Wort, in Anzeige-Reihenfolge.
LABELS: dict[str, str] = {s.value: s.label for s in CATALOG}
