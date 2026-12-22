"""►►► **Die Kompetenzen – EINE Liste** (Projektakte `docs/konzept/aufgaben.md` §3). ◄◄◄

Was eine Person kann, damit ihr eine Aufgabe zugeteilt wird: die sieben Fähigkeiten des Neubaus
(``SKILLS``, seit E2 die einzigen; Migration 216 bildete die alten Wörter ab).

Welche Kompetenz eine Aufgabe braucht, steht hier **nicht** je Art: sie folgt dem Ort, an dem die
Aufgabe steht (``services/tasks.competence_of``). Gespeichert wird nur, wer welche hat
(``user_profiles.competences``). **Eine Kompetenz ohne Person gibt es nicht** – die letzte Person
kann sie nicht verlieren (``drop_problem`` ↔ ``assert_drop``).
"""

from __future__ import annotations

from typing import Iterable, Optional

from .errors import Invalid

BAUEN = "Bauen"
SCHWEISSEN = "Schweissen"
ELEKTRIK = "Elektrik"
KRANPRUEFUNG = "Kranprüfung"
BUERO = "Büro"
LAGER = "Lager"
KONSTRUIEREN = "Konstruieren"

#: ►► **Die Fähigkeiten** (Zielbild Fassung 9, Glossar 18: «Wer kann das?») – die Startdaten des
#: Betriebs: allgemeingültig, für jede Gesellschaft dieselben sieben. Recht ≠ Fähigkeit (V15):
#: «Verrechnen» ist ein Recht, keine Fähigkeit. Die alten Wörter (Kommunizieren, Verrechnen, Bewegen,
#: Prüfen) bildete Migration 216 ab. ◄◄
SKILLS: tuple[str, ...] = (BUERO, LAGER, BAUEN, SCHWEISSEN, ELEKTRIK, KONSTRUIEREN, KRANPRUEFUNG)

#: Die Liste – in der Reihenfolge, in der die Oberfläche sie zeigt.
COMPETENCES: tuple[str, ...] = SKILLS

#: Wer an einer fremden Person kommuniziert (Mail, Anruf, Anfrage) – das Büro.
COMMUNICATION: str = BUERO

#: Wer eine Fassung freigeben darf (R23, Startdaten: «Konstruieren»); der Admin immer.
RELEASE: str = KONSTRUIEREN


def clean(raw: object) -> Optional[str]:
    """Eine Kompetenz aus einer Eingabe – ein Wort der Liste oder nichts."""
    if raw is None or raw == "":
        return None
    if raw not in COMPETENCES:
        raise Invalid(f"«{raw}» ist keine Fähigkeit. Möglich: {', '.join(COMPETENCES)}.",
                      field="competence")
    return str(raw)


def clean_list(raw: Iterable[object] | None) -> list[str]:
    """Die Kompetenzen einer Person – jedes Wort aus der Liste, einmal, in ihrer Reihenfolge."""
    given = {clean(r) for r in (raw or [])} - {None}
    return [c for c in COMPETENCES if c in given]


def able(have: Iterable[str] | None, wanted: Iterable[str] | str | None, *, admin: bool = False) -> bool:
    """►►► **Kann diese Person das?** – eine der verlangten Fähigkeiten genügt; ohne Verlangtes kann es jede. ◄◄◄

    EINE Regel für «darf prüfen» (T3, T8, T9) und «bekommt die Aufgabe» (``tasks.may``). ``admin``: der Admin kann es
    immer – so bei der **zweiten Person**: bei zwei Leuten bliebe die Prüfung sonst liegen."""
    need = {wanted} if isinstance(wanted, str) else set(wanted or ())
    return admin or not need or bool(need & set(have or ()))


def drop_problem(competence: str, holders_after: int) -> Optional[str]:
    """►► **Warum diese Kompetenz nicht entzogen werden kann** – oder ``None``. ◄◄

    ``holders_after``: wie viele Personen sie danach noch hätten."""
    if holders_after < 1:
        return (f"«{competence}» hat sonst niemand. Zuerst einer anderen Person geben – "
                f"eine Fähigkeit ohne Person gibt es nicht.")
    return None


def assert_drop(competence: str, holders_after: int) -> None:
    """Das Tor zu ``drop_problem``."""
    problem = drop_problem(competence, holders_after)
    if problem:
        raise Invalid(problem, field="competences")
