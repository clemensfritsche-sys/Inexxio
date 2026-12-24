"""►►► **Die Rechtstexte – AGB und Datenschutz sind Dokumente der Gesellschaft.** ◄◄◄

**AGB und Datenschutz** sind Pflichtfelder jeder eigenen Gesellschaft (``company.agb`` ·
``company.privacy``): je ein Dokument in der einen Ablage, geändert wird durch ein neues
Dokument im Feld, nie leer. Die Fassung gilt ab ``facts.valid_from`` (sonst ab der
Freigabe). **Angehängt werden sie nirgends** (Inhaber 20.12.2026): die Offerte nennt die Fassung
in einem Satz mit dem Link auf ``/agb`` und hält das Dokument fest (``offers.terms_document_id``). Die Website zeigt die AGB der Gesellschaft zum Land des Besuchers, den
Datenschutz und das Impressum des Betreibers.

``app/assets/legal/<art>/<JJJJ-MM-TT>.md`` ist die **Vorlage**: «Aus Vorlage» an der
Gesellschaft legt daraus ein Dokument an (ein Mensch entscheidet, nie von selbst); das
**Impressum** ist kein Dokument, sondern die Angaben des Betreibers in dieser Vorlage.

**Ein Text für alle**: es gibt keine Teile für Geschäfts- und Endkunden – wo etwas nur für
eine Seite gilt, sagt es der Satz selbst.

**Die Übersetzung ist eine Lesehilfe** (``assets/legal/<art>/<sprache>/<JJJJ-MM-TT>.md``, gleiches Datum wie das Original): sie steht
nur da, wenn der geltende deutsche Text Zeichen für Zeichen die Vorlage ist, zu der sie gehört (``translation``) – sonst Deutsch.
Zuoberst sagt sie, dass die deutsche Fassung gilt.

Die Datei ist schlichtes Markdown: ``#`` Titel, Absätze davor sind die Einleitung, ``##`` je
Abschnitt, darin Absätze und ``-`` Aufzählungen. **Werte aus dem ERP** stehen als
``{{schlüssel}}`` (``FIELDS``) und kommen von der Gesellschaft, die das Dokument stellt – sonst
vom Betreiber. Fehlt ein Wert, fällt die Zeile weg; erfunden wird nichts.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Optional

from ..core import clock
from . import address, sites
from ..domain import tongue
from ..domain.errors import Invalid, NotFound
from ..domain.tongue import say

DIR = Path(__file__).resolve().parent.parent / "assets" / "legal"

#: Die Arten – Schlüssel, das grosse Wort auf dem Papier, der Titel.
KINDS: dict[str, tuple[str, str]] = {
    "agb": ("AGB", "Allgemeine Geschäftsbedingungen"),
    "datenschutz": ("Datenschutz", "Datenschutzerklärung"),
    "impressum": ("Impressum", "Impressum"),
}
AGB = "agb"

_SLOT = re.compile(r"\{\{\s*([a-z]+)\s*\}\}")


@dataclass
class Section:
    title: str
    blocks: list[tuple[str, str]] = field(default_factory=list)   # ("p"|"li", Text)


@dataclass
class Text:
    """Eine Fassung eines Rechtstexts – Art, Datum, Einleitung, Abschnitte."""
    kind: str
    valid_from: date
    title: str
    intro: list[str] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    #: In dieser Sprache steht der Text da – gesetzt wird das Papier in ihr (``tongue.speaking``).
    lang: str = tongue.SOURCE

    @property
    def key(self) -> str:
        return self.valid_from.isoformat()

    @property
    def day(self) -> str:
        """Das Datum, wie es auf dem Papier steht – «01.01.2026»."""
        return clock.day(self.valid_from)

    @property
    def word(self) -> str:
        return say(KINDS[self.kind][0])

    @property
    def date_label(self) -> str:
        """AGB gelten ab einem Tag; Datenschutz und Impressum haben einen Stand."""
        return say("Gültig ab") if self.kind == AGB else say("Stand")


def versions(kind: str) -> list[date]:
    """Alle Fassungen einer Art, älteste zuerst."""
    out = []
    for f in (DIR / kind).glob("*.md"):
        try:
            out.append(date.fromisoformat(f.stem))
        except ValueError:
            continue
    return sorted(out)


def page_url(kind: str) -> str:
    """Die Seite eines Rechtstexts auf der Website, in der Sprache des Papiers, das sie nennt: «…/agb», «…/agb?lang=fr»."""
    lang = tongue.current()
    return f"{sites.website_url()}/{kind}" + ("" if lang == tongue.SOURCE else f"?lang={lang}")


def translation(kind: str, german: str, lang: str) -> Optional[str]:
    """►► **Die Übersetzung genau dieses deutschen Texts** ◄◄ – gesucht wird die Vorlage, die Zeichen für Zeichen gleich ist; hat
    jemand den Text im ERP geändert, oder ist diese Fassung nicht übersetzt, gibt es keine (``None``)."""
    if lang == tongue.SOURCE or lang not in tongue.LANGUAGES:
        return None
    for day in reversed(versions(kind)):
        file = f"{day.isoformat()}.md"
        if (DIR / kind / file).read_text(encoding="utf-8") == german:
            other = DIR / kind / lang / file
            return other.read_text(encoding="utf-8") if other.exists() else None
    return None


def in_language(kind: str, valid_from: date, german: str, values: dict[str, str], lang: str) -> Text:
    """Ein deutscher Text (roh, mit ``{{…}}``) in dieser Sprache, wenn es die Übersetzung gibt – sonst deutsch."""
    other = translation(kind, german, lang)
    if other is None:
        return parse(kind, valid_from, fill(german, values))
    with tongue.speaking(lang):
        text = parse(kind, valid_from, fill(other, values))
        text.lang = lang
        text.intro.insert(0, say("Übersetzung zur Information. Massgebend ist die deutsche Fassung."))
    return text


def fill(text: str, values: dict[str, str]) -> str:
    """Setzt die Werte ein; eine Zeile, der ein Wert fehlt, fällt weg."""
    out = []
    for line in text.splitlines():
        keys = _SLOT.findall(line)
        if any(not (values.get(k) or "").strip() for k in keys):
            continue
        out.append(_SLOT.sub(lambda m: values[m.group(1)].strip(), line))
    return "\n".join(out)


def parse(kind: str, valid_from: date, text: str) -> Text:
    """Markdown in Einleitung und Abschnitte – nur die Formen, die die Dateien kennen."""
    doc = Text(kind=kind, valid_from=valid_from, title=KINDS[kind][1])
    section: Optional[Section] = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("## "):
            section = Section(line[3:].strip())
            doc.sections.append(section)
        elif line.startswith("# "):
            doc.title = line[2:].strip()
        elif section is None:
            doc.intro.append(line)
        else:
            section.blocks.append(("li", line[2:].strip()) if line.startswith("- ")
                                  else ("p", line))
    return doc


def values_of(company: Any) -> dict[str, str]:
    """**Die Werte einer Gesellschaft** für ``{{…}}`` – aus dem ERP, eine Stelle."""
    if company is None:
        return {}
    seat = address.of_company(company)

    def clean(v: Any) -> str:
        v = (str(v) if v is not None else "").strip()
        return "" if v == "—" else v

    return {
        "firma": clean(sites.legal_name(company)),
        "strasse": clean(seat.get("street1")),
        "plz": clean(seat.get("zip")),
        "ort": clean(seat.get("city")),
        "telefon": clean(getattr(company, "phone", None)),
        "email": clean(getattr(company, "email", None)),
        "uid": clean(_uid(company)),
    }


def sender_line(values: dict[str, str]) -> list[str]:
    """Der Absender in der Fusszeile – Name, Sitz, MWST-Nummer; die Vorlage trennt die Teile
    (``a4.joined``)."""
    place = " ".join(x for x in (values.get("plz"), values.get("ort")) if x)
    return [x for x in (values.get("firma"), values.get("strasse"), place, values.get("uid")) if x]


def of_operator(db) -> dict[str, str]:
    """Die Werte des Betreibers – für die Seiten ``/agb``, ``/datenschutz``, ``/impressum``."""
    return values_of(sites.find_operator(db))


def _uid(company: Any) -> str:
    return sites.uid_of(company) or ""



# ---------------------------------------------------------------------------
# Die Dokumente einer Gesellschaft
# ---------------------------------------------------------------------------

#: Welche Art in welchem Pflichtfeld der Gesellschaft steht. Das Impressum hat keins.
FIELD_OF = {AGB: "company.agb", "datenschutz": "company.privacy"}
MARKDOWN = "text/markdown"


def document_of(db, company: Any, kind: str):
    """Das Dokument im Pflichtfeld einer Gesellschaft – oder ``None``."""
    from . import documents
    if company is None or kind not in FIELD_OF or not getattr(company, "object_id", None):
        return None
    return documents.field_document(db, company.object_id, FIELD_OF[kind])


def valid_from_of(doc: Any) -> date:
    """Ab wann eine Fassung gilt – so, wie sie freigegeben wurde."""
    try:
        return date.fromisoformat(str((doc.facts or {}).get("valid_from")))
    except ValueError:
        return clock.local_day(doc.created_at)


def text_of(db, company: Any, kind: str = AGB) -> Optional[Text]:
    """►►► **Der Rechtstext einer Gesellschaft** – mit ihren Werten eingesetzt. ◄◄◄

    Ein Text aus der Vorlage (Markdown) wird Seite für Seite gesetzt; eine andere Datei (ein
    PDF) nennt sich mit ihrer Nummer – angehängt wird, was sich setzen lässt."""
    from . import documents, objects
    doc = document_of(db, company, kind)
    if doc is None:
        return None
    day = valid_from_of(doc)
    raw = documents.raw_of(db, doc)
    if doc.mime == MARKDOWN and raw is not None:
        return parse(kind, day, fill(raw.decode("utf-8", "replace"), values_of(company)))
    text = Text(kind=kind, valid_from=day, title=KINDS[kind][1])
    text.intro.append(f"Es gilt das Dokument {objects.obj_nr(doc.object_id)} "
                      f"«{doc.name}» in der Fassung vom {text.day}.")
    return text


def from_template(db, company: Any, kind: str, actor: Any):
    """**«Aus Vorlage»** – ein Mensch übernimmt die Vorlage als Dokument seiner Gesellschaft
    (``company.agb`` · ``company.privacy``). Gilt ab heute."""
    from . import fields
    if kind not in FIELD_OF:
        raise Invalid(f"Eine Vorlage «{kind}» gibt es nicht.")
    found = template(kind)
    if found is None:
        raise NotFound(f"Die Vorlage «{kind}» ist nicht hinterlegt.")
    doc = _file_template(db, company, kind, found, clock.today(), actor)
    return fields.apply(db, actor=actor, doc=doc, object_id=company.object_id, part=None,
                        field=FIELD_OF[kind])


def template(kind: str, on: Optional[date] = None) -> Optional[tuple[date, str]]:
    """Die Vorlage, wie sie an einem Tag gilt – Datum und roher Text (mit ``{{…}}``)."""
    day = on or clock.today()
    valid = [d for d in versions(kind) if d <= day]
    if not valid:
        return None
    return valid[-1], (DIR / kind / f"{valid[-1].isoformat()}.md").read_text(encoding="utf-8")


def _file_template(db, company: Any, kind: str, found: tuple[date, str], valid: date,
                   actor: Any):
    """Die Vorlage als Dokument – dieselbe Vorlage ist dasselbe Dokument (Regel 1), auch für
    zwei Gesellschaften; die Werte setzt erst das Papier ein."""
    from . import documents
    word = KINDS[kind][0]
    doc, _ = documents.file(
        db, raw=found[1].encode("utf-8"), filename=f"{word}.md", mime=MARKDOWN, art=word,
        name=f"Vorlage vom {clock.day(found[0])}", source="compose", refs=[],
        actor=actor, facts={"kind": kind, "valid_from": valid.isoformat(),
                            "template": found[0].isoformat()})
    return doc


def for_visitor(db, kind: str, country: Optional[str], lang: str = tongue.SOURCE
                ) -> tuple[Optional[Text], Optional[str], dict[str, str]]:
    """►►► **Was die Website zeigt** – ``(Text, Datei-Link, Werte)``. ◄◄◄ Die AGB der
    Gesellschaft zum Land des Besuchers (``sites.company_for_country``), Datenschutz und
    Impressum des Betreibers. Ein Text aus der Vorlage wird gesetzt; eine andere Datei (PDF)
    zeigt die Seite, wie sie ist. ``lang``: übersetzt, wo es die Übersetzung genau dieses Texts gibt."""
    from . import documents
    company = (sites.company_for_country(db, country) if kind == AGB
               else sites.find_operator(db))
    values = values_of(company)
    if kind not in FIELD_OF:
        found = template(kind)
        return (in_language(kind, *found, values, lang) if found else None), None, values
    owner = company if document_of(db, company, kind) is not None else sites.find_operator(db)
    doc = document_of(db, owner, kind)
    if doc is None:
        return None, None, values
    if doc.mime == MARKDOWN:
        values, raw = values_of(owner), documents.raw_of(db, doc)
        text = (in_language(kind, valid_from_of(doc), raw.decode("utf-8", "replace"), values, lang) if raw is not None
                else text_of(db, owner, kind))
        return text, None, values
    return None, documents.file_url(db, doc), values


def outdated(db, company: Any, kind: str) -> Optional[date]:
    """►► **Gilt eine neuere Vorlage als die im Pflichtfeld?** – ihr Datum, oder ``None``. ◄◄ Nur für ein
    Dokument, das selbst aus der Vorlage stammt (``facts.template``); ein eigenes (PDF) wählt der Mensch."""
    doc = document_of(db, company, kind)
    found = template(kind)
    if doc is None or found is None:
        return None
    try:
        had = date.fromisoformat(str((doc.facts or {}).get("template")))
    except ValueError:
        return None
    return found[0] if found[0] > had else None


def adopt_templates(db) -> int:
    """►►► **Die Vorlagen einmal als Dokumente** – beim Start (``main.lifespan``). ◄◄◄ Gibt es
    noch nirgends ein Rechtstext-Feld (eine frische Datenbank), wird die Vorlage das Dokument
    jeder eigenen Gesellschaft; danach nie wieder (eine neue Gesellschaft wählt selbst,
    «Aus Vorlage»). Gibt zurück, wie viele Felder gesetzt wurden."""
    from ..models import CompanySettings, DocumentRef
    from . import documents
    if (db.query(DocumentRef.id).filter(DocumentRef.field.in_(tuple(FIELD_OF.values())))
            .first() is not None):
        return 0
    own = (db.query(CompanySettings).filter(CompanySettings.is_own.is_(True),
                                            CompanySettings.is_active.is_(True)).all())
    count = 0
    for kind, field_key in FIELD_OF.items():
        found = template(kind)
        if found is None:
            continue
        for company in own:
            if not company.object_id:
                continue
            doc = _file_template(db, company, kind, found, found[0], None)
            documents.set_field(db, document_object_id=doc.object_id,
                                object_id=company.object_id, part=None, field=field_key)
            count += 1
    db.flush()
    return count
