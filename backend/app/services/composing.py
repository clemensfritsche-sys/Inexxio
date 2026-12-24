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

from datetime import timedelta
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from ..core import clock
from ..domain import policy, tongue
from ..domain.errors import Invalid
from ..models import UserProfile
from . import ai, a4, conformity, legal, people, sites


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
    art: str = Field(description="Die Art des Dokuments in einem Wort, z. B. «Vertrag», «Bestätigung» – immer deutsch, so findet man "
                                 "es im ERP")
    word: str = Field("", max_length=80, description="Nur wenn das Papier nicht deutsch ist: die Art in seiner Sprache, z. B. "
                                                     "«Contrat» – sie steht gross im Kopf")
    name: str = Field(description="Was es von anderen derselben Art unterscheidet, z. B. «Wartung Heukran Muster AG 2027»")
    title: str = Field(description=(
        "Der Titel – Pflicht: die Überschrift des Texts, unter der Art im Kopf. Er sagt, worum es "
        "geht – mehr als die Art, nie nur sie, z. B. Art «Arbeitsvertrag» → «Arbeitsvertrag mit "
        "Lea Muster», Art «Vertrag» → «Wartung Heukran Muster AG 2027»"))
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
        return "Das Papier braucht einen Titel: worum es geht, z. B. «Arbeitsvertrag mit Lea Muster»."
    if title.casefold() in (art.casefold(), " ".join(paper.word.split()).casefold()):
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


#: ►► **Wie das Papier je Sprache geschrieben wird.** ◄◄
WRITE = {
    "de": "Deutsch (Schweiz: «ss» statt «ß», Anrede «Sie»)",
    "fr": "Französisch (Schweiz, Anrede «vous», Guillemets «…» ohne Abstand innen, Zahlen wie 1'200)",
    "en": "Englisch (britisch, Zahlen wie 1'200)",
    "it": "Italienisch (Schweiz, Anrede «Lei», Guillemets «…», Zahlen wie 1'200)",
}
#: Dazu, sobald das Papier nicht deutsch ist: was trotzdem deutsch bleibt.
FOREIGN = ("\n\nDas ganze Papier steht in dieser Sprache, auch Titel, Abschnitte, Partei und Funktion; die Art in seiner Sprache steht "
           "im Feld word. Deutsch bleiben nur die Felder art, name und reply. Das Gespräch führt der Mensch auf Deutsch.")

SYSTEM = (
    "Du schreibst Geschäftsdokumente für {firma}, ein Schweizer Maschinenbau-KMU. Schreibe "
    "auf {sprache}, klar, kurz und vollständig – wie ein "
    "erfahrener Sachbearbeiter. Erfinde keine Beträge, Daten oder Namen, die der Mensch nicht "
    "genannt hat; fehlt etwas Wesentliches, frage im Feld reply nach und lasse eine Lücke "
    "«[…]». Kein Briefkopf, keine Unterschriftszeilen, kein Datum – das setzt die Vorlage. "
    "Ändere bei einer Rückmeldung nur, was verlangt ist, und gib immer das ganze Papier zurück."
)


def system_for(firm: str, lang: str) -> str:
    """Der Auftrag an die KI – an die Sprache des Papiers gebunden."""
    return SYSTEM.format(firma=firm, sprache=WRITE[lang]) + ("" if lang == tongue.SOURCE else FOREIGN)


def language_for(chosen: Optional[str], about: list[UserProfile], *, german: bool = False) -> str:
    """►► **In welcher Sprache?** ◄◄ Die gewählte; sonst die der ersten Person von aussen, an die es geht (Unterzeichner, dann
    Referenzen); sonst Deutsch. ``german``: Arbeitsvertrag und Arbeitszeugnis sind immer deutsch (ihre Vorlage) – eine
    Übersetzung ist eine Lesehilfe (``translating``)."""
    if german:
        if chosen not in (None, tongue.SOURCE):
            raise Invalid("Arbeitsvertrag und Arbeitszeugnis entstehen auf Deutsch. Danach lässt sich das Dokument übersetzen.",
                          field="language")
        return tongue.SOURCE
    if chosen:
        return tongue.of(chosen)
    return next((tongue.of(u.language) for u in about if not policy.is_staff(u)), tongue.SOURCE)


def compose(db: Session, *, actor: UserProfile, turns: list[Turn],
            current: Optional[Paper], chosen: list[UserProfile],
            facts: Optional[str] = None, machine: Optional["conformity.Draft"] = None,
            lang: str = tongue.SOURCE) -> Optional[Paper]:
    """Eine Runde: Verlauf + letzter Stand rein, das neue Papier raus – oder ``None`` (keine
    KI, Deckel, Ausfall). ``chosen`` = wer im Feld «Unterschreiben» steht – die KI weiss es und
    nimmt niemanden dazu. ``lang``: die Sprache des Papiers (``language_for``)."""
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
    system = system_for(firm, lang)
    if facts is not None:     # Arbeitsvertrag oder -zeugnis: die Vorgabe und die Fakten der Anstellung
        system += "\n\n" + (REFERENCE if facts.startswith(REFERENCE_HEAD) else CONTRACT)
        content.insert(0, {"type": "text", "text": facts})
    if machine is not None:   # Risikobeurteilung oder Anleitung: die Vorgabe, die Fakten, danach die Prüfung im Code
        content.insert(0, {"type": "text", "text": machine.facts})
        paper = ai.ask(db, task="draft", actor=actor, system=f"{system}\n\n{MACHINE[machine.kind]}", content=content,
                       schema=Paper)
        return checked(paper, machine, turns) if paper is not None else None
    return ai.ask(db, task="compose", actor=actor, system=system, content=content, schema=Paper)


#: Die Vorgaben für die zwei Papiere der Mappe zur Konformität (``services/conformity``).
MACHINE = {kind: (Path(__file__).resolve().parents[1] / "assets" / "ai" / f"{name}.md").read_text("utf-8")
           for kind, name in (("risk", "risikobeurteilung"), ("manual", "betriebsanleitung"))}


def checked(paper: Paper, machine: "conformity.Draft", turns: list[Turn]) -> Paper:
    """►►► **Der Code prüft, was die KI schrieb** ◄◄◄ (``domain/conformity.review``): eine fremde Norm und ein Wert ohne Quelle
    werden zu «[prüfen: …]», ein fehlender Teil zu «[fehlt: …]». So ein Papier kommt nicht in die Mappe. Als Quelle zählt,
    was die Angaben, die Dokumente und der Mensch im Gespräch sagen – nie, was die KI vorher selbst schrieb."""
    from ..domain import conformity as dk
    said = "\n".join([machine.sources, *(t.text for t in turns if t.who == "user")])
    look = lambda rows: dk.review_all(rows, machine.norms, said)  # noqa: E731
    sections = [Section(title=dk.unmarked(s.title), paragraphs=look(s.paragraphs), bullets=look(s.bullets))
                for s in paper.sections if s.title != MISSING]
    text = "\n".join(x for s in sections for x in (s.title, *s.paragraphs, *s.bullets))
    left = dk.missing_parts(machine.kind, text, machine.data)
    if left:
        sections.append(Section(title=MISSING, bullets=[f"[fehlt: {x}]" for x in left]))
    out = paper.model_copy(update={"intro": look(paper.intro), "sections": sections})
    n = dk.gaps("\n".join([*out.intro, *(x for s in sections for x in (*s.paragraphs, *s.bullets))]))
    note = (f"Noch {n} offene {'Stelle' if n == 1 else 'Stellen'} in eckigen Klammern. Erst ohne sie kommt das Papier in die Mappe. "
            "Stimmt ein Wert, schreiben Sie ihn selbst hin, z. B. «230 V stimmt».")
    return out.model_copy(update={"reply": f"{paper.reply} {note}".strip()}) if n else out


#: Der Abschnitt, den der Code anhängt, wenn ein Teil fehlt.
MISSING = "Fehlt noch"


#: ►► **Die Vorgabe für einen Arbeitsvertrag** (Tor 1, ``tests/payroll_cases/d1_vertrag.md``) – die
#: Pflichtpunkte mit Mustersatz und was die KI nie darf. Kein fester Vorlagenweg: das gewöhnliche
#: Verfassen mit diesen Regeln und den Fakten der Anstellung. ◄◄
CONTRACT = (Path(__file__).resolve().parents[1] / "assets" / "ai" / "arbeitsvertrag.md").read_text("utf-8")

#: ►► **Die Vorgabe für ein Arbeitszeugnis** (OR 330a, ``tests/payroll_cases/d3_recht.md`` §7) – Aufbau
#: und Regeln (wahr, wohlwollend, keine Codes, nie Krankheit, Lohn oder Grund). ◄◄
REFERENCE = (Path(__file__).resolve().parents[1] / "assets" / "ai" / "arbeitszeugnis.md").read_text("utf-8")
REFERENCE_HEAD = "Die Fakten des Arbeitszeugnisses"
#: Die drei Sorten (OR 330a Abs. 1 und 2).
REFERENCE_SORTS = {"full": "Vollzeugnis", "interim": "Zwischenzeugnis", "confirmation": "Arbeitsbestätigung"}

_WEEKDAYS = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")
_FLAT = {"small": "Klein- und Repräsentationsspesen", "car": "Auto", "other": "übrige"}


def employment_facts(db: Session, actor: UserProfile, contract_id: int) -> str:
    """►► **Die Fakten einer Anstellung für den Arbeitsvertrag** – Vertrag, Personalangaben
    (nur bestätigte), Gesellschaft und Sätze; was fehlt, heisst «fehlt». ◄◄ Nur der Admin.
    IBAN, AHV-Nummer, Beitragssätze und Tarife stehen nie darin (Regel 10 der Vorgabe)."""
    from ..domain import payroll as pr
    from ..domain import policy
    from ..domain import timekeeping as tk
    from ..domain.errors import NotFound
    from ..models import TimeContract
    from . import pay_rates, staff_facts, time_book
    policy.require(actor, "pay.admin")
    c = db.get(TimeContract, contract_id)
    person = people.by_object_id(db, c.person_object_id) if c is not None else None
    if person is None or c is None:
        raise NotFound(f"Eine Anstellung mit Lohn «{contract_id}» gibt es nicht.")
    book = time_book.load(db, person)
    first = time_book.first_of(book, c) or c
    company = time_book.company_id(person)
    firm = sites.by_object_id(db, company)
    rates = pay_rates.at(db, company, c.valid_from)
    n = rates.normal_weekly_minutes if rates else None
    rows = staff_facts.rows_of(db, person.object_id)
    today = clock.today()
    sex = staff_facts.at(db, person.object_id, "sex", today, rows=rows)
    seat = legal.values_of(firm)
    home = staff_facts.residence(db, person)
    addr = _home_line(db, person)
    miss = "fehlt"
    lines = [
        "Die Fakten der Anstellung (nur diese Werte gelten):",
        f"- Gesellschaft: {seat.get('firma') or miss}, {seat.get('strasse') or miss}, "
        f"{seat.get('plz', '')} {seat.get('ort') or miss}, UID {seat.get('uid') or miss}",
        f"- Person: {person.display_name}, geboren am "
        f"{clock.day(person.date_of_birth) if person.date_of_birth else miss}, wohnhaft {addr or miss}"
        f" (Kanton {home[0] or miss})",
        f"- Geschlecht: {(sex.value or {}).get('sex') if sex else 'keine Angabe'}",
        f"- Beginn des Vertrags: {clock.day(c.valid_from)}; Beginn des Arbeitsverhältnisses: "
        f"{clock.day(first.valid_from)}",
        f"- Dienstjahre ab: {clock.day(first.service_from) if first.service_from else miss}"
        + (" (Übernahme nach Art. 333 OR von HS Steiner)" if first.service_from
           and first.service_from < first.valid_from else ""),
        f"- Funktion: {c.function}",
        f"- Wochenstunden: {c.weekly_minutes / 60:g}; Pensum: "
        + (f"{pr.pensum(c.weekly_minutes, n):.1f} % (100 % = {n / 60:g} Stunden)" if n else miss),
        f"- Arbeitstage: {', '.join(_WEEKDAYS[d] for d in tk.days_of(c.workdays))}",
        f"- Monatslohn brutto: CHF {c.monthly_wage:,.2f}".replace(",", "'")
        + (f" (bei 100 %: CHF {pr.wage_100(c.monthly_wage, c.weekly_minutes, n):,.2f})".replace(",", "'")
           if n else ""),
        f"- 13. Monatslohn: {'ja' if c.thirteenth else 'nein'}",
        "- Höhere leitende Tätigkeit: " + (
            "ja – Überstunden sind mit dem Monatslohn abgegolten (Ziffer 13, Variante leitend)" if c.overtime_included
            else "nein – Überstunden und Überzeit: Ausgleich durch Freizeit gleicher Dauer nach Rücksprache, "
                 "Überzeit innert 12 Monaten; sonst ausbezahlt mit 25 % Zuschlag (fest, Ziffer 13)"),
        f"- Ferienwochen: {c.vacation_weeks or tk.legal_weeks_label(person.date_of_birth, c.valid_from)}"
        "; unbezahlter Urlaub kürzt den Anspruch anteilig",
        f"- Probezeit: {first.probation_months} Monat(e); Frist in der Probezeit: "
        f"{pr.PROBATION_NOTICE_DAYS} Tage (Gesetz)",
        "- Kündigungsfrist: Gesetz – auf das Ende eines Monats, im 1. Dienstjahr 1 Monat, im 2. bis "
        "9. Dienstjahr 2 Monate, danach 3 Monate; schriftlich",
        "- Pauschalspesen: " + (f"CHF {c.flat_expenses} je Monat ({_FLAT[c.flat_expenses_kind]}),"
                                 f" Spesenreglement genehmigt am "
                                 f"{clock.day(rates.expense_rules_approved_on)}"
                                 if c.flat_expenses and rates else "keine"),
        f"- Pensionskasse: {rates.pk_name if rates and rates.pk_name else 'keine Angabe'}",
        f"- Kinder gemeldet: {'ja' if any(r.kind == 'child' and r.confirmed_by for r in rows) else 'nein'}",
        f"- Quellensteuer: {'ja' if staff_facts.qst_liable(rows, today) else 'nein'}",
    ]
    return "\n".join(lines)


def reference_facts(db: Session, actor: UserProfile, person_id: int, sort: str) -> str:
    """►► **Die Fakten eines Arbeitszeugnisses** – Person, Gesellschaft, Dienstbeginn, Austritt und je
    Vertrag Funktion und Pensum mit Zeitraum. ◄◄ Nur der Admin. **Nie** darin: Lohn, Absenzen,
    Krankheit, Unfall, Grund des Austritts, wer kündigte, Personalangaben (d3_recht §7.2)."""
    from ..domain import payroll as pr
    from ..domain import policy
    from ..domain.errors import NotFound
    from . import leaving, pay_rates, staff_facts, time_book
    policy.require(actor, "pay.admin")
    person = people.by_object_id(db, person_id)
    book = time_book.load(db, person) if person is not None else None
    wages = list(book.contracts) if book else []
    if not wages:
        raise NotFound(f"Eine Anstellung mit Lohn für «{person_id}» gibt es nicht.")
    first = time_book.first_of(book, wages[-1]) or wages[0]
    a = leaving.exit_day(db, person, book)
    final = sort != "interim" and a is not None
    sex = staff_facts.at(db, person.object_id, "sex", clock.today())
    word = {"female": "Frau", "male": "Herr"}.get((sex.value or {}).get("sex") if sex else None, "keine")
    company = time_book.company_id(person)
    firm = legal.values_of(sites.by_object_id(db, company))
    miss = "fehlt"
    lines = [
        f"{REFERENCE_HEAD} (nur diese Werte gelten):",
        f"- Sorte: {REFERENCE_SORTS[sort]}",
        f"- Person: {person.display_name}, geboren am "
        f"{clock.day(person.date_of_birth) if person.date_of_birth else miss}; Anrede: {word}",
        f"- Gesellschaft: {firm.get('firma') or miss}, {firm.get('ort') or miss}",
        f"- Eintritt: {clock.day(first.valid_from)}"
        + (f"; Dienstjahre ab {clock.day(first.service_from)} (bei HS Steiner, Übernahme nach Art. 333 OR "
           f"auf den {clock.day(first.valid_from)})"
           if first.service_from and first.service_from < first.valid_from else ""),
        f"- Austritt: {clock.day(a)}" if final else "- Austritt: keiner (angestellt)",
        f"- Datum des Zeugnisses: {clock.day(a) if final else clock.day(clock.today())}",
    ]
    for c in [w for w in wages if w.valid_from >= first.valid_from]:
        later = [w for w in wages if w.valid_from > c.valid_from]
        until = later[0].valid_from - timedelta(days=1) if later else (a if final else None)
        rates = pay_rates.at(db, company, c.valid_from)
        n = rates.normal_weekly_minutes if rates else None
        lines.append(f"- Vom {clock.day(c.valid_from)} bis {clock.day(until) if until else 'heute'}: "
                     f"{c.function or miss}, Pensum "
                     + (f"{pr.pensum(c.weekly_minutes, n):.1f}".removesuffix(".0") + " %" if n else miss))
    return "\n".join(lines)


def _home_line(db: Session, person: UserProfile) -> Optional[str]:
    """Die private Standardanschrift als eine Zeile."""
    from . import address_book
    a = address_book.default(db, person.id, "delivery", address_book.PRIVATE)
    if a is None:
        return None
    return ", ".join(x for x in (getattr(a, "street1", None),
                                 " ".join(y for y in (getattr(a, "zip", None),
                                                      getattr(a, "city", None)) if y)) if x)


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


def render(db: Session, paper: Paper, signers: list[dict], lang: str = tongue.SOURCE, note: str = "") -> str:
    """Das Papier als A4-HTML in der Vorlage, in seiner Sprache – mit dem Block jedes Unterzeichners
    (``who_signs``). ``note``: ein Satz zuoberst (die Übersetzung nennt ihr Original)."""
    values = legal.values_of(sites.find_operator(db))
    w = a4.Writing(
        word=paper.word.strip() or paper.art.strip() or "Dokument", title=paper.title.strip() or paper.name,
        day=clock.day(clock.today()), intro=[p for p in (note, *paper.intro) if p.strip()],
        sections=[legal.Section(title=s.title, blocks=[("p", p) for p in s.paragraphs if p.strip()]
                                + [("li", b) for b in s.bullets if b.strip()])
                  for s in paper.sections])
    with tongue.speaking(lang):
        return a4.written(w, sender=legal.sender_line(values), signers=[
            a4.Sign(object_id=x["object_id"], name=x["name"], party=x.get("party", ""),
                    firm=x.get("firm", ""), function=x.get("function", "")) for x in signers])
