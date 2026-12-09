"""►►► **Verfassen – ein Papier im Gespräch mit der KI.** ◄◄◄

Der Mensch sagt, was er braucht; die KI schreibt das Papier (Art, Name, Titel, Einleitung,
Abschnitte). **Wer unterschreibt, sagt das Feld «Unterschreiben»** (Objektnummern) – je Person
ein Block auf dem Papier; die KI ergänzt nur Partei, Firma und Funktion, nie eine Person. Gesetzt
wird es in der EINEN Vorlage (``a4.written``), auf A4-Seiten wie jeder Beleg. Das Gespräch lebt
im Browser: jede Runde schickt den Verlauf und den letzten Stand mit, gespeichert wird nichts – ein
Dokument entsteht erst mit der Freigabe (Regel 2). Um die Unterschrift gebeten wird erst mit
«Senden» (``signing``): es schlägt die Personen der Blöcke vor (``a4.signers_on``).

Ohne KI antwortet eine Runde mit dem Grund (``ai.problem``); ein fertiges Papier (``current``,
ohne Gespräch) setzt sich auch ohne sie.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from ..core import clock
from ..domain.errors import Invalid
from ..models import UserProfile
from . import ai, a4, legal, people, sites


class Section(BaseModel):
    title: str = Field(description="Überschrift des Abschnitts, z. B. «1. Gegenstand»")
    paragraphs: list[str] = Field(default_factory=list, description="Absätze, je ein Eintrag")
    bullets: list[str] = Field(default_factory=list, description="Aufzählungspunkte nach den Absätzen")


class Signatory(BaseModel):
    """Wer unterschreibt – so steht es im Block unter dem Papier."""
    object_id: int = Field(description="Objektnummer der Person, die unterschreibt (9-stellig) – nur "
                                       "wer im Feld «Unterschreiben» steht")
    party: str = Field("", max_length=60, description="Wofür sie unterschreibt, wie das Papier die Partei "
                                                     "nennt, z. B. «Arbeitgeberin», «Auftraggeber» – in jedem Block, "
                                                     "auch wer für sich selbst unterschreibt («Arbeitnehmerin»); "
                                                     "steht über der Linie")
    firm: str = Field("", max_length=120, description="Für welche Firma sie unterschreibt, z. B. «INEXXIO "
                                                     "GmbH»; leer, wenn für sich selbst")
    function: str = Field("", max_length=80, description="Ihre Funktion, z. B. «Geschäftsführer», "
                                                        "«Arbeitnehmer»; leer, wenn unbekannt")


class Paper(BaseModel):
    """Das Papier, wie die KI es schreibt – und was sie dem Menschen dazu sagt."""
    reply: str = Field("", description="Ein bis drei Sätze an den Menschen: was du geschrieben oder "
                                   "geändert hast, oder eine Rückfrage, wenn etwas Wesentliches fehlt.")
    art: str = Field(description="Die Art des Dokuments in einem Wort, z. B. «Vertrag», «Bestätigung»")
    name: str = Field(description="Was es von anderen derselben Art unterscheidet, z. B. «Wartung Heukran Muster AG 2027»")
    title: str = Field(description=(
        "Der Titel – Pflicht: die Überschrift des Texts, unter der Art im Kopf. Er sagt, worum es "
        "geht – mehr als die Art, nie nur sie, z. B. Art «Arbeitsvertrag» → «Arbeitsvertrag mit "
        "Thomas Stämpfli», Art «Vertrag» → «Wartung Heukran Muster AG 2027»"))
    intro: list[str] = Field(default_factory=list, description="Einleitende Absätze vor den Abschnitten")
    sections: list[Section] = Field(default_factory=list, description="Die Abschnitte des Papiers, in ihrer Reihenfolge")
    signers: list[Signatory] = Field(default_factory=list,
                                     description="Jede Person, die unterschreibt (Objektnummer), mit "
                                                 "Partei, Firma und Funktion – leer, wenn niemand "
                                                 "unterschreibt")

    @field_validator("signers", mode="before")
    @classmethod
    def _numbers(cls, v):
        # Ein Papier von früher (im Browser) nennt nur Namen – es gilt das Feld, nicht der Name.
        if not isinstance(v, list):
            return v
        return [x for x in v if not isinstance(x, (str, dict)) or (isinstance(x, dict) and "object_id" in x)]


def title_problem(paper: Paper) -> Optional[str]:
    """►►► **Jedes Papier hat einen Titel** (Inhaber 08.12.2026) – frei, aus dem Zusammenhang, aber
    nie leer und nie nur die Art (sie steht schon gross im Kopf). ◄◄◄ Der Grund als Satz, sonst
    ``None``; ``assert_title`` weist damit ab."""
    title, art = " ".join(paper.title.split()), " ".join(paper.art.split())
    if not title:
        return "Das Papier braucht einen Titel: worum es geht, z. B. «Arbeitsvertrag mit Thomas Stämpfli»."
    if title.casefold() == art.casefold():
        return (f"Der Titel sagt nur die Art «{art}» – sie steht schon im Kopf. Er sagt, worum es "
                f"geht, z. B. «{art} mit …».")
    return None


def assert_title(paper: Paper, *, field: str) -> None:
    if (why := title_problem(paper)) is not None:
        raise Invalid(why, field=field)


#: So viele Personen unterschreiben höchstens ein Papier.
MAX_SIGNERS = 10


class Turn(BaseModel):
    """Eine Runde im Gespräch – wer (``user`` · ``ai``) und was."""
    who: str
    text: str = Field(max_length=4000)


SYSTEM = (
    "Du schreibst Geschäftsdokumente für {firma}, ein Schweizer Maschinenbau-KMU. Schreibe "
    "auf Deutsch (Schweiz: «ss» statt «ß», Anrede «Sie»), klar, kurz und vollständig – wie ein "
    "erfahrener Sachbearbeiter. Erfinde keine Beträge, Daten oder Namen, die der Mensch nicht "
    "genannt hat; fehlt etwas Wesentliches, frage im Feld reply nach und lasse eine Lücke "
    "«[…]». Kein Briefkopf, keine Unterschriftszeilen, kein Datum – das setzt die Vorlage. "
    "Ändere bei einer Rückmeldung nur, was verlangt ist, und gib immer das ganze Papier zurück."
)


def compose(db: Session, *, actor: UserProfile, turns: list[Turn],
            current: Optional[Paper], chosen: list[UserProfile]) -> Optional[Paper]:
    """Eine Runde: Verlauf + letzter Stand rein, das neue Papier raus – oder ``None`` (keine
    KI, Deckel, Ausfall). ``chosen`` = wer im Feld «Unterschreiben» steht – die KI weiss es und
    nimmt niemanden dazu."""
    firm = legal.values_of(sites.find_operator(db)).get("firma") or "INEXXIO"
    talk = "\n".join(f"{'Mensch' if t.who == 'user' else 'Du'}: {t.text}" for t in turns[-20:])
    content = [{"type": "text", "text": f"Das Gespräch bisher:\n{talk}"}]
    if current is not None:
        content.append({"type": "text", "text": "Der letzte Stand des Papiers (JSON):\n"
                                                 + current.model_dump_json()})
    content.append({"type": "text", "text": (
        "Im Feld «Unterschreiben» stehen diese Personen – genau sie unterschreiben (nimm sie mit "
        "ihrer Objektnummer in signers auf, ergänze Partei, Firma und Funktion, wenn du sie kennst): "
        + "; ".join(_person_line(db, u) for u in chosen)) if chosen else (
        "Im Feld «Unterschreiben» steht niemand – signers bleibt leer. Soll jemand unterschreiben, "
        "sag dem Menschen, er trage die Person dort ein.")})
    return ai.ask(db, task="compose", actor=actor, system=SYSTEM.format(firma=firm),
                  content=content, schema=Paper)


def _person_line(db: Session, u: UserProfile) -> str:
    firm = sites.by_object_id(db, u.company_object_id) if u.company_object_id else None
    return f"{u.display_name} ({u.object_id}{', ' + sites.legal_name(firm) if firm else ''})"


def chosen(db: Session, ids: list[int], *, field: str) -> list[UserProfile]:
    """**Die Personen im Feld «Unterschreiben»** – eine unbekannte Nummer wird abgewiesen, mit
    dem Feld, aus dem sie kam (nie still weggelassen)."""
    ids = list(dict.fromkeys(ids))
    if len(ids) > MAX_SIGNERS:
        raise Invalid(f"Höchstens {MAX_SIGNERS} Personen unterschreiben ein Papier.", field=field)
    out = []
    for i in ids:
        u = people.by_object_id(db, i)
        if u is None:
            raise Invalid(f"Eine Person {i} gibt es nicht – wer unterschreibt, ist eine Person im "
                          f"ERP (Objektnummer).", field=field)
        out.append(u)
    return out


def who_signs(paper: Paper, chosen: list[UserProfile]) -> list[dict]:
    """►►► **Wer unterschreibt – das Feld ist der Meister.** ◄◄◄ Je Person im Feld ein Block,
    Partei, Firma und Funktion aus dem Papier (gleiche Objektnummer); wen die KI sonst nennt, der
    steht nicht auf dem Papier."""
    told = {s.object_id: s for s in paper.signers}
    out = []
    for u in chosen:
        s = told.get(u.object_id)
        out.append({"object_id": u.object_id, "name": u.display_name or str(u.object_id),
                    "party": s.party.strip() if s else "", "firm": s.firm.strip() if s else "",
                    "function": s.function.strip() if s else ""})
    return out


def render(db: Session, paper: Paper, signers: list[dict]) -> str:
    """Das Papier als A4-HTML in der Vorlage – mit dem Block jedes Unterzeichners
    (``who_signs``)."""
    values = legal.values_of(sites.find_operator(db))
    w = a4.Writing(
        word=paper.art.strip() or "Dokument", title=paper.title.strip() or paper.name,
        day=clock.day(clock.today()), intro=[p for p in paper.intro if p.strip()],
        sections=[legal.Section(title=s.title, blocks=[("p", p) for p in s.paragraphs if p.strip()]
                                + [("li", b) for b in s.bullets if b.strip()])
                  for s in paper.sections])
    return a4.written(w, sender=legal.sender_line(values), signers=[
        a4.Sign(object_id=x["object_id"], name=x["name"], party=x.get("party", ""),
                firm=x.get("firm", ""), function=x.get("function", "")) for x in signers])
