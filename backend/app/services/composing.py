"""►►► **Verfassen – ein Papier im Gespräch mit der KI.** ◄◄◄

Der Mensch sagt, was er braucht; die KI schreibt das Papier (Art, Name, Titel, Einleitung,
Abschnitte) und schlägt vor, wer unterschreibt. Gesetzt wird es in der EINEN Vorlage
(``a4.written``), auf A4-Seiten wie jeder Beleg. Das Gespräch lebt im Browser: jede
Runde schickt den Verlauf und den letzten Stand mit, gespeichert wird nichts – ein Dokument
entsteht erst mit der Freigabe (Regel 2).

Ohne KI gibt es kein Verfassen (die Kachel steht gesperrt da); sonst geht alles ohne sie.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from ..core import clock
from ..models import UserProfile
from . import ai, a4, legal, people, sites


class Section(BaseModel):
    title: str = Field(description="Überschrift des Abschnitts, z. B. «1. Gegenstand»")
    paragraphs: list[str] = Field(default_factory=list, description="Absätze, je ein Eintrag")
    bullets: list[str] = Field(default_factory=list, description="Aufzählungspunkte nach den Absätzen")


class Signatory(BaseModel):
    """Wer unterschreibt – so steht es im Block unter dem Papier."""
    name: str = Field(max_length=120, description="Vor- und Nachname, wie die Person im ERP heisst – "
                                                  "nur wer dort genau einmal so heisst, bekommt einen Block")
    party: str = Field("", max_length=60, description="Wofür sie unterschreibt, wie das Papier die Partei "
                                                     "nennt, z. B. «Arbeitgeberin», «Auftraggeber»; leer, wenn keine")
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
    title: str = Field(description="Der Titel auf dem Papier")
    intro: list[str] = Field(default_factory=list, description="Einleitende Absätze vor den Abschnitten")
    sections: list[Section] = Field(default_factory=list, description="Die Abschnitte des Papiers, in ihrer Reihenfolge")
    signers: list[Signatory] = Field(default_factory=list,
                                  description="Jede Person, die unterschreiben soll, mit Partei, Firma und "
                                              "Funktion – leer, wenn niemand unterschreibt")

    @field_validator("signers", mode="before")
    @classmethod
    def _names(cls, v):
        # Ein Papier von früher (im Browser) nennt nur Namen.
        return [{"name": x} if isinstance(x, str) else x for x in v] if isinstance(v, list) else v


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
            current: Optional[Paper], chosen: Optional[list[UserProfile]] = None) -> Optional[Paper]:
    """Eine Runde: Verlauf + letzter Stand rein, das neue Papier raus – oder ``None`` (keine
    KI, Deckel, Ausfall). ``chosen`` = wer im Feld «Unterschreiben» steht – die KI weiss es."""
    firm = legal.values_of(sites.find_operator(db)).get("firma") or "INEXXIO"
    talk = "\n".join(f"{'Mensch' if t.who == 'user' else 'Du'}: {t.text}" for t in turns[-20:])
    content = [{"type": "text", "text": f"Das Gespräch bisher:\n{talk}"}]
    if current is not None:
        content.append({"type": "text", "text": "Der letzte Stand des Papiers (JSON):\n"
                                                 + current.model_dump_json()})
    if chosen:
        content.append({"type": "text", "text": "Im Entwurf gewählt – diese Personen unterschreiben "
                        "(nimm sie so in signers auf, ergänze Partei, Firma und Funktion, wenn du sie "
                        "kennst): " + "; ".join(_person_line(db, u) for u in chosen)})
    return ai.ask(db, task="compose", actor=actor, system=SYSTEM.format(firma=firm),
                  content=content, schema=Paper)


def signers_of(db: Session, signers: list[Signatory]) -> list[dict]:
    """**Wer unterschreiben soll** – ein Name wird zur Person nur, wenn er genau eine trifft."""
    out = []
    for s in signers[:10]:
        name = s.name
        words = name.split()
        if not words:
            continue
        # Gesucht wird nach einem Wort (die Suche kennt Vor- ODER Nachname), passen muss der
        # ganze Name – sonst würde «Beat Muster» zu jedem Muster.
        found = [u for u in people.search(db, words[-1], limit=50)
                 if " ".join((u.display_name or "").lower().split()) == " ".join(w.lower() for w in words)]
        if len(found) == 1 and all(x["object_id"] != found[0].object_id for x in out):
            out.append({"object_id": found[0].object_id, "name": found[0].display_name or name,
                        "party": s.party.strip(), "firm": s.firm.strip(), "function": s.function.strip()})
    return out


def _person_line(db: Session, u: UserProfile) -> str:
    firm = sites.by_object_id(db, u.company_object_id) if u.company_object_id else None
    return f"{u.display_name} ({u.object_id}{', ' + sites.legal_name(firm) if firm else ''})"


def chosen(db: Session, ids: Optional[list[int]]) -> list[UserProfile]:
    """Die Personen im Feld «Unterschreiben» – eine unbekannte Nummer ist keine Person."""
    return [u for i in dict.fromkeys(ids or []) if (u := people.by_object_id(db, i)) is not None]


def who_signs(db: Session, paper: Paper, ids: Optional[list[int]], *, asked: bool) -> list[dict]:
    """►►► **Wer unterschreibt – das Feld ist der Meister.** ◄◄◄ Die Personen im Feld
    «Unterschreiben» bekommen je einen Block, Partei, Firma und Funktion aus dem Papier (gleicher
    Name). Nennt die KI in einer Runde jemanden dazu, kommt er hinzu; wird nur neu gesetzt (ohne
    Gespräch, nach einer Änderung im Feld), gilt allein das Feld. Ohne Feld (ein Vorschlag aus
    Claude) gelten die Namen im Papier."""
    named = signers_of(db, paper.signers)
    if ids is None:
        return named
    by_name = {" ".join(s.name.lower().split()): s for s in paper.signers}
    out = []
    for u in chosen(db, ids):
        s = by_name.get(" ".join((u.display_name or "").lower().split()))
        out.append({"object_id": u.object_id, "name": u.display_name or str(u.object_id),
                    "party": s.party.strip() if s else "", "firm": s.firm.strip() if s else "",
                    "function": s.function.strip() if s else ""})
    if asked:
        out += [x for x in named if all(x["object_id"] != o["object_id"] for o in out)]
    return out[:10]


def render(db: Session, paper: Paper, signers: list[dict]) -> str:
    """Das Papier als A4-HTML in der Vorlage – mit dem Block jedes Unterzeichners
    (``signers_of``)."""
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
